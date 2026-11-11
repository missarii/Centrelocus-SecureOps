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
import { remediationApi } from '@/services/api'
import { apiErrorMessage } from '@/services/http'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import type { FilterOptions, RemediationTask } from '@/types'
import { formatDate, timeAgo, titleCase } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const ui = useUiStore()

const task = ref<RemediationTask | null>(null)
const loading = ref(true)
const error = ref('')
const options = ref<(FilterOptions & { statuses?: string[] })>({})
const busy = ref(false)
const modal = ref<'submit' | 'review' | 'assign' | 'comment' | null>(null)
const submitForm = reactive({ evidence: '' })
const reviewForm = reactive({ action: 'approve', notes: '' })
const assignForm = reactive({ assigned_to: '' })
const commentForm = reactive({ body: '' })

const assigneeOptions = computed(() => (options.value.assignees || []).map((user) => ({ value: user.id, label: user.name })))
const isMine = computed(() => task.value?.assigned_to === auth.user?.id)
const canSubmit = computed(() => task.value && !['completed', 'rejected'].includes(task.value.status) && (isMine.value || auth.can('remediation.verify')))

async function load() {
  loading.value = true
  error.value = ''
  try {
    task.value = (await remediationApi.get(String(route.params.id))).data
  } catch (err) {
    error.value = apiErrorMessage(err)
  } finally {
    loading.value = false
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

async function updateStatus(status: string) {
  await run(() => remediationApi.update(String(route.params.id), { status }), 'Task updated.')
}

async function submitWork() {
  if (submitForm.evidence.trim().length < 10) {
    ui.error('Describe the work with at least 10 characters.')
    return
  }
  await run(() => remediationApi.submit(String(route.params.id), submitForm.evidence), 'Submitted for verification.')
}

async function review() {
  await run(() => remediationApi.review(String(route.params.id), reviewForm.action as 'approve' | 'reject', reviewForm.notes), 'Review recorded.')
}

async function assign() {
  if (!assignForm.assigned_to) {
    ui.error('Select an assignee.')
    return
  }
  await run(() => remediationApi.update(String(route.params.id), { assigned_to: assignForm.assigned_to }), 'Task reassigned.')
}

async function comment() {
  if (!commentForm.body.trim()) return
  await run(() => remediationApi.comment(String(route.params.id), commentForm.body), 'Comment added.')
}

onMounted(async () => {
  try { options.value = (await remediationApi.filterOptions()).data } catch { /* optional */ }
  await load()
})
</script>

<template>
  <div>
    <button class="mb-4 inline-flex items-center gap-1 text-xs text-slate-600 hover:text-slate-800" @click="router.push('/remediation')">
      <AppIcon name="arrow-left" :size="14" /> Remediation tasks
    </button>
    <ErrorState v-if="error" :message="error" @retry="load" />
    <div v-else-if="loading" class="panel p-6"><div class="skeleton h-52 w-full" /></div>
    <template v-else-if="task">
      <PageHeader :title="task.title" :eyebrow="`Task ${task.reference}`" :subtitle="`Linked finding: ${task.vulnerability_reference || '—'} · Due ${formatDate(task.due_date)}`">
        <template #actions>
          <AppButton v-if="auth.can('remediation.update')" variant="secondary" icon="user" @click="assignForm.assigned_to = task.assigned_to || ''; modal = 'assign'">Assign</AppButton>
          <AppButton v-if="canSubmit" icon="upload" @click="submitForm.evidence = task.implementation_evidence; modal = 'submit'">Submit remediation</AppButton>
          <AppButton v-if="auth.can('remediation.verify') && task.status === 'pending_verification'" variant="secondary" icon="shield-check" @click="reviewForm.action = 'approve'; reviewForm.notes = ''; modal = 'review'">Review</AppButton>
        </template>
      </PageHeader>

      <div class="mb-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
        <div class="panel p-4"><p class="text-[11px] uppercase tracking-wide text-slate-500">Status</p><div class="mt-2"><StatusBadge :status="task.status" /></div></div>
        <div class="panel p-4"><p class="text-[11px] uppercase tracking-wide text-slate-500">Priority</p><div class="mt-2"><SeverityBadge :severity="task.priority" /></div></div>
        <div class="panel p-4"><p class="text-[11px] uppercase tracking-wide text-slate-500">Assignee</p><p class="mt-1 text-sm text-slate-800">{{ task.assignee_name || 'Unassigned' }}</p></div>
        <div class="panel p-4"><p class="text-[11px] uppercase tracking-wide text-slate-500">Due date</p><p :class="['mt-1 text-sm', task.is_overdue ? 'text-red-700' : 'text-slate-800']">{{ formatDate(task.due_date) }}</p><p v-if="task.is_overdue" class="text-[10px] text-red-400">Overdue</p></div>
        <div class="panel p-4"><p class="text-[11px] uppercase tracking-wide text-slate-500">Submitted</p><p class="mt-1 text-sm text-slate-800">{{ formatDate(task.submitted_at, true) }}</p></div>
      </div>

      <div class="grid gap-4 lg:grid-cols-3">
        <div class="space-y-4 lg:col-span-2">
          <div class="panel p-5">
            <h3 class="section-title mb-3">Task detail</h3>
            <p class="whitespace-pre-line text-sm leading-relaxed text-slate-700">{{ task.description || 'No description.' }}</p>
            <div class="mt-4">
              <p class="text-[11px] uppercase tracking-wide text-slate-500">Implementation evidence</p>
              <p class="mt-1 whitespace-pre-line text-sm text-slate-700">{{ task.implementation_evidence || 'Not submitted yet.' }}</p>
            </div>
            <div v-if="task.verification_notes" class="mt-4">
              <p class="text-[11px] uppercase tracking-wide text-slate-500">Verification notes</p>
              <p class="mt-1 whitespace-pre-line text-sm text-slate-700">{{ task.verification_notes }}</p>
            </div>
          </div>
          <div class="panel p-5">
            <div class="mb-3 flex items-center justify-between">
              <h3 class="section-title">Comments</h3>
              <AppButton size="sm" variant="ghost" icon="plus" @click="commentForm.body = ''; modal = 'comment'">Add comment</AppButton>
            </div>
            <div v-if="task.comments?.length" class="space-y-3">
              <div v-for="item in task.comments" :key="item.id" class="rounded-lg border border-ink-700/70 bg-ink-900/50 p-3">
                <div class="flex justify-between"><p class="text-xs font-medium text-slate-700">{{ item.author_name }}</p><p class="text-[10px] text-slate-500">{{ timeAgo(item.created_at) }}</p></div>
                <p class="mt-1 whitespace-pre-line text-xs text-slate-600">{{ item.body }}</p>
              </div>
            </div>
            <p v-else class="text-xs text-slate-500">No comments yet.</p>
          </div>
        </div>
        <div class="space-y-4">
          <div class="panel p-5">
            <h3 class="section-title mb-2">Workflow</h3>
            <div class="flex flex-wrap gap-1.5">
              <span v-for="step in ['open','assigned','in_progress','pending_verification','completed','rejected','overdue']" :key="step" :class="['rounded px-1.5 py-0.5 text-[10px]', task.status === step ? 'bg-brand-500/20 text-brand-700' : 'bg-ink-800 text-slate-500']">{{ titleCase(step) }}</span>
            </div>
            <div v-if="canSubmit" class="mt-4 space-y-2">
              <AppButton size="sm" variant="secondary" block :disabled="task.status === 'in_progress'" @click="updateStatus('in_progress')">Mark in progress</AppButton>
              <AppButton size="sm" variant="secondary" block @click="submitForm.evidence = task.implementation_evidence; modal = 'submit'">Submit for verification</AppButton>
            </div>
          </div>
          <div class="panel p-5">
            <h3 class="section-title mb-2">Linked finding</h3>
            <RouterLink v-if="task.vulnerability_id" :to="`/vulnerabilities/${task.vulnerability_id}`" class="block rounded-lg border border-ink-700 bg-ink-900/50 p-3 hover:border-ink-500">
              <p class="font-mono text-[10px] text-slate-500">{{ task.vulnerability_reference }}</p>
              <p class="mt-1 text-xs text-slate-800">{{ task.vulnerability_title }}</p>
            </RouterLink>
          </div>
        </div>
      </div>

      <AppModal :open="modal === 'submit'" title="Submit remediation evidence" description="The analyst receives the task for verification. The vulnerability is not closed until verification passes." @close="modal = null">
        <form class="space-y-3" @submit.prevent="submitWork">
          <AppTextarea v-model="submitForm.evidence" label="What was changed?" :rows="5" required placeholder="Version bump, configuration change, deployment reference and verification steps." />
          <div class="flex justify-end gap-2"><AppButton variant="secondary" @click="modal = null">Cancel</AppButton><AppButton type="submit" :loading="busy">Submit</AppButton></div>
        </form>
      </AppModal>

      <AppModal :open="modal === 'review'" title="Review remediation" @close="modal = null">
        <form class="space-y-3" @submit.prevent="review">
          <AppSelect v-model="reviewForm.action" label="Decision" :include-placeholder="false" :options="[{ value: 'approve', label: 'Approve remediation' }, { value: 'reject', label: 'Reject and return to engineer' }]" />
          <AppTextarea v-model="reviewForm.notes" label="Notes" :rows="3" />
          <div class="flex justify-end gap-2"><AppButton variant="secondary" @click="modal = null">Cancel</AppButton><AppButton type="submit" :loading="busy">{{ reviewForm.action === 'approve' ? 'Approve' : 'Reject' }}</AppButton></div>
        </form>
      </AppModal>

      <AppModal :open="modal === 'assign'" title="Reassign task" size="sm" @close="modal = null">
        <form class="space-y-3" @submit.prevent="assign">
          <AppSelect v-model="assignForm.assigned_to" label="Assignee" :options="assigneeOptions" required />
          <div class="flex justify-end gap-2"><AppButton variant="secondary" @click="modal = null">Cancel</AppButton><AppButton type="submit" :loading="busy">Assign</AppButton></div>
        </form>
      </AppModal>

      <AppModal :open="modal === 'comment'" title="Add comment" size="sm" @close="modal = null">
        <form class="space-y-3" @submit.prevent="comment">
          <AppTextarea v-model="commentForm.body" label="Comment" :rows="4" required />
          <div class="flex justify-end gap-2"><AppButton variant="secondary" @click="modal = null">Cancel</AppButton><AppButton type="submit" :loading="busy">Add comment</AppButton></div>
        </form>
      </AppModal>
    </template>
  </div>
</template>
