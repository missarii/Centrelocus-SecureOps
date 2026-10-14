import { downloadWithAuth, http } from './http'
import type {
  ApiResponse, Assessment, AssessmentJob, AssessmentProfile, Asset, AuditEntry,
  ComplianceControl, ComplianceEvidence, ComplianceFramework, DashboardOverview,
  DashboardTrends, FilterOptions, Incident, Integration, NotificationItem,
  NotificationPreference, ReportItem, RoleRef, SecurityPolicy, User, Vulnerability,
  RemediationTask, PaginationMeta,
} from '@/types'

type Params = Record<string, unknown> | undefined

async function get<T>(url: string, params?: Params) {
  const response = await http.get<ApiResponse<T>>(url, { params })
  return response.data
}
async function post<T>(url: string, body?: unknown, config?: object) {
  const response = await http.post<ApiResponse<T>>(url, body, config)
  return response.data
}
async function patch<T>(url: string, body?: unknown) {
  const response = await http.patch<ApiResponse<T>>(url, body)
  return response.data
}
async function del<T>(url: string) {
  const response = await http.delete<ApiResponse<T>>(url)
  return response.data
}

export const authApi = {
  login: (email: string, password: string, totp?: string) =>
    post<{ tokens: { access_token: string; refresh_token: string }; user: User }>('/auth/login', {
      email, password, totp_code: totp || undefined,
    }),
  me: () => get<User>('/auth/me'),
  updateProfile: (body: Record<string, unknown>) => patch<User>('/auth/me', body),
  logout: (refreshToken: string | null) => post('/auth/logout', { refresh_token: refreshToken }),
  forgotPassword: (email: string) => post<{ reset_token?: string } | null>('/auth/forgot-password', { email }),
  resetPassword: (token: string, newPassword: string) =>
    post('/auth/reset-password', { token, new_password: newPassword }),
  changePassword: (current_password: string, new_password: string) =>
    post('/auth/change-password', { current_password, new_password }),
  sessions: () => get<{ id: string; user_agent: string; ip_address: string; created_at: string; expires_at: string }[]>('/auth/sessions'),
  revokeSession: (id: string) => del(`/auth/sessions/${id}`),
  setupMfa: () => post<{ secret: string; otpauth_uri: string }>('/auth/mfa/setup'),
  verifyMfa: (code: string) => post<{ mfa_enabled: boolean }>('/auth/mfa/verify', { code }),
  disableMfa: (password: string, code: string) => post('/auth/mfa/disable', { password, code }),
}

export const usersApi = {
  list: (params?: Params) => get<User[]>('/users', params),
  create: (body: Record<string, unknown>) => post<User>('/users', body),
  get: (id: string) => get<User>(`/users/${id}`),
  update: (id: string, body: Record<string, unknown>) => patch<User>(`/users/${id}`, body),
  deactivate: (id: string) => del<User>(`/users/${id}`),
  activate: (id: string) => post<User>(`/users/${id}/activate`),
  resetPassword: (id: string, new_password: string) => post(`/users/${id}/reset-password`, { new_password }),
  activity: (id: string, params?: Params) => get<AuditEntry[]>(`/users/${id}/activity`, params),
  roles: () => get<(RoleRef & { description: string; is_system: boolean; permissions: string[]; user_count: number })[]>('/roles'),
  createRole: (body: Record<string, unknown>) => post('/roles', body),
  updateRole: (id: string, body: Record<string, unknown>) => patch(`/roles/${id}`, body),
  permissions: () => get<{ id: string; name: string; description: string }[]>('/roles/permissions'),
}

export const assetsApi = {
  list: (params?: Params) => get<Asset[]>('/assets', params),
  create: (body: Record<string, unknown>) => post<Asset>('/assets', body),
  get: (id: string) => get<Asset>(`/assets/${id}`),
  update: (id: string, body: Record<string, unknown>) => patch<Asset>(`/assets/${id}`, body),
  retire: (id: string) => del(`/assets/${id}`),
  filterOptions: () => get<FilterOptions>('/assets/filter-options'),
  addRelationship: (id: string, body: Record<string, unknown>) => post(`/assets/${id}/relationships`, body),
  removeRelationship: (id: string) => del(`/assets/relationships/${id}`),
  history: (id: string) => get<{ assessments: Record<string, unknown>[]; vulnerabilities: Vulnerability[] }>(`/assets/${id}/security-history`),
}

export const vulnerabilitiesApi = {
  list: (params?: Params) => get<Vulnerability[]>('/vulnerabilities', params),
  statistics: () => get<Record<string, unknown>>('/vulnerabilities/statistics'),
  filterOptions: () => get<FilterOptions>('/vulnerabilities/filter-options'),
  create: (body: Record<string, unknown>) => post<Vulnerability>('/vulnerabilities', body),
  get: (id: string) => get<Vulnerability>(`/vulnerabilities/${id}`),
  update: (id: string, body: Record<string, unknown>) => patch<Vulnerability>(`/vulnerabilities/${id}`, body),
  validate: (id: string, notes: string) => post<Vulnerability>(`/vulnerabilities/${id}/validate`, { notes }),
  assign: (id: string, body: Record<string, unknown>) => post<{ vulnerability: Vulnerability; task_id: string | null }>(`/vulnerabilities/${id}/assign`, body),
  verify: (id: string, passed: boolean, notes: string) => post<Vulnerability>(`/vulnerabilities/${id}/verify`, { passed, notes }),
  falsePositive: (id: string, reason: string) => post<Vulnerability>(`/vulnerabilities/${id}/false-positive`, { reason }),
  acceptRisk: (id: string, reason: string) => post<Vulnerability>(`/vulnerabilities/${id}/accept-risk`, { reason }),
  addEvidence: (id: string, form: FormData) =>
    post(`/vulnerabilities/${id}/evidence`, form, { headers: { 'Content-Type': 'multipart/form-data' } }),
}

export const incidentsApi = {
  list: (params?: Params) => get<Incident[]>('/incidents', params),
  filterOptions: () => get<FilterOptions>('/incidents/filter-options'),
  create: (body: Record<string, unknown>) => post<Incident>('/incidents', body),
  get: (id: string) => get<Incident>(`/incidents/${id}`),
  update: (id: string, body: Record<string, unknown>) => patch<Incident>(`/incidents/${id}`, body),
  setStatus: (id: string, body: Record<string, unknown>) => post<Incident>(`/incidents/${id}/status`, body),
  assign: (id: string, analystId: string) => post<Incident>(`/incidents/${id}/assign`, { assigned_analyst: analystId }),
  escalate: (id: string, reason: string, severity: string) => post<Incident>(`/incidents/${id}/escalate`, { reason, severity }),
  comment: (id: string, body: string, internal: boolean) => post(`/incidents/${id}/comments`, { body, internal }),
  upload: (id: string, form: FormData) => post(`/incidents/${id}/attachments`, form, { headers: { 'Content-Type': 'multipart/form-data' } }),
  downloadAttachment: (attachmentId: string) => downloadWithAuth(`/incidents/attachments/${attachmentId}/download`, 'incident-evidence'),
}

export const assessmentsApi = {
  list: (params?: Params) => get<Assessment[]>('/assessments', params),
  create: (body: Record<string, unknown>) => post<Assessment>('/assessments', body),
  get: (id: string) => get<Assessment>(`/assessments/${id}`),
  update: (id: string, body: Record<string, unknown>) => patch<Assessment>(`/assessments/${id}`, body),
  execute: (id: string) => post<AssessmentJob>(`/assessments/${id}/execute`),
  schedule: (id: string, body: Record<string, unknown>) => post<Assessment>(`/assessments/${id}/schedule`, body),
  results: (id: string, jobId?: string) => get<AssessmentJob | null>(`/assessments/${id}/results`, jobId ? { job_id: jobId } : undefined),
  jobs: (params?: Params) => get<AssessmentJob[]>('/assessment-jobs', params),
  job: (id: string) => get<AssessmentJob>(`/assessment-jobs/${id}`),
  cancelJob: (id: string) => post(`/assessment-jobs/${id}/cancel`),
  approveJob: (id: string) => post(`/assessment-jobs/${id}/approve`),
  adapters: () => get<{ categories: Record<string, string>; adapters: { key: string; name: string; category: string; available: boolean; message: string }[] }>('/assessments/adapters/catalog'),
  profiles: () => get<AssessmentProfile[]>('/assessment-profiles'),
  createProfile: (body: Record<string, unknown>) => post<AssessmentProfile>('/assessment-profiles', body),
}

export const remediationApi = {
  list: (params?: Params) => get<RemediationTask[]>('/remediation-tasks', params),
  filterOptions: () => get<{ statuses: string[]; assignees: { id: string; name: string }[] }>('/remediation-tasks/filter-options'),
  create: (body: Record<string, unknown>) => post<RemediationTask>('/remediation-tasks', body),
  get: (id: string) => get<RemediationTask>(`/remediation-tasks/${id}`),
  update: (id: string, body: Record<string, unknown>) => patch<RemediationTask>(`/remediation-tasks/${id}`, body),
  comment: (id: string, body: string) => post(`/remediation-tasks/${id}/comments`, { body }),
  submit: (id: string, evidence: string) => post<RemediationTask>(`/remediation-tasks/${id}/submit`, { implementation_evidence: evidence }),
  review: (id: string, action: 'approve' | 'reject', notes: string) => post<RemediationTask>(`/remediation-tasks/${id}/review`, { action, notes }),
  escalateOverdue: () => post<{ escalated: number }>('/remediation-tasks/escalate-overdue'),
}

export const notificationsApi = {
  list: (params?: Params) => get<NotificationItem[]>('/notifications', params),
  unreadCount: () => get<{ unread: number }>('/notifications/unread-count'),
  markRead: (id: string) => post(`/notifications/${id}/read`),
  markAllRead: () => post<{ updated: number }>('/notifications/read-all'),
  preferences: () => get<NotificationPreference>('/notifications/preferences'),
  updatePreferences: (body: Partial<NotificationPreference>) => patch<NotificationPreference>('/notifications/preferences', body),
}

export const auditApi = {
  list: (params?: Params) => get<AuditEntry[]>('/audit-logs', params),
  get: (id: string) => get<AuditEntry>(`/audit-logs/${id}`),
  verify: () => get<{ valid: boolean; checked: number; broken_at: string | null }>('/audit-logs/verify'),
  checkpoint: () => post<Record<string, unknown>>('/audit-logs/checkpoint'),
  exportCsv: async (params: Record<string, string>) => {
    const response = await http.get('/audit-logs/export', { params, responseType: 'blob' })
    return response.data as Blob
  },
}

export const complianceApi = {
  frameworks: () => get<ComplianceFramework[]>('/compliance/frameworks'),
  summary: () => get<{
    frameworks: { id: string; key: string; name: string; version: string; controls: number; status_counts: Record<string, number>; coverage_percent: number; evidence_count: number }[]
    gaps: ComplianceControl[]
    disclaimer: string
  }>('/compliance/summary'),
  controls: (params?: Params) => get<ComplianceControl[]>('/compliance/controls', params),
  control: (id: string) => get<ComplianceControl>(`/compliance/controls/${id}`),
  updateControl: (id: string, body: Record<string, unknown>) => patch<ComplianceControl>(`/compliance/controls/${id}`, body),
  addEvidence: (controlId: string, form: FormData) =>
    post<ComplianceEvidence>(`/compliance/controls/${controlId}/evidence`, form, { headers: { 'Content-Type': 'multipart/form-data' } }),
  reviewEvidence: (id: string, review_status: string, review_notes: string) =>
    post<ComplianceEvidence>(`/compliance/evidence/${id}/review`, { review_status, review_notes }),
  downloadEvidence: (id: string, name: string) => downloadWithAuth(`/compliance/evidence/${id}/download`, name),
}

export const reportsApi = {
  list: (params?: Params) => get<ReportItem[]>('/reports', params),
  generate: (report_type: string, format: string) => post<ReportItem>('/reports/generate', { report_type, format }),
  download: (id: string, format: string) => downloadWithAuth(`/reports/${id}/download`, `secureops-report.${format}`),
  analytics: (days: number) => get<{
    range_days: number
    series: { date: string; vulnerabilities: number; resolved: number; incidents: number; incidents_resolved: number; assessments: number }[]
    remediation: { average_days: number; resolved_count: number }
    assessment_success_rate: number
    overdue_tasks: number
    unresolved_assets: number
  }>('/reports/analytics', { days }),
}

export const dashboardApi = {
  overview: (params?: Params) => get<DashboardOverview>('/dashboard/overview', params),
  trends: (params?: Params) => get<DashboardTrends>('/dashboard/trends', params),
  posture: (params?: Params) => get<{
    posture: { score: number; grade: string; open_penalty: number }
    applications: { application: string; open: number; critical: number; high: number }[]
    asset_status: Record<string, number>
    sla_compliance: number | null
    severity_breakdown: Record<string, number>
  }>('/dashboard/security-posture', params),
  filterOptions: () => get<FilterOptions>('/dashboard/filter-options'),
}

export const settingsApi = {
  integrations: () => get<Integration[]>('/settings/integrations'),
  updateIntegration: (id: string, body: Record<string, unknown>) => patch<Integration>(`/settings/integrations/${id}`, body),
  testIntegration: (id: string) => post<Integration>(`/settings/integrations/${id}/test`),
  adapters: () => get<{ key: string; name: string; category: string; available: boolean; message: string }[]>('/settings/adapters'),
  policies: () => get<SecurityPolicy[]>('/settings/policies'),
  updatePolicy: (id: string, value: unknown) => patch<SecurityPolicy>(`/settings/policies/${id}`, { value }),
  system: () => get<Record<string, unknown>>('/settings/system'),
}

export type { PaginationMeta }
