<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import AppButton from '@/components/common/AppButton.vue'
import AppIcon from '@/components/common/AppIcon.vue'
import AppPagination from '@/components/common/AppPagination.vue'
import AppSelect from '@/components/common/AppSelect.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import ErrorState from '@/components/common/ErrorState.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import SeverityBadge from '@/components/common/SeverityBadge.vue'
import { notificationsApi } from '@/services/api'
import { apiErrorMessage } from '@/services/http'
import { useNotificationStore } from '@/stores/notifications'
import { useUiStore } from '@/stores/ui'
import type { NotificationItem, NotificationPreference, PaginationMeta } from '@/types'
import { formatDate, timeAgo } from '@/utils/format'

const router = useRouter()
const notificationStore = useNotificationStore()
const ui = useUiStore()

const items = ref<NotificationItem[]>([])
const meta = ref<PaginationMeta | null>(null)
const preference = ref<NotificationPreference>({ in_app: true, email: false, min_severity: 'medium' })
const loading = ref(true)
const error = ref('')
const unreadOnly = ref(false)
const page = ref(1)
const savingPrefs = ref(false)

const unreadCount = computed(() => meta.value?.unread_count ?? notificationStore.unread)
const severityOptions = ['informational', 'low', 'medium', 'high', 'critical'].map((value) => ({ value, label: value[0].toUpperCase() + value.slice(1) }))

async function load() {
  loading.value = true
  error.value = ''
  try {
    const response = await notificationsApi.list({ page: page.value, per_page: 20, unread: unreadOnly.value ? 'true' : undefined })
    items.value = response.data
    meta.value = response.meta
    notificationStore.unread = Number(response.meta?.unread_count ?? 0)
  } catch (err) {
    error.value = apiErrorMessage(err)
  } finally {
    loading.value = false
  }
}

async function markRead(item: NotificationItem) {
  if (item.is_read) {
    if (item.link) router.push(item.link)
    return
  }
  try {
    await notificationsApi.markRead(item.id)
    item.is_read = true
    notificationStore.unread = Math.max(0, notificationStore.unread - 1)
    if (item.link) router.push(item.link)
  } catch (err) {
    ui.error(apiErrorMessage(err))
  }
}

async function markAll() {
  try {
    const response = await notificationsApi.markAllRead()
    ui.success(`${response.data.updated} notification(s) marked as read.`)
    notificationStore.unread = 0
    await load()
  } catch (err) {
    ui.error(apiErrorMessage(err))
  }
}

async function savePreferences() {
  savingPrefs.value = true
  try {
    const response = await notificationsApi.updatePreferences(preference.value)
    preference.value = response.data
    ui.success('Notification preferences saved.')
  } catch (err) {
    ui.error(apiErrorMessage(err))
  } finally {
    savingPrefs.value = false
  }
}

onMounted(async () => {
  try { preference.value = (await notificationsApi.preferences()).data } catch { /* defaults */ }
  await load()
})
</script>

<template>
  <div>
    <PageHeader eyebrow="Administration" title="Notifications" subtitle="Security alerts for your account. Severity rules decide which events reach you.">
      <template #actions>
        <AppButton v-if="unreadCount" variant="secondary" icon="check" @click="markAll">Mark all read</AppButton>
        <AppButton variant="secondary" icon="refresh" :loading="loading" @click="load">Refresh</AppButton>
      </template>
    </PageHeader>

    <div class="grid gap-4 lg:grid-cols-3">
      <div class="lg:col-span-2">
        <div class="mb-3 flex items-center justify-between">
          <p class="text-xs text-slate-600">{{ unreadCount }} unread notification(s)</p>
          <label class="flex items-center gap-2 text-xs text-slate-600"><input v-model="unreadOnly" type="checkbox" @change="page = 1; load()" /> Unread only</label>
        </div>
        <ErrorState v-if="error" :message="error" @retry="load" />
        <div v-else-if="loading" class="space-y-2">
          <div v-for="index in 5" :key="index" class="panel p-4"><div class="skeleton h-4 w-1/3" /><div class="skeleton mt-2 h-3 w-2/3" /></div>
        </div>
        <div v-else-if="items.length === 0" class="panel">
          <EmptyState title="No notifications" message="You are all caught up. New security alerts will appear here." icon="bell" />
        </div>
        <div v-else class="space-y-2">
          <button
            v-for="item in items" :key="item.id"
            :class="['panel w-full p-4 text-left transition-colors hover:border-ink-500', item.is_read ? 'opacity-70' : 'border-brand-500/30']"
            @click="markRead(item)"
          >
            <div class="flex items-start justify-between gap-3">
              <div class="flex items-start gap-2.5">
                <span :class="['mt-1 h-2 w-2 shrink-0 rounded-full', item.is_read ? 'bg-slate-600' : 'bg-brand-400']" />
                <div>
                  <p class="text-sm font-medium text-slate-900">{{ item.title }}</p>
                  <p class="mt-0.5 text-xs text-slate-600">{{ item.message }}</p>
                  <p class="mt-1 text-[10px] text-slate-500">{{ formatDate(item.created_at, true) }} · {{ timeAgo(item.created_at) }}</p>
                </div>
              </div>
              <SeverityBadge :severity="item.severity" />
            </div>
          </button>
        </div>
        <div v-if="meta && items.length" class="panel mt-3">
          <AppPagination :page="meta.page" :pages="meta.pages" :total="meta.total" :per-page="meta.per_page" @update:page="(p) => { page = p; load() }" />
        </div>
      </div>

      <div class="panel h-fit p-5">
        <h3 class="section-title mb-3">Notification preferences</h3>
        <div class="space-y-3">
          <label class="flex items-center justify-between gap-2 text-xs text-slate-700">
            In-app notifications
            <input v-model="preference.in_app" type="checkbox" />
          </label>
          <label class="flex items-center justify-between gap-2 text-xs text-slate-700">
            Email notifications
            <input v-model="preference.email" type="checkbox" />
          </label>
          <AppSelect v-model="preference.min_severity" label="Minimum severity" :options="severityOptions" :include-placeholder="false" />
          <p class="text-[11px] text-slate-500">Email delivery requires SMTP configuration on the server. The platform never sends credentials by email.</p>
          <AppButton size="sm" :loading="savingPrefs" @click="savePreferences">Save preferences</AppButton>
        </div>
        <div class="mt-5 border-t border-ink-700 pt-4 text-[11px] text-slate-500">
          <p class="mb-1 flex items-center gap-1 font-medium text-slate-600"><AppIcon name="info" :size="13" /> Delivery</p>
          <p>Failed email attempts are logged without message content. Webhook delivery is best-effort.</p>
        </div>
      </div>
    </div>
  </div>
</template>
