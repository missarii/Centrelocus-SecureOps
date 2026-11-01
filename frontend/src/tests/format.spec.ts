import { describe, expect, it } from 'vitest'
import { formatBytes, formatDate, formatNumber, initials, timeAgo, titleCase } from '@/utils/format'

describe('format utilities', () => {
  it('formats byte sizes', () => {
    expect(formatBytes(null)).toBe('—')
    expect(formatBytes(0)).toBe('0 B')
    expect(formatBytes(2048)).toBe('2.0 KB')
  })

  it('formats numbers with a fallback', () => {
    expect(formatNumber(12345)).toMatch(/12[,.]?345/)
    expect(formatNumber(undefined)).toBe('—')
  })

  it('formats titles and initials', () => {
    expect(titleCase('critical')).toBe('Critical')
    expect(titleCase('in_progress')).toBe('In Progress')
    expect(initials('Ada Lovelace')).toBe('AL')
  })

  it('formats UTC dates without throwing on empty values', () => {
    expect(formatDate(null)).toBe('—')
    expect(formatDate('2026-03-01T10:30:00Z')).toContain('2026')
  })

  it('describes recent times', () => {
    const recent = new Date(Date.now() - 5 * 60 * 1000).toISOString()
    expect(timeAgo(recent)).toContain('5')
  })
})
