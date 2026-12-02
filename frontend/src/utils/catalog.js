const utcFormatter = new Intl.DateTimeFormat('zh-CN', {
  timeZone: 'UTC',
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
  timeZoneName: 'short',
  hourCycle: 'h23',
})

export function displayValue(value) {
  return value == null || value === '' || value === 'unknown' ? '未知' : value
}

export function displayPrice(price, currency) {
  if (price == null) return '未知'
  return currency ? `${currency} ${price}` : `${price}（币种未知）`
}

export function displayUtc(value) {
  const date = value ? new Date(value) : null
  return date && !Number.isNaN(date.valueOf())
    ? utcFormatter.format(date)
    : '未知'
}

export function safeHttpUrl(value) {
  try {
    const url = new URL(value)
    if (
      ['https:', 'http:'].includes(url.protocol) &&
      !url.username &&
      !url.password
    )
      return url.href
  } catch {
    return null
  }
  return null
}
