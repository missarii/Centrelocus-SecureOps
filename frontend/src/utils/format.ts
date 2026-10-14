export function titleCase(value?: string | null): string {
  if (!value) return '—'
  return value
    .replace(/[_-]+/g, ' ')
    .replace(/\b\w/g, (char) => char.toUpperCase())
}

export function formatDate(value?: string | null, withTime = false): string {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  return date.toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    ...(withTime ? { hour: '2-digit', minute: '2-digit' } : {}),
  })
}

export function timeAgo(value?: string | null): string {
  if (!value) return '—'
  const date = new Date(value).getTime()
  if (Number.isNaN(date)) return '—'
  const seconds = Math.round((Date.now() - date) / 1000)
  if (seconds < 60) return 'just now'
  const minutes = Math.round(seconds / 60)
  if (minutes < 60) return `${minutes}m ago`
  const hours = Math.round(minutes / 60)
  if (hours < 24) return `${hours}h ago`
  const days = Math.round(hours / 24)
  if (days < 30) return `${days}d ago`
  return formatDate(value)
}

export function formatNumber(value?: number | null): string {
  if (value === null || value === undefined) return '—'
  return new Intl.NumberFormat().format(value)
}

export function formatBytes(bytes?: number | null): string {
  if (bytes === null || bytes === undefined) return '—'
  const units = ['B', 'KB', 'MB', 'GB']
  let size = bytes
  let index = 0
  while (size >= 1024 && index < units.length - 1) {
    size /= 1024
    index += 1
  }
  return `${size.toFixed(index === 0 ? 0 : 1)} ${units[index]}`
}

export const severityOrder = ['critical', 'high', 'medium', 'low', 'informational']

export function severityClass(severity?: string | null): string {
  switch ((severity || '').toLowerCase()) {
    case 'critical':
      return 'bg-red-500/15 text-red-700 ring-red-500/40'
    case 'high':
      return 'bg-orange-500/15 text-orange-700 ring-orange-500/40'
    case 'medium':
      return 'bg-yellow-500/15 text-yellow-800 ring-yellow-500/40'
    case 'low':
      return 'bg-sky-500/15 text-sky-700 ring-sky-500/40'
    default:
      return 'bg-slate-500/15 text-slate-700 ring-slate-500/30'
  }
}

export function statusClass(status?: string | null): string {
  switch ((status || '').toLowerCase()) {
    case 'resolved':
    case 'completed':
    case 'closed':
    case 'implemented':
    case 'healthy':
    case 'connected':
    case 'ready':
    case 'approved':
    case 'passed':
      return 'bg-emerald-500/15 text-emerald-700 ring-emerald-500/40'
    case 'open':
    case 'registered':
    case 'not_started':
    case 'failed':
    case 'error':
      return 'bg-red-500/15 text-red-700 ring-red-500/40'
    case 'in_progress':
    case 'investigating':
    case 'running':
    case 'partially_implemented':
    case 'pending_verification':
    case 'pending_review':
    case 'queued':
    case 'attention':
    case 'triaged':
    case 'assigned':
      return 'bg-sky-500/15 text-sky-700 ring-sky-500/40'
    case 'pending':
    case 'needs_review':
    case 'overdue':
    case 'at_risk':
    case 'rejected':
    case 'unreachable':
      return 'bg-yellow-500/15 text-yellow-800 ring-yellow-500/40'
    case 'false_positive':
    case 'accepted_risk':
    case 'not_applicable':
    case 'cancelled':
    case 'not_configured':
    case 'unknown':
    case 'skipped':
      return 'bg-slate-500/15 text-slate-700 ring-slate-500/30'
    default:
      return 'bg-slate-500/15 text-slate-700 ring-slate-500/30'
  }
}

export function initials(name?: string | null): string {
  if (!name) return '?'
  return name
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() || '')
    .join('')
}
