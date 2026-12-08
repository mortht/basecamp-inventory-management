<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { formatCurrencyWithDecimals } from '../utils/currency'

const { t, currentCurrency, translateProductName } = useI18n()

const loading = ref(true)
const error = ref(null)
const forecasts = ref([])
const budget = ref(0)
const excludedSkus = ref(new Set())
const submitting = ref(false)
const submitError = ref(null)
const placedOrder = ref(null)

const formatMoney = (amount) => formatCurrencyWithDecimals(amount, currentCurrency.value, 2)

// Same formula as getChangePercent in Demand.vue, but numeric. Zero baseline is
// treated as 0% growth to avoid Infinity/NaN breaking the sort.
const getGrowth = (f) => {
  if (!f.current_demand) return 0
  return (f.forecasted_demand - f.current_demand) / f.current_demand * 100
}

const trendRank = { increasing: 0, stable: 1, decreasing: 2 }

const rankedItems = computed(() => {
  return [...forecasts.value].sort((a, b) => {
    const byTrend = (trendRank[a.trend] ?? 3) - (trendRank[b.trend] ?? 3)
    if (byTrend !== 0) return byTrend
    return getGrowth(b) - getGrowth(a)
  })
})

// Slider max: cost of every item at full recommended quantity, rounded up to a whole unit.
const maxBudget = computed(() => {
  const cents = forecasts.value.reduce(
    (sum, f) => sum + f.forecasted_demand * Math.round(f.unit_cost * 100), 0)
  return Math.ceil(cents / 100)
})

// Greedy fill. All money math is done in integer cents so that the total the UI
// shows as within budget is not pushed over it by float error (the server
// rejects totals above the budget).
const allocations = computed(() => {
  let remainingCents = Math.round(budget.value * 100)
  return rankedItems.value.map(f => {
    const costCents = Math.round(f.unit_cost * 100)
    let quantity = 0
    // Excluded rows are skipped so their budget flows to the next items.
    if (!excludedSkus.value.has(f.item_sku) && costCents > 0) {
      const fullCents = f.forecasted_demand * costCents
      quantity = fullCents <= remainingCents
        ? f.forecasted_demand
        : Math.floor(remainingCents / costCents)
    }
    const lineCents = quantity * costCents
    remainingCents -= lineCents
    return { forecast: f, quantity, lineTotal: lineCents / 100, lineCents }
  })
})

const selectedLines = computed(() => allocations.value.filter(a => a.quantity > 0))

const usedCents = computed(() => selectedLines.value.reduce((s, a) => s + a.lineCents, 0))
const budgetUsed = computed(() => usedCents.value / 100)
const budgetRemaining = computed(() => (Math.round(budget.value * 100) - usedCents.value) / 100)

const orderLeadTime = computed(() => {
  if (!selectedLines.value.length) return null
  return Math.max(...selectedLines.value.map(a => a.forecast.lead_time_days))
})

const toggleExcluded = (sku) => {
  // Replace the Set so reactivity is triggered regardless of Set tracking details.
  const next = new Set(excludedSkus.value)
  if (next.has(sku)) next.delete(sku)
  else next.add(sku)
  excludedSkus.value = next
}

// placedOrder blocks re-submission: the confirmation refers to the current selection,
// so placing again would create a duplicate order.
const canPlaceOrder = computed(() =>
  selectedLines.value.length > 0 && !submitting.value && !placedOrder.value)

// Changing the budget or exclusions means the user is building a new order, so the
// previous confirmation no longer applies and Place Order is re-enabled.
watch([budget, excludedSkus], () => { placedOrder.value = null })

const loadData = async () => {
  try {
    loading.value = true
    error.value = null
    forecasts.value = await api.getDemandForecasts()
    budget.value = Math.floor(maxBudget.value / 2)
  } catch (err) {
    error.value = t('restocking.loadFailed') + ': ' + err.message
  } finally {
    loading.value = false
  }
}

const placeOrder = async () => {
  if (!canPlaceOrder.value) return
  submitting.value = true
  submitError.value = null
  placedOrder.value = null
  try {
    placedOrder.value = await api.createRestockingOrder({
      budget: budget.value,
      items: selectedLines.value.map(a => ({ sku: a.forecast.item_sku, quantity: a.quantity }))
    })
  } catch (err) {
    // FastAPI 422 validation errors return `detail` as an array of objects; rendering
    // that would show "[object Object]", so only trust string details.
    const detail = err.response?.data?.detail
    submitError.value = typeof detail === 'string' && detail ? detail : t('restocking.failed')
  } finally {
    submitting.value = false
  }
}

onMounted(loadData)
</script>

<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div v-if="loading" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <div v-else>
      <div class="card budget-card">
        <div class="budget-header">
          <label for="budget-slider" class="budget-label">{{ t('restocking.budget') }}</label>
          <span class="budget-value">{{ formatMoney(budget) }}</span>
        </div>
        <input
          id="budget-slider"
          v-model.number="budget"
          type="range"
          min="0"
          :max="maxBudget"
          step="1"
          class="budget-slider"
        />
        <div class="budget-max">{{ t('restocking.budgetMax', { amount: formatMoney(maxBudget) }) }}</div>
      </div>

      <div class="summary-grid">
        <div class="summary-card">
          <div class="summary-label">{{ t('restocking.budgetUsed') }}</div>
          <div class="summary-value">{{ formatMoney(budgetUsed) }}</div>
        </div>
        <div class="summary-card">
          <div class="summary-label">{{ t('restocking.budgetRemaining') }}</div>
          <div class="summary-value">{{ formatMoney(budgetRemaining) }}</div>
        </div>
        <div class="summary-card">
          <div class="summary-label">{{ t('restocking.orderLeadTime') }}</div>
          <div class="summary-value">
            {{ orderLeadTime === null ? t('restocking.noLeadTime') : t('restocking.days', { count: orderLeadTime }) }}
          </div>
        </div>
      </div>

      <div class="card">
        <div class="table-container">
          <table>
            <thead>
              <tr>
                <th class="col-check">{{ t('restocking.table.include') }}</th>
                <th>{{ t('restocking.table.item') }}</th>
                <th>{{ t('restocking.table.trend') }}</th>
                <th class="num">{{ t('restocking.table.unitCost') }}</th>
                <th class="num">{{ t('restocking.table.quantity') }}</th>
                <th class="num">{{ t('restocking.table.lineTotal') }}</th>
                <th class="num">{{ t('restocking.table.leadTime') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="!allocations.length">
                <td colspan="7" class="empty">{{ t('restocking.noItems') }}</td>
              </tr>
              <tr
                v-for="row in allocations"
                :key="row.forecast.item_sku"
                :class="{ muted: row.quantity === 0 }"
              >
                <td class="col-check">
                  <input
                    type="checkbox"
                    :checked="!excludedSkus.has(row.forecast.item_sku)"
                    :aria-label="t('restocking.table.include') + ': ' + row.forecast.item_name"
                    @change="toggleExcluded(row.forecast.item_sku)"
                  />
                </td>
                <td>
                  <strong>{{ translateProductName(row.forecast.item_name) }}</strong>
                  <div class="sku">{{ row.forecast.item_sku }}</div>
                </td>
                <td>
                  <span :class="['badge', row.forecast.trend]">{{ t(`trends.${row.forecast.trend}`) }}</span>
                </td>
                <td class="num">{{ formatMoney(row.forecast.unit_cost) }}</td>
                <td class="num"><strong>{{ row.quantity }}</strong></td>
                <td class="num">{{ formatMoney(row.lineTotal) }}</td>
                <td class="num">{{ row.forecast.lead_time_days }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <div class="actions">
        <button class="place-order" :disabled="!canPlaceOrder" @click="placeOrder">
          {{ submitting ? t('restocking.submitting') : t('restocking.placeOrder') }}
        </button>
      </div>

      <div v-if="placedOrder" class="notice success-notice" role="status">
        {{ t('restocking.success', { orderNumber: placedOrder.order_number }) }}
        <router-link to="/orders">{{ t('restocking.viewOrders') }}</router-link>
      </div>
      <div v-if="submitError" class="notice error-notice" role="alert">{{ submitError }}</div>
    </div>
  </div>
</template>

<style scoped>
.budget-card {
  padding: 1.5rem;
  margin-bottom: 1.5rem;
}

.budget-header {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-bottom: 0.75rem;
}

.budget-label {
  font-size: 0.875rem;
  font-weight: 600;
  color: #64748b;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.budget-value {
  font-size: 1.5rem;
  font-weight: 700;
  color: #0f172a;
}

.budget-slider {
  width: 100%;
  accent-color: #0f172a;
}

.budget-max {
  margin-top: 0.5rem;
  font-size: 0.813rem;
  color: #64748b;
  text-align: right;
}

.summary-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 1rem;
  margin-bottom: 1.5rem;
}

.summary-card {
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  padding: 1.25rem;
}

.summary-label {
  font-size: 0.813rem;
  font-weight: 600;
  color: #64748b;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.summary-value {
  margin-top: 0.25rem;
  font-size: 1.5rem;
  font-weight: 700;
  color: #0f172a;
}

.col-check {
  width: 72px;
  text-align: center;
}

.num {
  text-align: right;
}

.sku {
  font-size: 0.813rem;
  color: #64748b;
}

/* Rows that received no budget stay visible so users can see why and re-include them. */
tr.muted td {
  color: #94a3b8;
}

tr.muted td strong,
tr.muted .sku {
  color: #94a3b8;
}

tr.muted .badge {
  opacity: 0.5;
}

.empty {
  text-align: center;
  color: #64748b;
}

.actions {
  margin-top: 1.5rem;
  display: flex;
  justify-content: flex-end;
}

.place-order {
  background: #0f172a;
  color: white;
  border: none;
  border-radius: 8px;
  padding: 0.75rem 1.5rem;
  font-size: 0.938rem;
  font-weight: 600;
  cursor: pointer;
}

.place-order:hover:not(:disabled) {
  background: #1e293b;
}

.place-order:disabled {
  background: #cbd5e1;
  cursor: not-allowed;
}

.notice {
  margin-top: 1rem;
  padding: 0.875rem 1rem;
  border-radius: 8px;
  font-size: 0.875rem;
}

.success-notice {
  background: #d1fae5;
  color: #065f46;
  border: 1px solid #a7f3d0;
}

.success-notice a {
  margin-left: 0.5rem;
  font-weight: 600;
  color: #065f46;
}

.error-notice {
  background: #fee2e2;
  color: #991b1b;
  border: 1px solid #fecaca;
}
</style>
