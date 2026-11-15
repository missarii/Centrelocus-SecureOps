<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import AppButton from '@/components/common/AppButton.vue'
import BaseChart from '@/components/charts/BaseChart.vue'
import ErrorState from '@/components/common/ErrorState.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import SeverityBadge from '@/components/common/SeverityBadge.vue'
import { dashboardApi, reportsApi } from '@/services/api'
import { apiErrorMessage } from '@/services/http'
import type { EChartsOption } from 'echarts'
import type { DashboardTrends } from '@/types'
import { titleCase } from '@/utils/format'

const analytics = ref<Awaited<ReturnType<typeof reportsApi.analytics>>['data'] | null>(null)
const trends = ref<DashboardTrends | null>(null)
const days = ref(184)
const loading = ref(true)
const error = ref('')

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [analyticsResponse, trendsResponse] = await Promise.all([
      reportsApi.analytics(days.value),
      dashboardApi.trends({ days: days.value }),
    ])
    analytics.value = analyticsResponse.data
    trends.value = trendsResponse.data
  } catch (err) {
    error.value = apiErrorMessage(err)
  } finally {
    loading.value = false
  }
}

const discoveryOption = computed<EChartsOption>(() => ({
  tooltip: { trigger: 'axis' },
  legend: { textStyle: { color: '#64748b', fontSize: 11 }, right: 0 },
  xAxis: { type: 'category', data: (analytics.value?.series || []).map((point) => point.date.slice(5)) },
  yAxis: { type: 'value', minInterval: 1 },
  series: [
    { name: 'Discovered', type: 'line', smooth: true, data: (analytics.value?.series || []).map((p) => p.vulnerabilities), itemStyle: { color: '#f97316' }, areaStyle: { opacity: 0.12 } },
    { name: 'Resolved', type: 'line', smooth: true, data: (analytics.value?.series || []).map((p) => p.resolved), itemStyle: { color: '#10b981' }, areaStyle: { opacity: 0.1 } },
  ],
}))
const incidentOption = computed<EChartsOption>(() => ({
  tooltip: { trigger: 'axis' },
  legend: { textStyle: { color: '#64748b', fontSize: 11 }, right: 0 },
  xAxis: { type: 'category', data: (analytics.value?.series || []).map((point) => point.date.slice(5)) },
  yAxis: { type: 'value', minInterval: 1 },
  series: [
    { name: 'New incidents', type: 'bar', barMaxWidth: 16, data: (analytics.value?.series || []).map((p) => p.incidents), itemStyle: { color: '#0d9bff' } },
    { name: 'Resolved', type: 'bar', barMaxWidth: 16, data: (analytics.value?.series || []).map((p) => p.incidents_resolved), itemStyle: { color: '#10b981' } },
  ],
}))
const assessmentOption = computed<EChartsOption>(() => ({
  tooltip: { trigger: 'axis' },
  xAxis: { type: 'category', data: (analytics.value?.series || []).map((point) => point.date.slice(5)) },
  yAxis: { type: 'value', minInterval: 1 },
  series: [{ name: 'Assessments', type: 'bar', barMaxWidth: 16, data: (analytics.value?.series || []).map((p) => p.assessments), itemStyle: { color: '#38bdf8', borderRadius: [3, 3, 0, 0] } }],
}))
const severityOption = computed<EChartsOption>(() => ({
  tooltip: { trigger: 'item' },
  legend: { bottom: 0, textStyle: { color: '#64748b', fontSize: 11 } },
  series: [{
    type: 'pie', radius: ['42%', '68%'], center: ['50%', '42%'],
    itemStyle: { borderColor: '#ffffff', borderWidth: 2 }, label: { color: '#334155', fontSize: 11 },
    data: Object.entries(trends.value?.vulnerability_severity || {}).map(([severity, count]) => ({
      name: titleCase(severity), value: count,
      itemStyle: { color: { critical: '#ef4444', high: '#f97316', medium: '#eab308', low: '#38bdf8', informational: '#64748b' }[severity] || '#64748b' },
    })),
  }],
}))
const appOption = computed<EChartsOption>(() => ({
  tooltip: { trigger: 'axis' },
  grid: { left: 8, right: 24, containLabel: true },
  xAxis: { type: 'value', minInterval: 1 },
  yAxis: { type: 'category', data: (trends.value?.findings_by_application || []).map((row) => row.application) },
  series: [{ type: 'bar', data: (trends.value?.findings_by_application || []).map((row) => row.count), barMaxWidth: 14, itemStyle: { color: '#33b4ff', borderRadius: [0, 3, 3, 0] } }],
}) as EChartsOption)

onMounted(load)
</script>

<template>
  <div>
    <PageHeader eyebrow="Insights" title="Security analytics" subtitle="Trends from platform records: discovery, response, assessment throughput and remediation speed.">
      <template #actions>
        <select v-model.number="days" class="field w-36" aria-label="Time range" @change="load">
          <option :value="7">Last 7 days</option>
          <option :value="30">Last 30 days</option>
          <option :value="90">Last 90 days</option>
          <option :value="180">Last 180 days</option>
          <option :value="184">Jul – Dec 2026</option>
          <option :value="365">Last 12 months</option>
        </select>
        <AppButton variant="secondary" icon="refresh" :loading="loading" @click="load">Refresh</AppButton>
      </template>
    </PageHeader>

    <ErrorState v-if="error" :message="error" @retry="load" />
    <div v-else-if="loading" class="grid gap-4 lg:grid-cols-2">
      <div v-for="index in 4" :key="index" class="panel p-5"><div class="skeleton h-64 w-full" /></div>
    </div>
    <template v-else>
      <div class="mb-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-4 stagger">
        <div class="panel p-4"><p class="text-[11px] uppercase tracking-wide text-slate-500">Average remediation</p><p class="mt-1 text-2xl font-semibold text-slate-900">{{ analytics?.remediation.average_days ?? 0 }} <span class="text-xs font-normal text-slate-500">days</span></p><p class="mt-1 text-[11px] text-slate-500">{{ analytics?.remediation.resolved_count }} resolved findings</p></div>
        <div class="panel p-4"><p class="text-[11px] uppercase tracking-wide text-slate-500">Assessment pass rate</p><p class="mt-1 text-2xl font-semibold text-slate-900">{{ analytics?.assessment_success_rate ?? 0 }}%</p><p class="mt-1 text-[11px] text-slate-500">checks passed vs failed</p></div>
        <div class="panel p-4"><p class="text-[11px] uppercase tracking-wide text-slate-500">Overdue tasks</p><p class="mt-1 text-2xl font-semibold text-red-700">{{ analytics?.overdue_tasks ?? 0 }}</p><p class="mt-1 text-[11px] text-slate-500">past SLA due date</p></div>
        <div class="panel p-4"><p class="text-[11px] uppercase tracking-wide text-slate-500">Assets with findings</p><p class="mt-1 text-2xl font-semibold text-slate-900">{{ analytics?.unresolved_assets ?? 0 }}</p><p class="mt-1 text-[11px] text-slate-500">unresolved security findings</p></div>
      </div>

      <div class="grid gap-4 xl:grid-cols-2">
        <div class="panel p-4"><h3 class="section-title mb-2">Vulnerabilities discovered and resolved</h3><BaseChart :option="discoveryOption" :height="280" /></div>
        <div class="panel p-4"><h3 class="section-title mb-2">Incident response performance</h3><BaseChart :option="incidentOption" :height="280" /></div>
        <div class="panel p-4"><h3 class="section-title mb-2">Security assessment throughput</h3><BaseChart :option="assessmentOption" :height="250" /></div>
        <div class="panel p-4"><h3 class="section-title mb-2">Open findings by severity</h3><BaseChart :option="severityOption" :height="250" /></div>
        <div class="panel p-4 xl:col-span-2"><h3 class="section-title mb-2">Applications with the most open findings</h3><BaseChart :option="appOption" :height="260" /></div>
      </div>

      <div class="panel mt-4 p-4">
        <h3 class="section-title mb-3">Most affected applications</h3>
        <div class="divide-y divide-ink-800">
          <div v-for="row in trends?.findings_by_application || []" :key="row.application" class="flex items-center justify-between py-2.5">
            <span class="text-sm text-slate-700">{{ row.application }}</span>
            <SeverityBadge v-if="row.count >= 5" severity="high" />
            <span class="text-xs text-slate-600">{{ row.count }} open</span>
          </div>
          <p v-if="!(trends?.findings_by_application || []).length" class="py-4 text-center text-xs text-slate-500">No findings recorded in this period.</p>
        </div>
      </div>
    </template>
  </div>
</template>
