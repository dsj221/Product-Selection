<script setup>
import { ChevronRight, Database, Menu, Moon, Sun } from '@lucide/vue'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import SideNav from '../components/SideNav.vue'
import { useDashboard } from '../stores/dashboard'
import { usePreferences } from '../stores/preferences'

const preferences = usePreferences()
const dashboard = useDashboard()
const route = useRoute()
const mobileNav = ref(null)
const desktop = window.matchMedia('(min-width: 768px)')

const isDemo = computed(
  () =>
    dashboard.summary?.mode === 'fixture' ||
    dashboard.summary?.dataset?.source_kind === 'synthetic',
)
const dataLabel = computed(() => {
  if (isDemo.value) return '演示数据'
  if (dashboard.summary?.dataset_version)
    return dashboard.summary.dataset_version
  if (dashboard.summary) return '暂无数据集'
  return dashboard.summaryError ? '数据未连接' : '检查数据源'
})

function closeMobile() {
  mobileNav.value?.close()
}

function closeOnDesktop(event) {
  if (event.matches) closeMobile()
}

onMounted(() => desktop.addEventListener('change', closeOnDesktop))
onBeforeUnmount(() => desktop.removeEventListener('change', closeOnDesktop))
</script>

<template>
  <div
    class="app-shell"
    :class="{ 'app-shell--compact': preferences.collapsed }"
  >
    <a class="skip-link" href="#main-content">跳到主内容</a>
    <aside class="desktop-sidebar">
      <SideNav
        :compact="preferences.collapsed"
        @toggle="preferences.collapsed = !preferences.collapsed"
      />
    </aside>

    <dialog
      id="mobile-navigation"
      ref="mobileNav"
      class="mobile-sidebar"
      aria-label="工作台导航"
      @click.self="closeMobile"
    >
      <SideNav mobile @toggle="closeMobile" @navigate="closeMobile" />
    </dialog>

    <div class="page-column">
      <header class="topbar">
        <div class="topbar-start">
          <button
            type="button"
            class="icon-button mobile-menu"
            aria-label="打开导航"
            aria-haspopup="dialog"
            aria-controls="mobile-navigation"
            @click="mobileNav.showModal()"
          >
            <Menu :size="22" aria-hidden="true" />
          </button>
          <nav class="breadcrumb" aria-label="面包屑">
            <span>工作台</span>
            <ChevronRight :size="14" aria-hidden="true" />
            <span aria-current="page">{{
              route.meta.label ??
              (route.name === 'dashboard' ? '数据概览' : '未找到页面')
            }}</span>
          </nav>
        </div>
        <div class="topbar-end">
          <span
            v-if="route.name === 'dashboard'"
            class="dataset-tag"
            :class="{
              'dataset-tag--fixture': isDemo,
            }"
          >
            <Database :size="15" aria-hidden="true" />
            {{ dataLabel }}
          </span>
          <button
            type="button"
            class="icon-button theme-toggle"
            :aria-label="preferences.dark ? '切换至浅色主题' : '切换至深色主题'"
            :title="preferences.dark ? '切换至浅色主题' : '切换至深色主题'"
            @click="preferences.dark = !preferences.dark"
          >
            <component
              :is="preferences.dark ? Sun : Moon"
              :size="19"
              aria-hidden="true"
            />
          </button>
        </div>
      </header>
      <main id="main-content" class="page-content" tabindex="-1">
        <RouterView />
      </main>
    </div>
  </div>
</template>
