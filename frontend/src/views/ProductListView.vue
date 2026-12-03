<script setup>
import { ArrowLeft, ArrowRight, SearchX } from '@lucide/vue'
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { fetchProducts, searchProducts } from '../api/http'
import DatasetProvenance from '../components/DatasetProvenance.vue'
import ProductMedia from '../components/ProductMedia.vue'
import ProductSearchForm from '../components/ProductSearchForm.vue'
import { useCatalogRead } from '../composables/useCatalogRead'
import {
  buildProductSearchRequest,
  catalogSearchQuery,
  displayPrice,
  displayValue,
  readCatalogSearch,
} from '../utils/catalog'

const route = useRoute()
const router = useRouter()
function readPositive(value, limit, fallback) {
  if (typeof value !== 'string' || !/^\d+$/.test(value)) return fallback
  const number = Number(value)
  return number >= 1 && number <= limit ? number : fallback
}

const criteria = computed(() => readCatalogSearch(route.query))
const isSearch = computed(() => Boolean(criteria.value.q))
const query = computed(() => ({
  version:
    typeof route.query.dataset_version === 'string'
      ? route.query.dataset_version
      : undefined,
  page: readPositive(route.query.page, 1_000_000, 1),
  pageSize: readPositive(route.query.page_size, 100, 20),
  criteria: criteria.value,
}))
const { data, loading, errorStatus, errorCode, requestId, retry } =
  useCatalogRead(query, loadProducts)
const selectedVersion = computed(
  () => query.value.version || data.value?.dataset_version,
)
const ranked = computed(() => data.value?.score_type === 'cross_encoder_logit')
const rows = computed(() => {
  if (!data.value) return []
  return ranked.value
    ? data.value.items
    : data.value.items.map((product) => ({ product }))
})
const lastPage = computed(() =>
  Math.max(1, Math.ceil((data.value?.total ?? 0) / query.value.pageSize)),
)

const searchErrors = {
  SEARCH_NO_DATASET: '请选择已导入并建立索引的数据版本。',
  SEARCH_REQUIRES_API_MODE: '离线演示模式不提供搜索，请连接实际数据服务。',
  SEARCH_INDEX_NOT_READY: '该版本的商品索引尚未就绪，请建索引后重试。',
  MILVUS_UNAVAILABLE: '商品向量检索服务暂不可用，请稍后重试。',
  CATALOG_UNAVAILABLE: '商品数据服务暂不可用，请稍后重试。',
  EMBEDDING_UNAVAILABLE: '搜索编码模型暂不可用，请稍后重试。',
  RERANKER_UNAVAILABLE: '商品精排模型暂不可用，请稍后重试。',
  VALIDATION_ERROR: '请检查搜索词和筛选条件后重新搜索。',
  INVALID_SEARCH: '请检查搜索词和筛选条件后重新搜索。',
  ECONNABORTED: '搜索请求超时，请稍后重试。',
}

async function loadProducts({ version, page, pageSize, criteria, signal }) {
  if (!criteria.q) return fetchProducts({ version, page, pageSize, signal })
  let search
  try {
    search = buildProductSearchRequest(criteria)
  } catch (invalid) {
    invalid.code = 'INVALID_SEARCH'
    throw invalid
  }
  if (!version) {
    const catalog = await fetchProducts({ page: 1, pageSize: 1, signal })
    version = catalog.dataset_version
    if (!version || catalog.mode === 'fixture') {
      const error = new Error('No active search dataset')
      error.code =
        catalog.mode === 'fixture'
          ? 'SEARCH_REQUIRES_API_MODE'
          : 'SEARCH_NO_DATASET'
      throw error
    }
  }
  return searchProducts({ version, page, pageSize, search, signal })
}

function pageQuery(page, search = catalogSearchQuery(criteria.value)) {
  return {
    dataset_version: selectedVersion.value,
    ...search,
    page: page === 1 ? undefined : page,
    page_size: query.value.pageSize === 20 ? undefined : query.value.pageSize,
  }
}

function runSearch(search) {
  if (!selectedVersion.value || data.value?.mode === 'fixture') return
  const to = { name: 'products', query: pageQuery(1, search) }
  if (router.resolve(to).fullPath === route.fullPath) retry()
  else router.push(to)
}
</script>

<template>
  <div class="catalog-layout">
    <header class="catalog-heading">
      <h1>商品中心</h1>
      <p>在所选数据版本中浏览和搜索商品。</p>
    </header>

    <ProductSearchForm
      :criteria="criteria"
      :version="selectedVersion"
      :enabled="Boolean(selectedVersion) && data?.mode !== 'fixture'"
      @search="runSearch"
      @clear="router.push({ name: 'products', query: pageQuery(1, {}) })"
    />
    <section v-if="loading" class="panel catalog-message" role="status">
      <h2>{{ isSearch ? '正在搜索商品' : '正在加载商品列表' }}</h2>
      <div class="skeleton result-placeholder" aria-hidden="true" />
    </section>
    <section
      v-else-if="errorStatus !== null"
      class="panel catalog-message"
      role="alert"
    >
      <template v-if="errorStatus === 404">
        <h2>未找到该数据版本</h2>
        <p>请返回当前可用的数据版本。</p>
        <RouterLink class="catalog-action" :to="{ name: 'products' }"
          >查看当前版本</RouterLink
        >
      </template>
      <template v-else>
        <h2>{{ isSearch ? '无法完成商品搜索' : '无法加载商品列表' }}</h2>
        <p v-if="isSearch">
          {{ searchErrors[errorCode] ?? '搜索服务暂不可用，请稍后重试。' }}
        </p>
        <p v-else>确认 API 和 MySQL 已就绪后重试。</p>
        <p v-if="isSearch && requestId" class="request-id">
          请求 ID <code>{{ requestId }}</code>
        </p>
        <button class="catalog-action" type="button" @click="retry">
          重新加载
        </button>
      </template>
    </section>
    <template v-else-if="data">
      <DatasetProvenance v-if="data.dataset" :dataset="data.dataset" />

      <section v-if="!data.items.length" class="panel catalog-message">
        <h2 class="empty-heading">
          <SearchX v-if="ranked" :size="20" aria-hidden="true" />
          {{
            data.total ? '此页没有商品' : ranked ? '没有匹配的商品' : '暂无商品'
          }}
        </h2>
        <p v-if="data.mode === 'fixture'">
          当前为离线演示模式。使用 MySQL 数据模式可浏览已导入商品。
        </p>
        <p v-else-if="ranked && !data.total">试试其他搜索词或放宽筛选条件。</p>
        <p v-else>
          {{
            data.total
              ? '请选择记录所在的页码。'
              : '导入数据集后，商品会显示在这里。'
          }}
        </p>
        <RouterLink
          v-if="data.total"
          class="catalog-action"
          :to="{ name: 'products', query: pageQuery(1) }"
          >回到第一页</RouterLink
        >
      </section>
      <section v-else :aria-label="ranked ? '搜索结果' : '商品列表'">
        <div v-if="ranked" class="result-heading">
          <div>
            <h2>搜索结果</h2>
            <p class="record-count">
              共 {{ data.total }} 件匹配商品，按相关性排序
            </p>
          </div>
          <details class="score-details">
            <summary>精排分数说明</summary>
            <p>分数是模型输出的相关性 logit。数量按最终返回的候选计算。</p>
            <p>模型版本 {{ data.reranker_version }}</p>
          </details>
        </div>
        <p v-else class="record-count">共 {{ data.total }} 件商品</p>
        <ul class="product-grid">
          <li
            v-for="{ product, score } in rows"
            :key="product.id"
            class="panel product-card"
          >
            <ProductMedia :url="product.image_url" :title="product.title" />
            <div class="product-card-body">
              <p class="product-tags">
                <span>{{ displayValue(product.category) }}</span>
                <span>{{ displayValue(product.marketplace) }}</span>
              </p>
              <h2>
                <RouterLink
                  :to="{
                    name: 'product-detail',
                    params: { productId: product.id },
                    query: pageQuery(query.page),
                  }"
                  >{{ product.title }}</RouterLink
                >
              </h2>
              <p class="product-price">
                价格 · {{ displayPrice(product.price, product.currency) }}
              </p>
              <p v-if="ranked" class="product-score">
                <span>精排分数</span>
                <strong>{{ score.toFixed(3) }}</strong>
              </p>
            </div>
          </li>
        </ul>
      </section>

      <nav
        v-if="data.total && (lastPage > 1 || query.page > 1)"
        class="pager"
        aria-label="商品分页"
      >
        <RouterLink
          v-if="query.page > 1"
          class="catalog-action"
          :to="{
            name: 'products',
            query: pageQuery(Math.min(query.page - 1, lastPage)),
          }"
        >
          <ArrowLeft :size="15" aria-hidden="true" /> 上一页
        </RouterLink>
        <button v-else class="catalog-action" type="button" disabled>
          上一页
        </button>
        <span>第 {{ query.page }} / {{ lastPage }} 页</span>
        <RouterLink
          v-if="query.page < lastPage"
          class="catalog-action"
          :to="{ name: 'products', query: pageQuery(query.page + 1) }"
        >
          下一页 <ArrowRight :size="15" aria-hidden="true" />
        </RouterLink>
        <button v-else class="catalog-action" type="button" disabled>
          下一页
        </button>
      </nav>
    </template>
  </div>
</template>

<style scoped>
.record-count,
.pager {
  color: var(--color-muted);
}
.record-count {
  margin-bottom: 10px;
}
.result-placeholder {
  width: min(100%, 320px);
  height: 16px;
  margin-top: 16px;
}
.request-id,
.score-details {
  overflow-wrap: anywhere;
}
.request-id {
  font-size: 12px;
}
.empty-heading {
  display: flex;
  align-items: center;
  gap: 8px;
}
.empty-heading svg {
  flex: none;
  color: var(--color-muted);
}
.result-heading {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: flex-start;
  gap: 0 16px;
  margin-bottom: 8px;
}
.score-details {
  max-width: 360px;
  margin-bottom: 8px;
  color: var(--color-muted);
  font-size: 12px;
}
.score-details summary {
  color: var(--color-primary);
  cursor: pointer;
}
.score-details p {
  margin-top: 4px;
}
.product-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 244px), 1fr));
  gap: 16px;
  padding: 0;
  list-style: none;
}
.product-card {
  display: grid;
  align-content: start;
  gap: 12px;
  padding: 12px;
}
.product-card-body {
  display: grid;
  gap: 6px;
  min-width: 0;
  padding: 0 4px 5px;
}
.product-card h2 a {
  color: var(--color-text);
  overflow-wrap: anywhere;
}
.product-card h2 a:hover {
  color: var(--color-primary);
}
.product-tags,
.product-price {
  color: var(--color-muted);
}
.product-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 10px;
  font-size: 12px;
}
.product-score {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding-top: 8px;
  border-top: 1px solid var(--color-border);
  color: var(--color-muted);
  font-size: 12px;
}
.product-score strong {
  color: var(--color-text);
  font-variant-numeric: tabular-nums;
}
.pager {
  display: flex;
  justify-content: center;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}
</style>
