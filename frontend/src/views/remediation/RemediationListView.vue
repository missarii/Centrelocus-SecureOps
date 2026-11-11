<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import AppButton from '@/components/common/AppButton.vue'
import AppIcon from '@/components/common/AppIcon.vue'
import AppPagination from '@/components/common/AppPagination.vue'
import AppSelect from '@/components/common/AppSelect.vue'
import DataTable, { type Column } from '@/components/common/DataTable.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import SeverityBadge from '@/components/common/SeverityBadge.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import { remediationApi } from '@/services/api'
import { apiErrorMessage } from '@/services/http'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import type { FilterOptions, PaginationMeta, RemediationTask } from '@/types'
import { formatDate, titleCase } from '@/utils/format'

const router = useRouter()
const auth = useAuthStore()
const ui = useUiStore()

const rows = ref<RemediationTask[]>([])
const meta = ref<PaginationMeta | null>(null)
const options = ref<FilterOptions & { statuses?: string[] }>({})
const loading = ref(true)
const error = ref('')
const page = ref(1)
const search = ref('')
const filters = reactive({ status: '', priority: '', assigned_to: '', overdue: false, mine: false })
const statistics = ref<Record<string, number> | null>(null)
const escalating = ref(false)

const columns: Column[] = [
  { key: 'title', label: 'Task' },
  { key: 'vulnerability_reference', label: 'Finding' },
  { key: 'priority', label: 'Priority' },
  { key: 'status', label: 'Status' },
  { key: 'assignee_name', label: 'Assignee' },
  { key: 'due_date', label: 'Due' },
  { key: 'updated_at', label: 'Updated' },
]

const optionList = (values?: string[]) => (values || []).map((value) => ({ value, label: titleCase(value) }))
const statusOptions = computed(() => optionList(options.value.statuses))
const priorityOptions = optionList(['critical', 'high', 'medium', 'low'])
const assigneeOptions = computed(() => (options.value.assignees || []).map((user) => ({ value: user.id, label: user.name })))

async function load() {
  loading.value = true
  error.value = ''
  try {
    const response = await remediationApi.list({
      page: page.value, per_page: 20, search: search.value || undefined,
      status: filters.status || undefined, priority: filters.priority || undefined,
      assigned_to: filters.assigned_to || undefined, overdue: filters.overdue ? 'true' : undefined,
      mine: filters.mine ? 'true' : undefined,
    })
    rows.value = response.data
    meta.value = response.meta
    statistics.value = (response.meta?.statistics as Record<string, number>) || null
  } catch (err) {
    error.value = apiErrorMessage(err)
  } finally {
    loading.value = false
  }
}

async function escalate() {
  escalating.value = true
  try {
    const response = await remediationApi.escalateOverdue()
    ui.success(`${response.data.escalated} overdue task(s) escalated.`)
    await load()
  } catch (err) {
    ui.error(apiErrorMessage(err))
  } finally {
    escalating.value = false
  }
}

function applyFilters() {
  page.value = 1
  load()
}

onMounted(async () => {
  try { options.value = (await remediationApi.filterOptions()).data } catch { /* optional */ }
  await load()
})
</script>

<template>
  <div>
    <PageHeader eyebrow="Security management" title="Remediation tasks" subtitle="Engineering work connected to findings, with ownership, due dates, evidence and security verification.">
      <template #actions>
        <AppButton v-if="auth.can('remediation.verify')" variant="secondary" icon="alert-triangle" :loading="escalating" @click="escalate">Escalate overdue</AppButton>
      </template>
    </PageHeader>

    <div class="mb-4 grid grid-cols-3 gap-3">
      <div class="panel px-3 py-2.5"><p class="text-[10px] uppercase tracking-wide text-slate-500">Open</p><p class="text-lg font-semibold text-slate-900">{{ statistics?.open ?? '—' }}</p></div>
      <div class="panel px-3 py-2.5"><p class="text-[10px] uppercase tracking-wide text-slate-500">Awaiting verification</p><p class="text-lg font-semibold text-sky-700">{{ statistics?.pending_verification ?? '—' }}</p></div>
      <div class="panel px-3 py-2.5"><p class="text-[10px] uppercase tracking-wide text-slate-500">Overdue</p><p class="text-lg font-semibold text-red-700">{{ statistics?.overdue ?? '—' }}</p></div>
    </div>

    <div class="panel mb-4 p-4">
      <div class="grid gap-3 md:grid-cols-3 xl:grid-cols-5">
        <div>
          <label class="field-label" for="task-search">Search</label>
          <div class="relative">
            <span class="pointer-events-none absolute left-2.5 top-2.5 text-slate-500"><AppIcon name="search" :size="15" /></span>
            <input id="task-search" v-model="search" class="field pl-8" placeholder="Task or reference" @keyup.enter="applyFilters" />
          </div>
        </div>
        <AppSelect v-model="filters.status" label="Status" :options="statusOptions" placeholder="Any status" />
        <AppSelect v-model="filters.priority" label="Priority" :options="priorityOptions" placeholder="Any priority" />
        <AppSelect v-model="filters.assigned_to" label="Assignee" :options="assigneeOptions" placeholder="Anyone" />
        <div class="flex items-end gap-3 pb-1.5 text-xs text-slate-600">
          <label class="flex items-center gap-1.5"><input v-model="filters.overdue" type="checkbox" @change="applyFilters" /> Overdue</label>
          <label class="flex items-center gap-1.5"><input v-model="filters.mine" type="checkbox" @change="applyFilters" /> Mine</label>
        </div>
      </div>
      <div class="mt-3 flex justify-end"><AppButton size="sm" icon="filter" @click="applyFilters">Apply filters</AppButton></div>
    </div>

    <DataTable :columns="columns" :rows="rows" :loading="loading" :error="error" clickable
      empty-title="No remediation tasks" empty-message="Assign a vulnerability to an engineer to create a task."
      @row-click="(row) => router.push(`/remediation/${row.id}`)" @retry="load">
      <template #cell-title="{ row }">
        <p class="max-w-[320px] truncate text-sm text-slate-900">{{ row.title }}</p>
        <p class="font-mono text-[10px] text-slate-500">{{ row.reference }}</p>
      </template>
      <template #cell-vulnerability_reference="{ row }">
        <span class="font-mono text-[11px] text-slate-600">{{ row.vulnerability_reference || '—' }}</span>
      </template>
      <template #cell-priority="{ row }"><SeverityBadge :severity="String(row.priority)" /></template>
      <template #cell-status="{ row }"><StatusBadge :status="String(row.status)" /></template>
      <template #cell-due_date="{ row }"><span :class="['text-xs', row.is_overdue ? 'text-red-700' : 'text-slate-500']">{{ formatDate(row.due_date as string) }}</span></template>
      <template #cell-updated_at="{ row }"><span class="text-xs text-slate-500">{{ formatDate(row.updated_at as string) }}</span></template>
      <template #footer>
        <AppPagination v-if="meta" :page="meta.page" :pages="meta.pages" :total="meta.total" :per-page="meta.per_page" @update:page="(p) => { page = p; load() }" />
      </template>
    </DataTable>
  </div>
</template>
