<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppButton from '@/components/common/AppButton.vue'
import AppIcon from '@/components/common/AppIcon.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import ErrorState from '@/components/common/ErrorState.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import SeverityBadge from '@/components/common/SeverityBadge.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import { assessmentsApi } from '@/services/api'
import { apiErrorMessage } from '@/services/http'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import type { AssessmentJob } from '@/types'
import { formatDate, titleCase } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const ui = useUiStore()

const job = ref<AssessmentJob | null>(null)
const loading = ref(true)
const error = ref('')
const busy = ref(false)
let timer: number | undefined
const expanded = ref<string | null>(null)

const summary = computed(() => (job.value?.summary || {}) as Record<string, number>)
const inProgress = computed(() => job.value && ['queued', 'running'].includes(job.value.status))

async function load(silent = false) {
  if (!silent) loading.value = true
  try {
    job.value = (await assessmentsApi.job(String(route.params.id))).data
    error.value = ''
  } catch (err) {
    error.value = apiErrorMessage(err)
  } finally {
    loading.value = false
  }
}

async function approve() {
  busy.value = true
  try {
    await assessmentsApi.approveJob(String(route.params.id))
    ui.success('Job approved and queued.')
    await load()
  } catch (err) {
    ui.error(apiErrorMessage(err))
  } finally {
    busy.value = false
  }
}

async function cancel() {
  busy.value = true
  try {
    await assessmentsApi.cancelJob(String(route.params.id))
    ui.success('Job cancelled.')
    await load()
  } catch (err) {
    ui.error(apiErrorMessage(err))
  } finally {
    busy.value = false
  }
}

onMounted(async () => {
  await load()
  timer = window.setInterval(() => {
    if (inProgress.value) load(true)
  }, 3000)
})
onBeforeUnmount(() => {
  if (timer) window.clearInterval(timer)
})
</script>

<template>
  <div>
    <button class="mb-4 inline-flex items-center gap-1 text-xs text-slate-600 hover:text-slate-800" @click="router.push('/assessments')">
      <AppIcon name="arrow-left" :size="14" /> Assessments
    </button>
    <ErrorState v-if="error" :message="error" @retry="load()" />
    <div v-else-if="loading" class="panel p-6"><div class="skeleton h-52 w-full" /></div>
    <template v-else-if="job">
      <PageHeader :title="`Assessment execution`" :eyebrow="`Job ${job.id.slice(0, 8)}`" :subtitle="`${job.assessment_name || 'Assessment'} · ${job.asset_name || 'Asset'} · triggered ${job.trigger}`">
        <template #actions>
          <AppButton v-if="job.status === 'awaiting_approval' && auth.can('security_checks.approve')" icon="check" :loading="busy" @click="approve">Approve job</AppButton>
          <AppButton v-if="['queued', 'awaiting_approval'].includes(job.status) && auth.can('security_checks.execute')" variant="danger" icon="ban" :loading="busy" @click="cancel">Cancel job</AppButton>
          <AppButton variant="secondary" icon="refresh" :loading="loading" @click="load()">Refresh</AppButton>
        </template>
      </PageHeader>

      <div class="mb-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-6">
        <div class="panel p-4"><p class="text-[11px] uppercase tracking-wide text-slate-500">Status</p><div class="mt-2"><StatusBadge :status="job.status" /></div><p v-if="inProgress" class="mt-1 text-[10px] text-brand-700">Refreshing automatically…</p></div>
        <div class="panel p-4"><p class="text-[11px] uppercase tracking-wide text-slate-500">Checks</p><p class="mt-1 text-xl font-semibold text-slate-900">{{ summary.checks ?? '—' }}</p></div>
        <div class="panel p-4"><p class="text-[11px] uppercase tracking-wide text-slate-500">Passed</p><p class="mt-1 text-xl font-semibold text-emerald-700">{{ summary.passed ?? '—' }}</p></div>
        <div class="panel p-4"><p class="text-[11px] uppercase tracking-wide text-slate-500">Failed</p><p class="mt-1 text-xl font-semibold text-red-700">{{ summary.failed ?? '—' }}</p></div>
        <div class="panel p-4"><p class="text-[11px] uppercase tracking-wide text-slate-500">Skipped / errors</p><p class="mt-1 text-xl font-semibold text-slate-700">{{ (summary.skipped ?? 0) + (summary.error ?? 0) }}</p></div>
        <div class="panel p-4"><p class="text-[11px] uppercase tracking-wide text-slate-500">New findings</p><p class="mt-1 text-xl font-semibold text-orange-700">{{ job.findings_created }}</p></div>
      </div>

      <div v-if="job.error" class="mb-4 rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-700">{{ job.error }}</div>
      <div v-if="job.status === 'awaiting_approval'" class="mb-4 rounded-lg border border-yellow-500/30 bg-yellow-500/10 p-3 text-xs text-yellow-800">
        This job needs approval because the assessment is marked as requiring a second approver. No checks have run yet.
      </div>

      <div class="panel overflow-hidden">
        <div class="flex items-center justify-between border-b border-ink-700 px-4 py-3">
          <h3 class="section-title">Check results</h3>
          <span class="text-[11px] text-slate-500">{{ job.results?.length || 0 }} results · started {{ formatDate(job.started_at, true) }}</span>
        </div>
        <div v-if="job.results?.length" class="divide-y divide-ink-800">
          <div v-for="result in job.results" :key="result.id">
            <button class="flex w-full items-center gap-3 px-4 py-3 text-left hover:bg-ink-800/50" @click="expanded = expanded === result.id ? null : result.id">
              <span :class="['h-2 w-2 rounded-full', result.status === 'passed' ? 'bg-emerald-400' : result.status === 'failed' ? 'bg-red-400' : result.status === 'skipped' ? 'bg-slate-500' : 'bg-yellow-400']" />
              <div class="min-w-0 flex-1">
                <p class="truncate text-sm text-slate-800">{{ result.title || result.check_name }}</p>
                <p class="font-mono text-[10px] text-slate-500">{{ result.check_key }} · {{ titleCase(result.category) }}</p>
              </div>
              <SeverityBadge v-if="result.severity" :severity="result.severity" />
              <StatusBadge :status="result.status" />
              <span class="text-[10px] text-slate-500">{{ result.duration_ms != null ? `${result.duration_ms}ms` : '' }}</span>
              <AppIcon :name="expanded === result.id ? 'chevron-down' : 'chevron-right'" :size="14" class="text-slate-500" />
            </button>
            <div v-if="expanded === result.id" class="border-t border-ink-800 bg-ink-900/50 px-4 py-3">
              <p v-if="result.description" class="whitespace-pre-line text-xs text-slate-700">{{ result.description }}</p>
              <pre class="mt-2 max-h-64 overflow-auto rounded border border-ink-700 bg-ink-950 p-2 text-[10px] text-slate-600">{{ JSON.stringify(result.evidence || {}, null, 2) }}</pre>
              <RouterLink v-if="result.vulnerability_id" :to="`/vulnerabilities/${result.vulnerability_id}`" class="mt-2 inline-block text-xs text-brand-700 hover:underline">Open linked finding</RouterLink>
            </div>
          </div>
        </div>
        <EmptyState v-else :title="inProgress ? 'Checks are running' : 'No results recorded'" :message="inProgress ? 'This view refreshes every few seconds until the job completes.' : 'The job produced no results.'" icon="radar" />
      </div>
    </template>
  </div>
</template>
