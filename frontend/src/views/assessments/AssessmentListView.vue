<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import AppButton from '@/components/common/AppButton.vue'
import AppIcon from '@/components/common/AppIcon.vue'
import AppPagination from '@/components/common/AppPagination.vue'
import AppSelect from '@/components/common/AppSelect.vue'
import DataTable, { type Column } from '@/components/common/DataTable.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import { assessmentsApi, assetsApi } from '@/services/api'
import { apiErrorMessage } from '@/services/http'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import type { Assessment, Asset, PaginationMeta } from '@/types'
import { formatDate, titleCase } from '@/utils/format'

const router = useRouter()
const auth = useAuthStore()
const ui = useUiStore()

const rows = ref<Assessment[]>([])
const meta = ref<PaginationMeta | null>(null)
const assets = ref<Asset[]>([])
const loading = ref(true)
const error = ref('')
const page = ref(1)
const search = ref('')
const filters = reactive({ asset_id: '', is_active: '' })
const busyId = ref('')

const columns: Column[] = [
  { key: 'name', label: 'Assessment', sortable: true },
  { key: 'asset_name', label: 'Target asset' },
  { key: 'schedule_type', label: 'Schedule' },
  { key: 'categories', label: 'Checks' },
  { key: 'latest_job', label: 'Latest run' },
  { key: 'next_run_at', label: 'Next run' },
  { key: 'actions', label: '', align: 'right' },
]

const assetOptions = computed(() => assets.value.map((asset) => ({ value: asset.id, label: asset.name })))
const activeOptions = [{ value: 'true', label: 'Active' }, { value: 'false', label: 'Paused' }]

async function load() {
  loading.value = true
  error.value = ''
  try {
    const response = await assessmentsApi.list({
      page: page.value, per_page: 20, search: search.value || undefined,
      asset_id: filters.asset_id || undefined, is_active: filters.is_active || undefined,
    })
    rows.value = response.data
    meta.value = response.meta
  } catch (err) {
    error.value = apiErrorMessage(err)
  } finally {
    loading.value = false
  }
}

async function execute(assessment: Assessment) {
  busyId.value = assessment.id
  try {
    const response = await assessmentsApi.execute(assessment.id)
    ui.success('Assessment queued. The job runs in the background.')
    router.push(`/assessments/jobs/${response.data.id}`)
  } catch (err) {
    ui.error(apiErrorMessage(err))
  } finally {
    busyId.value = ''
  }
}

onMounted(async () => {
  try { assets.value = (await assetsApi.list({ per_page: 100 })).data } catch { /* optional */ }
  await load()
})
</script>

<template>
  <div>
    <PageHeader eyebrow="Automation" title="Security assessments" subtitle="Repeatable, non-destructive checks against authorized Centrelocus assets. Scans run in background workers.">
      <template #actions>
        <AppButton v-if="auth.can('security_checks.create')" icon="plus" @click="router.push('/assessments/new')">New assessment</AppButton>
      </template>
    </PageHeader>

    <div class="panel mb-4 p-4">
      <div class="grid gap-3 md:grid-cols-3 xl:grid-cols-5">
        <div class="md:col-span-2 xl:col-span-2">
          <label class="field-label" for="assessment-search">Search</label>
          <div class="relative">
            <span class="pointer-events-none absolute left-2.5 top-2.5 text-slate-500"><AppIcon name="search" :size="15" /></span>
            <input id="assessment-search" v-model="search" class="field pl-8" placeholder="Assessment name" @keyup.enter="load" />
          </div>
        </div>
        <AppSelect v-model="filters.asset_id" label="Asset" :options="assetOptions" placeholder="All assets" @update:model-value="load" />
        <AppSelect v-model="filters.is_active" label="State" :options="activeOptions" placeholder="All" @update:model-value="load" />
        <div class="flex items-end"><AppButton class="w-full" size="sm" variant="secondary" icon="refresh" @click="load">Reload</AppButton></div>
      </div>
    </div>

    <DataTable :columns="columns" :rows="rows" :loading="loading" :error="error"
      empty-title="No assessments configured" empty-message="Create an assessment to scan an authorized asset."
      @retry="load">
      <template #cell-name="{ row }">
        <button class="text-left" @click="router.push(`/assessments/${row.id}`)">
          <p class="text-sm font-medium text-slate-900 hover:text-brand-700">{{ row.name }}</p>
          <p class="text-[10px] text-slate-500">{{ (row.categories as string[]).map(titleCase).join(' · ') }}</p>
        </button>
      </template>
      <template #cell-schedule_type="{ row }">
        <span class="text-xs capitalize">{{ row.schedule_type }}</span>
        <p v-if="row.cron_expression" class="font-mono text-[10px] text-slate-500">{{ row.cron_expression }}</p>
      </template>
      <template #cell-categories="{ row }"><span class="text-xs text-slate-600">{{ (row.categories as string[]).length }} categories</span></template>
      <template #cell-latest_job="{ row }">
        <StatusBadge v-if="row.latest_job" :status="String((row.latest_job as any).status)" />
        <span v-else class="text-xs text-slate-500">Never run</span>
      </template>
      <template #cell-next_run_at="{ row }"><span class="text-xs text-slate-500">{{ formatDate(row.next_run_at as string, true) }}</span></template>
      <template #cell-actions="{ row }">
        <div class="flex justify-end gap-1">
          <AppButton v-if="auth.can('security_checks.execute') && row.is_active" size="sm" variant="secondary" icon="play" :loading="busyId === row.id" @click="execute(row as unknown as Assessment)">Run</AppButton>
          <AppButton size="sm" variant="ghost" icon="arrow-right" @click="router.push(`/assessments/${row.id}`)">Open</AppButton>
        </div>
      </template>
      <template #footer>
        <AppPagination v-if="meta" :page="meta.page" :pages="meta.pages" :total="meta.total" :per-page="meta.per_page" @update:page="(p) => { page = p; load() }" />
      </template>
    </DataTable>
  </div>
</template>
