<script setup lang="ts">
import * as echarts from 'echarts'
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import type { EChartsOption } from 'echarts'

const props = withDefaults(defineProps<{ option: EChartsOption; height?: number }>(), { height: 280 })
const element = ref<HTMLDivElement | null>(null)
let chart: echarts.ECharts | null = null
let observer: ResizeObserver | null = null

const baseText = '#7c8db5'
const axis = { axisLine: { lineStyle: { color: '#c7d2fe' } }, axisLabel: { color: baseText, fontSize: 11 }, splitLine: { lineStyle: { color: 'rgba(165,180,252,0.35)' } } }

function withTheme(option: EChartsOption): EChartsOption {
  return {
    backgroundColor: 'transparent',
    animationDuration: 900,
    animationEasing: 'cubicOut',
    textStyle: { color: baseText, fontFamily: 'Inter, system-ui, sans-serif' },
    grid: { left: 8, right: 12, top: 28, bottom: 8, containLabel: true, ...(option.grid as object) },
    tooltip: {
      backgroundColor: '#ffffff',
      borderColor: '#cbd5e1',
      textStyle: { color: '#1e293b', fontSize: 12 },
      ...(option.tooltip as object),
    },
    ...option,
    xAxis: Array.isArray(option.xAxis)
      ? option.xAxis.map((item) => ({ ...axis, ...item }))
      : option.xAxis
        ? { ...axis, ...(option.xAxis as object) }
        : undefined,
    yAxis: Array.isArray(option.yAxis)
      ? option.yAxis.map((item) => ({ ...axis, ...item }))
      : option.yAxis
        ? { ...axis, ...(option.yAxis as object) }
        : undefined,
  }
}

function render() {
  if (!element.value) return
  if (!chart) chart = echarts.init(element.value, undefined, { renderer: 'canvas' })
  chart.setOption(withTheme(props.option), true)
}

onMounted(() => {
  render()
  observer = new ResizeObserver(() => chart?.resize())
  if (element.value) observer.observe(element.value)
})

watch(() => props.option, render, { deep: true })

onBeforeUnmount(() => {
  observer?.disconnect()
  chart?.dispose()
  chart = null
})
</script>

<template>
  <div ref="element" :style="{ height: `${props.height}px`, width: '100%' }" />
</template>
