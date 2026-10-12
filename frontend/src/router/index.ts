import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const routes: RouteRecordRaw[] = [
  {
    path: '/login',
    name: 'login',
    component: () => import('@/views/auth/LoginView.vue'),
    meta: { public: true, title: 'Sign in' },
  },
  {
    path: '/forgot-password',
    name: 'forgot-password',
    component: () => import('@/views/auth/ForgotPasswordView.vue'),
    meta: { public: true, title: 'Forgot password' },
  },
  {
    path: '/reset-password',
    name: 'reset-password',
    component: () => import('@/views/auth/ResetPasswordView.vue'),
    meta: { public: true, title: 'Reset password' },
  },
  {
    path: '/',
    component: () => import('@/layouts/AppLayout.vue'),
    meta: { requiresAuth: true },
    children: [
      { path: '', redirect: '/dashboard' },
      { path: 'dashboard', name: 'dashboard', component: () => import('@/views/dashboard/DashboardView.vue'), meta: { permission: 'dashboard.read', title: 'Security dashboard' } },
      { path: 'assets', name: 'assets', component: () => import('@/views/assets/AssetListView.vue'), meta: { permission: 'assets.read', title: 'Asset inventory' } },
      { path: 'assets/:id', name: 'asset-detail', component: () => import('@/views/assets/AssetDetailView.vue'), meta: { permission: 'assets.read', title: 'Asset detail' } },
      { path: 'vulnerabilities', name: 'vulnerabilities', component: () => import('@/views/vulnerabilities/VulnerabilityListView.vue'), meta: { permission: 'vulnerabilities.read', title: 'Vulnerabilities' } },
      { path: 'vulnerabilities/:id', name: 'vulnerability-detail', component: () => import('@/views/vulnerabilities/VulnerabilityDetailView.vue'), meta: { permission: 'vulnerabilities.read', title: 'Vulnerability detail' } },
      { path: 'incidents', name: 'incidents', component: () => import('@/views/incidents/IncidentListView.vue'), meta: { permission: 'incidents.read', title: 'Security incidents' } },
      { path: 'incidents/:id', name: 'incident-detail', component: () => import('@/views/incidents/IncidentDetailView.vue'), meta: { permission: 'incidents.read', title: 'Incident detail' } },
      { path: 'remediation', name: 'remediation', component: () => import('@/views/remediation/RemediationListView.vue'), meta: { permission: 'remediation.read', title: 'Remediation tasks' } },
      { path: 'remediation/:id', name: 'remediation-detail', component: () => import('@/views/remediation/RemediationDetailView.vue'), meta: { permission: 'remediation.read', title: 'Remediation task' } },
      { path: 'assessments', name: 'assessments', component: () => import('@/views/assessments/AssessmentListView.vue'), meta: { permission: 'security_checks.read', title: 'Security assessments' } },
      { path: 'assessments/new', name: 'assessment-new', component: () => import('@/views/assessments/AssessmentFormView.vue'), meta: { permission: 'security_checks.create', title: 'New assessment' } },
      { path: 'assessments/:id/edit', name: 'assessment-edit', component: () => import('@/views/assessments/AssessmentFormView.vue'), meta: { permission: 'security_checks.create', title: 'Edit assessment' } },
      { path: 'assessments/:id', name: 'assessment-detail', component: () => import('@/views/assessments/AssessmentDetailView.vue'), meta: { permission: 'security_checks.read', title: 'Assessment' } },
      { path: 'assessments/jobs/:id', name: 'assessment-job', component: () => import('@/views/assessments/AssessmentJobView.vue'), meta: { permission: 'security_checks.read', title: 'Assessment execution' } },
      { path: 'scheduled-scans', name: 'scheduled-scans', component: () => import('@/views/assessments/ScheduledScansView.vue'), meta: { permission: 'security_checks.read', title: 'Scheduled scans' } },
      { path: 'integrations', name: 'integrations', component: () => import('@/views/admin/IntegrationsView.vue'), meta: { permission: 'integrations.read', title: 'Integration management' } },
      { path: 'compliance', name: 'compliance', component: () => import('@/views/compliance/ComplianceView.vue'), meta: { permission: 'compliance.read', title: 'Compliance controls' } },
      { path: 'compliance/evidence', name: 'evidence', component: () => import('@/views/compliance/EvidenceView.vue'), meta: { permission: 'compliance.read', title: 'Evidence management' } },
      { path: 'audit', name: 'audit', component: () => import('@/views/audit/AuditLogsView.vue'), meta: { permission: 'audit_logs.read', title: 'Audit logs' } },
      { path: 'reports', name: 'reports', component: () => import('@/views/reports/ReportsView.vue'), meta: { permission: 'reports.read', title: 'Security reports' } },
      { path: 'analytics', name: 'analytics', component: () => import('@/views/reports/AnalyticsView.vue'), meta: { permission: 'reports.read', title: 'Analytics' } },
      { path: 'notifications', name: 'notifications', component: () => import('@/views/notifications/NotificationsView.vue'), meta: { permission: 'notifications.read', title: 'Notifications' } },
      { path: 'users', name: 'users', component: () => import('@/views/admin/UsersView.vue'), meta: { permission: 'users.read', title: 'Users' } },
      { path: 'roles', name: 'roles', component: () => import('@/views/admin/RolesView.vue'), meta: { permission: 'roles.read', title: 'Roles and permissions' } },
      { path: 'settings', name: 'settings', component: () => import('@/views/admin/SettingsView.vue'), meta: { permission: 'system.settings.read', title: 'System settings' } },
      { path: 'profile', name: 'profile', component: () => import('@/views/profile/ProfileView.vue'), meta: { title: 'My profile' } },
      { path: 'forbidden', name: 'forbidden', component: () => import('@/views/ForbiddenView.vue'), meta: { title: 'Access denied' } },
    ],
  },
  { path: '/:pathMatch(.*)*', name: 'not-found', component: () => import('@/views/NotFoundView.vue'), meta: { public: true, title: 'Not found' } },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior: () => ({ top: 0 }),
})

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  document.title = to.meta.title ? `${to.meta.title} · SecureOps` : 'Centrelocus SecureOps'

  if (to.meta.public) {
    if (to.name === 'login' && localStorage.getItem('secureops.access_token')) return { name: 'dashboard' }
    return true
  }

  await auth.fetchMe()
  if (!auth.isAuthenticated) {
    return { name: 'login', query: { next: to.fullPath } }
  }
  const permission = to.meta.permission as string | undefined
  if (permission && !auth.can(permission)) return { name: 'forbidden' }
  return true
})

export default router
