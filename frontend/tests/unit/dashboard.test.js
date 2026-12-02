import { createPinia } from 'pinia'
import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import DashboardView from '../../src/views/DashboardView.vue'
import { fetchReadiness, fetchSummary } from '../../src/api/http'

vi.mock('../../src/api/http', () => ({
  fetchSummary: vi.fn(),
  fetchReadiness: vi.fn(),
}))

const summary = {
  mode: 'api',
  dataset_version: null,
  source: null,
  counts: {
    products: null,
    reviews: null,
    categories: null,
    research_tasks: null,
  },
  category_coverage: [],
}

function mountDashboard() {
  return mount(DashboardView, { global: { plugins: [createPinia()] } })
}

describe('Dashboard', () => {
  it('renders loading, empty data and actual service status independently', async () => {
    fetchSummary.mockResolvedValue(summary)
    fetchReadiness.mockResolvedValue({
      mysql: 'up',
      redis: 'up',
      milvus: 'down',
    })
    const wrapper = mountDashboard()

    expect(wrapper.find('.coverage-skeleton').exists()).toBe(true)
    await flushPromises()
    expect(wrapper.text()).toContain('暂无商品覆盖数据')
    expect(wrapper.text()).toContain('2/3 在线')
    expect(wrapper.find('.coverage-figure').exists()).toBe(false)
    expect(wrapper.findAll('.metric-value').map((node) => node.text())).toEqual(
      ['—', '—', '—', '—'],
    )
    wrapper.unmount()
  })

  it('retains an API error until refresh succeeds without substituting fixture data', async () => {
    fetchSummary
      .mockRejectedValueOnce(new Error())
      .mockResolvedValueOnce(summary)
    fetchReadiness.mockRejectedValue(new Error())
    const wrapper = mountDashboard()

    await flushPromises()
    expect(wrapper.get('[role="alert"]').text()).toContain('无法加载数据概览')
    expect(wrapper.text()).toContain('无法读取服务状态')
    expect(wrapper.text()).not.toContain('演示数据')

    await wrapper.get('button.refresh-button').trigger('click')
    await flushPromises()
    expect(wrapper.find('[role="alert"]').exists()).toBe(false)
    expect(wrapper.text()).toContain('暂无商品覆盖数据')
    wrapper.unmount()
  })
})
