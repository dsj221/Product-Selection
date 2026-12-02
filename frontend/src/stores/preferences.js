import { defineStore } from 'pinia'
import { ref, watch } from 'vue'

export const usePreferences = defineStore('preferences', () => {
  const collapsed = ref(
    localStorage.getItem('globalscout.sidebar') === 'collapsed',
  )
  const dark = ref(localStorage.getItem('globalscout.theme') === 'dark')

  watch(collapsed, (value) =>
    localStorage.setItem(
      'globalscout.sidebar',
      value ? 'collapsed' : 'expanded',
    ),
  )
  watch(
    dark,
    (value) => {
      document.documentElement.dataset.theme = value ? 'dark' : 'light'
      localStorage.setItem('globalscout.theme', value ? 'dark' : 'light')
    },
    { immediate: true, flush: 'sync' },
  )

  return { collapsed, dark }
})
