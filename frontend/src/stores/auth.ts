import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { authApi } from '@/services/api'
import { REFRESH_KEY, TOKEN_KEY } from '@/services/http'
import type { User } from '@/types'

export const useAuthStore = defineStore('auth', () => {
  const user = ref<User | null>(null)
  const permissions = ref<Set<string>>(new Set())
  const initialized = ref(false)
  const loading = ref(false)

  const isAuthenticated = computed(() => Boolean(user.value) && Boolean(localStorage.getItem(TOKEN_KEY)))
  const displayName = computed(() => user.value?.full_name || user.value?.email || '')
  const roles = computed(() => user.value?.role_names || [])

  const can = (permission?: string | string[]) => {
    if (!permission) return true
    if (Array.isArray(permission)) return permission.some((item) => permissions.value.has(item))
    return permissions.value.has(permission)
  }

  function applyUser(payload: User) {
    user.value = payload
    permissions.value = new Set(payload.permissions || [])
  }

  async function login(email: string, password: string, totp?: string) {
    loading.value = true
    try {
      const response = await authApi.login(email, password, totp)
      localStorage.setItem(TOKEN_KEY, response.data.tokens.access_token)
      localStorage.setItem(REFRESH_KEY, response.data.tokens.refresh_token)
      applyUser(response.data.user)
      initialized.value = true
      return response.data.user
    } finally {
      loading.value = false
    }
  }

  async function fetchMe(force = false) {
    if (!localStorage.getItem(TOKEN_KEY)) {
      initialized.value = true
      return null
    }
    if (initialized.value && !force) return user.value
    try {
      const response = await authApi.me()
      applyUser(response.data)
      return response.data
    } catch {
      clear()
      return null
    } finally {
      initialized.value = true
    }
  }

  function clear() {
    user.value = null
    permissions.value = new Set()
    localStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem(REFRESH_KEY)
  }

  async function logout() {
    const refresh = localStorage.getItem(REFRESH_KEY)
    try {
      await authApi.logout(refresh)
    } catch {
      // The local session is cleared even if the API call fails.
    }
    clear()
  }

  function updateUser(payload: User) {
    applyUser(payload)
  }

  return { user, permissions, initialized, loading, isAuthenticated, displayName, roles, can, login, fetchMe, logout, clear, updateUser }
})
