<template>
  <Teleport to="body">
    <Transition name="modal">
      <div v-if="isOpen && backlogItem" class="modal-overlay" @click="close">
        <div class="modal-container" role="dialog" aria-modal="true" @click.stop>
          <div class="modal-header">
            <h3 class="modal-title">
              {{ mode === 'view' ? t('purchaseOrder.viewTitle') : t('purchaseOrder.createTitle') }}
            </h3>
            <button class="close-button" :aria-label="t('purchaseOrder.close')" @click="close">
              <svg width="20" height="20" viewBox="0 0 20 20" fill="none">
                <path d="M15 5L5 15M5 5L15 15" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
              </svg>
            </button>
          </div>

          <form class="modal-form" novalidate @submit.prevent="submit">
            <div class="modal-body">
              <div class="info-grid context">
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.item') }}</div>
                  <div class="info-value">{{ translateProductName(backlogItem.item_name) }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.sku') }}</div>
                  <div class="info-value mono">{{ backlogItem.item_sku }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.orderId') }}</div>
                  <div class="info-value mono">{{ backlogItem.order_id }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.shortage') }}</div>
                  <div class="info-value danger">{{ t('purchaseOrder.units', { count: shortage }) }}</div>
                </div>
              </div>

              <!-- View mode -->
              <template v-if="mode === 'view'">
                <div v-if="viewLoading" class="state-message">{{ t('purchaseOrder.loading') }}</div>
                <div v-else-if="viewError" class="error-message" role="alert">{{ viewError }}</div>
                <div v-else-if="purchaseOrder" class="info-grid">
                  <div class="info-item">
                    <div class="info-label">{{ t('purchaseOrder.poNumber') }}</div>
                    <div class="info-value mono">{{ purchaseOrder.id }}</div>
                  </div>
                  <div class="info-item">
                    <div class="info-label">{{ t('purchaseOrder.status') }}</div>
                    <div class="info-value">{{ statusLabel }}</div>
                  </div>
                  <div class="info-item">
                    <div class="info-label">{{ t('purchaseOrder.supplierName') }}</div>
                    <div class="info-value">{{ purchaseOrder.supplier_name }}</div>
                  </div>
                  <div class="info-item">
                    <div class="info-label">{{ t('purchaseOrder.quantity') }}</div>
                    <div class="info-value">{{ purchaseOrder.quantity }}</div>
                  </div>
                  <div class="info-item">
                    <div class="info-label">{{ t('purchaseOrder.unitCost', { currency: currentCurrency }) }}</div>
                    <div class="info-value">{{ formatMoney(purchaseOrder.unit_cost) }}</div>
                  </div>
                  <div class="info-item">
                    <div class="info-label">{{ t('purchaseOrder.total') }}</div>
                    <div class="info-value strong">{{ formatMoney(purchaseOrder.quantity * purchaseOrder.unit_cost) }}</div>
                  </div>
                  <div class="info-item">
                    <div class="info-label">{{ t('purchaseOrder.expectedDelivery') }}</div>
                    <div class="info-value">{{ formatDate(purchaseOrder.expected_delivery_date) }}</div>
                  </div>
                  <div class="info-item">
                    <div class="info-label">{{ t('purchaseOrder.createdDate') }}</div>
                    <div class="info-value">{{ formatDate(purchaseOrder.created_date) }}</div>
                  </div>
                  <div class="info-item full-width">
                    <div class="info-label">{{ t('purchaseOrder.notes') }}</div>
                    <div class="info-value notes">{{ purchaseOrder.notes || t('purchaseOrder.noNotes') }}</div>
                  </div>
                </div>
              </template>

              <!-- Create mode -->
              <template v-else>
                <div class="form-grid">
                  <div class="form-field full-width">
                    <label for="po-supplier" class="info-label">{{ t('purchaseOrder.supplierName') }}</label>
                    <input
                      id="po-supplier"
                      v-model="form.supplier_name"
                      type="text"
                      class="form-input"
                      :placeholder="t('purchaseOrder.supplierPlaceholder')"
                      :disabled="saving"
                    />
                  </div>
                  <div class="form-field">
                    <label for="po-quantity" class="info-label">{{ t('purchaseOrder.quantity') }}</label>
                    <input
                      id="po-quantity"
                      v-model.number="form.quantity"
                      type="number"
                      min="1"
                      step="1"
                      class="form-input"
                      :disabled="saving"
                    />
                  </div>
                  <div class="form-field">
                    <label for="po-unit-cost" class="info-label">{{ t('purchaseOrder.unitCost', { currency: currentCurrency }) }}</label>
                    <div class="input-prefix-wrap">
                      <span class="input-prefix">{{ currencySymbol }}</span>
                      <input
                        id="po-unit-cost"
                        v-model.number="form.unit_cost"
                        type="number"
                        min="0"
                        :step="currentCurrency === 'JPY' ? 1 : 0.01"
                        class="form-input with-prefix"
                        :disabled="saving"
                      />
                    </div>
                    <div class="field-hint">{{ t('purchaseOrder.unitCostHint', { currency: currentCurrency }) }}</div>
                  </div>
                  <div class="form-field full-width">
                    <label for="po-delivery" class="info-label">{{ t('purchaseOrder.expectedDelivery') }}</label>
                    <input
                      id="po-delivery"
                      v-model="form.expected_delivery_date"
                      type="date"
                      :min="todayString"
                      class="form-input"
                      :disabled="saving"
                    />
                  </div>
                  <div class="form-field full-width">
                    <label for="po-notes" class="info-label">{{ t('purchaseOrder.notes') }}</label>
                    <textarea
                      id="po-notes"
                      v-model="form.notes"
                      rows="3"
                      class="form-input"
                      :placeholder="t('purchaseOrder.notesPlaceholder')"
                      :disabled="saving"
                    ></textarea>
                  </div>
                </div>

                <div class="total-row">
                  <span class="info-label">{{ t('purchaseOrder.total') }}</span>
                  <span class="total-value">{{ formatMoney(totalBase) }}</span>
                </div>

                <div v-if="submitError" class="error-message" role="alert">{{ submitError }}</div>
              </template>
            </div>

            <div class="modal-footer">
              <button type="button" class="btn-secondary" @click="close">
                {{ mode === 'view' ? t('purchaseOrder.close') : t('purchaseOrder.cancel') }}
              </button>
              <button v-if="mode !== 'view'" type="submit" class="btn-primary" :disabled="saving">
                {{ saving ? t('purchaseOrder.saving') : t('purchaseOrder.submit') }}
              </button>
            </div>
          </form>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { ref, reactive, computed, watch, onUnmounted } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { formatCurrencyWithDecimals, toBaseCurrency } from '../utils/currency'

const props = defineProps({
  isOpen: { type: Boolean, default: false },
  backlogItem: { type: Object, default: null },
  mode: { type: String, default: 'create' }
})

const emit = defineEmits(['close', 'po-created'])

const { t, currentCurrency, translateProductName } = useI18n()

const form = reactive({
  supplier_name: '',
  quantity: 1,
  unit_cost: 0,
  expected_delivery_date: '',
  notes: ''
})
const saving = ref(false)
const submitError = ref('')
const purchaseOrder = ref(null)
const viewLoading = ref(false)
const viewError = ref('')
// Guards against a slow response for a previously opened item overwriting the current one
let loadToken = 0

const shortage = computed(() => {
  if (!props.backlogItem) return 0
  return Math.max(props.backlogItem.quantity_needed - props.backlogItem.quantity_available, 0)
})

const currencySymbol = computed(() => (currentCurrency.value === 'JPY' ? '¥' : '$'))

// Built from local date parts: toISOString() converts to UTC and can shift the day
const toLocalDateString = (date) => {
  const y = date.getFullYear()
  const m = String(date.getMonth() + 1).padStart(2, '0')
  const d = String(date.getDate()).padStart(2, '0')
  return `${y}-${m}-${d}`
}

const todayString = computed(() => toLocalDateString(new Date()))

// The form field holds the amount in the display currency; the API stores USD
const unitCostBase = computed(() => toBaseCurrency(Number(form.unit_cost) || 0, currentCurrency.value))
const totalBase = computed(() => (Number(form.quantity) || 0) * unitCostBase.value)

const statusLabel = computed(() => {
  const status = purchaseOrder.value?.status
  return status === 'Pending' ? t('purchaseOrder.statusPending') : (status || '')
})

// Server amounts are USD; formatCurrencyWithDecimals converts for the active currency
const formatMoney = (usd) => formatCurrencyWithDecimals(Number(usd) || 0, currentCurrency.value, 2)

const formatDate = (value) => {
  if (!value) return 'N/A'
  // Date-only strings parse as UTC; add a time part so they stay on the same local day
  const date = new Date(/^\d{4}-\d{2}-\d{2}$/.test(value) ? `${value}T00:00:00` : value)
  if (isNaN(date.getTime())) return value
  return date.toLocaleDateString(currentCurrency.value === 'JPY' ? 'ja-JP' : 'en-US', {
    year: 'numeric',
    month: 'long',
    day: 'numeric'
  })
}

const resetState = () => {
  const delivery = new Date()
  delivery.setDate(delivery.getDate() + 14)
  form.supplier_name = ''
  form.quantity = shortage.value || 1
  form.unit_cost = 0
  form.expected_delivery_date = toLocalDateString(delivery)
  form.notes = ''
  saving.value = false
  submitError.value = ''
  purchaseOrder.value = null
  viewError.value = ''
  viewLoading.value = false
}

const loadPurchaseOrder = async () => {
  const token = ++loadToken
  viewLoading.value = true
  try {
    const po = await api.getPurchaseOrderByBacklogItem(props.backlogItem.id)
    if (token === loadToken) purchaseOrder.value = po
  } catch (err) {
    if (token !== loadToken) return
    viewError.value = err.response?.data?.detail || t('purchaseOrder.loadError')
    console.error('Failed to load purchase order:', err)
  } finally {
    if (token === loadToken) viewLoading.value = false
  }
}

const validate = () => {
  if (!form.supplier_name.trim()) return t('purchaseOrder.supplierRequired')
  if (!(Number(form.quantity) > 0)) return t('purchaseOrder.invalidQuantity')
  if (form.unit_cost === '' || form.unit_cost === null || !(Number(form.unit_cost) >= 0)) {
    return t('purchaseOrder.invalidUnitCost')
  }
  if (!form.expected_delivery_date) return t('purchaseOrder.dateRequired')
  // YYYY-MM-DD strings compare correctly as text
  if (form.expected_delivery_date < todayString.value) return t('purchaseOrder.datePast')
  return ''
}

const submit = async () => {
  if (saving.value) return
  submitError.value = validate()
  if (submitError.value) return

  saving.value = true
  try {
    const po = await api.createPurchaseOrder({
      backlog_item_id: props.backlogItem.id,
      supplier_name: form.supplier_name.trim(),
      quantity: Number(form.quantity),
      unit_cost: unitCostBase.value,
      expected_delivery_date: form.expected_delivery_date,
      notes: form.notes.trim()
    })
    emit('po-created', po)
  } catch (err) {
    const detail = err.response?.data?.detail
    // FastAPI validation errors can send detail as an array of objects
    submitError.value = typeof detail === 'string' ? detail : t('purchaseOrder.createError')
    console.error('Failed to create purchase order:', err)
  } finally {
    saving.value = false
  }
}

const close = () => emit('close')

const onKeydown = (event) => {
  if (event.key === 'Escape') close()
}

watch(
  () => props.isOpen,
  (open) => {
    if (open) {
      resetState()
      window.addEventListener('keydown', onKeydown)
      if (props.mode === 'view' && props.backlogItem) loadPurchaseOrder()
    } else {
      loadToken++
      window.removeEventListener('keydown', onKeydown)
    }
  },
  { immediate: true }
)

onUnmounted(() => window.removeEventListener('keydown', onKeydown))
</script>

<style scoped>
.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 2000;
  padding: 1rem;
}

.modal-container {
  background: white;
  border-radius: 12px;
  box-shadow: 0 20px 50px rgba(0, 0, 0, 0.15);
  max-width: 640px;
  width: 100%;
  max-height: 90vh;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.modal-form {
  display: flex;
  flex-direction: column;
  min-height: 0;
  flex: 1;
}

.modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1.5rem;
  border-bottom: 1px solid #e2e8f0;
}

.modal-title {
  font-size: 1.25rem;
  font-weight: 700;
  color: #0f172a;
  letter-spacing: -0.025em;
}

.close-button {
  background: none;
  border: none;
  color: #64748b;
  cursor: pointer;
  padding: 0.5rem;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 6px;
  transition: all 0.15s ease;
}

.close-button:hover {
  background: #f1f5f9;
  color: #0f172a;
}

.modal-body {
  flex: 1;
  overflow-y: auto;
  padding: 2rem;
}

.info-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 1.25rem 1.5rem;
}

.info-grid.context {
  padding-bottom: 1.5rem;
  margin-bottom: 1.5rem;
  border-bottom: 1px solid #e2e8f0;
}

.info-item,
.form-field {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  min-width: 0;
}

.full-width {
  grid-column: 1 / -1;
}

.info-label {
  font-size: 0.813rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: #64748b;
}

.info-value {
  font-size: 0.938rem;
  color: #0f172a;
  font-weight: 500;
  overflow-wrap: anywhere;
}

.info-value.mono {
  font-family: 'Monaco', 'Courier New', monospace;
  color: #2563eb;
}

.info-value.danger {
  color: #dc2626;
  font-weight: 700;
}

.info-value.strong {
  font-weight: 700;
}

.info-value.notes {
  white-space: pre-wrap;
}

.form-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 1.25rem 1.5rem;
}

.form-input {
  width: 100%;
  padding: 0.625rem 0.75rem;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  font-size: 0.875rem;
  font-family: inherit;
  color: #0f172a;
  background: white;
  box-sizing: border-box;
  transition: border-color 0.15s ease, box-shadow 0.15s ease;
}

.form-input:focus {
  outline: none;
  border-color: #64748b;
  box-shadow: 0 0 0 3px rgba(100, 116, 139, 0.15);
}

.form-input:disabled {
  background: #f8fafc;
  color: #64748b;
}

textarea.form-input {
  resize: vertical;
}

.input-prefix-wrap {
  position: relative;
}

.input-prefix {
  position: absolute;
  left: 0.75rem;
  top: 50%;
  transform: translateY(-50%);
  color: #64748b;
  font-size: 0.875rem;
  pointer-events: none;
}

.form-input.with-prefix {
  padding-left: 1.75rem;
}

.field-hint {
  font-size: 0.75rem;
  color: #64748b;
}

.total-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 1.5rem;
  padding: 1rem 1.25rem;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
}

.total-value {
  font-size: 1.5rem;
  font-weight: 700;
  color: #0f172a;
}

.state-message {
  color: #64748b;
  font-size: 0.938rem;
  text-align: center;
  padding: 1.5rem 0;
}

.error-message {
  margin-top: 1rem;
  padding: 0.75rem 1rem;
  background: #fef2f2;
  border: 1px solid #fecaca;
  border-radius: 8px;
  color: #991b1b;
  font-size: 0.875rem;
}

.modal-footer {
  padding: 1.5rem;
  border-top: 1px solid #e2e8f0;
  display: flex;
  justify-content: flex-end;
  gap: 0.75rem;
}

.btn-secondary,
.btn-primary {
  padding: 0.625rem 1.25rem;
  border-radius: 8px;
  font-weight: 500;
  font-size: 0.875rem;
  cursor: pointer;
  transition: all 0.15s ease;
  font-family: inherit;
}

.btn-secondary {
  background: #f1f5f9;
  border: 1px solid #e2e8f0;
  color: #334155;
}

.btn-secondary:hover {
  background: #e2e8f0;
  border-color: #cbd5e1;
}

.btn-primary {
  background: #0f172a;
  border: 1px solid #0f172a;
  color: white;
}

.btn-primary:hover:not(:disabled) {
  background: #1e293b;
}

.btn-primary:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

@media (max-width: 520px) {
  .info-grid,
  .form-grid {
    grid-template-columns: 1fr;
  }
}

/* Modal transition animations */
.modal-enter-active,
.modal-leave-active {
  transition: opacity 0.2s ease;
}

.modal-enter-from,
.modal-leave-to {
  opacity: 0;
}

.modal-enter-active .modal-container,
.modal-leave-active .modal-container {
  transition: transform 0.2s ease;
}

.modal-enter-from .modal-container,
.modal-leave-to .modal-container {
  transform: scale(0.95);
}
</style>
