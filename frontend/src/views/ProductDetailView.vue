<script setup>
import { ArrowLeft, ExternalLink } from '@lucide/vue'
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { fetchProduct } from '../api/http'
import DatasetProvenance from '../components/DatasetProvenance.vue'
import ProductMedia from '../components/ProductMedia.vue'
import { useCatalogRead } from '../composables/useCatalogRead'
import {
  catalogSearchQuery,
  displayPrice,
  displayUtc,
  displayValue,
  safeHttpUrl,
} from '../utils/catalog'

const route = useRoute()
const query = computed(() => ({
  id: route.params.productId,
  version:
    typeof route.query.dataset_version === 'string'
      ? route.query.dataset_version
      : undefined,
}))
const { data, loading, errorStatus, retry } = useCatalogRead(
  query,
  fetchProduct,
)
const product = computed(() => data.value?.product)
const sourceLink = computed(() => safeHttpUrl(product.value?.source_url))
const backQuery = computed(() => ({
  dataset_version:
    errorStatus.value === 404
      ? undefined
      : (data.value?.dataset.version ?? query.value.version),
  ...(errorStatus.value === 404 ? {} : catalogSearchQuery(route.query)),
  page: route.query.page,
  page_size: route.query.page_size,
}))
</script>

<template>
  <div class="catalog-layout" :aria-busy="loading">
    <div>
      <RouterLink
        class="catalog-action"
        :to="{ name: 'products', query: backQuery }"
      >
        <ArrowLeft :size="15" aria-hidden="true" /> 返回商品列表
      </RouterLink>
    </div>

    <section v-if="loading" class="panel catalog-message" role="status">
      <h1>正在加载商品详情</h1>
    </section>
    <section
      v-else-if="errorStatus !== null"
      class="panel catalog-message"
      role="alert"
    >
      <template v-if="errorStatus === 404 || errorStatus === 422">
        <h1>未找到该商品</h1>
        <p>该记录在当前数据版本中不可用。</p>
      </template>
      <template v-else>
        <h1>无法加载商品详情</h1>
        <p>确认 API 和 MySQL 已就绪后重试。</p>
        <button class="catalog-action" type="button" @click="retry">
          重新加载
        </button>
      </template>
    </section>
    <template v-else-if="product">
      <section class="panel product-detail" aria-labelledby="product-title">
        <ProductMedia :url="product.image_url" :title="product.title" />
        <div class="product-info">
          <header class="catalog-heading">
            <h1 id="product-title">{{ product.title }}</h1>
            <p>{{ displayValue(product.category) }}</p>
          </header>
          <dl class="product-facts">
            <div>
              <dt>价格</dt>
              <dd>{{ displayPrice(product.price, product.currency) }}</dd>
            </div>
            <div>
              <dt>币种</dt>
              <dd>{{ displayValue(product.currency) }}</dd>
            </div>
            <div>
              <dt>品牌</dt>
              <dd>{{ displayValue(product.brand) }}</dd>
            </div>
            <div>
              <dt>市场</dt>
              <dd>{{ displayValue(product.marketplace) }}</dd>
            </div>
            <div>
              <dt>平台商品编号</dt>
              <dd>{{ product.platform_product_id }}</dd>
            </div>
            <div>
              <dt>评分</dt>
              <dd>{{ displayValue(product.avg_rating) }}</dd>
            </div>
            <div>
              <dt>来源评论数</dt>
              <dd>{{ displayValue(product.review_count) }}</dd>
            </div>
            <div>
              <dt>已收录评论</dt>
              <dd>{{ data.stored_reviews }}</dd>
            </div>
            <div>
              <dt>商品观测时间</dt>
              <dd>
                <time
                  v-if="product.observed_at"
                  :datetime="product.observed_at"
                  >{{ displayUtc(product.observed_at) }}</time
                >
                <span v-else>未知</span>
              </dd>
            </div>
          </dl>
          <a
            v-if="sourceLink"
            class="catalog-action"
            :href="sourceLink"
            target="_blank"
            rel="noopener noreferrer"
          >
            查看商品来源 <ExternalLink :size="14" aria-hidden="true" />
          </a>
        </div>
      </section>
      <DatasetProvenance :dataset="data.dataset" />
      <section
        v-if="product.description"
        class="panel catalog-message product-description"
      >
        <h2>商品描述</h2>
        <p>{{ product.description }}</p>
      </section>
    </template>
  </div>
</template>

<style scoped>
.product-detail {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 2fr);
  gap: 24px;
  padding: 20px;
}
.product-info {
  display: grid;
  gap: 16px;
  justify-items: start;
  min-width: 0;
  overflow-wrap: anywhere;
}
.product-facts {
  display: grid;
  width: 100%;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 128px), 1fr));
  gap: 14px 16px;
  margin: 0;
}
.product-facts dt {
  color: var(--color-muted);
  font-size: 12px;
}
.product-facts dd {
  margin: 2px 0 0;
}
.product-description p {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
@media (max-width: 767px) {
  .product-detail {
    grid-template-columns: minmax(0, 1fr);
    gap: 16px;
    padding: 16px;
  }
}
</style>
