export interface ApiResponse<T> {
  success: boolean
  message: string
  data: T
  meta: PaginationMeta | null
  errors?: Record<string, string[]>
}

export interface PaginationMeta {
  page: number
  per_page: number
  total: number
  pages: number
  has_next: boolean
  has_prev: boolean
  [key: string]: unknown
}

export interface RoleRef {
  id: string
  name: string
}

export interface User {
  id: string
  email: string
  full_name: string
  department: string
  job_title: string
  is_active: boolean
  mfa_enabled: boolean
  locked_until: string | null
  last_login_at: string | null
  created_at: string
  roles?: RoleRef[]
  role_names?: string[]
  permissions?: string[]
}

export interface Asset {
  id: string
  asset_code: string
  name: string
  asset_type: string
  description: string
  application: string
  environment: string
  owner_id: string | null
  owner_name: string | null
  technology_stack: string
  repository_url: string
  base_url: string
  cloud_provider: string
  criticality: string
  business_impact: string
  last_assessed_at: string | null
  security_status: string
  is_active: boolean
  scan_authorized: boolean
  metadata?: Record<string, unknown> | null
  open_vulnerabilities?: { open: number; critical: number; high: number }
  relationships?: AssetRelationship[]
  created_at: string
  updated_at: string
}

export interface AssetRelationship {
  id: string
  relationship_type: string
  direction: 'incoming' | 'outgoing'
  related_asset_id: string
  related_asset_name: string
  related_asset_type?: string | null
  description?: string
}

export interface Vulnerability {
  id: string
  reference: string
  title: string
  description: string
  category: string
  cve_id: string | null
  cvss_score: number | null
  cvss_version: string
  severity: string
  affected_asset_id: string | null
  affected_asset_name: string | null
  affected_component: string
  detection_source: string
  remediation_recommendation: string
  assigned_to: string | null
  assignee_name: string | null
  status: string
  first_detected_at: string
  last_detected_at: string
  due_date: string | null
  resolved_at: string | null
  verified_at: string | null
  validation_notes: string
  false_positive_reason: string
  is_overdue: boolean
  evidence?: EvidenceItem[]
  remediation_tasks?: RemediationTask[]
  created_at: string
  updated_at: string
}

export interface EvidenceItem {
  id: string
  kind: string
  content: string
  original_name?: string | null
  content_type?: string | null
  size_bytes?: number | null
  sha256?: string | null
  created_by_name?: string | null
  created_at: string
}

export interface Incident {
  id: string
  reference: string
  title: string
  description: string
  category: string
  severity: string
  priority: string
  affected_asset_id: string | null
  affected_asset_name: string | null
  detection_source: string
  reported_by: string | null
  reported_by_name: string | null
  assigned_analyst: string | null
  analyst_name: string | null
  status: string
  is_overdue: boolean
  root_cause: string
  resolution: string
  response_checklist: { item: string; done: boolean }[]
  detected_at: string | null
  contained_at: string | null
  resolved_at: string | null
  closed_at: string | null
  sla_due_at: string | null
  timeline?: IncidentTimeline[]
  comments?: IncidentComment[]
  attachments?: IncidentAttachment[]
  post_incident_report?: string
  created_at: string
  updated_at: string
}

export interface IncidentTimeline {
  id: string
  event_type: string
  description: string
  actor_name: string
  created_at: string
}

export interface IncidentComment {
  id: string
  body: string
  internal: boolean
  author_name: string
  created_at: string
}

export interface IncidentAttachment {
  id: string
  original_name: string
  content_type: string
  size_bytes: number
  sha256: string
  uploaded_by_name: string | null
  created_at: string
}

export interface Assessment {
  id: string
  name: string
  asset_id: string
  asset_name: string | null
  profile_id: string | null
  profile_name: string | null
  categories: string[]
  safe_mode: boolean
  schedule_type: string
  cron_expression: string | null
  next_run_at: string | null
  last_run_at: string | null
  is_active: boolean
  requires_approval: boolean
  approved_at: string | null
  approved_by_name: string | null
  latest_job: AssessmentJob | null
  created_at: string
  updated_at: string
}

export interface AssessmentJob {
  id: string
  assessment_id: string
  assessment_name: string | null
  asset_id: string | null
  asset_name: string | null
  status: string
  trigger: string
  started_at: string | null
  finished_at: string | null
  summary: Record<string, number> | null
  error: string | null
  findings_created: number
  results?: AssessmentResult[]
  created_at: string
}

export interface AssessmentResult {
  id: string
  job_id: string
  check_key: string
  check_name: string
  category: string
  status: string
  severity: string | null
  title: string
  description: string
  evidence: Record<string, unknown> | null
  duration_ms: number | null
  vulnerability_id: string | null
  created_at: string
}

export interface AssessmentProfile {
  id: string
  name: string
  description: string
  categories: string[]
  safe_mode: boolean
  is_system: boolean
}

export interface RemediationTask {
  id: string
  reference: string
  vulnerability_id: string
  vulnerability_reference: string | null
  vulnerability_title: string | null
  title: string
  description: string
  assigned_to: string | null
  assignee_name: string | null
  status: string
  priority: string
  due_date: string | null
  submitted_at: string | null
  completed_at: string | null
  is_overdue: boolean
  implementation_evidence: string
  verification_notes: string
  comments?: { id: string; body: string; author_name: string; created_at: string }[]
  created_at: string
  updated_at: string
}

export interface NotificationItem {
  id: string
  type: string
  title: string
  message: string
  severity: string
  link: string | null
  is_read: boolean
  read_at: string | null
  created_at: string
}

export interface AuditEntry {
  id: string
  actor_id: string | null
  actor_email: string
  action: string
  resource_type: string
  resource_id: string | null
  timestamp: string
  source_ip: string
  request_id: string
  previous_state: Record<string, unknown> | null
  new_state: Record<string, unknown> | null
  outcome: string
  metadata: Record<string, unknown> | null
  prev_hash: string
  entry_hash: string
}

export interface ReportItem {
  id: string
  report_type: string
  title: string
  format: string
  parameters: Record<string, unknown> | null
  status: string
  error: string | null
  generated_by_name: string | null
  generated_at: string | null
  created_at: string
}

export interface ComplianceFramework {
  id: string
  key: string
  name: string
  version: string
  description: string
  control_count: number
}

export interface ComplianceControl {
  id: string
  framework_id: string
  framework_name: string | null
  control_ref: string
  title: string
  description: string
  category: string
  owner_id: string | null
  owner_name: string | null
  implementation_status: string
  implementation_notes: string
  last_reviewed_at: string | null
  evidence_count: number
  evidence?: ComplianceEvidence[]
  history?: { id: string; status: string; notes: string; assessor_name: string; assessed_at: string }[]
}

export interface ComplianceEvidence {
  id: string
  control_id: string
  title: string
  description: string
  original_name: string | null
  content_type: string | null
  size_bytes: number | null
  sha256: string | null
  review_status: string
  review_notes: string
  reviewed_at: string | null
  uploaded_by_name: string | null
  reviewed_by_name: string | null
  created_at: string
}

export interface Integration {
  id: string
  name: string
  kind: string
  base_url: string
  config: Record<string, unknown> | null
  status: string
  is_enabled: boolean
  last_checked_at: string | null
  last_message: string
}

export interface SecurityPolicy {
  id: string
  key: string
  value: unknown
  description: string
  category: string
  updated_at: string
}

export interface NotificationPreference {
  in_app: boolean
  email: boolean
  min_severity: string
}

export interface DashboardOverview {
  statistics: {
    total_findings: number
    open_findings: number
    critical_vulnerabilities: number
    high_vulnerabilities: number
    open_incidents: number
    investigating_incidents: number
    resolved_incidents: number
    overdue_remediation_tasks: number
    checks_executed: number
    failed_checks: number
    mttd_hours: number | null
    mttr_hours: number | null
    active_assets: number
    assets_at_risk: number
    posture: { score: number; grade: string; open_penalty: number }
  }
  filters: Record<string, unknown>
}

export interface DashboardTrends {
  series: {
    date: string
    findings: number
    resolved_findings: number
    incidents: number
    resolved_incidents: number
    assessments: number
  }[]
  vulnerability_severity: Record<string, number>
  incident_status: Record<string, number>
  findings_by_application: { application: string; count: number }[]
  most_affected_assets: { id: string; name: string; count: number }[]
  assessment_history: { id: string; name: string; status: string; created_at: string; failed: number }[]
  remediation_performance: { total: number; completed: number; overdue: number; completion_rate: number }
}

export interface FilterOptions {
  asset_types?: string[]
  environments?: string[]
  criticalities?: string[]
  security_statuses?: string[]
  applications?: string[]
  owners?: { id: string; name: string }[]
  assignees?: { id: string; name: string }[]
  analysts?: { id: string; name: string }[]
  assets?: { id: string; name: string }[]
  severities?: string[]
  statuses?: string[]
  categories?: string[]
  incident_statuses?: string[]
  priorities?: string[]
}
