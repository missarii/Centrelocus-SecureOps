<script setup lang="ts">
import { onMounted, ref } from 'vue'
import AppButton from '@/components/common/AppButton.vue'
import AppIcon from '@/components/common/AppIcon.vue'
import ErrorState from '@/components/common/ErrorState.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import { settingsApi } from '@/services/api'
import { apiErrorMessage } from '@/services/http'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import type { SecurityPolicy } from '@/types'
import { titleCase } from '@/utils/format'

const auth = useAuthStore()
const ui = useUiStore()

const system = ref<Record<string, any> | null>(null)
const policies = ref<SecurityPolicy[]>([])
const loading = ref(true)
const error = ref('')
const editing = ref<Record<string, string>>({})
const savingId = ref('')

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [systemResponse, policyResponse] = await Promise.all([settingsApi.system(), settingsApi.policies()])
    system.value = systemResponse.data
    policies.value = policyResponse.data
    editing.value = Object.fromEntries(policyResponse.data.map((policy) => [policy.id, JSON.stringify(policy.value)]))
  } catch (err) {
    error.value = apiErrorMessage(err)
  } finally {
    loading.value = false
  }
}

async function save(policy: SecurityPolicy) {
  savingId.value = policy.id
  try {
    let value: unknown
    try {
      value = JSON.parse(editing.value[policy.id])
    } catch {
      value = editing.value[policy.id]
    }
    await settingsApi.updatePolicy(policy.id, value)
    ui.success('Policy updated.')
    await load()
  } catch (err) {
    ui.error(apiErrorMessage(err))
  } finally {
    savingId.value = ''
  }
}

onMounted(load)
</script>

<template>
  <div>
    <PageHeader eyebrow="Administration" title="System settings" subtitle="Runtime configuration and security policies. Secret values are never displayed here.">
      <template #actions>
        <AppButton variant="secondary" icon="refresh" :loading="loading" @click="load">Reload</AppButton>
      </template>
    </PageHeader>

    <ErrorState v-if="error" :message="error" @retry="load" />
    <div v-else-if="loading" class="grid gap-4 lg:grid-cols-2">
      <div v-for="index in 2" :key="index" class="panel p-5"><div class="skeleton h-48 w-full" /></div>
    </div>
    <div v-else class="grid gap-4 lg:grid-cols-2">
      <div class="panel p-5">
        <div class="mb-3 flex items-center gap-2"><AppIcon name="server" :size="16" class="text-brand-700" /><h3 class="section-title">Platform information</h3></div>
        <dl class="space-y-2.5 text-xs">
          <div class="flex justify-between border-b border-ink-800 pb-2"><dt class="text-slate-500">Environment</dt><dd class="text-slate-800">{{ titleCase(String(system?.environment)) }}</dd></div>
          <div class="flex justify-between border-b border-ink-800 pb-2"><dt class="text-slate-500">Database</dt><dd class="text-slate-800">{{ system?.database }}</dd></div>
          <div class="flex justify-between border-b border-ink-800 pb-2"><dt class="text-slate-500">Background queue</dt><dd class="text-slate-800">{{ system?.celery_enabled ? 'Celery + Redis' : 'Local worker thread (development)' }}</dd></div>
          <div class="flex justify-between border-b border-ink-800 pb-2"><dt class="text-slate-500">Access token lifetime</dt><dd class="text-slate-800">{{ system?.access_token_minutes }} minutes</dd></div>
          <div class="flex justify-between border-b border-ink-800 pb-2"><dt class="text-slate-500">Refresh token lifetime</dt><dd class="text-slate-800">{{ system?.refresh_token_days }} days</dd></div>
          <div class="flex justify-between border-b border-ink-800 pb-2"><dt class="text-slate-500">Maximum upload</dt><dd class="text-slate-800">{{ Math.round((system?.max_upload_bytes || 0) / 1048576) }} MB</dd></div>
          <div class="flex justify-between"><dt class="text-slate-500">API version</dt><dd class="font-mono text-slate-800">{{ system?.api_version }}</dd></div>
        </dl>
        <div class="mt-4 rounded-lg border border-ink-700 bg-ink-900/50 p-3 text-[11px] text-slate-500">
          Authentication secrets, database credentials and scanner tokens are loaded from environment variables or a secrets
          manager. They are not editable from this page.
        </div>
      </div>

      <div class="panel p-5">
        <div class="mb-3 flex items-center gap-2"><AppIcon name="settings" :size="16" class="text-brand-700" /><h3 class="section-title">Security policies</h3></div>
        <div class="space-y-3">
          <div v-for="policy in policies" :key="policy.id" class="rounded-lg border border-ink-700 bg-ink-900/40 p-3">
            <div class="flex items-start justify-between gap-2">
              <div>
                <p class="font-mono text-[11px] text-slate-700">{{ policy.key }}</p>
                <p class="text-[10px] text-slate-500">{{ policy.description }} · {{ titleCase(policy.category) }}</p>
              </div>
              <input v-model="editing[policy.id]" class="field max-w-[140px] py-1 text-xs" :disabled="!auth.can('system.settings.manage')" />
            </div>
            <div class="mt-2 flex justify-end">
              <AppButton v-if="auth.can('system.settings.manage')" size="sm" variant="secondary" :loading="savingId === policy.id" @click="save(policy)">Save</AppButton>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>
