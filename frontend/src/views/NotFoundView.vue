<template>
  <section class="panel not-found">
    <h1>未找到页面</h1>
    <p>请从导航进入当前可用的页面。</p>
    <RouterLink :to="{ name: 'dashboard' }">返回数据概览</RouterLink>
  </section>
</template>

<style scoped>
.not-found {
  padding: 28px;
}
.not-found p {
  margin: 8px 0 16px;
  color: var(--color-muted);
}
</style>
