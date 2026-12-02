<script setup>
import { BarChart } from 'echarts/charts'
import { GridComponent, TooltipComponent } from 'echarts/components'
import { init, use } from 'echarts/core'
import { SVGRenderer } from 'echarts/renderers'
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

use([BarChart, GridComponent, TooltipComponent, SVGRenderer])

const props = defineProps({ option: { type: Object, required: true } })
const host = ref(null)
let chart
let observer

onMounted(() => {
  chart = init(host.value, null, { renderer: 'svg' })
  chart.setOption(props.option)
  observer = new ResizeObserver(() => chart?.resize())
  observer.observe(host.value)
})

watch(
  () => props.option,
  (option) => chart?.setOption(option, { notMerge: true }),
)

onBeforeUnmount(() => {
  observer?.disconnect()
  chart?.dispose()
  chart = undefined
})
</script>

<template>
  <div ref="host" class="chart" aria-hidden="true" />
</template>

<style scoped>
.chart {
  width: 100%;
  height: 204px;
}
</style>
