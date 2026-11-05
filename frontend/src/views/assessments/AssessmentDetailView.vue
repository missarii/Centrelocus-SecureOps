<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppButton from '@/components/common/AppButton.vue'
import AppIcon from '@/components/common/AppIcon.vue'
import AppInput from '@/components/common/AppInput.vue'
import AppModal from '@/components/common/AppModal.vue'
import AppSelect from '@/components/common/AppSelect.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import ErrorState from '@/components/common/ErrorState.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import { assessmentsApi } from '@/services/api'
import { apiErrorMessage } from '@/services/http'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import type { Assessment, AssessmentJob } from '@/types'
import { formatDate, titleCase } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const ui = useUiStore()

const assessment = ref<Assessment | null>(null)
const jobs = ref<AssessmentJob[]>([])
const loading = ref(true)
const error = ref('')
const busy = ref(false)
const scheduleOpen = ref(false)
const scheduleForm = reactive({ schedule_type: 'none', cron_expression: '' })
const scheduleOptions = ['none', 'once', 'daily', 'weekly', 'monthly', 'cron'].map((value) => ({ value, label: titleCase(value) }))

const categoriesLabel = computed(() => Object.fromEntries([
  ['web_security', 'Web security'], ['api_security', 'API security'], ['dependency_security', 'Dependencies'],
  ['container_security', 'Containers'], ['infrastructure', 'Infrastructure'], ['ssl_tls', 'SSL/TLS'],
  ['configuration', 'Configuration'], ['code_security', 'Code'], ['database_security', 'Database'],
]))

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [assessmentResponse, jobsResponse] = await Promise.all([
      assessmentsApi.get(String(route.params.id)),
      assessmentsApi.jobs({ assessment_id: String(route.params.id), per_page: 20 }),
    ])
    assessment.value = assessmentResponse.data
    jobs.value = jobsResponse.data
    scheduleForm.schedule_type = assessment.value.schedule_type
    scheduleForm.cron_expression = assessment.value.cron_expression || ''
  } catch (err) {
    error.value = apiErrorMessage(err)
  } finally {
    loading.value = false
  }
}

async function execute() {
  busy.value = true
  try {
    const response = await assessmentsApi.execute(String(route.params.id))
    ui.success('Assessment queued.')
    router.push(`/assessments/jobs/${response.data.id}`)
  } catch (err) {
    ui.error(apiErrorMessage(err))
  } finally {
    busy.value = false
  }
}

async function saveSchedule() {
  busy.value = true
  try {
    await assessmentsApi.schedule(String(route.params.id), {
      schedule_type: scheduleForm.schedule_type,
      cron_expression: scheduleForm.schedule_type === 'cron' ? scheduleForm.cron_expression : null,
    })
    ui.success('Schedule updated.')
    scheduleOpen.value = false
    await load()
  } catch (err) {
    ui.error(apiErrorMessage(err))
  } finally {
    busy.value = false
  }
}

async function toggleActive() {
  if (!assessment.value) return
  busy.value = true
  try {
    await assessmentsApi.update(assessment.value.id, { is_active: !assessment.value.is_active })
    ui.success(assessment.value.is_active ? 'Assessment paused.' : 'Assessment resumed.')
    await load()
  } catch (err) {
    ui.error(apiErrorMessage(err))
  } finally {
    busy.value = false
  }
}

onMounted(load)
</script>

<template>
  <div>
    <button class="mb-4 inline-flex items-center gap-1 text-xs text-slate-600 hover:text-slate-800" @click="router.push('/assessments')">
      <AppIcon name="arrow-left" :size="14" /> Assessments
    </button>
    <ErrorState v-if="error" :message="error" @retry="load" />
    <div v-else-if="loading" class="panel p-6"><div class="skeleton h-52 w-full" /></div>
    <template v-else-if="assessment">
      <PageHeader :title="assessment.name" :subtitle="`${assessment.asset_name || 'Asset'} · ${assessment.categories.length} check categories · ${assessment.safe_mode ? 'safe mode' : 'extended mode'}`" eyebrow="Assessment">
        <template #actions>
          <AppButton v-if="auth.can('security_checks.schedule')" variant="secondary" icon="calendar" @click="scheduleOpen = true">Schedule</AppButton>
          <AppButton v-if="auth.can('security_checks.create')" variant="secondary" icon="edit" @click="router.push(`/assessments/${assessment.id}/edit`)">Edit</AppButton>
          <AppButton v-if="auth.can('security_checks.execute')" icon="play" :loading="busy" :disabled="!assessment.is_active" @click="execute">Run now</AppButton>
        </template>
      </PageHeader>

      <div class="mb-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <div class="panel p-4"><p class="text-[11px] uppercase tracking-wide text-slate-500">State</p><div class="mt-2"><StatusBadge :status="assessment.is_active ? 'approved' : 'cancelled'" /> <span class="ml-1 text-[10px] text-slate-500">{{ assessment.is_active ? 'active' : 'paused' }}</span></div></div>
        <div class="panel p-4"><p class="text-[11px] uppercase tracking-wide text-slate-500">Schedule</p><p class="mt-1 text-sm capitalize text-slate-800">{{ assessment.schedule_type }}</p><p v-if="assessment.cron_expression" class="font-mono text-[10px] text-slate-500">{{ assessment.cron_expression }}</p></div>
        <div class="panel p-4"><p class="text-[11px] uppercase tracking-wide text-slate-500">Next run</p><p class="mt-1 text-sm text-slate-800">{{ formatDate(assessment.next_run_at, true) }}</p></div>
        <div class="panel p-4"><p class="text-[11px] uppercase tracking-wide text-slate-500">Approval</p><p class="mt-1 text-sm text-slate-800">{{ assessment.requires_approval ? (assessment.approved_at ? 'Approved' : 'Required') : 'Not required' }}</p><p class="text-[10px] text-slate-500">{{ assessment.approved_by_name || '' }}</p></div>
      </div>

      <div class="grid gap-4 lg:grid-cols-3">
        <div class="panel p-5">
          <h3 class="section-title mb-3">Assessment configuration</h3>
          <dl class="space-y-3 text-xs">
            <div><dt class="text-slate-500">Target asset</dt><dd class="mt-0.5 text-sm text-slate-800">{{ assessment.asset_name }}</dd></div>
            <div><dt class="text-slate-500">Profile</dt><dd class="mt-0.5 text-sm text-slate-800">{{ assessment.profile_name || 'Custom' }}</dd></div>
            <div><dt class="text-slate-500">Check categories</dt><dd class="mt-1 flex flex-wrap gap-1"><span v-for="category in assessment.categories" :key="category" class="rounded bg-ink-800 px-1.5 py-0.5 text-[10px] text-slate-700">{{ categoriesLabel[category] || titleCase(category) }}</span></dd></div>
            <div><dt class="text-slate-500">Last run</dt><dd class="mt-0.5 text-sm text-slate-800">{{ formatDate(assessment.last_run_at, true) }}</dd></div>
          </dl>
          <AppButton class="mt-4" size="sm" variant="secondary" :loading="busy" @click="toggleActive">{{ assessment.is_active ? 'Pause schedule' : 'Resume schedule' }}</AppButton>
        </div>
        <div class="panel p-5 lg:col-span-2">
          <h3 class="section-title mb-3">Execution history</h3>
          <div v-if="jobs.length" class="overflow-x-auto">
            <table class="min-w-full divide-y divide-ink-700 text-xs">
              <thead><tr><th class="table-head">Job</th><th class="table-head">Trigger</th><th class="table-head">Status</th><th class="table-head">Checks</th><th class="table-head">Failed</th><th class="table-head">New findings</th><th class="table-head">Created</th></tr></thead>
              <tbody class="divide-y divide-ink-800">
                <tr v-for="job in jobs" :key="job.id" class="cursor-pointer hover:bg-ink-800/60" @click="router.push(`/assessments/jobs/${job.id}`)">
                  <td class="table-cell font-mono text-[10px]">{{ job.id.slice(0, 8) }}</td>
                  <td class="table-cell capitalize">{{ job.trigger }}</td>
                  <td class="table-cell"><StatusBadge :status="job.status" /></td>
                  <td class="table-cell">{{ job.summary?.checks ?? '—' }}</td>
                  <td class="table-cell">{{ job.summary?.failed ?? '—' }}</td>
                  <td class="table-cell">{{ job.findings_created }}</td>
                  <td class="table-cell text-slate-500">{{ formatDate(job.created_at, true) }}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <EmptyState v-else title="No runs yet" message="Run the assessment to create the first job." icon="radar" />
        </div>
      </div>

      <AppModal :open="scheduleOpen" title="Change schedule" @close="scheduleOpen = false">
        <form class="space-y-3" @submit.prevent="saveSchedule">
          <AppSelect v-model="scheduleForm.schedule_type" label="Frequency" :options="scheduleOptions" :include-placeholder="false" />
          <AppInput v-if="scheduleForm.schedule_type === 'cron'" v-model="scheduleForm.cron_expression" label="Cron expression (UTC)" placeholder="0 2 * * 1" />
          <div class="flex justify-end gap-2"><AppButton variant="secondary" @click="scheduleOpen = false">Cancel</AppButton><AppButton type="submit" :loading="busy">Save schedule</AppButton></div>
        </form>
      </AppModal>
    </template>
  </div>
</template>
