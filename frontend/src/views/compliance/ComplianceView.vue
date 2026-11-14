<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import AppButton from '@/components/common/AppButton.vue'
import AppIcon from '@/components/common/AppIcon.vue'
import AppInput from '@/components/common/AppInput.vue'
import AppModal from '@/components/common/AppModal.vue'
import AppPagination from '@/components/common/AppPagination.vue'
import AppSelect from '@/components/common/AppSelect.vue'
import AppTextarea from '@/components/common/AppTextarea.vue'
import DataTable, { type Column } from '@/components/common/DataTable.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import ErrorState from '@/components/common/ErrorState.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import { complianceApi } from '@/services/api'
import { apiErrorMessage } from '@/services/http'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import type { ComplianceControl, PaginationMeta } from '@/types'
import { formatBytes, formatDate, titleCase } from '@/utils/format'

const auth = useAuthStore()
const ui = useUiStore()

const summary = ref<Awaited<ReturnType<typeof complianceApi.summary>>['data'] | null>(null)
const controls = ref<ComplianceControl[]>([])
const meta = ref<PaginationMeta | null>(null)
const loading = ref(true)
const error = ref('')
const page = ref(1)
const search = ref('')
const filters = reactive({ framework_id: '', status: '' })

const detailOpen = ref(false)
const detail = ref<ComplianceControl | null>(null)
const detailLoading = ref(false)
const busy = ref(false)
const statusForm = reactive({ status: '', notes: '' })
const evidenceForm = reactive({ title: '', description: '' })
const evidenceFile = ref<File | null>(null)

const statuses = [
  { value: 'not_started', label: 'Not started' }, { value: 'implemented', label: 'Implemented' },
  { value: 'partially_implemented', label: 'Partially implemented' }, { value: 'needs_review', label: 'Needs review' },
  { value: 'not_applicable', label: 'Not applicable' },
]
const frameworkOptions = computed(() => (summary.value?.frameworks || []).map((framework) => ({ value: framework.id, label: `${framework.name} ${framework.version}` })))
const columns: Column[] = [
  { key: 'control_ref', label: 'Control' },
  { key: 'title', label: 'Requirement' },
  { key: 'framework_name', label: 'Framework' },
  { key: 'owner_name', label: 'Owner' },
  { key: 'implementation_status', label: 'Status' },
  { key: 'evidence_count', label: 'Evidence', align: 'right' },
  { key: 'last_reviewed_at', label: 'Last reviewed' },
]

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [summaryResponse, controlsResponse] = await Promise.all([
      complianceApi.summary(),
      complianceApi.controls({
        page: page.value, per_page: 20, search: search.value || undefined,
        framework_id: filters.framework_id || undefined, status: filters.status || undefined,
      }),
    ])
    summary.value = summaryResponse.data
    controls.value = controlsResponse.data
    meta.value = controlsResponse.meta
  } catch (err) {
    error.value = apiErrorMessage(err)
  } finally {
    loading.value = false
  }
}

async function openControl(control: ComplianceControl) {
  detailOpen.value = true
  detailLoading.value = true
  evidenceForm.title = ''
  evidenceForm.description = ''
  evidenceFile.value = null
  try {
    detail.value = (await complianceApi.control(control.id)).data
    statusForm.status = detail.value.implementation_status
    statusForm.notes = ''
  } catch (err) {
    ui.error(apiErrorMessage(err))
    detailOpen.value = false
  } finally {
    detailLoading.value = false
  }
}

async function saveStatus() {
  if (!detail.value) return
  busy.value = true
  try {
    await complianceApi.updateControl(detail.value.id, { implementation_status: statusForm.status, notes: statusForm.notes })
    ui.success('Control status updated and review history recorded.')
    detail.value = (await complianceApi.control(detail.value.id)).data
    await load()
  } catch (err) {
    ui.error(apiErrorMessage(err))
  } finally {
    busy.value = false
  }
}

async function uploadEvidence() {
  if (!detail.value) return
  if (!evidenceForm.title.trim()) {
    ui.error('Give the evidence a title.')
    return
  }
  const form = new FormData()
  form.append('title', evidenceForm.title)
  form.append('description', evidenceForm.description)
  if (evidenceFile.value) form.append('file', evidenceFile.value)
  busy.value = true
  try {
    await complianceApi.addEvidence(detail.value.id, form)
    ui.success('Evidence added for review.')
    evidenceForm.title = ''
    evidenceForm.description = ''
    evidenceFile.value = null
    detail.value = (await complianceApi.control(detail.value.id)).data
    await load()
  } catch (err) {
    ui.error(apiErrorMessage(err))
  } finally {
    busy.value = false
  }
}

async function reviewEvidence(id: string, decision: 'approved' | 'rejected') {
  if (!detail.value) return
  busy.value = true
  try {
    await complianceApi.reviewEvidence(id, decision, decision === 'approved' ? 'Reviewed and accepted.' : 'Not sufficient evidence.')
    ui.success(`Evidence ${decision}.`)
    detail.value = (await complianceApi.control(detail.value.id)).data
  } catch (err) {
    ui.error(apiErrorMessage(err))
  } finally {
    busy.value = false
  }
}

async function downloadEvidence(id: string, name: string | null) {
  try {
    await complianceApi.downloadEvidence(id, name || 'evidence')
  } catch (err) {
    ui.error(apiErrorMessage(err))
  }
}

function onFile(event: Event) {
  evidenceFile.value = (event.target as HTMLInputElement).files?.[0] || null
}

function applyFilters() {
  page.value = 1
  load()
}

onMounted(load)
</script>

<template>
  <div>
    <PageHeader eyebrow="Governance" title="Compliance controls" subtitle="Track control status and reviewed evidence for ISO/IEC 27001, SOC 2, OWASP ASVS and GDPR-aligned controls.">
      <template #actions>
        <AppButton variant="secondary" icon="file-text" @click="$router.push('/compliance/evidence')">Evidence register</AppButton>
      </template>
    </PageHeader>

    <div class="mb-4 rounded-lg border border-yellow-500/30 bg-yellow-500/10 p-3 text-xs text-yellow-800">
      <span class="font-semibold">Tracking only.</span> {{ summary?.disclaimer }}
    </div>

    <div v-if="summary" class="mb-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
      <div v-for="framework in summary.frameworks" :key="framework.id" class="panel p-4">
        <div class="flex items-start justify-between gap-2">
          <div>
            <p class="text-sm font-medium text-slate-900">{{ framework.name }}</p>
            <p class="text-[10px] text-slate-500">{{ framework.version }} · {{ framework.controls }} controls</p>
          </div>
          <span class="text-lg font-semibold text-slate-900">{{ framework.coverage_percent }}%</span>
        </div>
        <div class="mt-3 h-1.5 overflow-hidden rounded-full bg-ink-700">
          <div class="h-full rounded-full bg-brand-400" :style="{ width: `${framework.coverage_percent}%` }" />
        </div>
        <p class="mt-2 text-[10px] text-slate-500">{{ framework.status_counts.implemented }} implemented · {{ framework.evidence_count }} evidence items</p>
      </div>
    </div>

    <div class="panel mb-4 p-4">
      <div class="grid gap-3 md:grid-cols-4">
        <div class="md:col-span-2">
          <label class="field-label" for="control-search">Search</label>
          <div class="relative">
            <span class="pointer-events-none absolute left-2.5 top-2.5 text-slate-500"><AppIcon name="search" :size="15" /></span>
            <input id="control-search" v-model="search" class="field pl-8" placeholder="Control reference or title" @keyup.enter="applyFilters" />
          </div>
        </div>
        <AppSelect v-model="filters.framework_id" label="Framework" :options="frameworkOptions" placeholder="All frameworks" />
        <AppSelect v-model="filters.status" label="Status" :options="statuses" placeholder="Any status" />
      </div>
      <div class="mt-3 flex justify-end"><AppButton size="sm" icon="filter" @click="applyFilters">Apply</AppButton></div>
    </div>

    <ErrorState v-if="error" :message="error" @retry="load" />
    <DataTable v-else :columns="columns" :rows="controls" :loading="loading" clickable
      empty-title="No controls match" empty-message="Adjust the framework or status filter."
      @row-click="(row) => openControl(row as unknown as ComplianceControl)" @retry="load">
      <template #cell-control_ref="{ row }"><span class="font-mono text-xs text-brand-700">{{ row.control_ref }}</span></template>
      <template #cell-title="{ row }"><p class="max-w-[320px] text-sm text-slate-800">{{ row.title }}</p></template>
      <template #cell-implementation_status="{ row }"><StatusBadge :status="String(row.implementation_status)" /></template>
      <template #cell-evidence_count="{ row }"><span class="text-xs text-slate-600">{{ row.evidence_count }}</span></template>
      <template #cell-last_reviewed_at="{ row }"><span class="text-xs text-slate-500">{{ formatDate(row.last_reviewed_at as string) }}</span></template>
      <template #footer>
        <AppPagination v-if="meta" :page="meta.page" :pages="meta.pages" :total="meta.total" :per-page="meta.per_page" @update:page="(p) => { page = p; load() }" />
      </template>
    </DataTable>

    <AppModal :open="detailOpen" :title="detail ? `${detail.control_ref} · ${detail.title}` : 'Control'" size="lg" @close="detailOpen = false; detail = null">
      <div v-if="detailLoading" class="skeleton h-52 w-full" />
      <div v-else-if="detail" class="space-y-4">
        <div class="grid gap-3 sm:grid-cols-3 text-xs">
          <div class="rounded-lg border border-ink-700 bg-ink-900/50 p-3"><p class="text-slate-500">Framework</p><p class="mt-1 text-slate-800">{{ detail.framework_name }}</p></div>
          <div class="rounded-lg border border-ink-700 bg-ink-900/50 p-3"><p class="text-slate-500">Owner</p><p class="mt-1 text-slate-800">{{ detail.owner_name || 'Unassigned' }}</p></div>
          <div class="rounded-lg border border-ink-700 bg-ink-900/50 p-3"><p class="text-slate-500">Current status</p><div class="mt-1"><StatusBadge :status="detail.implementation_status" /></div></div>
        </div>
        <p class="text-xs leading-relaxed text-slate-600">{{ detail.description }}</p>

        <div v-if="auth.can('compliance.manage')" class="rounded-lg border border-ink-700 bg-ink-900/40 p-3">
          <p class="mb-2 text-xs font-medium text-slate-700">Update control status</p>
          <div class="grid gap-2 sm:grid-cols-[1fr_1fr_auto]">
            <AppSelect v-model="statusForm.status" :options="statuses" :include-placeholder="false" />
            <input v-model="statusForm.notes" class="field" placeholder="Review note" />
            <AppButton size="sm" :loading="busy" @click="saveStatus">Save</AppButton>
          </div>
        </div>

        <div>
          <div class="mb-2 flex items-center justify-between">
            <p class="section-title">Evidence</p>
            <span class="text-[10px] text-slate-500">{{ detail.evidence?.length || 0 }} records</span>
          </div>
          <div v-if="detail.evidence?.length" class="space-y-2">
            <div v-for="item in detail.evidence" :key="item.id" class="rounded-lg border border-ink-700/70 bg-ink-900/50 p-3">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <p class="text-xs text-slate-800">{{ item.title }}</p>
                  <p class="text-[10px] text-slate-500">{{ item.original_name || 'No file' }} · {{ formatBytes(item.size_bytes) }} · uploaded by {{ item.uploaded_by_name }} · {{ formatDate(item.created_at) }}</p>
                </div>
                <StatusBadge :status="item.review_status" />
              </div>
              <p v-if="item.description" class="mt-1 text-[11px] text-slate-600">{{ item.description }}</p>
              <p v-if="item.review_notes" class="mt-1 text-[10px] text-slate-500">Review: {{ item.review_notes }} — {{ item.reviewed_by_name }}</p>
              <div class="mt-2 flex flex-wrap gap-1.5">
                <AppButton v-if="item.original_name" size="sm" variant="ghost" icon="download" @click="downloadEvidence(item.id, item.original_name)">Download</AppButton>
                <template v-if="auth.can('compliance.manage') && item.review_status === 'pending'">
                  <AppButton size="sm" variant="secondary" @click="reviewEvidence(item.id, 'approved')">Approve</AppButton>
                  <AppButton size="sm" variant="ghost" @click="reviewEvidence(item.id, 'rejected')">Reject</AppButton>
                </template>
              </div>
            </div>
          </div>
          <EmptyState v-else title="No evidence recorded" message="Upload policy extracts, screenshots or logs for this control." icon="file-text" />
        </div>

        <div v-if="auth.can('compliance.manage')" class="rounded-lg border border-ink-700 bg-ink-900/40 p-3">
          <p class="mb-2 text-xs font-medium text-slate-700">Add evidence</p>
          <div class="space-y-2">
            <AppInput v-model="evidenceForm.title" placeholder="Evidence title" />
            <AppInput v-model="evidenceForm.description" placeholder="Short description" />
            <input type="file" class="field text-xs file:mr-2 file:rounded file:border-0 file:bg-ink-700 file:px-2 file:py-1 file:text-xs file:text-slate-800" @change="onFile" />
            <AppButton size="sm" :loading="busy" icon="upload" @click="uploadEvidence">Upload evidence</AppButton>
          </div>
        </div>

        <div v-if="detail.history?.length">
          <p class="section-title mb-2">Review history</p>
          <div class="space-y-1.5">
            <div v-for="entry in detail.history" :key="entry.id" class="flex items-center justify-between rounded border border-ink-800 px-2.5 py-1.5 text-[11px]">
              <span class="text-slate-700">{{ titleCase(entry.status) }}</span>
              <span class="text-slate-500">{{ entry.assessor_name }} · {{ formatDate(entry.assessed_at) }}</span>
            </div>
          </div>
        </div>
      </div>
    </AppModal>
  </div>
</template>
