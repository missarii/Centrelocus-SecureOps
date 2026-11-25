<script setup lang="ts">
import { computed, onMounted, onBeforeUnmount, ref } from 'vue'
import { RouterLink, RouterView, useRoute, useRouter } from 'vue-router'
import AppIcon from '@/components/common/AppIcon.vue'
import { useAuthStore } from '@/stores/auth'
import { useNotificationStore } from '@/stores/notifications'
import { useUiStore } from '@/stores/ui'
import { initials } from '@/utils/format'

const auth = useAuthStore()
const notifications = useNotificationStore()
const ui = useUiStore()
const route = useRoute()
const router = useRouter()
const sidebarOpen = ref(false)
const profileOpen = ref(false)

interface NavItem { label: string; to: string; icon: string; permission?: string }
interface NavGroup { label: string; items: NavItem[] }

const groups: NavGroup[] = [
  {
    label: 'Overview',
    items: [{ label: 'Security Dashboard', to: '/dashboard', icon: 'grid', permission: 'dashboard.read' }],
  },
  {
    label: 'Security Management',
    items: [
      { label: 'Asset Inventory', to: '/assets', icon: 'server', permission: 'assets.read' },
      { label: 'Vulnerabilities', to: '/vulnerabilities', icon: 'bug', permission: 'vulnerabilities.read' },
      { label: 'Security Incidents', to: '/incidents', icon: 'alert-triangle', permission: 'incidents.read' },
      { label: 'Remediation Tasks', to: '/remediation', icon: 'wrench', permission: 'remediation.read' },
    ],
  },
  {
    label: 'Automation',
    items: [
      { label: 'Security Assessments', to: '/assessments', icon: 'radar', permission: 'security_checks.read' },
      { label: 'Scheduled Scans', to: '/scheduled-scans', icon: 'calendar', permission: 'security_checks.read' },
      { label: 'Integration Management', to: '/integrations', icon: 'plug', permission: 'integrations.read' },
    ],
  },
  {
    label: 'Governance',
    items: [
      { label: 'Compliance Controls', to: '/compliance', icon: 'check-square', permission: 'compliance.read' },
      { label: 'Evidence Management', to: '/compliance/evidence', icon: 'file-text', permission: 'compliance.read' },
      { label: 'Audit Logs', to: '/audit', icon: 'shield', permission: 'audit_logs.read' },
    ],
  },
  {
    label: 'Insights',
    items: [
      { label: 'Security Reports', to: '/reports', icon: 'file-text', permission: 'reports.read' },
      { label: 'Analytics', to: '/analytics', icon: 'bar-chart', permission: 'reports.read' },
    ],
  },
  {
    label: 'Administration',
    items: [
      { label: 'Users', to: '/users', icon: 'users', permission: 'users.read' },
      { label: 'Roles & Permissions', to: '/roles', icon: 'key', permission: 'roles.read' },
      { label: 'Notifications', to: '/notifications', icon: 'bell', permission: 'notifications.read' },
      { label: 'System Settings', to: '/settings', icon: 'settings', permission: 'system.settings.read' },
    ],
  },
]

const visibleGroups = computed(() =>
  groups
    .map((group) => ({ ...group, items: group.items.filter((item) => auth.can(item.permission)) }))
    .filter((group) => group.items.length > 0),
)

const pageTitle = computed(() => (route.meta.title as string) || 'SecureOps')

async function signOut() {
  profileOpen.value = false
  await auth.logout()
  notifications.stopPolling()
  ui.info('You have been signed out.')
  router.push('/login')
}

function onDocumentClick(event: MouseEvent) {
  const target = event.target as HTMLElement
  if (!target.closest('[data-profile-menu]')) profileOpen.value = false
}

onMounted(() => {
  notifications.startPolling()
  document.addEventListener('click', onDocumentClick)
})
onBeforeUnmount(() => {
  notifications.stopPolling()
  document.removeEventListener('click', onDocumentClick)
})
</script>

<template>
  <div class="flex min-h-screen">
    <div v-if="sidebarOpen" class="fixed inset-0 z-30 bg-black/60 lg:hidden" @click="sidebarOpen = false" />
    <aside
      :class="[
        'fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-brand-100 bg-white/90 shadow-panel backdrop-blur-xl transition-transform duration-300 lg:static lg:translate-x-0',
        sidebarOpen ? 'translate-x-0' : '-translate-x-full',
      ]"
      aria-label="Main navigation"
    >
      <div class="flex h-16 items-center justify-between border-b border-brand-100 px-4">
        <RouterLink to="/dashboard" class="flex items-center gap-2.5">
          <img src="/logo.png" alt="Centrelocus" class="h-10 w-auto" />
          <span class="text-[10px] font-bold uppercase tracking-[0.22em]"><span class="gradient-text">SecureOps</span></span>
        </RouterLink>
        <button class="rounded p-1 text-slate-600 hover:text-slate-900 lg:hidden" aria-label="Close navigation" @click="sidebarOpen = false">
          <AppIcon name="close" />
        </button>
      </div>
      <nav class="flex-1 space-y-5 overflow-y-auto px-3 py-4">
        <div v-for="group in visibleGroups" :key="group.label">
          <p class="mb-1.5 px-2 text-[10px] font-semibold uppercase tracking-[0.18em] text-slate-500">{{ group.label }}</p>
          <RouterLink
            v-for="item in group.items"
            :key="item.to"
            :to="item.to"
            class="group mb-0.5 flex items-center gap-2.5 rounded-xl px-2.5 py-2 text-[13px] text-slate-600 transition-all duration-300 hover:translate-x-1 hover:bg-brand-50 hover:text-brand-700"
            active-class="bg-brand-gradient text-white shadow-glow hover:text-white"
            @click="sidebarOpen = false"
          >
            <AppIcon :name="item.icon" :size="16" />
            {{ item.label }}
          </RouterLink>
        </div>
      </nav>
      <div class="border-t border-brand-100 p-3">
        <div class="flex items-center gap-2 rounded-xl bg-gradient-to-r from-brand-50 to-cyan-50 p-2.5 ring-1 ring-brand-100">
          <span class="flex h-8 w-8 items-center justify-center rounded-full bg-brand-500/15 text-xs font-semibold text-brand-700">
            {{ initials(auth.displayName) }}
          </span>
          <div class="min-w-0 flex-1">
            <p class="truncate text-xs font-medium text-slate-800">{{ auth.displayName }}</p>
            <p class="truncate text-[10px] text-slate-500">{{ auth.roles.join(', ') || 'No role' }}</p>
          </div>
          <RouterLink to="/profile" class="rounded p-1 text-slate-500 hover:text-slate-800" aria-label="My profile">
            <AppIcon name="user" :size="15" />
          </RouterLink>
        </div>
      </div>
    </aside>

    <div class="flex min-w-0 flex-1 flex-col">
      <header class="sticky top-0 z-20 flex h-16 items-center gap-3 border-b border-brand-100/80 bg-white/75 px-4 shadow-sm backdrop-blur-xl lg:px-6">
        <button class="rounded p-1.5 text-slate-600 hover:bg-ink-800 hover:text-slate-900 lg:hidden" aria-label="Open navigation" @click="sidebarOpen = true">
          <AppIcon name="menu" />
        </button>
        <div class="min-w-0">
          <p class="text-[10px] uppercase tracking-[0.2em] text-slate-500">Security operations</p>
          <h2 class="truncate text-sm font-semibold text-slate-800">{{ pageTitle }}</h2>
        </div>
        <div class="ml-auto flex items-center gap-1.5">
          <button
            class="rounded p-1.5 text-slate-600 hover:bg-ink-800 hover:text-slate-900"
            aria-label="Notifications"
            @click="router.push('/notifications')"
          >
            <span class="relative">
              <AppIcon name="bell" :size="18" />
              <span
                v-if="notifications.unread > 0"
                class="absolute -right-1.5 -top-1.5 flex h-4 min-w-[16px] animate-pulse-ring items-center justify-center rounded-full bg-rose-500 px-1 text-[9px] font-bold text-white"
              >
                {{ notifications.unread > 99 ? '99+' : notifications.unread }}
              </span>
            </span>
          </button>
          <div class="relative" data-profile-menu>
            <button
              class="flex items-center gap-2 rounded-md px-1.5 py-1 hover:bg-ink-800"
              :aria-expanded="profileOpen"
              aria-haspopup="menu"
              @click.stop="profileOpen = !profileOpen"
            >
              <span class="flex h-7 w-7 items-center justify-center rounded-full bg-ink-700 text-[11px] font-semibold text-slate-800">
                {{ initials(auth.displayName) }}
              </span>
              <AppIcon name="chevron-down" :size="14" class="text-slate-500" />
            </button>
            <div v-if="profileOpen" role="menu" class="absolute right-0 mt-1 w-52 origin-top-right animate-pop-in overflow-hidden rounded-xl border border-brand-100 bg-white py-1 shadow-lift">
              <div class="border-b border-ink-700 px-3 py-2">
                <p class="truncate text-xs font-medium text-slate-800">{{ auth.user?.full_name }}</p>
                <p class="truncate text-[11px] text-slate-500">{{ auth.user?.email }}</p>
              </div>
              <RouterLink to="/profile" class="flex items-center gap-2 px-3 py-2 text-xs text-slate-700 hover:bg-ink-800" @click="profileOpen = false">
                <AppIcon name="user" :size="14" /> My profile
              </RouterLink>
              <button class="flex w-full items-center gap-2 px-3 py-2 text-left text-xs text-red-700 hover:bg-ink-800" @click="signOut">
                <AppIcon name="log-out" :size="14" /> Sign out
              </button>
            </div>
          </div>
        </div>
      </header>
      <main class="mx-auto w-full max-w-[1400px] flex-1 px-4 py-6 lg:px-6">
        <RouterView />
      </main>
      <footer class="border-t border-ink-800 px-6 py-3 text-[11px] text-slate-500">
        Centrelocus SecureOps · Internal use only · All security actions are audited.
      </footer>
    </div>
  </div>
</template>
