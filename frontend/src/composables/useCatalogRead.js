import { onBeforeUnmount, ref, watch } from 'vue'

export function useCatalogRead(query, fetchRecord) {
  const data = ref(null)
  const loading = ref(true)
  const errorStatus = ref(null)
  const errorCode = ref(null)
  const requestId = ref(null)
  let controller

  async function load() {
    controller?.abort()
    controller = new AbortController()
    const { signal } = controller
    loading.value = true
    data.value = null
    errorStatus.value = null
    errorCode.value = null
    requestId.value = null
    try {
      const response = await fetchRecord({ ...query.value, signal })
      if (!signal.aborted) data.value = response
    } catch (error) {
      if (!signal.aborted) {
        const failure = error?.response?.data?.error
        errorStatus.value = error?.response?.status ?? 0
        errorCode.value = failure?.code ?? error?.code ?? null
        requestId.value = failure?.request_id ?? null
      }
    } finally {
      if (!signal.aborted) loading.value = false
    }
  }

  watch(query, load, { immediate: true })
  onBeforeUnmount(() => controller?.abort())
  return { data, loading, errorStatus, errorCode, requestId, retry: load }
}
