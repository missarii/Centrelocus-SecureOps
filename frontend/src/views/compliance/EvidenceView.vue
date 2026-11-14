<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import AppButton from '@/components/common/AppButton.vue'
import AppIcon from '@/components/common/AppIcon.vue'
import AppInput from '@/components/common/AppInput.vue'
import AppModal from '@/components/common/AppModal.vue'
import AppSelect from '@/components/common/AppSelect.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import ErrorState from '@/components/common/ErrorState.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import { complianceApi } from '@/services/api'
import { apiErrorMessage } from '@/services/http'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import type { ComplianceControl } from '@/types'
import { formatBytes, formatDate } from '@/utils/format'

const auth = useAuthStore()
const ui = useUiStore()

const controls = ref<ComplianceControl[]>([])
const loading = ref(true)
const error = ref('')
const search = ref('')
const evidenceOnly = ref(true)
const framework = ref('')
const frameworks = ref<{ id: string; name: string; version: string }[]>([])

const open = ref(false)
const detail = ref<ComplianceControl | null>(null)
const detailLoading = ref(false)
const busy = ref(false)
const form = reactive({ title: '', description: '' })
const file = ref<File | null>(null)

const frameworkOptions = () => frameworks.value.map((item) => ({ value: item.id, label: `${item.name} ${item.version}` }))

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [summaryResponse, controlsResponse] = await Promise.all([
      complianceApi.summary(),
      complianceApi.controls({ per_page: 100, search: search.value || undefined, framework_id: framework.value || undefined }),
    ])
    frameworks.value = summaryResponse.data.frameworks
    controls.value = controlsResponse.data
  } catch (err) {
    error.value = apiErrorMessage(err)
  } finally {
    loading.value = false
  }
}

const visible = () => controls.value.filter((control) => (evidenceOnly.value ? control.evidence_count > 0 : true))

async function openControl(control: ComplianceControl) {
  open.value = true
  detailLoading.value = true
  form.title = ''
  form.description = ''
  file.value = null
  try {
    detail.value = (await complianceApi.control(control.id)).data
  } catch (err) {
    ui.error(apiErrorMessage(err))
    open.value = false
  } finally {
    detailLoading.value = false
  }
}

async function upload() {
  if (!detail.value) return
  if (!form.title.trim()) {
    ui.error('Give the evidence a title.')
    return
  }
  const formData = new FormData()
  formData.append('title', form.title)
  formData.append('description', form.description)
  if (file.value) formData.append('file', file.value)
  busy.value = true
  try {
    await complianceApi.addEvidence(detail.value.id, formData)
    ui.success('Evidence added.')
    detail.value = (await complianceApi.control(detail.value.id)).data
    await load()
  } catch (err) {
    ui.error(apiErrorMessage(err))
  } finally {
    busy.value = false
  }
}

async function review(id: string, decision: 'approved' | 'rejected') {
  if (!detail.value) return
  busy.value = true
  try {
    await complianceApi.reviewEvidence(id, decision, decision === 'approved' ? 'Accepted.' : 'Insufficient evidence.')
    ui.success(`Evidence ${decision}.`)
    detail.value = (await complianceApi.control(detail.value.id)).data
  } catch (err) {
    ui.error(apiErrorMessage(err))
  } finally {
    busy.value = false
  }
}

async function download(id: string, name: string | null) {
  try { await complianceApi.downloadEvidence(id, name || 'evidence') } catch (err) { ui.error(apiErrorMessage(err)) }
}

onMounted(load)
</script>

<template>
  <div>
    <PageHeader eyebrow="Governance" title="Evidence management" subtitle="Collect, review and retain control evidence. Evidence review is separate from any certification claim.">
      <template #actions>
        <AppButton variant="secondary" icon="check-square" @click="$router.push('/compliance')">Control registry</AppButton>
      </template>
    </PageHeader>

    <div class="panel mb-4 p-4">
      <div class="grid gap-3 md:grid-cols-4">
        <div class="md:col-span-2">
          <label class="field-label" for="evidence-search">Search controls</label>
          <div class="relative">
            <span class="pointer-events-none absolute left-2.5 top-2.5 text-slate-500"><AppIcon name="search" :size="15" /></span>
            <input id="evidence-search" v-model="search" class="field pl-8" placeholder="Control or title" @keyup.enter="load" />
          </div>
        </div>
        <AppSelect v-model="framework" label="Framework" :options="frameworkOptions()" placeholder="All frameworks" @update:model-value="load" />
        <label class="flex items-end gap-2 pb-2 text-xs text-slate-600"><input v-model="evidenceOnly" type="checkbox" /> With evidence only</label>
      </div>
    </div>

    <ErrorState v-if="error" :message="error" @retry="load" />
    <div v-else-if="loading" class="space-y-2">
      <div v-for="index in 5" :key="index" class="panel p-4"><div class="skeleton h-4 w-1/2" /></div>
    </div>
    <EmptyState v-else-if="visible().length === 0" title="No evidence records" message="Choose a control and upload a policy extract, screenshot or log." icon="file-text" />
    <div v-else class="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
      <button v-for="control in visible()" :key="control.id" class="panel panel-hover p-4 text-left" @click="openControl(control)">
        <div class="flex items-start justify-between gap-2">
          <div>
            <p class="font-mono text-[11px] text-brand-700">{{ control.control_ref }}</p>
            <p class="mt-1 text-sm text-slate-800">{{ control.title }}</p>
          </div>
          <StatusBadge :status="control.implementation_status" />
        </div>
        <p class="mt-2 text-[10px] text-slate-500">{{ control.framework_name }} · {{ control.evidence_count }} evidence item(s) · reviewed {{ formatDate(control.last_reviewed_at) }}</p>
      </button>
    </div>

    <AppModal :open="open" :title="detail ? `${detail.control_ref} evidence` : 'Evidence'" size="lg" @close="open = false; detail = null">
      <div v-if="detailLoading" class="skeleton h-40 w-full" />
      <div v-else-if="detail" class="space-y-4">
        <div v-if="detail.evidence?.length" class="space-y-2">
          <div v-for="item in detail.evidence" :key="item.id" class="rounded-lg border border-ink-700/70 bg-ink-900/50 p-3">
            <div class="flex items-start justify-between gap-2">
              <div>
                <p class="text-xs text-slate-800">{{ item.title }}</p>
                <p class="text-[10px] text-slate-500">{{ item.original_name || 'No file' }} · {{ formatBytes(item.size_bytes) }} · {{ formatDate(item.created_at, true) }}</p>
              </div>
              <StatusBadge :status="item.review_status" />
            </div>
            <p v-if="item.description" class="mt-1.5 text-[11px] text-slate-600">{{ item.description }}</p>
            <div class="mt-2 flex flex-wrap gap-1.5">
              <AppButton v-if="item.original_name" size="sm" variant="ghost" icon="download" @click="download(item.id, item.original_name)">Download</AppButton>
              <template v-if="auth.can('compliance.manage') && item.review_status === 'pending'">
                <AppButton size="sm" variant="secondary" @click="review(item.id, 'approved')">Approve</AppButton>
                <AppButton size="sm" variant="ghost" @click="review(item.id, 'rejected')">Reject</AppButton>
              </template>
            </div>
          </div>
        </div>
        <EmptyState v-else title="No evidence for this control" message="Upload the first evidence item below." icon="file-text" />

        <div v-if="auth.can('compliance.manage')" class="rounded-lg border border-ink-700 bg-ink-900/40 p-3">
          <p class="mb-2 text-xs font-medium text-slate-700">Upload evidence</p>
          <div class="space-y-2">
            <AppInput v-model="form.title" placeholder="Evidence title" />
            <AppInput v-model="form.description" placeholder="Description" />
            <input type="file" class="field text-xs file:mr-2 file:rounded file:border-0 file:bg-ink-700 file:px-2 file:py-1 file:text-xs file:text-slate-800" @change="(event) => file = (event.target as HTMLInputElement).files?.[0] || null" />
            <AppButton size="sm" icon="upload" :loading="busy" @click="upload">Upload</AppButton>
          </div>
        </div>
      </div>
    </AppModal>
  </div>
</template>
