import { defineStore } from 'pinia'
import { fetchReadiness, fetchSummary } from '../api/http'

export const useDashboard = defineStore('dashboard', {
  state: () => ({
    summary: null,
    summaryError: false,
    checks: null,
    checksError: false,
    checkedAt: null,
    refreshing: false,
  }),
  actions: {
    async refresh() {
      if (this.refreshing) return
      this.refreshing = true
      try {
        await Promise.all([this.loadSummary(), this.loadChecks()])
      } finally {
        this.refreshing = false
      }
    },
    async loadSummary() {
      try {
        this.summary = await fetchSummary()
        this.summaryError = false
      } catch {
        this.summary = null
        this.summaryError = true
      }
    },
    async loadChecks() {
      try {
        this.checks = await fetchReadiness()
        this.checkedAt = new Date()
        this.checksError = false
      } catch {
        this.checks = null
        this.checkedAt = null
        this.checksError = true
      }
    },
  },
})
