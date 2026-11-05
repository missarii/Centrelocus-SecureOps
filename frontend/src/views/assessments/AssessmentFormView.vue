<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppButton from '@/components/common/AppButton.vue'
import AppIcon from '@/components/common/AppIcon.vue'
import AppInput from '@/components/common/AppInput.vue'
import AppSelect from '@/components/common/AppSelect.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import { assessmentsApi, assetsApi } from '@/services/api'
import { ApiError, apiErrorMessage } from '@/services/http'
import { useUiStore } from '@/stores/ui'
import type { Assessment, Asset } from '@/types'
import { titleCase } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const ui = useUiStore()

const editing = computed(() => Boolean(route.params.id))
const loading = ref(false)
const saving = ref(false)
const error = ref('')
const assets = ref<Asset[]>([])
const profiles = ref<{ id: string; name: string; description: string; categories: string[]; safe_mode: boolean }[]>([])
const categories = ref<Record<string, string>>({})
const adapters = ref<{ key: string; name: string; category: string; available: boolean; message: string }[]>([])

const form = reactive({
  name: '', asset_id: (route.query.asset as string) || '', profile_id: '', categories: ['web_security', 'api_security', 'ssl_tls'] as string[],
  schedule_type: 'none', cron_expression: '', safe_mode: true, requires_approval: false,
})
const errors = reactive<Record<string, string>>({})

const assetOptions = computed(() => assets.value.map((asset) => ({ value: asset.id, label: `${asset.name}${asset.scan_authorized ? '' : ' (not scan authorized)'}` })))
const profileOptions = computed(() => profiles.value.map((profile) => ({ value: profile.id, label: profile.name })))
const scheduleOptions = ['none', 'once', 'daily', 'weekly', 'monthly', 'cron'].map((value) => ({ value, label: titleCase(value) }))
const categoryEntries = computed(() => Object.entries(categories.value))

function toggleCategory(key: string) {
  form.categories = form.categories.includes(key) ? form.categories.filter((item) => item !== key) : [...form.categories, key]
}

function applyProfile() {
  const profile = profiles.value.find((item) => item.id === form.profile_id)
  if (profile) {
    form.categories = [...profile.categories]
    form.safe_mode = profile.safe_mode
  }
}

async function load() {
  loading.value = true
  try {
    const [assetResponse, catalog, profileResponse] = await Promise.all([
      assetsApi.list({ per_page: 100 }), assessmentsApi.adapters(), assessmentsApi.profiles(),
    ])
    assets.value = assetResponse.data
    categories.value = catalog.data.categories
    adapters.value = catalog.data.adapters
    profiles.value = profileResponse.data
    if (editing.value) {
      const assessment: Assessment = (await assessmentsApi.get(String(route.params.id))).data
      Object.assign(form, {
        name: assessment.name, asset_id: assessment.asset_id, profile_id: assessment.profile_id || '',
        categories: assessment.categories, schedule_type: assessment.schedule_type,
        cron_expression: assessment.cron_expression || '', safe_mode: assessment.safe_mode,
        requires_approval: assessment.requires_approval,
      })
    } else if (route.query.profile) {
      form.profile_id = String(route.query.profile)
      applyProfile()
    }
  } catch (err) {
    error.value = apiErrorMessage(err)
  } finally {
    loading.value = false
  }
}

async function save() {
  error.value = ''
  Object.keys(errors).forEach((key) => delete errors[key])
  if (form.name.trim().length < 3) errors.name = 'Give the assessment a name of at least 3 characters.'
  if (!form.asset_id) errors.asset_id = 'Select the asset to assess.'
  if (!form.categories.length) errors.categories = 'Select at least one check category.'
  if (Object.keys(errors).length) return
  saving.value = true
  try {
    const payload = {
      name: form.name, asset_id: form.asset_id, profile_id: form.profile_id || null,
      categories: form.categories, schedule_type: form.schedule_type,
      cron_expression: form.schedule_type === 'cron' ? form.cron_expression : null,
      safe_mode: form.safe_mode, requires_approval: form.requires_approval,
    }
    const response = editing.value
      ? await assessmentsApi.update(String(route.params.id), payload)
      : await assessmentsApi.create(payload)
    ui.success(editing.value ? 'Assessment updated.' : 'Assessment created.')
    router.push(`/assessments/${response.data.id}`)
  } catch (err) {
    if (err instanceof ApiError && Object.keys(err.errors).length) {
      Object.entries(err.errors).forEach(([field, messages]) => (errors[field] = messages[0]))
      error.value = err.message
    } else {
      error.value = apiErrorMessage(err)
    }
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<template>
  <div>
    <button class="mb-4 inline-flex items-center gap-1 text-xs text-slate-600 hover:text-slate-800" @click="router.push('/assessments')">
      <AppIcon name="arrow-left" :size="14" /> Assessments
    </button>
    <PageHeader :title="editing ? 'Edit assessment' : 'New security assessment'" subtitle="Assessments only run against assets that are explicitly marked as scan authorized. Safe mode avoids disruptive checks.">
      <template #actions>
        <AppButton variant="secondary" @click="router.push('/assessments')">Cancel</AppButton>
        <AppButton :loading="saving" icon="check" @click="save">{{ editing ? 'Save changes' : 'Create assessment' }}</AppButton>
      </template>
    </PageHeader>

    <div v-if="error" class="mb-4 rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-700">{{ error }}</div>
    <div v-if="loading" class="panel p-6"><div class="skeleton h-64 w-full" /></div>
    <div v-else class="grid gap-4 lg:grid-cols-3">
      <div class="panel space-y-4 p-5 lg:col-span-2">
        <AppInput v-model="form.name" label="Assessment name" :error="errors.name" placeholder="Atlas production baseline" required />
        <AppSelect v-model="form.asset_id" label="Target asset" :options="assetOptions" :error="errors.asset_id" required />
        <AppSelect v-model="form.profile_id" label="Assessment profile" :options="profileOptions" placeholder="Custom selection" @update:model-value="applyProfile" />
        <div>
          <p class="field-label">Check categories <span class="text-red-400">*</span></p>
          <div class="grid gap-2 sm:grid-cols-2">
            <label v-for="[key, label] in categoryEntries" :key="key" class="flex items-start gap-2 rounded-lg border border-ink-700 bg-ink-900/40 p-2.5 text-xs">
              <input type="checkbox" :checked="form.categories.includes(key)" class="mt-0.5 rounded border-ink-500 bg-ink-800" @change="toggleCategory(key)" />
              <span>
                <span class="block text-slate-800">{{ label }}</span>
                <span class="text-[10px] text-slate-500">{{ adapters.filter((a) => a.category === key).map((a) => a.name).join(', ') || 'Adapter not installed' }}</span>
              </span>
            </label>
          </div>
          <p v-if="errors.categories" class="mt-1 text-xs text-red-700">{{ errors.categories }}</p>
        </div>
        <div class="grid gap-3 sm:grid-cols-2">
          <AppSelect v-model="form.schedule_type" label="Schedule" :options="scheduleOptions" :include-placeholder="false" />
          <AppInput v-if="form.schedule_type === 'cron'" v-model="form.cron_expression" label="Cron expression" placeholder="0 2 * * 1" hint="UTC. Example: 0 2 * * 1 = Mondays at 02:00." />
        </div>
        <label class="flex items-start gap-2 rounded-lg border border-ink-600 bg-ink-900/60 p-3 text-xs text-slate-700">
          <input v-model="form.safe_mode" type="checkbox" class="mt-0.5" />
          <span>Safe mode: passive, non-destructive checks only. This is the default and recommended setting.</span>
        </label>
        <label class="flex items-start gap-2 rounded-lg border border-ink-600 bg-ink-900/60 p-3 text-xs text-slate-700">
          <input v-model="form.requires_approval" type="checkbox" class="mt-0.5" />
          <span>Require a second approver before each job runs (recommended for production targets).</span>
        </label>
        <div v-if="!form.safe_mode" class="rounded-lg border border-yellow-500/40 bg-yellow-500/10 p-3 text-xs text-yellow-800">
          Safe mode is disabled. Use this only for explicitly approved, non-production targets. A second approver is required.
        </div>
      </div>
      <div class="space-y-4">
        <div class="panel p-5">
          <h3 class="section-title mb-2">Safety guardrails</h3>
          <ul class="space-y-2 text-xs text-slate-600">
            <li>• Only registered, active assets can be targeted.</li>
            <li>• Scan authorization must be recorded on the asset.</li>
            <li>• Jobs run in background workers, never in the API request.</li>
            <li>• No exploitation or destructive test is executed.</li>
            <li>• Timeouts and rate limits apply to HTTP checks.</li>
            <li>• Missing scanner binaries are reported as skipped, never faked.</li>
          </ul>
        </div>
        <div class="panel p-5">
          <h3 class="section-title mb-2">Adapter availability</h3>
          <div class="space-y-1.5">
            <div v-for="adapter in adapters" :key="adapter.key" class="flex items-center justify-between gap-2 text-[11px]">
              <span class="text-slate-700">{{ adapter.name }}</span>
              <span :class="adapter.available ? 'text-emerald-700' : 'text-slate-500'">{{ adapter.available ? 'ready' : 'unavailable' }}</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>
