<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import AppButton from '@/components/common/AppButton.vue'
import AppIcon from '@/components/common/AppIcon.vue'
import AppSelect from '@/components/common/AppSelect.vue'
import BaseChart from '@/components/charts/BaseChart.vue'
import ErrorState from '@/components/common/ErrorState.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import SeverityBadge from '@/components/common/SeverityBadge.vue'
import StatCard from '@/components/common/StatCard.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import { dashboardApi } from '@/services/api'
import { apiErrorMessage } from '@/services/http'
import type { EChartsOption } from 'echarts'
import type { DashboardOverview, DashboardTrends, FilterOptions } from '@/types'
import { formatDate, formatNumber, severityOrder, titleCase } from '@/utils/format'

const overview = ref<DashboardOverview | null>(null)
const trends = ref<DashboardTrends | null>(null)
const posture = ref<Awaited<ReturnType<typeof dashboardApi.posture>>['data'] | null>(null)
const filters = ref<FilterOptions>({ applications: [], assignees: [], severities: [], incident_statuses: [], categories: [] })
const loading = ref(true)
const error = ref('')
const days = ref(184)
const applied = reactive({ application: '', environment: '', severity: '', status: '', assigned_to: '', category: '' })

const severityOptions = computed(() => (filters.value.severities || []).map((value) => ({ value, label: titleCase(value) })))
const applicationOptions = computed(() => (filters.value.applications || []).map((value) => ({ value, label: value })))
const environmentOptions = [
  { value: 'production', label: 'Production' },
  { value: 'staging', label: 'Staging' },
  { value: 'development', label: 'Development' },
]
const statusOptions = computed(() => (filters.value.incident_statuses || []).map((value) => ({ value, label: titleCase(value) })))
const assigneeOptions = computed(() => (filters.value.assignees || []).map((item) => ({ value: item.id, label: item.name })))
const categoryOptions = computed(() => (filters.value.categories || []).map((value) => ({ value, label: titleCase(value) })))

function filterParams() {
  const params: Record<string, string> = {}
  Object.entries(applied).forEach(([key, value]) => {
    if (value) params[key] = value
  })
  return params
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const params = filterParams()
    const [overviewResponse, trendsResponse, postureResponse] = await Promise.all([
      dashboardApi.overview(params),
      dashboardApi.trends({ ...params, days: days.value }),
      dashboardApi.posture(params),
    ])
    overview.value = overviewResponse.data
    trends.value = trendsResponse.data
    posture.value = postureResponse.data
  } catch (err) {
    error.value = apiErrorMessage(err)
  } finally {
    loading.value = false
  }
}

async function loadFilters() {
  try {
    const response = await dashboardApi.filterOptions()
    filters.value = response.data
  } catch {
    // Filters are optional; the dashboard still loads without them.
  }
}

function resetFilters() {
  Object.keys(applied).forEach((key) => ((applied as Record<string, string>)[key] = ''))
  days.value = 184
  load()
}

onMounted(() => {
  loadFilters()
  load()
})

const stats = computed(() => overview.value?.statistics)

const incidentTrendOption = computed<EChartsOption>(() => ({
  tooltip: { trigger: 'axis' },
  legend: { textStyle: { color: '#64748b', fontSize: 11 }, right: 0, top: 0 },
  xAxis: { type: 'category', data: (trends.value?.series || []).map((point) => point.date.slice(5)) },
  yAxis: { type: 'value', minInterval: 1 },
  series: [
    { name: 'Incidents', type: 'line', smooth: true, data: (trends.value?.series || []).map((p) => p.incidents), itemStyle: { color: '#f97316' }, areaStyle: { opacity: 0.12 } },
    { name: 'Resolved', type: 'line', smooth: true, data: (trends.value?.series || []).map((p) => p.resolved_incidents), itemStyle: { color: '#10b981' } },
    { name: 'Findings', type: 'line', smooth: true, data: (trends.value?.series || []).map((p) => p.findings), itemStyle: { color: '#38bdf8' } },
  ],
}))
const severityOption = computed<EChartsOption>(() => ({
  tooltip: { trigger: 'item' },
  legend: { bottom: 0, textStyle: { color: '#64748b', fontSize: 11 } },
  series: [{
    type: 'pie', radius: ['45%', '70%'], center: ['50%', '44%'], avoidLabelOverlap: true,
    itemStyle: { borderColor: '#ffffff', borderWidth: 2 },
    label: { color: '#334155', fontSize: 11 },
    data: severityOrder.map((severity) => ({
      name: titleCase(severity),
      value: posture.value?.severity_breakdown?.[severity] ?? stats.value?.[severity === 'critical' ? 'critical_vulnerabilities' : severity === 'high' ? 'high_vulnerabilities' : 'open_findings'] ?? 0,
      itemStyle: { color: { critical: '#ef4444', high: '#f97316', medium: '#eab308', low: '#38bdf8', informational: '#64748b' }[severity] },
    })),
  }],
}))
const incidentStatusOption = computed<EChartsOption>(() => ({
  tooltip: { trigger: 'axis' },
  xAxis: { type: 'category', data: Object.keys(trends.value?.incident_status || {}).map(titleCase), axisLabel: { rotate: 30 } },
  yAxis: { type: 'value', minInterval: 1 },
  series: [{ type: 'bar', barMaxWidth: 26, data: Object.values(trends.value?.incident_status || {}), itemStyle: { color: '#0d9bff', borderRadius: [4, 4, 0, 0] } }],
}))
const applicationOption = computed<EChartsOption>(() => ({
  tooltip: { trigger: 'axis' },
  grid: { left: 8, right: 24, top: 10, bottom: 8, containLabel: true },
  xAxis: { type: 'value', minInterval: 1 },
  yAxis: { type: 'category', data: (trends.value?.findings_by_application || []).map((row) => row.application) },
  series: [{ type: 'bar', data: (trends.value?.findings_by_application || []).map((row) => row.count), barMaxWidth: 16, itemStyle: { color: '#38bdf8', borderRadius: [0, 4, 4, 0] } }],
}))
const assetsOption = computed<EChartsOption>(() => ({
  tooltip: { trigger: 'axis' },
  grid: { left: 8, right: 24, top: 10, bottom: 8, containLabel: true },
  xAxis: { type: 'value', minInterval: 1 },
  yAxis: { type: 'category', data: (trends.value?.most_affected_assets || []).map((row) => row.name) },
  series: [{ type: 'bar', data: (trends.value?.most_affected_assets || []).map((row) => row.count), barMaxWidth: 16, itemStyle: { color: '#f97316', borderRadius: [0, 4, 4, 0] } }],
}))
const remediationOption = computed<EChartsOption>(() => ({
  tooltip: { trigger: 'axis' },
  xAxis: { type: 'category', data: ['Completed', 'Overdue', 'Open'] },
  yAxis: { type: 'value', minInterval: 1 },
  series: [{
    type: 'bar', barMaxWidth: 40,
    data: [
      { value: trends.value?.remediation_performance.completed ?? 0, itemStyle: { color: '#10b981' } },
      { value: trends.value?.remediation_performance.overdue ?? 0, itemStyle: { color: '#ef4444' } },
      { value: Math.max((trends.value?.remediation_performance.total ?? 0) - (trends.value?.remediation_performance.completed ?? 0) - (trends.value?.remediation_performance.overdue ?? 0), 0), itemStyle: { color: '#38bdf8' } },
    ],
    borderRadius: [4, 4, 0, 0],
  }],
}))
const assessmentOption = computed<EChartsOption>(() => ({
  tooltip: { trigger: 'axis' },
  legend: { textStyle: { color: '#64748b', fontSize: 11 }, right: 0 },
  xAxis: { type: 'category', data: (trends.value?.assessment_history || []).slice().reverse().map((job) => formatDate(job.created_at).slice(0, 6)) },
  yAxis: { type: 'value', minInterval: 1 },
  series: [
    { name: 'Failed checks', type: 'bar', stack: 'total', barMaxWidth: 20, data: (trends.value?.assessment_history || []).slice().reverse().map((job) => job.failed), itemStyle: { color: '#f97316' } },
  ],
}))
const openResolvedOption = computed<EChartsOption>(() => ({
  tooltip: { trigger: 'axis' },
  legend: { textStyle: { color: '#64748b', fontSize: 11 }, right: 0 },
  xAxis: { type: 'category', data: Object.keys(trends.value?.incident_status || {}).map(titleCase) },
  yAxis: { type: 'value', minInterval: 1 },
  series: [
    { name: 'Incidents', type: 'bar', barMaxWidth: 24, data: Object.entries(trends.value?.incident_status || {}).map(([status, count]) => ({ value: count, itemStyle: { color: status === 'closed' ? '#10b981' : '#f97316' } })) },
  ],
}))
</script>

<template>
  <div>
    <PageHeader eyebrow="Overview" title="Security dashboard" subtitle="Live posture across Centrelocus applications, infrastructure and security operations. Every figure is read from platform records.">
      <template #actions>
        <AppButton variant="secondary" icon="refresh" :loading="loading" @click="load">Refresh</AppButton>
        <AppButton icon="plus" @click="$router.push('/vulnerabilities?create=1')">New finding</AppButton>
      </template>
    </PageHeader>

    <div class="panel mb-5 p-4">
      <div class="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-7">
        <label class="block">
          <span class="field-label">Date range</span>
          <select v-model.number="days" class="field" @change="load">
            <option :value="7">Last 7 days</option>
            <option :value="30">Last 30 days</option>
            <option :value="90">Last 90 days</option>
            <option :value="180">Last 180 days</option>
            <option :value="184">Jul – Dec 2026</option>
            <option :value="365">Last 12 months</option>
          </select>
        </label>
        <AppSelect v-model="applied.application" label="Application" :options="applicationOptions" placeholder="All applications" />
        <AppSelect v-model="applied.environment" label="Environment" :options="environmentOptions" placeholder="All environments" />
        <AppSelect v-model="applied.severity" label="Severity" :options="severityOptions" placeholder="All severities" />
        <AppSelect v-model="applied.status" label="Incident status" :options="statusOptions" placeholder="Any status" />
        <AppSelect v-model="applied.assigned_to" label="Assignee" :options="assigneeOptions" placeholder="Anyone" />
        <AppSelect v-model="applied.category" label="Category" :options="categoryOptions" placeholder="Any category" />
      </div>
      <div class="mt-3 flex justify-end gap-2">
        <AppButton variant="ghost" size="sm" @click="resetFilters">Reset filters</AppButton>
        <AppButton size="sm" icon="filter" @click="load">Apply filters</AppButton>
      </div>
    </div>

    <ErrorState v-if="error" :message="error" @retry="load" />

    <template v-else>
      <div class="mb-5 grid gap-4 lg:grid-cols-[1.15fr_2fr]">
        <div class="panel relative overflow-hidden p-5">
          <div class="absolute inset-0 bg-grid-fade opacity-70" aria-hidden="true" />
          <div class="relative flex items-start justify-between">
            <div>
              <p class="text-xs font-medium uppercase tracking-wide text-slate-500">Overall security posture</p>
              <div class="mt-2 flex items-end gap-3">
                <p class="text-4xl font-semibold text-slate-900">{{ stats?.posture.score ?? '—' }}</p>
                <span class="mb-1 rounded-md bg-ink-800 px-2 py-1 text-xs font-semibold text-slate-700">Grade {{ stats?.posture.grade ?? '—' }}</span>
              </div>
              <p class="mt-2 max-w-xs text-xs leading-relaxed text-slate-500">
                Weighted penalty from open findings and active incidents. Not an attestation of compliance.
              </p>
            </div>
            <div class="rounded-full border border-ink-600 bg-ink-900/70 p-2.5 text-brand-700">
              <AppIcon name="shield-check" :size="24" />
            </div>
          </div>
          <div class="relative mt-5 grid grid-cols-3 gap-2 text-center">
            <div class="rounded-lg border border-ink-700 bg-ink-900/60 p-2">
              <p class="text-[10px] uppercase tracking-wide text-slate-500">MTTD</p>
              <p class="mt-0.5 text-sm font-semibold text-slate-800">{{ stats?.mttd_hours != null ? `${stats.mttd_hours}h` : '—' }}</p>
            </div>
            <div class="rounded-lg border border-ink-700 bg-ink-900/60 p-2">
              <p class="text-[10px] uppercase tracking-wide text-slate-500">MTTR</p>
              <p class="mt-0.5 text-sm font-semibold text-slate-800">{{ stats?.mttr_hours != null ? `${stats.mttr_hours}h` : '—' }}</p>
            </div>
            <div class="rounded-lg border border-ink-700 bg-ink-900/60 p-2">
              <p class="text-[10px] uppercase tracking-wide text-slate-500">SLA</p>
              <p class="mt-0.5 text-sm font-semibold text-slate-800">{{ posture?.sla_compliance != null ? `${posture.sla_compliance}%` : '—' }}</p>
            </div>
          </div>
        </div>
        <div class="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-4 stagger">
          <StatCard label="Total findings" :value="formatNumber(stats?.total_findings)" icon="bug" :loading="loading" />
          <StatCard label="Critical" :value="formatNumber(stats?.critical_vulnerabilities)" icon="alert-triangle" tone="text-red-700 bg-red-500/10" :loading="loading" />
          <StatCard label="High severity" :value="formatNumber(stats?.high_vulnerabilities)" icon="alert-circle" tone="text-orange-700 bg-orange-500/10" :loading="loading" />
          <StatCard label="Open incidents" :value="formatNumber(stats?.open_incidents)" icon="alert-triangle" tone="text-yellow-800 bg-yellow-500/10" :loading="loading" />
          <StatCard label="Investigating" :value="formatNumber(stats?.investigating_incidents)" icon="eye" :loading="loading" />
          <StatCard label="Resolved incidents" :value="formatNumber(stats?.resolved_incidents)" icon="check" tone="text-emerald-700 bg-emerald-500/10" :loading="loading" />
          <StatCard label="Overdue tasks" :value="formatNumber(stats?.overdue_remediation_tasks)" icon="clock" tone="text-red-700 bg-red-500/10" :loading="loading" />
          <StatCard label="Checks executed" :value="formatNumber(stats?.checks_executed)" icon="radar" :loading="loading" />
          <StatCard label="Failed checks" :value="formatNumber(stats?.failed_checks)" icon="x" tone="text-orange-700 bg-orange-500/10" :loading="loading" />
          <StatCard label="Active assets" :value="formatNumber(stats?.active_assets)" icon="server" :loading="loading" />
          <StatCard label="Assets at risk" :value="formatNumber(stats?.assets_at_risk)" icon="alert-circle" tone="text-red-700 bg-red-500/10" :loading="loading" />
          <StatCard label="Open findings" :value="formatNumber(stats?.open_findings)" icon="activity" :loading="loading" />
        </div>
      </div>

      <div class="grid gap-4 xl:grid-cols-2">
        <div class="panel p-4">
          <div class="mb-2 flex items-center justify-between">
            <h3 class="section-title">Security activity over time</h3>
            <span class="text-[11px] text-slate-500">Last {{ days }} days</span>
          </div>
          <BaseChart :option="incidentTrendOption" :height="270" />
        </div>
        <div class="panel p-4">
          <div class="mb-2 flex items-center justify-between">
            <h3 class="section-title">Vulnerability distribution by severity</h3>
            <SeverityBadge v-if="stats?.critical_vulnerabilities" severity="critical" />
          </div>
          <BaseChart :option="severityOption" :height="270" />
        </div>
        <div class="panel p-4">
          <h3 class="section-title mb-2">Incidents by status</h3>
          <BaseChart :option="incidentStatusOption" :height="250" />
        </div>
        <div class="panel p-4">
          <h3 class="section-title mb-2">Findings by application</h3>
          <BaseChart :option="applicationOption" :height="250" />
        </div>
        <div class="panel p-4">
          <h3 class="section-title mb-2">Remediation performance</h3>
          <BaseChart :option="remediationOption" :height="240" />
        </div>
        <div class="panel p-4">
          <h3 class="section-title mb-2">Assessment execution history</h3>
          <BaseChart :option="assessmentOption" :height="240" />
        </div>
        <div class="panel p-4">
          <h3 class="section-title mb-2">Open versus resolved incidents</h3>
          <BaseChart :option="openResolvedOption" :height="240" />
        </div>
        <div class="panel p-4">
          <h3 class="section-title mb-2">Most affected applications and assets</h3>
          <BaseChart :option="assetsOption" :height="240" />
        </div>
      </div>

      <div class="mt-4 grid gap-4 lg:grid-cols-2">
        <div class="panel p-4">
          <div class="mb-3 flex items-center justify-between">
            <h3 class="section-title">Newest critical and high findings</h3>
            <RouterLink to="/vulnerabilities?severity=critical&severity=high" class="text-xs text-brand-700 hover:underline">View all</RouterLink>
          </div>
          <div v-if="posture?.applications?.length" class="space-y-2">
            <div v-for="app in posture.applications.slice(0, 6)" :key="app.application" class="flex items-center justify-between rounded-lg border border-ink-700/70 bg-ink-900/50 px-3 py-2">
              <span class="truncate text-xs text-slate-700">{{ app.application }}</span>
              <div class="flex items-center gap-2">
                <SeverityBadge v-if="app.critical" severity="critical" />
                <span class="text-xs text-slate-600">{{ app.open }} open</span>
              </div>
            </div>
          </div>
          <p v-else class="py-6 text-center text-xs text-slate-500">No open findings in this period.</p>
        </div>
        <div class="panel p-4">
          <div class="mb-3 flex items-center justify-between">
            <h3 class="section-title">Recent assessment activity</h3>
            <RouterLink to="/assessments" class="text-xs text-brand-700 hover:underline">View assessments</RouterLink>
          </div>
          <div v-if="trends?.assessment_history?.length" class="space-y-2">
            <RouterLink
              v-for="job in trends.assessment_history.slice(0, 6)"
              :key="job.id"
              :to="`/assessments/jobs/${job.id}`"
              class="flex items-center justify-between rounded-lg border border-ink-700/70 bg-ink-900/50 px-3 py-2 hover:border-ink-500"
            >
              <div class="min-w-0">
                <p class="truncate text-xs text-slate-800">{{ job.name }}</p>
                <p class="text-[10px] text-slate-500">{{ formatDate(job.created_at, true) }}</p>
              </div>
              <StatusBadge :status="job.status" />
            </RouterLink>
          </div>
          <p v-else class="py-6 text-center text-xs text-slate-500">No assessment jobs yet.</p>
        </div>
      </div>
    </template>
  </div>
</template>
