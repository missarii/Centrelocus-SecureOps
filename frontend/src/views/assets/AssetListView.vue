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
import { assetsApi } from '@/services/api'
import { ApiError, apiErrorMessage } from '@/services/http'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import type { Asset, FilterOptions, PaginationMeta } from '@/types'
import { formatDate, titleCase } from '@/utils/format'

const router = useRouter()
const auth = useAuthStore()
const ui = useUiStore()

const rows = ref<Asset[]>([])
const meta = ref<PaginationMeta | null>(null)
const loading = ref(true)
const error = ref('')
const options = ref<FilterOptions>({})
const page = ref(1)
const search = ref('')
const filters = reactive({ asset_type: '', environment: '', criticality: '', security_status: '', application: '' })

const createOpen = ref(false)
const saving = ref(false)
const formError = ref('')
const form = reactive({
  name: '', asset_type: 'web_application', environment: 'production', application: '', criticality: 'medium',
  description: '', base_url: '', repository_url: '', technology_stack: '', cloud_provider: '',
  owner_id: '', business_impact: '', scan_authorized: false,
})
const errors = reactive<Record<string, string>>({})

const columns: Column[] = [
  { key: 'name', label: 'Asset', sortable: true },
  { key: 'asset_type', label: 'Type' },
  { key: 'application', label: 'Application' },
  { key: 'environment', label: 'Environment' },
  { key: 'criticality', label: 'Criticality' },
  { key: 'security_status', label: 'Status' },
  { key: 'open_vulnerabilities', label: 'Open findings', align: 'right' },
  { key: 'owner_name', label: 'Owner' },
  { key: 'last_assessed_at', label: 'Last assessed' },
]

const optionList = (values?: string[]) => (values || []).map((value) => ({ value, label: titleCase(value) }))
const typeOptions = computed(() => optionList(options.value.asset_types))
const environmentOptions = computed(() => optionList(options.value.environments))
const criticalityOptions = computed(() => optionList(options.value.criticalities))
const statusOptions = computed(() => optionList(options.value.security_statuses))
const applicationOptions = computed(() => (options.value.applications || []).map((value) => ({ value, label: value })))
const ownerOptions = computed(() => (options.value.owners || []).map((owner) => ({ value: owner.id, label: owner.name })))

async function load() {
  loading.value = true
  error.value = ''
  try {
    const response = await assetsApi.list({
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
    options.value = (await assetsApi.filterOptions()).data
  } catch {
    // Filters degrade gracefully.
  }
}

function applyFilters() {
  page.value = 1
  load()
}

function resetForm() {
  Object.assign(form, {
    name: '', asset_type: 'web_application', environment: 'production', application: '', criticality: 'medium',
    description: '', base_url: '', repository_url: '', technology_stack: '', cloud_provider: '',
    owner_id: '', business_impact: '', scan_authorized: false,
  })
  Object.keys(errors).forEach((key) => delete errors[key])
  formError.value = ''
}

function openCreate() {
  resetForm()
  createOpen.value = true
}

async function save() {
  formError.value = ''
  errors.name = form.name.trim() ? '' : 'Asset name is required.'
  errors.asset_type = form.asset_type ? '' : 'Select an asset type.'
  if (errors.name || errors.asset_type) return
  saving.value = true
  try {
    const payload = {
      ...form,
      owner_id: form.owner_id || null,
      description: form.description || '',
    }
    const response = await assetsApi.create(payload)
    ui.success('Asset registered.')
    createOpen.value = false
    router.push(`/assets/${response.data.id}`)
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
    <PageHeader eyebrow="Security management" title="Asset inventory" subtitle="Registered applications, APIs, services, data stores and infrastructure with ownership and exposure context.">
      <template #actions>
        <AppButton v-if="auth.can('assets.create')" icon="plus" @click="openCreate">Register asset</AppButton>
      </template>
    </PageHeader>

    <div class="panel mb-4 p-4">
      <div class="grid gap-3 md:grid-cols-3 xl:grid-cols-6">
        <div class="md:col-span-2 xl:col-span-1">
          <label class="field-label" for="asset-search">Search</label>
          <div class="relative">
            <span class="pointer-events-none absolute left-2.5 top-2.5 text-slate-500"><AppIcon name="search" :size="15" /></span>
            <input id="asset-search" v-model="search" class="field pl-8" placeholder="Name, code or application" @keyup.enter="applyFilters" />
          </div>
        </div>
        <AppSelect v-model="filters.asset_type" label="Type" :options="typeOptions" placeholder="All types" />
        <AppSelect v-model="filters.environment" label="Environment" :options="environmentOptions" placeholder="All" />
        <AppSelect v-model="filters.criticality" label="Criticality" :options="criticalityOptions" placeholder="All" />
        <AppSelect v-model="filters.security_status" label="Status" :options="statusOptions" placeholder="All" />
        <AppSelect v-model="filters.application" label="Application" :options="applicationOptions" placeholder="All" />
      </div>
      <div class="mt-3 flex justify-end gap-2">
        <AppButton variant="ghost" size="sm" @click="() => { search = ''; Object.keys(filters).forEach((k) => ((filters as any)[k] = '')); applyFilters() }">Clear</AppButton>
        <AppButton size="sm" icon="filter" @click="applyFilters">Apply</AppButton>
      </div>
    </div>

    <DataTable
      :columns="columns" :rows="rows" :loading="loading" :error="error" clickable
      empty-title="No assets registered" empty-message="Register the first asset to start tracking security exposure."
      @row-click="(row) => router.push(`/assets/${row.id}`)" @retry="load"
    >
      <template #cell-name="{ row }">
        <div>
          <p class="text-sm font-medium text-slate-900">{{ row.name }}</p>
          <p class="font-mono text-[10px] text-slate-500">{{ row.asset_code }}</p>
        </div>
      </template>
      <template #cell-asset_type="{ row }"><span class="text-xs text-slate-600">{{ titleCase(String(row.asset_type)) }}</span></template>
      <template #cell-environment="{ row }"><span class="text-xs capitalize">{{ row.environment }}</span></template>
      <template #cell-criticality="{ row }"><SeverityBadge :severity="String(row.criticality)" /></template>
      <template #cell-security_status="{ row }"><StatusBadge :status="String(row.security_status)" /></template>
      <template #cell-open_vulnerabilities="{ row }">
        <span :class="['text-xs font-medium', (row.open_vulnerabilities as any)?.critical ? 'text-red-700' : 'text-slate-700']">
          {{ (row.open_vulnerabilities as any)?.open ?? 0 }}
        </span>
      </template>
      <template #cell-last_assessed_at="{ row }">
        <span class="text-xs text-slate-500">{{ formatDate(row.last_assessed_at as string, true) }}</span>
      </template>
      <template #footer>
        <AppPagination v-if="meta" :page="meta.page" :pages="meta.pages" :total="meta.total" :per-page="meta.per_page" @update:page="(p) => { page = p; load() }" />
      </template>
    </DataTable>

    <AppModal :open="createOpen" title="Register asset" description="Only assets marked as scan authorized can be targeted by automated assessments." size="lg" @close="createOpen = false">
      <form class="space-y-4" @submit.prevent="save">
        <div v-if="formError" class="rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-700">{{ formError }}</div>
        <div class="grid gap-3 sm:grid-cols-2">
          <AppInput v-model="form.name" label="Asset name" :error="errors.name" required />
          <AppSelect v-model="form.asset_type" label="Asset type" :options="typeOptions" :include-placeholder="false" :error="errors.asset_type" required />
          <AppInput v-model="form.application" label="Application or project" placeholder="Atlas" />
          <AppSelect v-model="form.environment" label="Environment" :options="environmentOptions" :include-placeholder="false" />
          <AppSelect v-model="form.criticality" label="Criticality" :options="criticalityOptions" :include-placeholder="false" />
          <AppSelect v-model="form.owner_id" label="Owner" :options="ownerOptions" placeholder="Unassigned" />
          <AppInput v-model="form.base_url" label="Base URL" placeholder="https://service.centrelocus.test" />
          <AppInput v-model="form.repository_url" label="Repository URL" placeholder="https://github.com/…" />
          <AppInput v-model="form.technology_stack" label="Technology stack" placeholder="Flask, PostgreSQL" />
          <AppInput v-model="form.cloud_provider" label="Cloud provider" placeholder="AWS" />
        </div>
        <AppInput v-model="form.business_impact" label="Business impact" placeholder="Revenue-critical customer platform" />
        <AppTextarea v-model="form.description" label="Description" :rows="3" />
        <label class="flex items-start gap-2 rounded-lg border border-ink-600 bg-ink-900/60 p-3 text-xs text-slate-700">
          <input v-model="form.scan_authorized" type="checkbox" class="mt-0.5 rounded border-ink-500 bg-ink-800" />
          <span>Scan authorization granted: this asset is owned by Centrelocus and approved for non-destructive security checks.</span>
        </label>
        <div class="flex justify-end gap-2">
          <AppButton variant="secondary" @click="createOpen = false">Cancel</AppButton>
          <AppButton type="submit" :loading="saving">Register asset</AppButton>
        </div>
      </form>
    </AppModal>
  </div>
</template>
