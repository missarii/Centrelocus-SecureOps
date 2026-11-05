<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import AppButton from '@/components/common/AppButton.vue'
import DataTable, { type Column } from '@/components/common/DataTable.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import { assessmentsApi } from '@/services/api'
import { apiErrorMessage } from '@/services/http'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import type { Assessment } from '@/types'
import { formatDate, titleCase } from '@/utils/format'

const router = useRouter()
const auth = useAuthStore()
const ui = useUiStore()
const assessments = ref<Assessment[]>([])
const loading = ref(true)
const error = ref('')
const busyId = ref('')
const onlyActive = ref(false)

const rows = computed(() => assessments.value
  .filter((assessment) => assessment.schedule_type !== 'none')
  .filter((assessment) => !onlyActive.value || assessment.is_active)
  .sort((a, b) => (a.next_run_at || '').localeCompare(b.next_run_at || '')))

const columns: Column[] = [
  { key: 'name', label: 'Assessment' },
  { key: 'asset_name', label: 'Target' },
  { key: 'schedule_type', label: 'Frequency' },
  { key: 'next_run_at', label: 'Next run' },
  { key: 'last_run_at', label: 'Last run' },
  { key: 'is_active', label: 'State' },
  { key: 'actions', label: '', align: 'right' },
]

async function load() {
  loading.value = true
  error.value = ''
  try {
    assessments.value = (await assessmentsApi.list({ per_page: 100 })).data
  } catch (err) {
    error.value = apiErrorMessage(err)
  } finally {
    loading.value = false
  }
}

async function toggle(assessment: Assessment) {
  busyId.value = assessment.id
  try {
    await assessmentsApi.update(assessment.id, { is_active: !assessment.is_active })
    ui.success(assessment.is_active ? 'Schedule paused.' : 'Schedule resumed.')
    await load()
  } catch (err) {
    ui.error(apiErrorMessage(err))
  } finally {
    busyId.value = ''
  }
}

onMounted(load)
</script>

<template>
  <div>
    <PageHeader eyebrow="Automation" title="Scheduled scans" subtitle="Recurring assessment schedules handled by the background scheduler. Pause a schedule without deleting its history." />

    <div class="mb-4 flex items-center justify-between">
      <label class="flex items-center gap-2 text-xs text-slate-600"><input v-model="onlyActive" type="checkbox" /> Show active schedules only</label>
      <AppButton variant="secondary" size="sm" icon="refresh" :loading="loading" @click="load">Refresh</AppButton>
    </div>

    <DataTable :columns="columns" :rows="rows" :loading="loading" :error="error"
      empty-title="No scheduled assessments" empty-message="Set a daily, weekly, monthly or cron schedule on an assessment."
      @retry="load">
      <template #cell-name="{ row }">
        <button class="text-left text-sm text-slate-800 hover:text-brand-700" @click="router.push(`/assessments/${row.id}`)">{{ row.name }}</button>
      </template>
      <template #cell-schedule_type="{ row }">
        <span class="text-xs capitalize">{{ titleCase(String(row.schedule_type)) }}</span>
        <p v-if="row.cron_expression" class="font-mono text-[10px] text-slate-500">{{ row.cron_expression }}</p>
      </template>
      <template #cell-next_run_at="{ row }"><span class="text-xs text-slate-600">{{ formatDate(row.next_run_at as string, true) }}</span></template>
      <template #cell-last_run_at="{ row }"><span class="text-xs text-slate-500">{{ formatDate(row.last_run_at as string, true) }}</span></template>
      <template #cell-is_active="{ row }"><StatusBadge :status="row.is_active ? 'approved' : 'cancelled'" /></template>
      <template #cell-actions="{ row }">
        <AppButton v-if="auth.can('security_checks.schedule')" size="sm" variant="secondary" :loading="busyId === row.id" @click="toggle(row as unknown as Assessment)">
          {{ row.is_active ? 'Pause' : 'Resume' }}
        </AppButton>
      </template>
    </DataTable>
  </div>
</template>
