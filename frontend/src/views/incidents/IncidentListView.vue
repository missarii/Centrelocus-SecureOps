<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import AppButton from '@/components/common/AppButton.vue'
import AppIcon from '@/components/common/AppIcon.vue'
import AppInput from '@/components/common/AppInput.vue'
import AppModal from '@/components/common/AppModal.vue'
import AppPagination from '@/components/common/AppPagination.vue'
import AppSelect from '@/components/common/AppSelect.vue'
import AppTextarea from '@/components/common/AppTextarea.vue'
import DataTable, { type Column } from '@/components/common/DataTable.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import SeverityBadge from '@/components/common/SeverityBadge.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import { incidentsApi } from '@/services/api'
import { ApiError, apiErrorMessage } from '@/services/http'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import type { FilterOptions, Incident, PaginationMeta } from '@/types'
import { formatDate, titleCase } from '@/utils/format'

const router = useRouter()
const auth = useAuthStore()
const ui = useUiStore()

const rows = ref<Incident[]>([])
const meta = ref<PaginationMeta | null>(null)
const loading = ref(true)
const error = ref('')
const options = ref<FilterOptions>({})
const page = ref(1)
const search = ref('')
const filters = reactive({ severity: '', status: '', category: '', priority: '', assigned_analyst: '' })
const createOpen = ref(false)
const saving = ref(false)
const formError = ref('')
const errors = reactive<Record<string, string>>({})
const form = reactive({
  title: '', description: '', category: 'suspicious_login', severity: 'high', priority: 'p3',
  affected_asset_id: '', detection_source: 'manual',
})

const columns: Column[] = [
  { key: 'title', label: 'Incident', sortable: true },
  { key: 'severity', label: 'Severity' },
  { key: 'priority', label: 'Priority' },
  { key: 'status', label: 'Status' },
  { key: 'affected_asset_name', label: 'Asset' },
  { key: 'analyst_name', label: 'Analyst' },
  { key: 'sla_due_at', label: 'SLA due' },
  { key: 'created_at', label: 'Created' },
]

const optionList = (values?: string[]) => (values || []).map((value) => ({ value, label: titleCase(value) }))
const severityOptions = optionList(['critical', 'high', 'medium', 'low', 'informational'])
const statusOptions = computed(() => optionList(options.value.statuses))
const categoryOptions = computed(() => optionList(options.value.categories))
const priorityOptions = computed(() => optionList(options.value.priorities))
const assetOptions = computed(() => (options.value.assets || []).map((asset) => ({ value: asset.id, label: asset.name })))
const analystOptions = computed(() => (options.value.analysts || []).map((user) => ({ value: user.id, label: user.name })))

async function load() {
  loading.value = true
  error.value = ''
  try {
    const response = await incidentsApi.list({
      page: page.value, per_page: 20, search: search.value || undefined,
      ...Object.fromEntries(Object.entries(filters).filter(([, value]) => value)),
    })
    rows.value = response.data
    meta.value = response.meta
  } catch (err) {
    error.value = apiErrorMessage(err)
  } finally {
    loading.value = false
  }
}

async function loadOptions() {
  try {
    options.value = (await incidentsApi.filterOptions()).data
  } catch {
    // Defaults remain.
  }
}

function applyFilters() {
  page.value = 1
  load()
}

function openCreate() {
  Object.assign(form, { title: '', description: '', category: 'suspicious_login', severity: 'high', priority: 'p3', affected_asset_id: '', detection_source: 'manual' })
  Object.keys(errors).forEach((key) => delete errors[key])
  formError.value = ''
  createOpen.value = true
}

async function save() {
  formError.value = ''
  errors.title = form.title.trim().length >= 3 ? '' : 'Give a title of at least 3 characters.'
  if (errors.title) return
  saving.value = true
  try {
    const response = await incidentsApi.create({ ...form, affected_asset_id: form.affected_asset_id || null })
    ui.success('Incident registered.')
    createOpen.value = false
    router.push(`/incidents/${response.data.id}`)
  } catch (err) {
    if (err instanceof ApiError && Object.keys(err.errors).length) {
      Object.entries(err.errors).forEach(([field, messages]) => (errors[field] = messages[0]))
      formError.value = err.message
    } else {
      formError.value = apiErrorMessage(err)
    }
  } finally {
    saving.value = false
  }
}

onMounted(() => {
  loadOptions()
  load()
})
</script>

<template>
  <div>
    <PageHeader eyebrow="Security management" title="Security incidents" subtitle="Register, investigate, contain and close incidents with a complete timeline and response checklist.">
      <template #actions>
        <AppButton v-if="auth.can('incidents.create')" icon="plus" @click="openCreate">Register incident</AppButton>
      </template>
    </PageHeader>

    <div class="panel mb-4 p-4">
      <div class="grid gap-3 md:grid-cols-3 xl:grid-cols-6">
        <div>
          <label class="field-label" for="incident-search">Search</label>
          <div class="relative">
            <span class="pointer-events-none absolute left-2.5 top-2.5 text-slate-500"><AppIcon name="search" :size="15" /></span>
            <input id="incident-search" v-model="search" class="field pl-8" placeholder="Title or reference" @keyup.enter="applyFilters" />
          </div>
        </div>
        <AppSelect v-model="filters.severity" label="Severity" :options="severityOptions" placeholder="All" />
        <AppSelect v-model="filters.status" label="Status" :options="statusOptions" placeholder="Any status" />
        <AppSelect v-model="filters.category" label="Category" :options="categoryOptions" placeholder="Any category" />
        <AppSelect v-model="filters.priority" label="Priority" :options="priorityOptions" placeholder="Any" />
        <AppSelect v-model="filters.assigned_analyst" label="Analyst" :options="analystOptions" placeholder="Anyone" />
      </div>
      <div class="mt-3 flex justify-end gap-2">
        <AppButton variant="ghost" size="sm" @click="() => { search=''; Object.assign(filters, { severity:'', status:'', category:'', priority:'', assigned_analyst:'' }); applyFilters() }">Clear</AppButton>
        <AppButton size="sm" icon="filter" @click="applyFilters">Apply</AppButton>
      </div>
    </div>

    <DataTable :columns="columns" :rows="rows" :loading="loading" :error="error" clickable
      empty-title="No incidents match these filters" empty-message="Adjust the filters or register a new incident."
      @row-click="(row) => router.push(`/incidents/${row.id}`)" @retry="load">
      <template #cell-title="{ row }">
        <div class="max-w-[320px]">
          <p class="truncate text-sm font-medium text-slate-900">{{ row.title }}</p>
          <p class="font-mono text-[10px] text-slate-500">{{ row.reference }} · {{ titleCase(String(row.category)) }}</p>
        </div>
      </template>
      <template #cell-severity="{ row }"><SeverityBadge :severity="String(row.severity)" /></template>
      <template #cell-priority="{ row }"><span class="font-mono text-xs uppercase text-slate-700">{{ row.priority }}</span></template>
      <template #cell-status="{ row }"><StatusBadge :status="String(row.status)" /></template>
      <template #cell-sla_due_at="{ row }"><span :class="['text-xs', row.is_overdue ? 'font-medium text-red-700' : 'text-slate-500']">{{ formatDate(row.sla_due_at as string, true) }}</span></template>
      <template #cell-created_at="{ row }"><span class="text-xs text-slate-500">{{ formatDate(row.created_at as string) }}</span></template>
      <template #footer>
        <AppPagination v-if="meta" :page="meta.page" :pages="meta.pages" :total="meta.total" :per-page="meta.per_page" @update:page="(p) => { page = p; load() }" />
      </template>
    </DataTable>

    <AppModal :open="createOpen" title="Register incident" description="The lifecycle starts in 'registered'. Every status change is written to the audit trail." size="lg" @close="createOpen = false">
      <form class="space-y-4" @submit.prevent="save">
        <div v-if="formError" class="rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-700">{{ formError }}</div>
        <AppInput v-model="form.title" label="Incident title" :error="errors.title" required />
        <div class="grid gap-3 sm:grid-cols-2">
          <AppSelect v-model="form.category" label="Category" :options="categoryOptions" :include-placeholder="false" />
          <AppSelect v-model="form.severity" label="Severity" :options="severityOptions" :include-placeholder="false" />
          <AppSelect v-model="form.priority" label="Priority" :options="priorityOptions" :include-placeholder="false" />
          <AppSelect v-model="form.affected_asset_id" label="Affected asset" :options="assetOptions" placeholder="Unknown" />
          <AppSelect v-model="form.detection_source" label="Detection source" :include-placeholder="false" :options="[{ value: 'manual', label: 'Manual report' }, { value: 'siem', label: 'SIEM' }, { value: 'edr', label: 'EDR' }, { value: 'cloud_guardrail', label: 'Cloud guardrail' }, { value: 'employee_report', label: 'Employee report' }, { value: 'third_party', label: 'Third party' }]" />
        </div>
        <AppTextarea v-model="form.description" label="Description" :rows="4" placeholder="What was observed, when, and what is the potential impact?" />
        <div class="flex justify-end gap-2">
          <AppButton variant="secondary" @click="createOpen = false">Cancel</AppButton>
          <AppButton type="submit" :loading="saving">Register incident</AppButton>
        </div>
      </form>
    </AppModal>
  </div>
</template>
