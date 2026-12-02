<script setup>
import { Database } from '@lucide/vue'
import { computed } from 'vue'
import { displayUtc, safeHttpUrl } from '../utils/catalog'

const props = defineProps({
  dataset: { type: Object, required: true },
  latestObservedAt: { type: String, default: null },
})

const sourceLink = computed(() => safeHttpUrl(props.dataset.source_url))
</script>

<template>
  <section class="panel provenance" aria-label="数据来源">
    <div class="provenance-heading">
      <span class="provenance-icon"
        ><Database :size="18" aria-hidden="true"
      /></span>
      <div>
        <div class="provenance-title">
          <h2>数据来源</h2>
          <span
            v-if="dataset.source_kind === 'synthetic'"
            class="chip chip--fixture"
            >构造样例</span
          >
          <span
            v-else-if="dataset.source_kind === 'unknown'"
            class="chip chip--warning"
            >来源类型未知</span
          >
        </div>
        <a
          v-if="sourceLink"
          :href="sourceLink"
          target="_blank"
          rel="noopener noreferrer"
          >{{ dataset.name }}</a
        >
        <p v-else>{{ dataset.name }}</p>
      </div>
    </div>

    <dl>
      <div>
        <dt>数据版本</dt>
        <dd>{{ dataset.version }}</dd>
      </div>
      <div>
        <dt>数据获取时间</dt>
        <dd>
          <time v-if="dataset.fetched_at" :datetime="dataset.fetched_at">{{
            displayUtc(dataset.fetched_at)
          }}</time><span v-else>未知</span>
        </dd>
      </div>
      <div v-if="latestObservedAt">
        <dt>最新商品观测</dt>
        <dd>
          <time :datetime="latestObservedAt">{{
            displayUtc(latestObservedAt)
          }}</time>
        </dd>
      </div>
      <div v-if="dataset.checksum" class="provenance-hash">
        <dt>源文件 SHA-256</dt>
        <dd>
          <code>{{ dataset.checksum }}</code>
        </dd>
      </div>
    </dl>
    <p v-if="dataset.license_note" class="provenance-note">
      {{ dataset.license_note }}
    </p>
  </section>
</template>

<style scoped>
.provenance {
  padding: 16px 20px;
}
.provenance-heading,
.provenance-title {
  display: flex;
  align-items: center;
  gap: 10px;
}
.provenance-heading {
  gap: 12px;
  align-items: flex-start;
}
.provenance-heading p,
.provenance-heading a {
  color: var(--color-muted);
  overflow-wrap: anywhere;
}
.provenance-heading a {
  color: var(--color-primary);
}
.provenance-title {
  flex-wrap: wrap;
  margin-bottom: 3px;
}
.provenance-icon {
  display: grid;
  place-items: center;
  flex: 0 0 36px;
  height: 36px;
  border-radius: var(--radius-control);
  background: var(--color-primary-soft);
  color: var(--color-primary);
}
dl {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 175px), 1fr));
  gap: 12px 20px;
  margin-top: 12px;
}
dt,
.provenance-note {
  color: var(--color-muted);
  font-size: 12px;
}
dd {
  margin: 2px 0 0;
  overflow-wrap: anywhere;
}
.provenance-hash {
  grid-column: 1 / -1;
}
.provenance-hash code {
  font-size: 12px;
}
.provenance-note {
  margin-top: 12px;
  overflow-wrap: anywhere;
}
</style>
