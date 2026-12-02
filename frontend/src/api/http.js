import axios from 'axios'

const http = axios.create({
  timeout: 8000,
  headers: { Accept: 'application/json' },
})

export const services = ['mysql', 'redis', 'milvus']

export async function fetchSummary() {
  const { data } = await http.get('/api/v1/dashboard/summary')
  if (
    !['api', 'fixture'].includes(data?.mode) ||
    !data.counts ||
    !Array.isArray(data.category_coverage)
  ) {
    throw new Error('Unexpected dashboard response')
  }
  return data
}

export async function fetchProducts({ version, page, pageSize, signal }) {
  const { data } = await http.get('/api/v1/products', {
    params: { dataset_version: version, page, page_size: pageSize },
    signal,
  })
  if (
    !['api', 'fixture'].includes(data?.mode) ||
    !Array.isArray(data.items) ||
    !Number.isInteger(data.total)
  ) {
    throw new Error('Unexpected product list response')
  }
  return data
}

export async function fetchProduct({ id, version, signal }) {
  const { data } = await http.get(
    `/api/v1/products/${encodeURIComponent(id)}`,
    {
      params: { dataset_version: version },
      signal,
    },
  )
  if (!data?.dataset?.version || typeof data?.product?.id !== 'string') {
    throw new Error('Unexpected product detail response')
  }
  return data
}

export async function fetchReadiness() {
  const { data, status } = await http.get('/health/ready', {
    validateStatus: (status) => status === 200 || status === 503,
  })
  const checks = status === 200 ? data?.checks : data?.error?.details?.checks
  if (!services.every((name) => ['up', 'down'].includes(checks?.[name]))) {
    throw new Error('Unexpected readiness response')
  }
  return checks
}
