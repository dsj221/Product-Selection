<script setup>
import {
  Activity,
  BarChart3,
  Compass,
  FileText,
  GitCompareArrows,
  LayoutDashboard,
  MessageSquareText,
  PackageSearch,
  PanelLeftClose,
  PanelLeftOpen,
  Settings2,
  Sparkles,
  X,
} from '@lucide/vue'

defineProps({ compact: Boolean, mobile: Boolean })
const emit = defineEmits(['toggle', 'navigate'])

const groups = [
  {
    label: '工作台',
    items: [
      {
        label: '数据概览',
        icon: LayoutDashboard,
        route: { name: 'dashboard' },
      },
      {
        label: '商品中心',
        icon: PackageSearch,
        route: { name: 'products' },
      },
      { label: '竞品分析', icon: GitCompareArrows },
      { label: '评论洞察', icon: MessageSquareText },
    ],
  },
  {
    label: '研究与评测',
    items: [
      { label: 'AI 研究工作台', icon: Sparkles },
      { label: '研究报告', icon: FileText },
      { label: '评测中心', icon: BarChart3 },
      { label: '设置', icon: Settings2 },
    ],
  },
]
</script>

<template>
  <div class="side-nav" :class="{ 'side-nav--compact': compact }">
    <div class="brand-row">
      <RouterLink
        class="brand"
        :to="{ name: 'dashboard' }"
        title="GlobalScout AI"
        @click="emit('navigate')"
      >
        <span class="brand-mark"
          ><Compass :size="23" aria-hidden="true"
        /></span>
        <span class="brand-name">GlobalScout <strong>AI</strong></span>
      </RouterLink>
      <button
        v-if="mobile"
        class="icon-button close-nav"
        type="button"
        aria-label="关闭导航"
        @click="emit('toggle')"
      >
        <X :size="20" aria-hidden="true" />
      </button>
    </div>

    <nav class="side-links" aria-label="主导航">
      <div v-for="group in groups" :key="group.label" class="nav-group">
        <p>{{ group.label }}</p>
        <ul>
          <li v-for="item in group.items" :key="item.label">
            <RouterLink
              v-if="item.route"
              :to="item.route"
              :title="compact ? item.label : undefined"
              @click="emit('navigate')"
            >
              <component :is="item.icon" :size="18" aria-hidden="true" />
              <span class="nav-label">{{ item.label }}</span>
            </RouterLink>
            <span
              v-else
              class="nav-disabled"
              role="link"
              aria-disabled="true"
              :title="item.label + ' · 待开放'"
            >
              <component :is="item.icon" :size="18" aria-hidden="true" />
              <span class="nav-label">{{ item.label }}</span>
            </span>
          </li>
        </ul>
      </div>
    </nav>

    <div class="side-footer">
      <div class="environment" :title="compact ? '本地工作台' : undefined">
        <Activity :size="17" aria-hidden="true" />
        <span class="nav-label">本地工作台</span>
      </div>
      <button
        v-if="!mobile"
        class="collapse-nav"
        type="button"
        :aria-label="compact ? '展开侧栏' : '折叠侧栏'"
        :title="compact ? '展开侧栏' : '折叠侧栏'"
        @click="emit('toggle')"
      >
        <component
          :is="compact ? PanelLeftOpen : PanelLeftClose"
          :size="18"
          aria-hidden="true"
        />
        <span v-if="!compact" aria-hidden="true">折叠侧栏</span>
      </button>
    </div>
  </div>
</template>

<style scoped>
.side-nav {
  display: flex;
  flex-direction: column;
  min-height: 100%;
  background: var(--color-surface);
}
.brand-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  min-height: 72px;
  padding: 0 18px;
}
.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  white-space: nowrap;
  color: var(--color-text);
  text-decoration: none;
}
.brand-mark {
  display: grid;
  flex: 0 0 36px;
  width: 36px;
  height: 36px;
  place-items: center;
  border-radius: 10px;
  color: white;
  background: #4f46e5;
}
.brand-name {
  font-size: 17px;
  font-weight: 750;
  letter-spacing: -0.045em;
}
.brand-name strong {
  color: var(--color-primary);
}
.side-links {
  display: grid;
  gap: 24px;
  padding: 20px 12px;
}
.nav-group p {
  margin: 0 0 8px 12px;
  color: var(--color-muted);
  font-size: 11px;
  font-weight: 650;
  letter-spacing: 0.06em;
}
.nav-group ul {
  display: grid;
  gap: 4px;
  padding: 0;
  list-style: none;
}
.nav-group a,
.nav-disabled,
.collapse-nav,
.environment {
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 40px;
  padding: 0 12px;
  border-radius: var(--radius-control);
  color: var(--color-muted);
  font-size: 13px;
  white-space: nowrap;
  text-decoration: none;
}
.nav-group svg,
.collapse-nav svg,
.environment svg {
  flex: none;
}
.nav-group a:hover,
.collapse-nav:hover {
  background: var(--color-bg);
  color: var(--color-text);
}
.nav-group a.router-link-exact-active {
  color: var(--color-primary);
  background: var(--color-primary-soft);
  font-weight: 700;
}
.nav-disabled {
  cursor: default;
}
.side-footer {
  display: grid;
  gap: 8px;
  margin-top: auto;
  padding: 12px;
}
.environment {
  color: var(--color-accent);
  background: var(--color-accent-soft);
  font-weight: 650;
}
.collapse-nav {
  width: 100%;
  border: 0;
  background: transparent;
  text-align: left;
  cursor: pointer;
}
.side-nav--compact .brand-name,
.side-nav--compact .nav-label {
  position: absolute;
  clip-path: inset(50%);
}
.side-nav--compact .nav-group p {
  display: none;
}
.side-nav--compact .side-links {
  gap: 12px;
}
.side-nav--compact .nav-group + .nav-group {
  padding-top: 12px;
  border-top: 1px solid var(--color-border);
}
.side-nav--compact .nav-group a,
.side-nav--compact .nav-disabled,
.side-nav--compact .collapse-nav,
.side-nav--compact .environment {
  justify-content: center;
  padding: 0;
}
</style>
