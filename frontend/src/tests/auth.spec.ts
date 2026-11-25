import { beforeEach, describe, expect, it } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { useAuthStore } from '@/stores/auth'
import type { User } from '@/types'

const user: User = {
  id: 'u1',
  email: 'analyst@centrelocus.com',
  full_name: 'Ada Analyst',
  department: 'Security',
  job_title: 'Analyst',
  is_active: true,
  mfa_enabled: false,
  last_login_at: null,
  role_names: ['Security Analyst'],
  roles: [],
  permissions: ['assets.read', 'vulnerabilities.read', 'vulnerabilities.create'],
  created_at: '2026-01-01T00:00:00Z',
} as unknown as User

describe('auth store permissions', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    localStorage.clear()
  })

  it('grants only permissions returned by the server', () => {
    const store = useAuthStore()
    store.updateUser(user)
    expect(store.can('assets.read')).toBe(true)
    expect(store.can('users.create')).toBe(false)
    expect(store.can('users.create')).toBe(false)
    expect(store.can()).toBe(true)
  })

  it('supports a list of permissions with any-match semantics', () => {
    const store = useAuthStore()
    store.updateUser(user)
    expect(store.can(['assets.delete', 'vulnerabilities.create'])).toBe(true)
    expect(store.can(['assets.delete', 'users.delete'])).toBe(false)
  })

  it('clears the session and token on logout', async () => {
    const store = useAuthStore()
    store.updateUser(user)
    localStorage.setItem('secureops.access_token', 'token')
    localStorage.setItem('secureops.refresh_token', 'refresh')
    await store.logout()
    expect(store.user).toBeNull()
    expect(store.can('assets.read')).toBe(false)
    expect(localStorage.getItem('secureops.access_token')).toBeNull()
  })

  it('derives display name and roles', () => {
    const store = useAuthStore()
    store.updateUser(user)
    expect(store.displayName).toBe('Ada Analyst')
    expect(store.roles).toEqual(['Security Analyst'])
  })
})
