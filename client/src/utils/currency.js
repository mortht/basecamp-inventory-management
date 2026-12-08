// Currency conversion utility
// USD to JPY exchange rate (approximate)
const USD_TO_JPY = 150

export function formatCurrency(amount, currency = 'USD') {
  if (currency === 'JPY') {
    const yenAmount = Math.round(amount * USD_TO_JPY)
    return `¥${yenAmount.toLocaleString('ja-JP')}`
  }
  // Default USD
  return `$${amount.toLocaleString('en-US', { maximumFractionDigits: 0 })}`
}

export function formatCurrencyWithDecimals(amount, currency = 'USD', decimals = 0) {
  if (currency === 'JPY') {
    const yenAmount = Math.round(amount * USD_TO_JPY)
    return `¥${yenAmount.toLocaleString('ja-JP')}`
  }
  // Default USD
  return `$${amount.toLocaleString('en-US', { minimumFractionDigits: decimals, maximumFractionDigits: decimals })}`
}

export function convertAmount(amount, currency = 'USD') {
  if (currency === 'JPY') {
    return Math.round(amount * USD_TO_JPY)
  }
  return amount
}

// Inverse of convertAmount: user-entered amounts in the display currency back to the
// USD base currency the API stores. Kept at 4 decimals because 1 JPY is ~0.0067 USD,
// and 2 decimals would visibly distort small yen values on the round trip.
export function toBaseCurrency(amount, currency = 'USD') {
  if (currency === 'JPY') {
    return Math.round((amount / USD_TO_JPY) * 10000) / 10000
  }
  return amount
}

// Short form for chart axis labels (e.g. $5.2M / ¥785M). Converts before picking the
// K/M/B suffix, because the yen amount is 150x larger and needs a different suffix
// than the USD amount it came from.
export function formatCompactCurrency(amount, currency = 'USD') {
  const value = currency === 'JPY' ? amount * USD_TO_JPY : amount
  const symbol = currency === 'JPY' ? '¥' : '$'
  const units = [[1e9, 'B'], [1e6, 'M'], [1e3, 'K']]
  for (const [size, suffix] of units) {
    if (Math.abs(value) >= size) {
      // Number() drops a trailing ".0" so round values read "¥3M", not "¥3.0M"
      return `${symbol}${Number((value / size).toFixed(1))}${suffix}`
    }
  }
  return `${symbol}${Math.round(value)}`
}
