<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import AppButton from '@/components/common/AppButton.vue'
import AppIcon from '@/components/common/AppIcon.vue'
import AppInput from '@/components/common/AppInput.vue'
import AppModal from '@/components/common/AppModal.vue'
import AppPagination from '@/components/common/AppPagination.vue'
import AppSelect from '@/components/common/AppSelect.vue'
import DataTable, { type Column } from '@/components/common/DataTable.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import { usersApi } from '@/services/api'
import { ApiError, apiErrorMessage } from '@/services/http'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import type { PaginationMeta, RoleRef, User } from '@/types'
import { formatDate, initials } from '@/utils/format'

const auth = useAuthStore()
const ui = useUiStore()

const users = ref<User[]>([])
const roles = ref<(RoleRef & { description: string; is_system: boolean; permissions: string[]; user_count: number })[]>([])
const meta = ref<PaginationMeta | null>(null)
const loading = ref(true)
const error = ref('')
const page = ref(1)
const search = ref('')
const roleFilter = ref('')
const activeFilter = ref('')

const userModal = ref(false)
const editing = ref<User | null>(null)
const saving = ref(false)
const formError = ref('')
const form = reactive({ full_name: '', email: '', password: '', department: '', job_title: '', role_ids: [] as string[], is_active: true })
const errors = reactive<Record<string, string>>({})
const resetModal = ref(false)
const resetUser = ref<User | null>(null)
const resetPassword = ref('')

const columns: Column[] = [
  { key: 'full_name', label: 'Employee' },
  { key: 'roles', label: 'Roles' },
  { key: 'department', label: 'Department' },
  { key: 'is_active', label: 'State' },
  { key: 'mfa_enabled', label: 'MFA' },
  { key: 'last_login_at', label: 'Last sign-in' },
  { key: 'actions', label: '', align: 'right' },
]

const roleOptions = computed(() => roles.value.map((role) => ({ value: role.name, label: role.name })))

async function load() {
  loading.value = true
  error.value = ''
  try {
    const response = await usersApi.list({
      page: page.value, per_page: 20, search: search.value || undefined,
      role: roleFilter.value || undefined,
      is_active: activeFilter.value || undefined,
    })
    users.value = response.data
    meta.value = response.meta
  } catch (err) {
    error.value = apiErrorMessage(err)
  } finally {
    loading.value = false
  }
}

async function loadRoles() {
  try { roles.value = (await usersApi.roles()).data } catch { /* optional */ }
}

function openCreate() {
  editing.value = null
  Object.assign(form, { full_name: '', email: '', password: '', department: '', job_title: '', role_ids: ['Developer'], is_active: true })
  Object.keys(errors).forEach((key) => delete errors[key])
  formError.value = ''
  userModal.value = true
}

function openEdit(user: User) {
  editing.value = user
  Object.assign(form, {
    full_name: user.full_name, email: user.email, password: '', department: user.department,
    job_title: user.job_title, role_ids: (user.roles || []).map((role) => role.id), is_active: user.is_active,
  })
  Object.keys(errors).forEach((key) => delete errors[key])
  formError.value = ''
  userModal.value = true
}

function toggleRole(roleId: string) {
  form.role_ids = form.role_ids.includes(roleId) ? form.role_ids.filter((id) => id !== roleId) : [...form.role_ids, roleId]
}

async function save() {
  formError.value = ''
  Object.keys(errors).forEach((key) => delete errors[key])
  if (!form.full_name.trim()) errors.full_name = 'Full name is required.'
  if (!form.email.trim()) errors.email = 'Work email is required.'
  if (!editing.value && form.password.length < 12) errors.password = 'Initial password must be at least 12 characters.'
  if (!form.role_ids.length) formError.value = 'Select at least one role.'
  if (Object.keys(errors).length || formError.value) return
  saving.value = true
  try {
    const payload: Record<string, unknown> = {
      full_name: form.full_name, department: form.department, job_title: form.job_title,
      role_ids: form.role_ids, is_active: form.is_active,
    }
    if (editing.value) {
      await usersApi.update(editing.value.id, payload)
      ui.success('Employee updated.')
    } else {
      await usersApi.create({ ...payload, email: form.email, password: form.password })
      ui.success('Employee account created.')
    }
    userModal.value = false
    await load()
  } catch (err) {
    if (err instanceof ApiError && Object.keys(err.errors).length) {
      Object.entries(err.errors).forEach(([field, messages]) => (errors[field] = messages[0]))
      formError.value = err.message
    } else {
      formError.value = apiErrorMessage(err)
    }
  } finally {
    saving.value = false
  }
}

async function toggleActive(user: User) {
  try {
    if (user.is_active) await usersApi.deactivate(user.id)
    else await usersApi.activate(user.id)
    ui.success(user.is_active ? 'Account deactivated.' : 'Account activated.')
    await load()
  } catch (err) {
    ui.error(apiErrorMessage(err))
  }
}

function openReset(user: User) {
  resetUser.value = user
  resetPassword.value = ''
  resetModal.value = true
}

async function doReset() {
  if (!resetUser.value) return
  try {
    await usersApi.resetPassword(resetUser.value.id, resetPassword.value)
    ui.success('Password reset. Existing sessions were revoked.')
    resetModal.value = false
  } catch (err) {
    ui.error(apiErrorMessage(err))
  }
}

onMounted(async () => {
  await loadRoles()
  await load()
})
</script>

<template>
  <div>
    <PageHeader eyebrow="Administration" title="Users" subtitle="Employee accounts, role assignment and session control. Permissions are enforced on the server.">
      <template #actions>
        <AppButton v-if="auth.can('users.create')" icon="plus" @click="openCreate">Create employee</AppButton>
      </template>
    </PageHeader>

    <div class="panel mb-4 p-4">
      <div class="grid gap-3 md:grid-cols-4">
        <div>
          <label class="field-label" for="user-search">Search</label>
          <div class="relative">
            <span class="pointer-events-none absolute left-2.5 top-2.5 text-slate-500"><AppIcon name="search" :size="15" /></span>
            <input id="user-search" v-model="search" class="field pl-8" placeholder="Name or email" @keyup.enter="load" />
          </div>
        </div>
        <AppSelect v-model="roleFilter" label="Role" :options="roleOptions" placeholder="All roles" @update:model-value="load" />
        <AppSelect v-model="activeFilter" label="State" :options="[{ value: 'true', label: 'Active' }, { value: 'false', label: 'Inactive' }]" placeholder="All" @update:model-value="load" />
        <div class="flex items-end"><AppButton class="w-full" size="sm" variant="secondary" icon="refresh" @click="load">Reload</AppButton></div>
      </div>
    </div>

    <DataTable :columns="columns" :rows="users" :loading="loading" :error="error"
      empty-title="No employees found" empty-message="Adjust the filters or create an employee account." @retry="load">
      <template #cell-full_name="{ row }">
        <div class="flex items-center gap-2.5">
          <span class="flex h-8 w-8 items-center justify-center rounded-full bg-ink-700 text-[11px] font-semibold text-slate-800">{{ initials(String(row.full_name)) }}</span>
          <div><p class="text-sm text-slate-900">{{ row.full_name }}</p><p class="text-[10px] text-slate-500">{{ row.email }}</p></div>
        </div>
      </template>
      <template #cell-roles="{ row }"><span class="text-xs text-slate-600">{{ (row.role_names as string[])?.join(', ') || '—' }}</span></template>
      <template #cell-is_active="{ row }"><StatusBadge :status="row.is_active ? 'approved' : 'cancelled'" /></template>
      <template #cell-mfa_enabled="{ row }"><span :class="['text-[11px]', row.mfa_enabled ? 'text-emerald-700' : 'text-slate-500']">{{ row.mfa_enabled ? 'Enabled' : 'Not enabled' }}</span></template>
      <template #cell-last_login_at="{ row }"><span class="text-xs text-slate-500">{{ formatDate(row.last_login_at as string, true) }}</span></template>
      <template #cell-actions="{ row }">
        <div class="flex justify-end gap-1">
          <AppButton v-if="auth.can('users.update')" size="sm" variant="ghost" icon="edit" @click="openEdit(row as unknown as User)">Edit</AppButton>
          <AppButton v-if="auth.can('users.update')" size="sm" variant="ghost" icon="key" @click="openReset(row as unknown as User)">Reset</AppButton>
          <AppButton v-if="auth.can('users.deactivate')" size="sm" variant="ghost" @click="toggleActive(row as unknown as User)">{{ row.is_active ? 'Deactivate' : 'Activate' }}</AppButton>
        </div>
      </template>
      <template #footer>
        <AppPagination v-if="meta" :page="meta.page" :pages="meta.pages" :total="meta.total" :per-page="meta.per_page" @update:page="(p) => { page = p; load() }" />
      </template>
    </DataTable>

    <AppModal :open="userModal" :title="editing ? 'Edit employee' : 'Create employee'" size="lg" @close="userModal = false">
      <form class="space-y-4" @submit.prevent="save">
        <div v-if="formError" class="rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-700">{{ formError }}</div>
        <div class="grid gap-3 sm:grid-cols-2">
          <AppInput v-model="form.full_name" label="Full name" :error="errors.full_name" required />
          <AppInput v-model="form.email" label="Work email" type="email" :error="errors.email" :disabled="Boolean(editing)" required />
          <AppInput v-if="!editing" v-model="form.password" label="Initial password" type="password" :error="errors.password" hint="Minimum 12 characters with upper, lower and a digit." required />
          <AppInput v-model="form.department" label="Department" />
          <AppInput v-model="form.job_title" label="Job title" />
        </div>
        <div>
          <p class="field-label">Roles <span class="text-red-400">*</span></p>
          <div class="grid gap-2 sm:grid-cols-2">
            <label v-for="role in roles" :key="role.id" class="flex items-start gap-2 rounded-lg border border-ink-700 bg-ink-900/40 p-2.5 text-xs">
              <input type="checkbox" :checked="form.role_ids.includes(role.id)" class="mt-0.5" @change="toggleRole(role.id)" />
              <span><span class="block text-slate-800">{{ role.name }}</span><span class="text-[10px] text-slate-500">{{ role.description }}</span></span>
            </label>
          </div>
        </div>
        <label v-if="editing" class="flex items-center gap-2 text-xs text-slate-700"><input v-model="form.is_active" type="checkbox" /> Account active</label>
        <div class="flex justify-end gap-2">
          <AppButton variant="secondary" @click="userModal = false">Cancel</AppButton>
          <AppButton type="submit" :loading="saving">{{ editing ? 'Save changes' : 'Create employee' }}</AppButton>
        </div>
      </form>
    </AppModal>

    <AppModal :open="resetModal" title="Reset password" :description="resetUser ? `Set a new password for ${resetUser.full_name}. All sessions will be revoked.` : ''" size="sm" @close="resetModal = false">
      <form class="space-y-3" @submit.prevent="doReset">
        <AppInput v-model="resetPassword" label="New password" type="password" hint="Minimum 12 characters with upper, lower and a digit." required />
        <div class="flex justify-end gap-2"><AppButton variant="secondary" @click="resetModal = false">Cancel</AppButton><AppButton type="submit">Reset password</AppButton></div>
      </form>
    </AppModal>
  </div>
</template>
