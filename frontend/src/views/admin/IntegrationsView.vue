<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import AppButton from '@/components/common/AppButton.vue'
import AppIcon from '@/components/common/AppIcon.vue'
import AppInput from '@/components/common/AppInput.vue'
import AppModal from '@/components/common/AppModal.vue'
import ErrorState from '@/components/common/ErrorState.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import { settingsApi } from '@/services/api'
import { apiErrorMessage } from '@/services/http'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import type { Integration } from '@/types'
import { formatDate, titleCase } from '@/utils/format'

const auth = useAuthStore()
const ui = useUiStore()

const integrations = ref<Integration[]>([])
const adapters = ref<{ key: string; name: string; category: string; available: boolean; message: string }[]>([])
const loading = ref(true)
const error = ref('')
const busyId = ref('')
const modal = ref(false)
const editing = ref<Integration | null>(null)
const form = reactive({ base_url: '', config: '{}' })
const formError = ref('')

const grouped = computed<{ label: string; items: Integration[] }[]>(() => [
  { label: 'Scanner integrations', items: integrations.value.filter((item) => item.kind === 'scanner') },
  { label: 'Notification channels', items: integrations.value.filter((item) => item.kind === 'notification') },
  { label: 'Other integrations', items: integrations.value.filter((item) => !['scanner', 'notification'].includes(item.kind)) },
])

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [integrationsResponse, adaptersResponse] = await Promise.all([settingsApi.integrations(), settingsApi.adapters()])
    integrations.value = integrationsResponse.data
    adapters.value = adaptersResponse.data
  } catch (err) {
    error.value = apiErrorMessage(err)
  } finally {
    loading.value = false
  }
}

async function toggle(integration: Integration) {
  busyId.value = integration.id
  try {
    await settingsApi.updateIntegration(integration.id, { is_enabled: !integration.is_enabled })
    ui.success(integration.is_enabled ? 'Integration disabled.' : 'Integration enabled.')
    await load()
  } catch (err) {
    ui.error(apiErrorMessage(err))
  } finally {
    busyId.value = ''
  }
}

async function test(integration: Integration) {
  busyId.value = integration.id
  try {
    const response = await settingsApi.testIntegration(integration.id)
    ui.success(response.data.last_message || 'Connection checked.')
    await load()
  } catch (err) {
    ui.error(apiErrorMessage(err))
  } finally {
    busyId.value = ''
  }
}

function openEdit(integration: Integration) {
  editing.value = integration
  form.base_url = integration.base_url
  form.config = JSON.stringify(integration.config || {}, null, 2)
  formError.value = ''
  modal.value = true
}

async function save() {
  if (!editing.value) return
  formError.value = ''
  let config: Record<string, unknown> = {}
  try {
    config = JSON.parse(form.config || '{}')
  } catch {
    formError.value = 'Configuration must be valid JSON.'
    return
  }
  busyId.value = editing.value.id
  try {
    await settingsApi.updateIntegration(editing.value.id, { base_url: form.base_url, config })
    ui.success('Integration updated. Secrets belong in environment variables, not here.')
    modal.value = false
    await load()
  } catch (err) {
    formError.value = apiErrorMessage(err)
  } finally {
    busyId.value = ''
  }
}

onMounted(load)
</script>

<template>
  <div>
    <PageHeader eyebrow="Automation" title="Integration management" subtitle="Scanner adapters and notification channels. Unavailable tools are shown as unavailable, never as successful scans.">
      <template #actions>
        <AppButton variant="secondary" icon="refresh" :loading="loading" @click="load">Refresh status</AppButton>
      </template>
    </PageHeader>

    <ErrorState v-if="error" :message="error" @retry="load" />
    <div v-else-if="loading" class="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
      <div v-for="index in 6" :key="index" class="panel p-4"><div class="skeleton h-28 w-full" /></div>
    </div>
    <template v-else>
      <div v-for="group in grouped" :key="group.label">
        <div v-if="group.items.length" class="mb-6">
          <h3 class="section-title mb-3">{{ group.label }}</h3>
          <div class="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            <div v-for="integration in group.items" :key="integration.id" class="panel p-4">
              <div class="flex items-start justify-between gap-2">
                <div>
                  <p class="text-sm font-medium text-slate-900">{{ integration.name }}</p>
                  <p class="text-[10px] uppercase tracking-wide text-slate-500">{{ titleCase(integration.kind) }}</p>
                </div>
                <StatusBadge :status="integration.status" />
              </div>
              <p class="mt-2 break-all font-mono text-[10px] text-slate-500">{{ integration.base_url || 'No endpoint configured' }}</p>
              <p v-if="integration.last_message" class="mt-1 text-[10px] text-slate-500">{{ integration.last_message }}</p>
              <p class="mt-1 text-[10px] text-slate-500">Last checked {{ formatDate(integration.last_checked_at, true) }}</p>
              <div class="mt-3 flex flex-wrap gap-1.5">
                <AppButton v-if="auth.can('integrations.manage')" size="sm" variant="secondary" :loading="busyId === integration.id" @click="toggle(integration)">{{ integration.is_enabled ? 'Disable' : 'Enable' }}</AppButton>
                <AppButton v-if="auth.can('integrations.manage')" size="sm" variant="ghost" icon="edit" @click="openEdit(integration)">Configure</AppButton>
                <AppButton v-if="auth.can('integrations.manage')" size="sm" variant="ghost" icon="plug" :loading="busyId === integration.id" @click="test(integration)">Test</AppButton>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div class="panel p-4">
        <div class="mb-3 flex items-center gap-2">
          <AppIcon name="radar" :size="16" class="text-brand-700" />
          <h3 class="section-title">Scanner adapter readiness</h3>
        </div>
        <div class="overflow-x-auto">
          <table class="min-w-full divide-y divide-ink-700 text-xs">
            <thead><tr><th class="table-head">Adapter</th><th class="table-head">Category</th><th class="table-head">Status</th><th class="table-head">Detail</th></tr></thead>
            <tbody class="divide-y divide-ink-800">
              <tr v-for="adapter in adapters" :key="adapter.key">
                <td class="table-cell">{{ adapter.name }}</td>
                <td class="table-cell">{{ titleCase(adapter.category) }}</td>
                <td class="table-cell"><StatusBadge :status="adapter.available ? 'connected' : 'not_configured'" /></td>
                <td class="table-cell text-slate-500">{{ adapter.message }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p class="mt-3 text-[11px] text-slate-500">
          Built-in HTTP, TLS and exposed-configuration checks run without external binaries. ZAP, Semgrep, Trivy, Gitleaks and
          Checkov require the tool on the worker host or a configured service URL.
        </p>
      </div>
    </template>

    <AppModal :open="modal" :title="`Configure ${editing?.name || 'integration'}`" @close="modal = false">
      <form class="space-y-3" @submit.prevent="save">
        <div v-if="formError" class="rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-700">{{ formError }}</div>
        <AppInput v-model="form.base_url" label="Endpoint URL" placeholder="http://zap:8080" />
        <div>
          <label class="field-label" for="integration-config">Configuration (JSON)</label>
          <textarea id="integration-config" v-model="form.config" rows="6" class="field font-mono text-xs" />
          <p class="mt-1 text-[10px] text-slate-500">Secret-like keys are replaced with a placeholder. Store real credentials in environment variables.</p>
        </div>
        <div class="flex justify-end gap-2"><AppButton variant="secondary" @click="modal = false">Cancel</AppButton><AppButton type="submit" :loading="busyId === editing?.id">Save</AppButton></div>
      </form>
    </AppModal>
  </div>
</template>
