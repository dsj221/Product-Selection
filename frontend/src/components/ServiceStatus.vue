<script setup>
import { Activity, Database, Layers3, Radio } from '@lucide/vue'
import { computed } from 'vue'
import { useDashboard } from '../stores/dashboard'

const store = useDashboard()
const services = [
  { id: 'mysql', name: 'MySQL', description: '业务数据库', icon: Database },
  { id: 'redis', name: 'Redis', description: '缓存与队列', icon: Layers3 },
  { id: 'milvus', name: 'Milvus', description: '向量检索服务', icon: Radio },
]
const activeCount = computed(
  () =>
    Object.values(store.checks ?? {}).filter((status) => status === 'up')
      .length,
)
const checkedTime = computed(() =>
  store.checkedAt?.toLocaleTimeString('zh-CN', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  }),
)

function statusLabel(service) {
  if (service === 'up') return '在线'
  if (service === 'down') return '离线'
  return store.checksError ? '未知' : '检查中'
}
</script>

<template>
  <section
    id="service-status"
    class="panel service-panel"
    aria-labelledby="services-title"
    tabindex="-1"
  >
    <div class="panel-header">
      <div>
        <h2 id="services-title">
          <Activity :size="19" aria-hidden="true" /> 服务状态
        </h2>
        <p>来自 FastAPI 依赖检查</p>
      </div>
      <span
        v-if="store.checks"
        class="chip"
        :class="
          activeCount === services.length ? 'chip--success' : 'chip--warning'
        "
      >
        {{ activeCount }}/{{ services.length }} 在线
      </span>
    </div>

    <ul class="service-list" aria-live="polite" :aria-busy="store.refreshing">
      <li v-for="service in services" :key="service.id">
        <span class="service-icon"
          ><component :is="service.icon" :size="17" aria-hidden="true"
        /></span>
        <div class="service-name">
          <strong>{{ service.name }}</strong><span>{{
            service.description
          }}</span>
        </div>
        <span class="service-state" :data-state="store.checks?.[service.id]">
          <span aria-hidden="true" class="status-dot" />
          {{ statusLabel(store.checks?.[service.id]) }}
        </span>
      </li>
    </ul>
    <p v-if="store.checksError" class="panel-note" role="status">
      无法读取服务状态。请确认 API 已启动。
    </p>
    <p v-else class="panel-note">
      {{ checkedTime ? `上次检查 ${checkedTime}` : '正在检查本地依赖…' }}
    </p>
  </section>
</template>

<style scoped>
.service-panel {
  display: flex;
  flex-direction: column;
  scroll-margin-top: calc(var(--topbar-height) + 16px);
}
.service-list {
  display: grid;
  gap: 0;
  padding: 4px 20px;
  list-style: none;
}
.service-list li {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 0;
  min-height: 64px;
}
.service-list li + li {
  border-top: 1px solid var(--color-border);
}
.service-icon {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  flex: none;
  background: var(--color-bg);
  color: var(--color-muted);
  border-radius: var(--radius-control);
}
.service-name {
  display: grid;
  flex: 1;
  min-width: 0;
  gap: 2px;
  font-size: 13px;
}
.service-name span {
  color: var(--color-muted);
  font-size: 12px;
}
.service-state {
  display: flex;
  align-items: center;
  gap: 6px;
  color: var(--color-muted);
  font-size: 12px;
  white-space: nowrap;
}
.service-state[data-state='up'] {
  color: var(--color-accent);
}
.service-state[data-state='down'] {
  color: var(--color-warning);
}
.status-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: currentColor;
}
.panel-note {
  margin-top: auto;
}
</style>
