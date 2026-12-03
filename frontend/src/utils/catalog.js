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

const searchFields = [
  'q',
  'category',
  'marketplace',
  'currency',
  'min_price_minor',
  'max_price_minor',
]

export function readCatalogSearch(source) {
  return Object.fromEntries(
    searchFields.map((key) => [
      key,
      typeof source[key] === 'string' ? source[key].trim() : '',
    ]),
  )
}

export function catalogSearchQuery(source) {
  const criteria = readCatalogSearch(source)
  return criteria.q
    ? Object.fromEntries(Object.entries(criteria).filter(([, value]) => value))
    : {}
}

export function buildProductSearchRequest(criteria) {
  const { q, min_price_minor, max_price_minor, ...fields } =
    readCatalogSearch(criteria)
  const filters = Object.fromEntries(
    Object.entries(fields).filter(([, value]) => value),
  )
  if (filters.currency) filters.currency = filters.currency.toUpperCase()
  if (!q || q.length > 1024)
    throw new Error('请输入 1 至 1024 个字符的搜索词。')
  if (filters.currency && !/^[A-Z]{3}$/.test(filters.currency)) {
    throw new Error('请输入三位币种代码，例如 USD。')
  }
  for (const [key, value] of Object.entries({
    min_price_minor,
    max_price_minor,
  })) {
    if (value === '') continue
    const amount = Number(value)
    if (!/^\d+$/.test(value) || !Number.isSafeInteger(amount)) {
      throw new Error('价格须为有效的非负整数，使用币种最小单位。')
    }
    filters[key] = amount
  }
  if ((min_price_minor || max_price_minor) && !filters.currency) {
    throw new Error('使用价格范围时，请先填写币种。')
  }
  if (filters.min_price_minor > filters.max_price_minor) {
    throw new Error('最低价不能高于最高价。')
  }
  return { query: q, filters }
}
