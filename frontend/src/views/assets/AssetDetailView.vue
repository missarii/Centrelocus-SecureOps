<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppButton from '@/components/common/AppButton.vue'
import AppIcon from '@/components/common/AppIcon.vue'
import AppInput from '@/components/common/AppInput.vue'
import AppModal from '@/components/common/AppModal.vue'
import AppSelect from '@/components/common/AppSelect.vue'
import AppTextarea from '@/components/common/AppTextarea.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import ErrorState from '@/components/common/ErrorState.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import SeverityBadge from '@/components/common/SeverityBadge.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import { assetsApi } from '@/services/api'
import { ApiError, apiErrorMessage } from '@/services/http'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import type { Asset, Vulnerability } from '@/types'
import { formatDate, titleCase } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const ui = useUiStore()

const asset = ref<Asset | null>(null)
const history = ref<{ assessments: Record<string, unknown>[]; vulnerabilities: Vulnerability[] } | null>(null)
const loading = ref(true)
const error = ref('')
const activeTab = ref<'overview' | 'findings' | 'assessments' | 'relationships'>('overview')

const editOpen = ref(false)
const saving = ref(false)
const formError = ref('')
const form = reactive<Record<string, any>>({})
const options = ref<{ asset_types?: string[]; environments?: string[]; criticalities?: string[]; owners?: { id: string; name: string }[] }>({})
const allAssets = ref<Asset[]>([])
const relationOpen = ref(false)
const relation = reactive({ target_asset_id: '', relationship_type: 'depends_on', description: '' })
const retireOpen = ref(false)

const assetId = computed(() => String(route.params.id))
const optionList = (values?: string[]) => (values || []).map((value) => ({ value, label: titleCase(value) }))
const typeOptions = computed(() => optionList(options.value.asset_types))
const environmentOptions = computed(() => optionList(options.value.environments))
const criticalityOptions = computed(() => optionList(options.value.criticalities))
const ownerOptions = computed(() => (options.value.owners || []).map((owner) => ({ value: owner.id, label: owner.name })))
const relatedOptions = computed(() => allAssets.value.filter((item) => item.id !== assetId.value).map((item) => ({ value: item.id, label: `${item.name} (${item.asset_type})` })))

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [assetResponse, historyResponse] = await Promise.all([
      assetsApi.get(assetId.value),
      assetsApi.history(assetId.value).catch(() => null),
    ])
    asset.value = assetResponse.data
    history.value = historyResponse?.data || null
  } catch (err) {
    error.value = apiErrorMessage(err)
  } finally {
    loading.value = false
  }
}

async function loadOptions() {
  try {
    options.value = (await assetsApi.filterOptions()).data
    allAssets.value = (await assetsApi.list({ per_page: 100 })).data
  } catch {
    // Optional helpers.
  }
}

function openEdit() {
  if (!asset.value) return
  Object.assign(form, {
    name: asset.value.name, asset_type: asset.value.asset_type, environment: asset.value.environment,
    application: asset.value.application, criticality: asset.value.criticality, description: asset.value.description,
    base_url: asset.value.base_url, repository_url: asset.value.repository_url,
    technology_stack: asset.value.technology_stack, cloud_provider: asset.value.cloud_provider,
    owner_id: asset.value.owner_id || '', business_impact: asset.value.business_impact,
    scan_authorized: asset.value.scan_authorized,
  })
  formError.value = ''
  editOpen.value = true
}

async function save() {
  formError.value = ''
  saving.value = true
  try {
    const response = await assetsApi.update(assetId.value, { ...form, owner_id: form.owner_id || null })
    asset.value = response.data
    editOpen.value = false
    ui.success('Asset updated.')
  } catch (err) {
    formError.value = err instanceof ApiError && Object.keys(err.errors).length
      ? Object.values(err.errors).flat().join(' ')
      : apiErrorMessage(err)
  } finally {
    saving.value = false
  }
}

async function retire() {
  try {
    await assetsApi.retire(assetId.value)
    ui.success('Asset retired. Historical records are retained.')
    retireOpen.value = false
    router.push('/assets')
  } catch (err) {
    ui.error(apiErrorMessage(err))
  }
}

async function addRelationship() {
  if (!relation.target_asset_id) {
    ui.error('Select a related asset.')
    return
  }
  try {
    await assetsApi.addRelationship(assetId.value, relation)
    relationOpen.value = false
    relation.target_asset_id = ''
    relation.description = ''
    ui.success('Relationship added.')
    await load()
  } catch (err) {
    ui.error(apiErrorMessage(err))
  }
}

async function removeRelationship(id: string) {
  try {
    await assetsApi.removeRelationship(id)
    ui.success('Relationship removed.')
    await load()
  } catch (err) {
    ui.error(apiErrorMessage(err))
  }
}

const counts = computed(() => {
  const vulns = history.value?.vulnerabilities || []
  return {
    open: vulns.filter((v) => !['resolved', 'false_positive', 'accepted_risk'].includes(v.status)).length,
    critical: vulns.filter((v) => v.severity === 'critical' && !['resolved', 'false_positive'].includes(v.status)).length,
  }
})

onMounted(() => {
  loadOptions()
  load()
})
</script>

<template>
  <div>
    <button class="mb-4 inline-flex items-center gap-1 text-xs text-slate-600 hover:text-slate-800" @click="router.push('/assets')">
      <AppIcon name="arrow-left" :size="14" /> Asset inventory
    </button>

    <ErrorState v-if="error" :message="error" @retry="load" />
    <div v-else-if="loading" class="space-y-4">
      <div class="panel p-6"><div class="skeleton h-8 w-1/3" /><div class="skeleton mt-3 h-4 w-2/3" /></div>
      <div class="panel p-6"><div class="skeleton h-40 w-full" /></div>
    </div>
    <template v-else-if="asset">
      <PageHeader :title="asset.name" :subtitle="`${asset.asset_code} · ${titleCase(asset.asset_type)} · ${titleCase(asset.environment)} environment`" eyebrow="Asset detail">
        <template #actions>
          <AppButton v-if="auth.can('security_checks.create')" variant="secondary" icon="radar" @click="router.push(`/assessments/new?asset=${asset.id}`)">Assess asset</AppButton>
          <AppButton v-if="auth.can('assets.update')" variant="secondary" icon="edit" @click="openEdit">Edit</AppButton>
          <AppButton v-if="auth.can('assets.delete')" variant="danger" icon="trash" @click="retireOpen = true">Retire</AppButton>
        </template>
      </PageHeader>

      <div class="mb-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <div class="panel p-4"><p class="text-[11px] uppercase tracking-wide text-slate-500">Security status</p><div class="mt-2"><StatusBadge :status="asset.security_status" /></div></div>
        <div class="panel p-4"><p class="text-[11px] uppercase tracking-wide text-slate-500">Criticality</p><div class="mt-2"><SeverityBadge :severity="asset.criticality" /></div></div>
        <div class="panel p-4"><p class="text-[11px] uppercase tracking-wide text-slate-500">Open findings</p><p class="mt-1 text-xl font-semibold text-slate-900">{{ counts.open }} <span v-if="counts.critical" class="text-xs text-red-700">({{ counts.critical }} critical)</span></p></div>
        <div class="panel p-4"><p class="text-[11px] uppercase tracking-wide text-slate-500">Scan authorization</p><div class="mt-2"><StatusBadge :status="asset.scan_authorized ? 'approved' : 'not_configured'" /> <span class="ml-1 text-[10px] text-slate-500">{{ asset.scan_authorized ? 'authorized' : 'not authorized' }}</span></div></div>
      </div>

      <div class="mb-4 flex flex-wrap gap-1 border-b border-ink-700">
        <button v-for="tab in (['overview','findings','assessments','relationships'] as const)" :key="tab"
          :class="['px-3 py-2 text-xs font-medium capitalize transition-colors', activeTab === tab ? 'border-b-2 border-brand-400 text-brand-700' : 'text-slate-600 hover:text-slate-800']"
          @click="activeTab = tab">
          {{ tab }} <span v-if="tab === 'findings'" class="ml-1 text-[10px] text-slate-500">{{ history?.vulnerabilities.length || 0 }}</span>
        </button>
      </div>

      <div v-if="activeTab === 'overview'" class="grid gap-4 lg:grid-cols-3">
        <div class="panel p-5 lg:col-span-2">
          <h3 class="section-title mb-3">Asset profile</h3>
          <dl class="grid gap-x-6 gap-y-4 sm:grid-cols-2">
            <div><dt class="text-[11px] uppercase tracking-wide text-slate-500">Description</dt><dd class="mt-1 text-sm text-slate-700">{{ asset.description || '—' }}</dd></div>
            <div><dt class="text-[11px] uppercase tracking-wide text-slate-500">Application</dt><dd class="mt-1 text-sm text-slate-700">{{ asset.application || '—' }}</dd></div>
            <div><dt class="text-[11px] uppercase tracking-wide text-slate-500">Owner</dt><dd class="mt-1 text-sm text-slate-700">{{ asset.owner_name || 'Unassigned' }}</dd></div>
            <div><dt class="text-[11px] uppercase tracking-wide text-slate-500">Cloud provider</dt><dd class="mt-1 text-sm text-slate-700">{{ asset.cloud_provider || '—' }}</dd></div>
            <div><dt class="text-[11px] uppercase tracking-wide text-slate-500">Technology stack</dt><dd class="mt-1 text-sm text-slate-700">{{ asset.technology_stack || '—' }}</dd></div>
            <div><dt class="text-[11px] uppercase tracking-wide text-slate-500">Business impact</dt><dd class="mt-1 text-sm text-slate-700">{{ asset.business_impact || '—' }}</dd></div>
            <div class="sm:col-span-2"><dt class="text-[11px] uppercase tracking-wide text-slate-500">Base URL</dt><dd class="mt-1 break-all font-mono text-xs text-slate-700">{{ asset.base_url || '—' }}</dd></div>
            <div class="sm:col-span-2"><dt class="text-[11px] uppercase tracking-wide text-slate-500">Repository</dt><dd class="mt-1 break-all font-mono text-xs text-slate-700">{{ asset.repository_url || '—' }}</dd></div>
          </dl>
        </div>
        <div class="panel p-5">
          <h3 class="section-title mb-3">Assessment activity</h3>
          <p class="text-xs text-slate-500">Last assessed</p>
          <p class="mt-1 text-sm text-slate-800">{{ formatDate(asset.last_assessed_at, true) }}</p>
          <div class="mt-4 space-y-2">
            <div v-for="job in (history?.assessments || []).slice(0, 4)" :key="String(job.id)" class="rounded-lg border border-ink-700/70 bg-ink-900/50 p-2.5">
              <div class="flex items-center justify-between gap-2">
                <p class="truncate text-xs text-slate-700">{{ job.assessment_name || 'Assessment' }}</p>
                <StatusBadge :status="String(job.status)" />
              </div>
              <p class="mt-1 text-[10px] text-slate-500">{{ formatDate(String(job.created_at), true) }} · {{ (job.summary as any)?.failed ?? 0 }} failed checks</p>
            </div>
            <p v-if="!(history?.assessments || []).length" class="text-xs text-slate-500">No assessments have run against this asset.</p>
          </div>
          <RouterLink to="/assessments" class="mt-3 inline-block text-xs text-brand-700 hover:underline">View assessments</RouterLink>
        </div>
      </div>

      <div v-else-if="activeTab === 'findings'" class="panel overflow-hidden">
        <table v-if="history?.vulnerabilities.length" class="min-w-full divide-y divide-ink-700">
          <thead class="bg-ink-800/60"><tr><th class="table-head">Finding</th><th class="table-head">Severity</th><th class="table-head">Status</th><th class="table-head">Detected</th><th class="table-head">Due</th></tr></thead>
          <tbody class="divide-y divide-ink-800">
            <tr v-for="vuln in history.vulnerabilities" :key="vuln.id" class="cursor-pointer hover:bg-ink-800/60" @click="router.push(`/vulnerabilities/${vuln.id}`)">
              <td class="table-cell"><p class="text-sm text-slate-800">{{ vuln.title }}</p><p class="font-mono text-[10px] text-slate-500">{{ vuln.reference }}</p></td>
              <td class="table-cell"><SeverityBadge :severity="vuln.severity" /></td>
              <td class="table-cell"><StatusBadge :status="vuln.status" /></td>
              <td class="table-cell text-xs text-slate-500">{{ formatDate(vuln.first_detected_at) }}</td>
              <td class="table-cell text-xs" :class="vuln.is_overdue ? 'text-red-700' : 'text-slate-500'">{{ formatDate(vuln.due_date) }}</td>
            </tr>
          </tbody>
        </table>
        <EmptyState v-else title="No findings for this asset" message="Run an assessment or record a finding manually." icon="bug" />
      </div>

      <div v-else-if="activeTab === 'assessments'" class="panel p-4">
        <div v-if="history?.assessments.length" class="space-y-2">
          <RouterLink v-for="job in history.assessments" :key="String(job.id)" :to="`/assessments/jobs/${job.id}`" class="flex items-center justify-between rounded-lg border border-ink-700/70 bg-ink-900/50 p-3 hover:border-ink-500">
            <div><p class="text-sm text-slate-800">{{ job.assessment_name || 'Assessment' }}</p><p class="text-[11px] text-slate-500">{{ formatDate(String(job.created_at), true) }} · {{ job.trigger }}</p></div>
            <div class="flex items-center gap-2"><span class="text-[11px] text-slate-500">{{ (job.summary as any)?.checks ?? 0 }} checks</span><StatusBadge :status="String(job.status)" /></div>
          </RouterLink>
        </div>
        <EmptyState v-else title="No assessment history" message="Create an assessment for this asset to build history." icon="radar" />
      </div>

      <div v-else class="panel p-4">
        <div class="mb-3 flex items-center justify-between">
          <h3 class="section-title">Related assets</h3>
          <AppButton v-if="auth.can('assets.update')" size="sm" variant="secondary" icon="plus" @click="relationOpen = true">Add relationship</AppButton>
        </div>
        <div v-if="asset.relationships?.length" class="space-y-2">
          <div v-for="rel in asset.relationships" :key="rel.id" class="flex items-center justify-between gap-3 rounded-lg border border-ink-700/70 bg-ink-900/50 p-3">
            <div class="min-w-0">
              <p class="text-sm text-slate-800">{{ rel.related_asset_name }}</p>
              <p class="text-[11px] text-slate-500">{{ titleCase(rel.relationship_type) }} · {{ rel.direction }} · {{ rel.related_asset_type ? titleCase(rel.related_asset_type) : '' }}</p>
            </div>
            <div class="flex gap-1">
              <AppButton size="sm" variant="ghost" icon="arrow-right" @click="router.push(`/assets/${rel.related_asset_id}`)">Open</AppButton>
              <AppButton v-if="auth.can('assets.update')" size="sm" variant="ghost" icon="trash" @click="removeRelationship(rel.id)">Remove</AppButton>
            </div>
          </div>
        </div>
        <EmptyState v-else title="No relationships" message="Link this asset to its APIs, databases, services or dependencies." icon="layers" />
      </div>

      <AppModal :open="editOpen" title="Edit asset" size="lg" @close="editOpen = false">
        <form class="space-y-4" @submit.prevent="save">
          <div v-if="formError" class="rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-700">{{ formError }}</div>
          <div class="grid gap-3 sm:grid-cols-2">
            <AppInput v-model="form.name" label="Asset name" required />
            <AppSelect v-model="form.asset_type" label="Asset type" :options="typeOptions" :include-placeholder="false" />
            <AppInput v-model="form.application" label="Application" />
            <AppSelect v-model="form.environment" label="Environment" :options="environmentOptions" :include-placeholder="false" />
            <AppSelect v-model="form.criticality" label="Criticality" :options="criticalityOptions" :include-placeholder="false" />
            <AppSelect v-model="form.owner_id" label="Owner" :options="ownerOptions" placeholder="Unassigned" />
            <AppInput v-model="form.base_url" label="Base URL" />
            <AppInput v-model="form.repository_url" label="Repository URL" />
            <AppInput v-model="form.technology_stack" label="Technology stack" />
            <AppInput v-model="form.cloud_provider" label="Cloud provider" />
          </div>
          <AppInput v-model="form.business_impact" label="Business impact" />
          <AppTextarea v-model="form.description" label="Description" :rows="3" />
          <label class="flex items-start gap-2 rounded-lg border border-ink-600 bg-ink-900/60 p-3 text-xs text-slate-700">
            <input v-model="form.scan_authorized" type="checkbox" class="mt-0.5" />
            <span>This asset is authorized for non-destructive security scanning.</span>
          </label>
          <div class="flex justify-end gap-2">
            <AppButton variant="secondary" @click="editOpen = false">Cancel</AppButton>
            <AppButton type="submit" :loading="saving">Save changes</AppButton>
          </div>
        </form>
      </AppModal>

      <AppModal :open="relationOpen" title="Add asset relationship" @close="relationOpen = false">
        <form class="space-y-3" @submit.prevent="addRelationship">
          <AppSelect v-model="relation.target_asset_id" label="Related asset" :options="relatedOptions" required />
          <AppSelect v-model="relation.relationship_type" label="Relationship" :include-placeholder="false" :options="[{ value: 'depends_on', label: 'Depends on' }, { value: 'uses', label: 'Uses' }, { value: 'authenticates_with', label: 'Authenticates with' }, { value: 'hosts', label: 'Hosts' }, { value: 'part_of', label: 'Part of' }]" />
          <AppInput v-model="relation.description" label="Description" placeholder="Optional context" />
          <div class="flex justify-end gap-2"><AppButton variant="secondary" @click="relationOpen = false">Cancel</AppButton><AppButton type="submit">Add relationship</AppButton></div>
        </form>
      </AppModal>

      <AppModal :open="retireOpen" title="Retire asset?" description="The asset leaves the active inventory and cannot be scanned. Findings and history stay in the audit trail." size="sm" @close="retireOpen = false">
        <div class="flex justify-end gap-2"><AppButton variant="secondary" @click="retireOpen = false">Cancel</AppButton><AppButton variant="danger" @click="retire">Retire asset</AppButton></div>
      </AppModal>
    </template>
  </div>
</template>
