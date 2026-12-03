<script setup>
import { Search } from '@lucide/vue'
import { reactive, ref, watch } from 'vue'
import { buildProductSearchRequest, catalogSearchQuery } from '../utils/catalog'

const props = defineProps({
  criteria: { type: Object, required: true },
  version: { type: String, default: null },
  enabled: { type: Boolean, required: true },
})
const emit = defineEmits(['search', 'clear'])
const draft = reactive({ ...props.criteria })
const error = ref('')

watch(
  () => props.criteria,
  (criteria) => {
    Object.assign(draft, criteria)
    error.value = ''
  },
)

function submit() {
  error.value = ''
  try {
    buildProductSearchRequest(draft)
  } catch (invalid) {
    error.value = invalid.message
    return
  }
  emit('search', catalogSearchQuery(draft))
}
</script>

<template>
  <form
    class="panel search-form"
    role="search"
    aria-label="商品搜索"
    @submit.prevent="submit"
  >
    <div class="query-row">
      <label class="field query-field">
        <span>搜索商品</span>
        <span class="query-input">
          <Search :size="18" aria-hidden="true" />
          <input
            v-model="draft.q"
            type="search"
            maxlength="1024"
            placeholder="输入商品名称、用途或特征"
          />
        </span>
      </label>
      <button
        class="catalog-action search-submit"
        type="submit"
        :disabled="!enabled"
      >
        搜索
      </button>
      <button
        v-if="criteria.q"
        class="catalog-action"
        type="button"
        @click="emit('clear')"
      >
        清除搜索
      </button>
    </div>
    <fieldset class="search-filters">
      <legend class="sr-only">搜索筛选</legend>
      <label class="field">
        <span>类目</span>
        <input v-model="draft.category" type="text" maxlength="255" />
      </label>
      <label class="field">
        <span>站点</span>
        <input
          v-model="draft.marketplace"
          type="text"
          maxlength="32"
          placeholder="US"
        />
      </label>
      <label class="field">
        <span>币种</span>
        <input
          v-model="draft.currency"
          type="text"
          maxlength="3"
          placeholder="USD"
          autocapitalize="characters"
        />
      </label>
      <label class="field">
        <span>最低价</span>
        <input
          v-model="draft.min_price_minor"
          type="text"
          inputmode="numeric"
          aria-describedby="price-unit"
        />
      </label>
      <label class="field">
        <span>最高价</span>
        <input
          v-model="draft.max_price_minor"
          type="text"
          inputmode="numeric"
          aria-describedby="price-unit"
        />
      </label>
    </fieldset>
    <div class="form-notes">
      <p id="price-unit">价格使用币种最小单位，例如 USD 39.95 填 3995。</p>
      <p v-if="version" class="search-version">数据版本 {{ version }}</p>
      <p v-else>有可用数据版本后即可搜索。</p>
    </div>
    <p v-if="error" class="form-error" role="alert">{{ error }}</p>
  </form>
</template>

<style scoped>
.search-form {
  display: grid;
  gap: 12px;
  padding: 16px;
}
.query-row,
.search-filters {
  display: grid;
  gap: 12px;
}
.query-row {
  grid-template-columns: minmax(0, 1fr) auto auto;
  align-items: end;
}
.search-filters {
  min-width: 0;
  grid-template-columns: minmax(0, 1.25fr) repeat(4, minmax(0, 1fr));
  padding: 0;
  margin: 0;
  border: 0;
}
.field {
  display: grid;
  min-width: 0;
  gap: 4px;
  font-weight: 600;
}
.field input {
  width: 100%;
  min-width: 0;
  min-height: 40px;
  padding: 8px 10px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-control);
  background: var(--color-bg);
  color: var(--color-text);
  font: inherit;
  font-weight: 400;
}
.field input:focus-visible {
  outline: 2px solid var(--color-primary);
  outline-offset: 1px;
}
.query-input {
  position: relative;
}
.query-input svg {
  position: absolute;
  top: 11px;
  left: 12px;
  color: var(--color-muted);
  pointer-events: none;
}
.query-input input {
  padding-inline-start: 38px;
}
.query-row button {
  justify-content: center;
  min-height: 40px;
}
.search-submit:not(:disabled) {
  border-color: var(--color-primary);
  background: var(--color-primary);
  color: var(--color-surface);
}
.search-submit:not(:disabled):hover {
  filter: brightness(0.9);
}
.form-notes {
  display: flex;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 4px 16px;
  color: var(--color-muted);
  font-size: 12px;
  overflow-wrap: anywhere;
}
.search-version {
  font-variant-numeric: tabular-nums;
}
.form-error {
  color: var(--color-danger);
}
@media (max-width: 767px) {
  .query-row {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .query-field {
    grid-column: 1 / -1;
  }
  .search-filters {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
