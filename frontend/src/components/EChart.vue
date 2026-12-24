<template>
  <div ref="el" class="echart-box" :style="{ height: typeof height === 'number' ? `${height}px` : height }"></div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts/core'
import { BarChart, FunnelChart, LineChart, PieChart } from 'echarts/charts'
import { GridComponent, LegendComponent, TitleComponent, TooltipComponent } from 'echarts/components'
import { LabelLayout } from 'echarts/features'
import { CanvasRenderer } from 'echarts/renderers'

echarts.use([
  BarChart, LineChart, PieChart, FunnelChart,
  GridComponent, TooltipComponent, LegendComponent, TitleComponent,
  LabelLayout, CanvasRenderer,
])

const props = withDefaults(
  defineProps<{
    option: Record<string, any>
    height?: number | string
  }>(),
  { height: 320 },
)

const el = ref<HTMLElement | null>(null)
let chart: ReturnType<typeof echarts.init> | null = null
let observer: ResizeObserver | null = null

const palette = ['#176b63', '#e9783d', '#4d8ea8', '#d99a2b', '#6d5bb5', '#2d8a6e', '#8aa6ad']

function render() {
  if (!el.value) return
  if (!chart) {
    chart = echarts.init(el.value)
    observer = new ResizeObserver(() => chart?.resize())
    observer.observe(el.value)
  }
  chart.setOption(
    {
      color: palette,
      textStyle: { fontFamily: 'PingFang SC, Microsoft YaHei, sans-serif' },
      ...props.option,
    },
    true,
  )
}

onMounted(() => {
  setTimeout(render, 0)
})

watch(() => props.option, render, { deep: true })

onBeforeUnmount(() => {
  observer?.disconnect()
  chart?.dispose()
  chart = null
})
</script>

<style scoped>
.echart-box {
  width: 100%;
  min-height: 180px;
}
</style>
