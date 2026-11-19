<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import AppButton from '@/components/common/AppButton.vue'
import AppIcon from '@/components/common/AppIcon.vue'
import AppInput from '@/components/common/AppInput.vue'
import AppModal from '@/components/common/AppModal.vue'
import AppTextarea from '@/components/common/AppTextarea.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import { usersApi } from '@/services/api'
import { apiErrorMessage } from '@/services/http'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import type { RoleRef } from '@/types'

const auth = useAuthStore()
const ui = useUiStore()

interface RoleRow extends RoleRef { description: string; is_system: boolean; permissions: string[]; user_count: number }
const roles = ref<RoleRow[]>([])
const permissions = ref<{ id: string; name: string; description: string }[]>([])
const loading = ref(true)
const error = ref('')
const modal = ref<'create' | 'edit' | null>(null)
const saving = ref(false)
const formError = ref('')
const form = reactive({ name: '', description: '', permissions: [] as string[] })
const editing = ref<RoleRow | null>(null)
const search = ref('')

const filteredRoles = computed(() => roles.value.filter((role) => role.name.toLowerCase().includes(search.value.toLowerCase())))
const groupedPermissions = computed(() => {
  const groups: Record<string, { name: string; description: string }[]> = {}
  permissions.value.forEach((permission) => {
    const group = permission.name.split('.')[0]
    groups[group] = groups[group] || []
    groups[group].push(permission)
  })
  return groups
})

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [rolesResponse, permissionsResponse] = await Promise.all([usersApi.roles(), usersApi.permissions()])
    roles.value = rolesResponse.data
    permissions.value = permissionsResponse.data
  } catch (err) {
    error.value = apiErrorMessage(err)
  } finally {
    loading.value = false
  }
}

function openCreate() {
  editing.value = null
  Object.assign(form, { name: '', description: '', permissions: [] })
  formError.value = ''
  modal.value = 'create'
}

function openEdit(role: RoleRow) {
  if (role.is_system) {
    ui.info('System role permissions are fixed. Create a custom role to change access.')
    return
  }
  editing.value = role
  Object.assign(form, { name: role.name, description: role.description, permissions: [...role.permissions] })
  formError.value = ''
  modal.value = 'edit'
}

function togglePermission(name: string) {
  form.permissions = form.permissions.includes(name)
    ? form.permissions.filter((item) => item !== name)
    : [...form.permissions, name]
}

function toggleGroup(group: string, checked: boolean) {
  const names = (groupedPermissions.value[group] || []).map((permission) => permission.name)
  form.permissions = checked
    ? Array.from(new Set([...form.permissions, ...names]))
    : form.permissions.filter((name) => !names.includes(name))
}

async function save() {
  formError.value = ''
  if (modal.value === 'create' && form.name.trim().length < 2) {
    formError.value = 'Give the role a name.'
    return
  }
  if (!form.permissions.length) {
    formError.value = 'Select at least one permission.'
    return
  }
  saving.value = true
  try {
    if (modal.value === 'create') {
      await usersApi.createRole({ name: form.name, description: form.description, permissions: form.permissions })
      ui.success('Role created.')
    } else if (editing.value) {
      await usersApi.updateRole(editing.value.id, { description: form.description, permissions: form.permissions })
      ui.success('Role permissions updated.')
    }
    modal.value = null
    await load()
  } catch (err) {
    formError.value = apiErrorMessage(err)
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<template>
  <div>
    <PageHeader eyebrow="Administration" title="Roles and permissions" subtitle="Permission-level access control. Changes take effect on the server for the next request.">
      <template #actions>
        <AppButton v-if="auth.can('roles.manage')" icon="plus" @click="openCreate">Create role</AppButton>
      </template>
    </PageHeader>

    <div class="mb-4 max-w-sm">
      <label class="field-label" for="role-search">Search roles</label>
      <div class="relative">
        <span class="pointer-events-none absolute left-2.5 top-2.5 text-slate-500"><AppIcon name="search" :size="15" /></span>
        <input id="role-search" v-model="search" class="field pl-8" placeholder="Role name" />
      </div>
    </div>

    <div v-if="error" class="panel p-4 text-xs text-red-700">{{ error }}</div>
    <div v-else-if="loading" class="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
      <div v-for="index in 6" :key="index" class="panel p-4"><div class="skeleton h-24 w-full" /></div>
    </div>
    <div v-else class="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
      <div v-for="role in filteredRoles" :key="role.id" class="panel p-4">
        <div class="flex items-start justify-between gap-2">
          <div>
            <p class="text-sm font-medium text-slate-900">{{ role.name }}</p>
            <p class="mt-0.5 text-[11px] text-slate-500">{{ role.description }}</p>
          </div>
          <span class="rounded bg-ink-800 px-1.5 py-0.5 text-[10px] text-slate-600">{{ role.user_count }} users</span>
        </div>
        <p class="mt-3 text-[11px] text-slate-500">{{ role.permissions.length }} permissions</p>
        <div class="mt-1 flex flex-wrap gap-1">
          <span v-for="permission in role.permissions.slice(0, 6)" :key="permission" class="rounded bg-ink-800 px-1.5 py-0.5 font-mono text-[9px] text-slate-600">{{ permission }}</span>
          <span v-if="role.permissions.length > 6" class="text-[9px] text-slate-500">+{{ role.permissions.length - 6 }}</span>
        </div>
        <div class="mt-3 flex items-center gap-2">
          <AppButton v-if="auth.can('roles.manage')" size="sm" variant="secondary" :disabled="role.is_system" @click="openEdit(role)">Edit permissions</AppButton>
          <span v-if="role.is_system" class="text-[10px] text-slate-500">System role (fixed)</span>
        </div>
      </div>
    </div>

    <AppModal :open="modal !== null" :title="modal === 'create' ? 'Create role' : `Edit ${editing?.name || 'role'}`" size="lg" @close="modal = null">
      <form class="space-y-4" @submit.prevent="save">
        <div v-if="formError" class="rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-700">{{ formError }}</div>
        <div class="grid gap-3 sm:grid-cols-2">
          <AppInput v-model="form.name" label="Role name" :disabled="modal === 'edit'" required />
          <AppInput v-model="form.description" label="Description" />
        </div>
        <div class="max-h-80 space-y-3 overflow-y-auto pr-1">
          <div v-for="(items, group) in groupedPermissions" :key="group" class="rounded-lg border border-ink-700 bg-ink-900/40 p-3">
            <div class="mb-2 flex items-center justify-between">
              <p class="text-xs font-semibold uppercase tracking-wide text-slate-700">{{ group }}</p>
              <label class="flex items-center gap-1.5 text-[10px] text-slate-500">
                <input type="checkbox" :checked="items.every((item) => form.permissions.includes(item.name))" @change="(event) => toggleGroup(String(group), (event.target as HTMLInputElement).checked)" />
                all
              </label>
            </div>
            <div class="grid gap-1.5 sm:grid-cols-2">
              <label v-for="permission in items" :key="permission.name" class="flex items-start gap-2 text-[11px] text-slate-600">
                <input type="checkbox" :checked="form.permissions.includes(permission.name)" class="mt-0.5" @change="togglePermission(permission.name)" />
                <span><span class="font-mono text-slate-700">{{ permission.name }}</span><span class="block text-[10px] text-slate-500">{{ permission.description }}</span></span>
              </label>
            </div>
          </div>
        </div>
        <div class="flex justify-end gap-2">
          <AppButton variant="secondary" @click="modal = null">Cancel</AppButton>
          <AppButton type="submit" :loading="saving">{{ modal === 'create' ? 'Create role' : 'Save permissions' }}</AppButton>
        </div>
      </form>
    </AppModal>
  </div>
</template>
