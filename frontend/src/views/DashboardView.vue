<script setup>
import { ElButton } from 'element-plus'
import 'element-plus/theme-chalk/base.css'
import 'element-plus/theme-chalk/el-button.css'
import {
  ArrowDownRight,
  Box,
  ChartBarIncreasing,
  Database,
  Layers3,
  MessageSquareText,
  RefreshCw,
  Telescope,
} from '@lucide/vue'
import { computed, defineAsyncComponent, onMounted } from 'vue'
import DatasetProvenance from '../components/DatasetProvenance.vue'
import ServiceStatus from '../components/ServiceStatus.vue'
import { useDashboard } from '../stores/dashboard'
import { usePreferences } from '../stores/preferences'

const BaseChart = defineAsyncComponent(
  () => import('../components/BaseChart.vue'),
)
const store = useDashboard()
const preferences = usePreferences()
const metrics = [
  {
    key: 'products',
    title: '收录商品',
    description: '当前数据版本',
    icon: Box,
    tone: 'indigo',
  },
  {
    key: 'reviews',
    title: '收录评论',
    description: '当前数据版本',
    icon: MessageSquareText,
    tone: 'teal',
  },
  {
    key: 'categories',
    title: '覆盖类目',
    description: '有商品记录的类目',
    icon: Layers3,
    tone: 'blue',
  },
  {
    key: 'research_tasks',
    title: '研究任务',
    description: '任务模块待开放',
    icon: Telescope,
    tone: 'amber',
  },
]
const loading = computed(() => !store.summary && !store.summaryError)
const coverage = computed(() => store.summary?.category_coverage ?? [])
const isDemo = computed(
  () =>
    store.summary?.mode === 'fixture' ||
    store.summary?.dataset?.source_kind === 'synthetic',
)
const chartSummary = computed(() =>
  coverage.value
    .map(({ category, count }) => `${category} ${count} 件`)
    .join('，'),
)
const chartOption = computed(() => {
  const styles = getComputedStyle(document.documentElement)
  const muted = styles.getPropertyValue('--color-muted').trim()
  const border = styles.getPropertyValue('--color-border').trim()
  return {
    darkMode: preferences.dark,
    animation: false,
    grid: { top: 12, right: 24, left: 94, bottom: 28 },
    xAxis: {
      type: 'value',
      minInterval: 1,
      axisLabel: { color: muted },
      splitLine: { lineStyle: { color: border, type: 'dashed' } },
    },
    yAxis: {
      type: 'category',
      inverse: true,
      data: coverage.value.map(({ category }) => category),
      axisLabel: { color: muted, margin: 12 },
      axisTick: { show: false },
      axisLine: { show: false },
    },
    tooltip: {
      trigger: 'axis',
      renderMode: 'richText',
      valueFormatter: (count) => `${count} 件`,
    },
    series: [
      {
        name: '商品件数',
        type: 'bar',
        data: coverage.value.map(({ count }) => count),
        barMaxWidth: 14,
        itemStyle: {
          color: styles.getPropertyValue('--color-chart').trim(),
          borderRadius: [0, 5, 5, 0],
        },
      },
    ],
  }
})

onMounted(() => store.refresh())
</script>

<template>
  <div class="dashboard">
    <div class="page-heading">
      <div>
        <h1>数据概览</h1>
        <p>查看商品与评论的样本覆盖，以及本地服务状态。</p>
      </div>
      <ElButton
        class="refresh-button"
        :loading="store.refreshing"
        @click="store.refresh()"
      >
        <RefreshCw
          v-if="!store.refreshing"
          :size="15"
          aria-hidden="true"
        />刷新概览
      </ElButton>
    </div>

    <section class="masthead" aria-labelledby="masthead-title">
      <div class="masthead-copy">
        <h2 id="masthead-title">跨境选品研究工作台</h2>
        <p>默认研究类目为宠物用品。</p>
        <div class="masthead-actions">
          <RouterLink
            v-if="store.summary?.dataset"
            class="masthead-link"
            :to="{
              name: 'products',
              query: { dataset_version: store.summary.dataset.version },
            }"
            >查看收录商品</RouterLink
          >
          <a class="masthead-link" href="#service-status">
            查看服务状态 <ArrowDownRight :size="16" aria-hidden="true" />
          </a>
        </div>
      </div>
    </section>

    <section aria-label="数据指标" :aria-busy="loading">
      <div v-if="store.summaryError" class="summary-error" role="alert">
        <strong>无法加载数据概览</strong>
        <span>确认 API 服务已启动，然后选择「刷新概览」。</span>
      </div>
      <ul class="metrics">
        <li v-for="metric in metrics" :key="metric.key" class="panel metric">
          <span class="metric-icon" :data-tone="metric.tone"
            ><component :is="metric.icon" :size="19" aria-hidden="true"
          /></span>
          <div class="metric-body">
            <p>{{ metric.title }}</p>
            <span
              v-if="loading"
              class="skeleton metric-skeleton"
              aria-label="加载中"
            />
            <strong
              v-else
              class="metric-value"
              :aria-label="
                store.summary?.counts[metric.key] == null
                  ? '暂无数据'
                  : undefined
              "
            >
              {{ store.summary?.counts[metric.key] ?? '—' }}
            </strong>
          </div>
          <span class="metric-description">{{ metric.description }}</span>
        </li>
      </ul>
    </section>

    <div class="panels-grid">
      <section
        class="panel coverage-panel"
        aria-labelledby="coverage-title"
        :aria-busy="loading"
      >
        <div class="panel-header">
          <div>
            <h2 id="coverage-title">
              <ChartBarIncreasing :size="19" aria-hidden="true" /> 商品类目覆盖
            </h2>
            <p>按类目统计当前版本收录的商品数</p>
          </div>
          <span v-if="isDemo" class="chip chip--fixture">演示数据</span>
        </div>
        <div v-if="loading" class="skeleton coverage-skeleton" role="status">
          <span class="sr-only">正在加载覆盖数据</span>
        </div>
        <figure v-else-if="coverage.length" class="coverage-figure">
          <BaseChart :option="chartOption" />
          <figcaption class="sr-only">
            当前数据版本的商品数，{{ chartSummary }}。
          </figcaption>
        </figure>
        <div v-else class="empty-coverage">
          <span class="empty-icon"
            ><ChartBarIncreasing :size="25" aria-hidden="true"
          /></span>
          <strong>{{
            store.summaryError ? '覆盖数据暂不可用' : '暂无商品覆盖数据'
          }}</strong>
          <p>
            {{
              store.summaryError
                ? '服务恢复后可刷新重试。'
                : '导入商品数据集后可查看各类目的覆盖情况。'
            }}
          </p>
        </div>
        <p class="panel-note">统计单位 · 商品件数</p>
      </section>

      <ServiceStatus />
    </div>

    <DatasetProvenance
      v-if="store.summary?.dataset"
      :dataset="store.summary.dataset"
      :latest-observed-at="store.summary.latest_observed_at"
    />
    <section v-else class="panel provenance" aria-labelledby="provenance-title">
      <span class="provenance-icon"
        ><Database :size="20" aria-hidden="true"
      /></span>
      <div class="provenance-text">
        <h2 id="provenance-title">数据来源</h2>
        <p v-if="store.summary?.mode === 'fixture'">
          用于验证界面与统计口径的构造样例。
        </p>
        <p v-else-if="loading">正在读取数据版本…</p>
        <p v-else-if="store.summaryError">数据来源读取失败。</p>
        <p v-else>当前工作台尚无已导入的数据集。</p>
      </div>
      <dl class="provenance-details">
        <div>
          <dt>来源</dt>
          <dd>{{ store.summary?.source ?? '—' }}</dd>
        </div>
        <div>
          <dt>数据版本</dt>
          <dd>{{ store.summary?.dataset_version ?? '—' }}</dd>
        </div>
      </dl>
    </section>
  </div>
</template>

<style scoped>
.masthead-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.dashboard {
  display: grid;
  gap: 24px;
}
.page-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}
.page-heading p {
  margin-top: 4px;
  color: var(--color-muted);
}
.refresh-button.el-button {
  height: 40px;
  border-radius: var(--radius-control);
  font-weight: 650;
}
.refresh-button :deep(svg) {
  margin-right: 7px;
}
.masthead {
  position: relative;
  display: flex;
  align-items: center;
  min-height: 196px;
  overflow: hidden;
  isolation: isolate;
  border-radius: var(--radius-card);
  background: #17173c url('../assets/dashboard-globe.webp') center right / cover
    no-repeat;
  color: #fff;
}
.masthead::before {
  position: absolute;
  z-index: -1;
  inset: 0;
  background: linear-gradient(
    90deg,
    #191a40 0%,
    rgba(25, 26, 64, 0.88) 33%,
    transparent 72%
  );
  content: '';
}
.masthead-copy {
  padding: 24px 28px;
}
.masthead h2 {
  font-size: clamp(22px, 2.5vw, 30px);
  letter-spacing: -0.03em;
}
.masthead p {
  margin: 6px 0 20px;
  color: #d3d7f2;
}
.masthead-link {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-height: 36px;
  padding: 0 12px;
  border: 1px solid #7276ab;
  border-radius: var(--radius-control);
  background: #272856;
  color: #fff;
  font-size: 13px;
  font-weight: 650;
  text-decoration: none;
}
.masthead-link:hover {
  background: #3d3b77;
}
.masthead-link:focus-visible {
  outline-color: #c9c7ff;
}
.metrics {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
  padding: 0;
  list-style: none;
}
.metric {
  display: grid;
  grid-template-columns: 40px minmax(0, 1fr);
  align-items: start;
  gap: 10px 12px;
  padding: 16px;
}
.metric-icon,
.empty-icon,
.provenance-icon {
  display: grid;
  place-items: center;
  border-radius: 10px;
}
.metric-icon {
  width: 40px;
  height: 40px;
  color: var(--color-primary);
  background: var(--color-primary-soft);
}
.metric-icon[data-tone='teal'] {
  color: var(--color-accent);
  background: var(--color-accent-soft);
}
.metric-icon[data-tone='blue'] {
  color: var(--color-info);
  background: var(--color-info-soft);
}
.metric-icon[data-tone='amber'] {
  color: var(--color-warning);
  background: var(--color-warning-soft);
}
.metric-body p {
  color: var(--color-muted);
  font-size: 13px;
  font-weight: 650;
}
.metric-value {
  display: block;
  font-size: 28px;
  font-variant-numeric: tabular-nums;
  line-height: 1.25;
}
.metric-description {
  grid-column: 1 / -1;
  color: var(--color-muted);
  font-size: 12px;
}
.metric-skeleton {
  display: block;
  width: 42px;
  height: 20px;
  margin: 7px 0 4px;
}
.summary-error {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 12px;
  margin-bottom: 12px;
  padding: 10px 14px;
  border-radius: var(--radius-control);
  color: var(--color-danger);
  background: var(--color-danger-soft);
}
.panels-grid {
  display: grid;
  grid-template-columns: repeat(12, minmax(0, 1fr));
  gap: 16px;
}
.coverage-panel {
  display: flex;
  flex-direction: column;
  grid-column: span 8;
}
.panels-grid > :last-child {
  grid-column: span 4;
}
.coverage-figure {
  margin: 0;
  min-width: 0;
}
.empty-coverage,
.coverage-skeleton {
  min-height: 204px;
}
.empty-coverage {
  display: grid;
  justify-items: center;
  align-content: center;
  gap: 6px;
  padding: 16px;
  text-align: center;
}
.empty-icon {
  width: 48px;
  height: 48px;
  margin-bottom: 4px;
  color: var(--color-primary);
  background: var(--color-primary-soft);
}
.empty-coverage p {
  color: var(--color-muted);
  font-size: 13px;
}
.coverage-skeleton {
  margin: 0 20px 8px;
}
.coverage-panel .panel-note {
  margin-top: auto;
}
.provenance {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
  padding: 16px 20px;
}
.provenance-icon {
  width: 38px;
  height: 38px;
  flex: none;
  color: var(--color-primary);
  background: var(--color-primary-soft);
}
.provenance-text {
  flex: 1;
  min-width: 160px;
}
.provenance-text p {
  margin-top: 2px;
}
.provenance-text p,
dt {
  color: var(--color-muted);
  font-size: 12px;
}
.provenance-details {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 24px;
}
.provenance-details dd {
  margin: 2px 0 0;
  overflow-wrap: anywhere;
  font-size: 13px;
}
@media (max-width: 1023px) {
  .metrics {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .coverage-panel,
  .panels-grid > :last-child {
    grid-column: 1 / -1;
  }
}
@media (max-width: 767px) {
  .dashboard {
    gap: 16px;
  }
  .metrics,
  .panels-grid {
    grid-template-columns: minmax(0, 1fr);
    gap: 10px;
  }
  .metric {
    grid-template-columns: 40px minmax(0, 1fr) auto;
    align-items: center;
  }
  .metric-description {
    grid-column: auto;
  }
  .masthead {
    min-height: 170px;
    background-position: 63% center;
  }
  .masthead::before {
    background: linear-gradient(
      90deg,
      #191a40 12%,
      rgba(25, 26, 64, 0.8) 58%,
      rgba(25, 26, 64, 0.32)
    );
  }
  .masthead-copy {
    padding: 20px;
  }
  .masthead p {
    max-width: 210px;
  }
  .page-heading {
    align-items: start;
  }
  .page-heading .el-button {
    padding: 0 10px;
  }
  .provenance-details {
    flex-basis: 100%;
    padding-left: 50px;
  }
}
</style>
