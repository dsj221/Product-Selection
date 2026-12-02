<script setup>
import { Package } from '@lucide/vue'
import { computed, ref } from 'vue'
import { safeHttpUrl } from '../utils/catalog'

const props = defineProps({
  url: { type: String, default: null },
  title: { type: String, required: true },
})
const failed = ref(null)
const src = computed(() => safeHttpUrl(props.url))
</script>

<template>
  <div class="product-media">
    <img
      v-if="src && failed !== src"
      :src="src"
      :alt="title"
      loading="lazy"
      referrerpolicy="no-referrer"
      @error="failed = src"
    />
    <Package v-else :size="32" aria-hidden="true" />
  </div>
</template>

<style scoped>
.product-media {
  display: grid;
  min-width: 0;
  min-height: 112px;
  place-items: center;
  overflow: hidden;
  border-radius: var(--radius-control);
  background: var(--color-bg);
  color: var(--color-muted);
}
img {
  display: block;
  width: 100%;
  height: 100%;
  max-height: 300px;
  object-fit: contain;
}
</style>
