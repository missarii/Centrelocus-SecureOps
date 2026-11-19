<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import AppButton from '@/components/common/AppButton.vue'
import AppIcon from '@/components/common/AppIcon.vue'
import AppInput from '@/components/common/AppInput.vue'
import AppModal from '@/components/common/AppModal.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import { authApi } from '@/services/api'
import { ApiError, apiErrorMessage } from '@/services/http'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import { formatDate, initials, titleCase } from '@/utils/format'

const auth = useAuthStore()
const ui = useUiStore()

const profile = reactive({ full_name: '', department: '', job_title: '' })
const passwordForm = reactive({ current_password: '', new_password: '', confirm: '' })
const passwordError = ref('')
const savingProfile = ref(false)
const savingPassword = ref(false)
const sessions = ref<{ id: string; user_agent: string; ip_address: string; created_at: string; expires_at: string }[]>([])
const mfaModal = ref(false)
const mfaSetup = ref<{ secret: string; otpauth_uri: string } | null>(null)
const mfaCode = ref('')
const disableForm = reactive({ password: '', code: '' })
const disableOpen = ref(false)

const permissions = computed(() => auth.user?.permissions || [])

async function load() {
  const user = await auth.fetchMe(true)
  if (user) {
    profile.full_name = user.full_name
    profile.department = user.department
    profile.job_title = user.job_title
  }
  try { sessions.value = (await authApi.sessions()).data } catch { /* sessions optional */ }
}

async function saveProfile() {
  savingProfile.value = true
  try {
    const response = await authApi.updateProfile(profile)
    auth.updateUser(response.data)
    ui.success('Profile updated.')
  } catch (err) {
    ui.error(apiErrorMessage(err))
  } finally {
    savingProfile.value = false
  }
}

async function changePassword() {
  passwordError.value = ''
  if (passwordForm.new_password.length < 12) {
    passwordError.value = 'Use at least 12 characters.'
    return
  }
  if (passwordForm.new_password !== passwordForm.confirm) {
    passwordError.value = 'Passwords do not match.'
    return
  }
  savingPassword.value = true
  try {
    await authApi.changePassword(passwordForm.current_password, passwordForm.new_password)
    passwordForm.current_password = ''
    passwordForm.new_password = ''
    passwordForm.confirm = ''
    ui.success('Password changed. Other sessions were revoked.')
    sessions.value = (await authApi.sessions()).data
  } catch (err) {
    passwordError.value = err instanceof ApiError && Object.keys(err.errors).length
      ? Object.values(err.errors).flat().join(' ')
      : apiErrorMessage(err)
  } finally {
    savingPassword.value = false
  }
}

async function revokeSession(id: string) {
  try {
    await authApi.revokeSession(id)
    ui.success('Session revoked.')
    sessions.value = (await authApi.sessions()).data
  } catch (err) {
    ui.error(apiErrorMessage(err))
  }
}

async function startMfa() {
  try {
    mfaSetup.value = (await authApi.setupMfa()).data
    mfaCode.value = ''
    mfaModal.value = true
  } catch (err) {
    ui.error(apiErrorMessage(err))
  }
}

async function confirmMfa() {
  try {
    await authApi.verifyMfa(mfaCode.value)
    ui.success('Multi-factor authentication enabled.')
    mfaModal.value = false
    await auth.fetchMe(true)
  } catch (err) {
    ui.error(apiErrorMessage(err))
  }
}

async function disableMfa() {
  try {
    await authApi.disableMfa(disableForm.password, disableForm.code)
    ui.success('Multi-factor authentication disabled.')
    disableOpen.value = false
    await auth.fetchMe(true)
  } catch (err) {
    ui.error(apiErrorMessage(err))
  }
}

onMounted(load)
</script>

<template>
  <div>
    <PageHeader eyebrow="Account" title="My profile" subtitle="Your identity, sessions, authentication factors and effective permissions." />

    <div class="grid gap-4 lg:grid-cols-3">
      <div class="space-y-4 lg:col-span-2">
        <div class="panel p-5">
          <div class="mb-4 flex items-center gap-3">
            <span class="flex h-12 w-12 items-center justify-center rounded-full bg-brand-500/15 text-sm font-semibold text-brand-700">{{ initials(auth.displayName) }}</span>
            <div>
              <p class="text-sm font-medium text-slate-900">{{ auth.user?.full_name }}</p>
              <p class="text-xs text-slate-500">{{ auth.user?.email }} · {{ auth.roles.join(', ') }}</p>
            </div>
            <StatusBadge class="ml-auto" :status="auth.user?.is_active ? 'approved' : 'cancelled'" />
          </div>
          <form class="grid gap-3 sm:grid-cols-2" @submit.prevent="saveProfile">
            <AppInput v-model="profile.full_name" label="Full name" />
            <AppInput v-model="profile.job_title" label="Job title" />
            <AppInput v-model="profile.department" label="Department" />
            <div class="flex items-end"><AppButton type="submit" :loading="savingProfile" icon="check">Save profile</AppButton></div>
          </form>
        </div>

        <div class="panel p-5">
          <h3 class="section-title mb-3">Change password</h3>
          <form class="grid gap-3 sm:grid-cols-3" @submit.prevent="changePassword">
            <div v-if="passwordError" class="sm:col-span-3 rounded-lg border border-red-500/30 bg-red-500/10 p-2.5 text-xs text-red-700">{{ passwordError }}</div>
            <AppInput v-model="passwordForm.current_password" label="Current password" type="password" autocomplete="current-password" />
            <AppInput v-model="passwordForm.new_password" label="New password" type="password" autocomplete="new-password" />
            <AppInput v-model="passwordForm.confirm" label="Confirm new password" type="password" autocomplete="new-password" />
            <div class="sm:col-span-3"><AppButton type="submit" variant="secondary" :loading="savingPassword">Change password</AppButton></div>
          </form>
        </div>

        <div class="panel p-5">
          <div class="mb-3 flex items-center justify-between">
            <h3 class="section-title">Active sessions</h3>
            <span class="text-[10px] text-slate-500">Refresh tokens rotate on use</span>
          </div>
          <div v-if="sessions.length" class="space-y-2">
            <div v-for="session in sessions" :key="session.id" class="flex items-center justify-between gap-3 rounded-lg border border-ink-700/70 bg-ink-900/50 p-3">
              <div class="min-w-0">
                <p class="truncate text-xs text-slate-700">{{ session.user_agent || 'Unknown client' }}</p>
                <p class="text-[10px] text-slate-500">{{ session.ip_address }} · started {{ formatDate(session.created_at, true) }}</p>
              </div>
              <AppButton size="sm" variant="ghost" @click="revokeSession(session.id)">Revoke</AppButton>
            </div>
          </div>
          <p v-else class="text-xs text-slate-500">No active sessions found.</p>
        </div>
      </div>

      <div class="space-y-4">
        <div class="panel p-5">
          <h3 class="section-title mb-2">Multi-factor authentication</h3>
          <p class="text-xs text-slate-600">TOTP codes from an authenticator app add a second factor at sign-in.</p>
          <p class="mt-2 text-xs">Status: <span :class="auth.user?.mfa_enabled ? 'text-emerald-700' : 'text-slate-500'">{{ auth.user?.mfa_enabled ? 'Enabled' : 'Not enabled' }}</span></p>
          <div class="mt-3 flex gap-2">
            <AppButton v-if="!auth.user?.mfa_enabled" size="sm" icon="lock" @click="startMfa">Enable MFA</AppButton>
            <AppButton v-else size="sm" variant="secondary" @click="disableOpen = true">Disable MFA</AppButton>
          </div>
        </div>
        <div class="panel p-5">
          <h3 class="section-title mb-2">Effective permissions</h3>
          <p class="mb-2 flex items-center gap-1 text-[10px] text-slate-500"><AppIcon name="info" :size="12" /> Checked by the server on every request</p>
          <div class="flex flex-wrap gap-1">
            <span v-for="permission in permissions" :key="permission" class="rounded bg-ink-800 px-1.5 py-0.5 font-mono text-[9px] text-slate-600">{{ permission }}</span>
          </div>
        </div>
      </div>
    </div>

    <AppModal :open="mfaModal" title="Enable multi-factor authentication" @close="mfaModal = false">
      <div v-if="mfaSetup" class="space-y-3">
        <p class="text-xs text-slate-600">Add this secret to your authenticator app, then enter the current 6-digit code.</p>
        <p class="break-all rounded border border-ink-700 bg-ink-950 p-2 font-mono text-xs text-slate-700">{{ mfaSetup.secret }}</p>
        <p class="break-all text-[10px] text-slate-500">{{ mfaSetup.otpauth_uri }}</p>
        <AppInput v-model="mfaCode" label="Authenticator code" inputmode="numeric" placeholder="123456" />
        <div class="flex justify-end gap-2"><AppButton variant="secondary" @click="mfaModal = false">Cancel</AppButton><AppButton @click="confirmMfa">Verify and enable</AppButton></div>
      </div>
    </AppModal>

    <AppModal :open="disableOpen" title="Disable multi-factor authentication" size="sm" @close="disableOpen = false">
      <div class="space-y-3">
        <AppInput v-model="disableForm.password" label="Password" type="password" />
        <AppInput v-model="disableForm.code" label="Authenticator code" inputmode="numeric" />
        <div class="flex justify-end gap-2"><AppButton variant="secondary" @click="disableOpen = false">Cancel</AppButton><AppButton variant="danger" @click="disableMfa">Disable MFA</AppButton></div>
      </div>
    </AppModal>
  </div>
</template>
