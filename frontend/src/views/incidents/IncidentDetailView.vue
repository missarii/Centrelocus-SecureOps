<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppButton from '@/components/common/AppButton.vue'
import AppIcon from '@/components/common/AppIcon.vue'
import AppInput from '@/components/common/AppInput.vue'
import AppModal from '@/components/common/AppModal.vue'
import AppSelect from '@/components/common/AppSelect.vue'
import AppTextarea from '@/components/common/AppTextarea.vue'
import ErrorState from '@/components/common/ErrorState.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import SeverityBadge from '@/components/common/SeverityBadge.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import { incidentsApi } from '@/services/api'
import { apiErrorMessage } from '@/services/http'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import type { FilterOptions, Incident } from '@/types'
import { formatBytes, formatDate, titleCase, timeAgo } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const ui = useUiStore()

const incident = ref<Incident | null>(null)
const loading = ref(true)
const error = ref('')
const options = ref<FilterOptions>({})
const busy = ref(false)
const modal = ref<'assign' | 'escalate' | 'status' | 'comment' | 'resolution' | null>(null)

const assignForm = reactive({ assigned_analyst: '' })
const escalateForm = reactive({ reason: '', severity: 'high' })
const statusForm = reactive({ status: '', note: '', resolution: '' })
const commentForm = reactive({ body: '', internal: false })
const resolutionForm = reactive({ root_cause: '', resolution: '', post_incident_report: '' })
const attachmentFile = ref<File | null>(null)

const TRANSITIONS: Record<string, string[]> = {
  detected: ['registered'],
  registered: ['triaged', 'investigating'],
  triaged: ['assigned', 'investigating', 'closed'],
  assigned: ['investigating', 'closed'],
  investigating: ['contained', 'closed'],
  contained: ['eradicating', 'recovering', 'investigating'],
  eradicating: ['recovering'],
  recovering: ['verification', 'contained'],
  verification: ['closed', 'investigating'],
  closed: ['investigating'],
}

const analystOptions = computed(() => (options.value.analysts || []).map((user) => ({ value: user.id, label: user.name })))
const nextStatuses = computed(() => (incident.value ? TRANSITIONS[incident.value.status] || [] : []).map((status) => ({ value: status, label: titleCase(status) })))
const severityOptions = ['critical', 'high', 'medium', 'low', 'informational'].map((value) => ({ value, label: titleCase(value) }))

async function load() {
  loading.value = true
  error.value = ''
  try {
    incident.value = (await incidentsApi.get(String(route.params.id))).data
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
    // Assignment options are optional.
  }
}

async function run(action: () => Promise<unknown>, message: string) {
  busy.value = true
  try {
    await action()
    ui.success(message)
    modal.value = null
    await load()
  } catch (err) {
    ui.error(apiErrorMessage(err))
  } finally {
    busy.value = false
  }
}

function openStatus(status = '') {
  statusForm.status = status
  statusForm.note = ''
  statusForm.resolution = ''
  modal.value = 'status'
}

async function submitStatus() {
  if (!statusForm.status) {
    ui.error('Select the next status.')
    return
  }
  await run(
    () => incidentsApi.setStatus(String(route.params.id), {
      status: statusForm.status, note: statusForm.note, resolution: statusForm.resolution,
    }),
    'Incident status updated.',
  )
}

async function toggleChecklist(index: number) {
  if (!incident.value) return
  const items = incident.value.response_checklist.map((item, position) =>
    position === index ? { ...item, done: !item.done } : item,
  )
  incident.value.response_checklist = items
  try {
    await incidentsApi.update(incident.value.id, { response_checklist: items })
  } catch (err) {
    ui.error(apiErrorMessage(err))
  }
}

function onAttachment(event: Event) {
  attachmentFile.value = (event.target as HTMLInputElement).files?.[0] || null
}

async function uploadAttachment() {
  if (!attachmentFile.value) {
    ui.error('Choose a file first.')
    return
  }
  const form = new FormData()
  form.append('file', attachmentFile.value)
  await run(() => incidentsApi.upload(String(route.params.id), form), 'Evidence attached.')
  attachmentFile.value = null
}

async function saveResolution() {
  await run(() => incidentsApi.update(String(route.params.id), { ...resolutionForm }), 'Incident record updated.')
}

async function submitComment() {
  if (!commentForm.body.trim()) {
    ui.error('Write a comment first.')
    return
  }
  await run(() => incidentsApi.comment(String(route.params.id), commentForm.body, commentForm.internal), 'Comment added.')
  commentForm.body = ''
}

function openComment(internal = false) {
  commentForm.internal = internal
  commentForm.body = ''
  modal.value = 'comment'
}

onMounted(() => {
  loadOptions()
  load()
})
</script>

<template>
  <div>
    <button class="mb-4 inline-flex items-center gap-1 text-xs text-slate-600 hover:text-slate-800" @click="router.push('/incidents')">
      <AppIcon name="arrow-left" :size="14" /> Security incidents
    </button>

    <ErrorState v-if="error" :message="error" @retry="load" />
    <div v-else-if="loading" class="space-y-4">
      <div class="panel p-6"><div class="skeleton h-7 w-2/3" /><div class="skeleton mt-3 h-4 w-1/3" /></div>
      <div class="panel p-6"><div class="skeleton h-56 w-full" /></div>
    </div>
    <template v-else-if="incident">
      <PageHeader :title="incident.title" :eyebrow="`Incident ${incident.reference}`" :subtitle="`${titleCase(incident.category)} · ${incident.affected_asset_name || 'Asset unknown'} · Detected ${formatDate(incident.detected_at, true)}`">
        <template #actions>
          <AppButton v-if="auth.can('incidents.assign')" variant="secondary" icon="user" @click="assignForm.assigned_analyst = incident.assigned_analyst || ''; modal = 'assign'">Assign</AppButton>
          <AppButton v-if="auth.can('incidents.escalate')" variant="secondary" icon="alert-triangle" @click="escalateForm.reason = ''; modal = 'escalate'">Escalate</AppButton>
          <AppButton v-if="auth.can('incidents.update') && nextStatuses.length" icon="arrow-right" @click="openStatus()">Change status</AppButton>
        </template>
      </PageHeader>

      <div class="mb-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
        <div class="panel p-4"><p class="text-[11px] uppercase tracking-wide text-slate-500">Status</p><div class="mt-2"><StatusBadge :status="incident.status" /></div></div>
        <div class="panel p-4"><p class="text-[11px] uppercase tracking-wide text-slate-500">Severity</p><div class="mt-2"><SeverityBadge :severity="incident.severity" /></div></div>
        <div class="panel p-4"><p class="text-[11px] uppercase tracking-wide text-slate-500">Priority</p><p class="mt-1 font-mono text-lg uppercase text-slate-800">{{ incident.priority }}</p></div>
        <div class="panel p-4"><p class="text-[11px] uppercase tracking-wide text-slate-500">Analyst</p><p class="mt-1 text-sm text-slate-800">{{ incident.analyst_name || 'Unassigned' }}</p></div>
        <div class="panel p-4"><p class="text-[11px] uppercase tracking-wide text-slate-500">SLA due</p><p :class="['mt-1 text-sm', incident.is_overdue ? 'text-red-700' : 'text-slate-800']">{{ formatDate(incident.sla_due_at, true) }}</p><p v-if="incident.is_overdue" class="text-[10px] text-red-400">SLA breached</p></div>
      </div>

      <div class="grid gap-4 lg:grid-cols-3">
        <div class="space-y-4 lg:col-span-2">
          <div class="panel p-5">
            <div class="mb-3 flex items-center justify-between">
              <h3 class="section-title">Incident investigation</h3>
              <AppButton v-if="auth.can('incidents.update')" size="sm" variant="ghost" icon="edit" @click="resolutionForm.root_cause = incident.root_cause; resolutionForm.resolution = incident.resolution; resolutionForm.post_incident_report = incident.post_incident_report || ''; modal = 'resolution'">Update record</AppButton>
            </div>
            <p class="whitespace-pre-line text-sm leading-relaxed text-slate-700">{{ incident.description || 'No description recorded.' }}</p>
            <dl class="mt-4 grid gap-4 sm:grid-cols-2">
              <div><dt class="text-[11px] uppercase tracking-wide text-slate-500">Root cause</dt><dd class="mt-1 whitespace-pre-line text-sm text-slate-700">{{ incident.root_cause || 'Not recorded yet.' }}</dd></div>
              <div><dt class="text-[11px] uppercase tracking-wide text-slate-500">Resolution</dt><dd class="mt-1 whitespace-pre-line text-sm text-slate-700">{{ incident.resolution || 'Not recorded yet.' }}</dd></div>
              <div><dt class="text-[11px] uppercase tracking-wide text-slate-500">Detection source</dt><dd class="mt-1 text-sm text-slate-700">{{ incident.detection_source }}</dd></div>
              <div><dt class="text-[11px] uppercase tracking-wide text-slate-500">Reporter</dt><dd class="mt-1 text-sm text-slate-700">{{ incident.reported_by_name || 'System' }}</dd></div>
              <div v-if="incident.post_incident_report" class="sm:col-span-2"><dt class="text-[11px] uppercase tracking-wide text-slate-500">Post-incident report</dt><dd class="mt-1 whitespace-pre-line text-sm text-slate-700">{{ incident.post_incident_report }}</dd></div>
            </dl>
          </div>

          <div class="panel p-5">
            <h3 class="section-title mb-3">Response checklist</h3>
            <div class="space-y-2">
              <label v-for="(item, index) in incident.response_checklist" :key="index" class="flex items-center gap-2.5 rounded-md border border-ink-700/60 bg-ink-900/40 px-3 py-2 text-xs">
                <input type="checkbox" :checked="item.done" :disabled="!auth.can('incidents.update')" class="rounded border-ink-500 bg-ink-800" @change="toggleChecklist(index)" />
                <span :class="item.done ? 'text-slate-500 line-through' : 'text-slate-700'">{{ item.item }}</span>
              </label>
            </div>
          </div>

          <div class="panel p-5">
            <h3 class="section-title mb-3">Evidence and attachments</h3>
            <div v-if="incident.attachments?.length" class="space-y-2">
              <div v-for="file in incident.attachments" :key="file.id" class="flex items-center justify-between gap-3 rounded-lg border border-ink-700/70 bg-ink-900/50 p-3">
                <div class="min-w-0">
                  <p class="truncate text-xs text-slate-800">{{ file.original_name }}</p>
                  <p class="text-[10px] text-slate-500">{{ formatBytes(file.size_bytes) }} · {{ file.uploaded_by_name }} · {{ formatDate(file.created_at, true) }}</p>
                </div>
                <button class="rounded border border-ink-600 px-2 py-1 text-[11px] text-slate-700 hover:bg-ink-800" @click="incidentsApi.downloadAttachment(file.id)">Download</button>
              </div>
            </div>
            <p v-else class="text-xs text-slate-500">No attachments yet.</p>
            <div v-if="auth.can('incidents.update')" class="mt-3 flex flex-wrap items-center gap-2">
              <input type="file" class="field max-w-xs text-xs file:mr-2 file:rounded file:border-0 file:bg-ink-700 file:px-2 file:py-1 file:text-xs file:text-slate-800" @change="onAttachment" />
              <AppButton size="sm" variant="secondary" icon="upload" :loading="busy" @click="uploadAttachment">Upload evidence</AppButton>
            </div>
          </div>

          <div class="panel p-5">
            <div class="mb-3 flex items-center justify-between">
              <h3 class="section-title">Comments</h3>
              <AppButton v-if="auth.can('incidents.comment')" size="sm" variant="ghost" icon="plus" @click="openComment()">Add comment</AppButton>
            </div>
            <div v-if="incident.comments?.length" class="space-y-3">
              <div v-for="comment in incident.comments" :key="comment.id" class="rounded-lg border border-ink-700/70 bg-ink-900/50 p-3">
                <div class="flex items-center justify-between gap-2">
                  <p class="text-xs font-medium text-slate-700">{{ comment.author_name }} <span v-if="comment.internal" class="ml-1 rounded bg-yellow-500/10 px-1.5 py-0.5 text-[10px] text-yellow-800">internal</span></p>
                  <p class="text-[10px] text-slate-500">{{ timeAgo(comment.created_at) }}</p>
                </div>
                <p class="mt-1.5 whitespace-pre-line text-xs text-slate-600">{{ comment.body }}</p>
              </div>
            </div>
            <p v-else class="text-xs text-slate-500">No comments recorded.</p>
          </div>
        </div>

        <div class="space-y-4">
          <div class="panel p-5">
            <h3 class="section-title mb-3">Incident timeline</h3>
            <ol class="relative space-y-4 border-l border-ink-700 pl-4">
              <li v-for="event in incident.timeline" :key="event.id" class="relative">
                <span class="absolute -left-[21px] top-1 h-2.5 w-2.5 rounded-full border border-brand-400 bg-ink-900" />
                <p class="text-xs text-slate-700">{{ event.description }}</p>
                <p class="mt-0.5 text-[10px] text-slate-500">{{ event.actor_name }} · {{ formatDate(event.created_at, true) }}</p>
              </li>
            </ol>
          </div>
          <div class="panel p-5">
            <h3 class="section-title mb-2">Lifecycle</h3>
            <div class="flex flex-wrap gap-1.5">
              <span v-for="step in ['detected','registered','triaged','assigned','investigating','contained','eradicating','recovering','verification','closed']" :key="step"
                :class="['rounded px-1.5 py-0.5 text-[10px]', incident.status === step ? 'bg-brand-500/20 text-brand-700' : 'bg-ink-800 text-slate-500']">
                {{ titleCase(step) }}
              </span>
            </div>
            <dl class="mt-4 space-y-2 text-xs">
              <div class="flex justify-between"><dt class="text-slate-500">Contained</dt><dd class="text-slate-700">{{ formatDate(incident.contained_at, true) }}</dd></div>
              <div class="flex justify-between"><dt class="text-slate-500">Resolved</dt><dd class="text-slate-700">{{ formatDate(incident.resolved_at, true) }}</dd></div>
              <div class="flex justify-between"><dt class="text-slate-500">Closed</dt><dd class="text-slate-700">{{ formatDate(incident.closed_at, true) }}</dd></div>
            </dl>
          </div>
        </div>
      </div>

      <AppModal :open="modal === 'assign'" title="Assign incident" size="sm" @close="modal = null">
        <form class="space-y-3" @submit.prevent="run(() => incidentsApi.assign(incident!.id, assignForm.assigned_analyst), 'Incident assigned.')">
          <AppSelect v-model="assignForm.assigned_analyst" label="Analyst" :options="analystOptions" required />
          <div class="flex justify-end gap-2"><AppButton variant="secondary" @click="modal = null">Cancel</AppButton><AppButton type="submit" :loading="busy">Assign</AppButton></div>
        </form>
      </AppModal>

      <AppModal :open="modal === 'escalate'" title="Escalate incident" @close="modal = null">
        <form class="space-y-3" @submit.prevent="run(() => incidentsApi.escalate(incident!.id, escalateForm.reason, escalateForm.severity), 'Incident escalated.')">
          <AppSelect v-model="escalateForm.severity" label="Raise severity to" :options="severityOptions" :include-placeholder="false" />
          <AppTextarea v-model="escalateForm.reason" label="Reason" :rows="3" required />
          <div class="flex justify-end gap-2"><AppButton variant="secondary" @click="modal = null">Cancel</AppButton><AppButton type="submit" :loading="busy">Escalate</AppButton></div>
        </form>
      </AppModal>

      <AppModal :open="modal === 'status'" title="Advance incident" :description="`Allowed from ${titleCase(incident.status)}: ${nextStatuses.map((item) => item.label).join(', ') || 'none'}`" @close="modal = null">
        <form class="space-y-3" @submit.prevent="submitStatus">
          <AppSelect v-model="statusForm.status" label="Next status" :options="nextStatuses" required />
          <AppTextarea v-model="statusForm.note" label="Transition note" :rows="2" />
          <AppTextarea v-if="statusForm.status === 'closed'" v-model="statusForm.resolution" label="Resolution summary" :rows="3" required />
          <div class="flex justify-end gap-2"><AppButton variant="secondary" @click="modal = null">Cancel</AppButton><AppButton type="submit" :loading="busy">Update status</AppButton></div>
        </form>
      </AppModal>

      <AppModal :open="modal === 'comment'" title="Add comment" size="sm" @close="modal = null">
        <form class="space-y-3" @submit.prevent="submitComment">
          <AppTextarea v-model="commentForm.body" label="Comment" :rows="4" required />
          <label class="flex items-center gap-2 text-xs text-slate-700"><input v-model="commentForm.internal" type="checkbox" /> Internal note</label>
          <div class="flex justify-end gap-2"><AppButton variant="secondary" @click="modal = null">Cancel</AppButton><AppButton type="submit" :loading="busy">Add comment</AppButton></div>
        </form>
      </AppModal>

      <AppModal :open="modal === 'resolution'" title="Update incident record" size="lg" @close="modal = null">
        <form class="space-y-3" @submit.prevent="saveResolution">
          <AppTextarea v-model="resolutionForm.root_cause" label="Root cause" :rows="3" />
          <AppTextarea v-model="resolutionForm.resolution" label="Resolution summary" :rows="3" />
          <AppTextarea v-model="resolutionForm.post_incident_report" label="Post-incident report" :rows="4" />
          <div class="flex justify-end gap-2"><AppButton variant="secondary" @click="modal = null">Cancel</AppButton><AppButton type="submit" :loading="busy">Save</AppButton></div>
        </form>
      </AppModal>
    </template>
  </div>
</template>
