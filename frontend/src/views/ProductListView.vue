<script setup>
import { ArrowLeft, ArrowRight } from '@lucide/vue'
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { fetchProducts } from '../api/http'
import DatasetProvenance from '../components/DatasetProvenance.vue'
import ProductMedia from '../components/ProductMedia.vue'
import { useCatalogRead } from '../composables/useCatalogRead'
import { displayPrice, displayValue } from '../utils/catalog'

const route = useRoute()
function readPositive(value, limit, fallback) {
  if (typeof value !== 'string' || !/^\d+$/.test(value)) return fallback
  const number = Number(value)
  return number >= 1 && number <= limit ? number : fallback
}

const query = computed(() => ({
  version:
    typeof route.query.dataset_version === 'string'
      ? route.query.dataset_version
      : undefined,
  page: readPositive(route.query.page, 1_000_000, 1),
  pageSize: readPositive(route.query.page_size, 100, 20),
}))
const { data, loading, errorStatus, retry } = useCatalogRead(
  query,
  fetchProducts,
)
const lastPage = computed(() =>
  Math.max(1, Math.ceil((data.value?.total ?? 0) / query.value.pageSize)),
)

function pageQuery(page) {
  return {
    dataset_version: data.value?.dataset_version ?? query.value.version,
    page: page === 1 ? undefined : page,
    page_size: query.value.pageSize === 20 ? undefined : query.value.pageSize,
  }
}
</script>

<template>
  <div class="catalog-layout" :aria-busy="loading">
    <header class="catalog-heading">
      <h1>商品中心</h1>
      <p>按数据版本浏览已导入的商品。</p>
    </header>

    <section v-if="loading" class="panel catalog-message" role="status">
      <h2>正在加载商品列表</h2>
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
        <h2>无法加载商品列表</h2>
        <p>确认 API 和 MySQL 已就绪后重试。</p>
        <button class="catalog-action" type="button" @click="retry">
          重新加载
        </button>
      </template>
    </section>
    <template v-else-if="data">
      <DatasetProvenance v-if="data.dataset" :dataset="data.dataset" />

      <section v-if="!data.items.length" class="panel catalog-message">
        <h2>{{ data.total ? '此页没有商品' : '暂无商品' }}</h2>
        <p v-if="data.mode === 'fixture'">
          当前为离线演示模式。使用 MySQL 数据模式可浏览已导入商品。
        </p>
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
      <section v-else aria-label="商品列表">
        <p class="record-count">共 {{ data.total }} 件商品</p>
        <ul class="product-grid">
          <li
            v-for="product in data.items"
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
.pager {
  display: flex;
  justify-content: center;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}
</style>
