import { onBeforeUnmount, ref, watch } from 'vue'

export function useCatalogRead(query, fetchRecord) {
  const data = ref(null)
  const loading = ref(true)
  const errorStatus = ref(null)
  let controller

  async function load() {
    controller?.abort()
    controller = new AbortController()
    const { signal } = controller
    loading.value = true
    data.value = null
    errorStatus.value = null
    try {
      const response = await fetchRecord({ ...query.value, signal })
      if (!signal.aborted) data.value = response
    } catch (error) {
      if (!signal.aborted) errorStatus.value = error?.response?.status ?? 0
    } finally {
      if (!signal.aborted) loading.value = false
    }
  }

  watch(query, load, { immediate: true })
  onBeforeUnmount(() => controller?.abort())
  return { data, loading, errorStatus, retry: load }
}
