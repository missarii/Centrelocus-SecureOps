<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import AppButton from '@/components/common/AppButton.vue'
import AppIcon from '@/components/common/AppIcon.vue'
import AppPagination from '@/components/common/AppPagination.vue'
import AppSelect from '@/components/common/AppSelect.vue'
import DataTable, { type Column } from '@/components/common/DataTable.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import { reportsApi } from '@/services/api'
import { apiErrorMessage } from '@/services/http'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import type { PaginationMeta, ReportItem } from '@/types'
import { formatDate, titleCase } from '@/utils/format'

const auth = useAuthStore()
const ui = useUiStore()

const reports = ref<ReportItem[]>([])
const meta = ref<PaginationMeta | null>(null)
const reportTypes = ref<Record<string, string>>({})
const loading = ref(true)
const generating = ref(false)
const error = ref('')
const page = ref(1)
const form = reactive({ report_type: 'posture', format: 'pdf' })

const columns: Column[] = [
  { key: 'title', label: 'Report' },
  { key: 'report_type', label: 'Type' },
  { key: 'format', label: 'Format' },
  { key: 'status', label: 'Status' },
  { key: 'generated_by_name', label: 'Requested by' },
  { key: 'generated_at', label: 'Generated' },
  { key: 'actions', label: '', align: 'right' },
]

const typeOptions = computed(() => Object.entries(reportTypes.value).map(([value, label]) => ({ value, label })))
const formatOptions = [{ value: 'pdf', label: 'PDF' }, { value: 'csv', label: 'CSV' }, { value: 'xlsx', label: 'Excel (XLSX)' }]

async function load() {
  loading.value = true
  error.value = ''
  try {
    const response = await reportsApi.list({ page: page.value, per_page: 20 })
    reports.value = response.data
    meta.value = response.meta
    if (response.meta?.report_types) reportTypes.value = response.meta.report_types as Record<string, string>
  } catch (err) {
    error.value = apiErrorMessage(err)
  } finally {
    loading.value = false
  }
}

async function generate() {
  generating.value = true
  try {
    const response = await reportsApi.generate(form.report_type, form.format)
    ui.success(response.data.status === 'ready' ? 'Report generated.' : 'Report generation failed.')
    page.value = 1
    await load()
  } catch (err) {
    ui.error(apiErrorMessage(err))
  } finally {
    generating.value = false
  }
}

async function download(report: ReportItem) {
  try {
    await reportsApi.download(report.id, report.format)
  } catch (err) {
    ui.error(apiErrorMessage(err))
  }
}

onMounted(load)
</script>

<template>
  <div>
    <PageHeader eyebrow="Insights" title="Security reports" subtitle="Generate evidence-ready reports from platform records in PDF, CSV or Excel format.">
      <template #actions>
        <AppButton variant="secondary" icon="bar-chart" @click="$router.push('/analytics')">Open analytics</AppButton>
      </template>
    </PageHeader>

    <div class="grid gap-4 lg:grid-cols-3">
      <div v-if="auth.can('reports.export')" class="panel h-fit p-5">
        <h3 class="section-title mb-3">Generate report</h3>
        <div class="space-y-3">
          <AppSelect v-model="form.report_type" label="Report type" :options="typeOptions" :include-placeholder="false" />
          <AppSelect v-model="form.format" label="Format" :options="formatOptions" :include-placeholder="false" />
          <p class="text-[11px] leading-relaxed text-slate-500">
            Reports read current database records. PDF output shows the first 800 rows; CSV and XLSX include the full
            data set up to 5,000 rows per report.
          </p>
          <AppButton block icon="file-text" :loading="generating" @click="generate">Generate report</AppButton>
        </div>
        <div class="mt-4 border-t border-ink-700 pt-4 text-[11px] text-slate-500">
          <p class="mb-1 flex items-center gap-1 font-medium text-slate-600"><AppIcon name="info" :size="13" /> Report integrity</p>
          <p>Generation and download events are written to the audit log with the requesting user.</p>
        </div>
      </div>

      <div class="lg:col-span-2">
        <DataTable :columns="columns" :rows="reports" :loading="loading" :error="error"
          empty-title="No reports generated" empty-message="Choose a report type and format to create the first report."
          @retry="load">
          <template #cell-title="{ row }"><p class="text-sm text-slate-900">{{ row.title }}</p></template>
          <template #cell-report_type="{ row }"><span class="text-xs text-slate-600">{{ titleCase(String(row.report_type)) }}</span></template>
          <template #cell-format="{ row }"><span class="font-mono text-[11px] uppercase text-slate-600">{{ row.format }}</span></template>
          <template #cell-status="{ row }"><StatusBadge :status="String(row.status)" /></template>
          <template #cell-generated_at="{ row }"><span class="text-xs text-slate-500">{{ formatDate(row.generated_at as string, true) }}</span></template>
          <template #cell-actions="{ row }">
            <AppButton v-if="row.status === 'ready' && auth.can('reports.export')" size="sm" variant="secondary" icon="download" @click="download(row as unknown as ReportItem)">Download</AppButton>
            <span v-else-if="row.error" class="text-[10px] text-red-700">{{ row.error }}</span>
          </template>
          <template #footer>
            <AppPagination v-if="meta" :page="meta.page" :pages="meta.pages" :total="meta.total" :per-page="meta.per_page" @update:page="(p) => { page = p; load() }" />
          </template>
        </DataTable>
      </div>
    </div>
  </div>
</template>
