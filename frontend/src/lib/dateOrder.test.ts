// English dates come in one order across the app, the order of the browser's region:
// en-US "Oct 8", en-GB "8 Oct" (and an English UI in a German browser: day first).
import { afterEach, describe, expect, it, vi } from 'vitest'
import { dateLocale } from '../i18n'
import { formatDate } from './dates'
import { formatDateTime, formatListDate } from './format'

function browser(...languages: string[]) {
  vi.stubGlobal('window', {})
  vi.stubGlobal('navigator', { language: languages[0], languages })
}

describe('English date order', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('follows a US browser: month first everywhere', () => {
    browser('en-US', 'en')
    expect(dateLocale()).toBe('en-US')
    expect(formatDate('2026-10-08', 'short')).toBe('Oct 8')
    expect(formatDate('2026-10-08', 'day')).toBe('Thu, Oct 8')
    const now = new Date('2026-10-20T12:00:00Z')
    expect(formatListDate('2026-10-08T15:00:00Z', now)).toBe('Oct 8')
    expect(formatDateTime('2026-10-08T15:00:00Z')).toMatch(/^Thu, Oct 8\b/)
  })

  it('follows a British browser: day first everywhere', () => {
    browser('en-GB', 'en')
    expect(dateLocale()).toBe('en-GB')
    expect(formatDate('2026-10-08', 'short')).toBe('8 Oct')
    expect(formatDate('2026-10-08', 'day')).toBe('Thu 8 Oct')
    const now = new Date('2026-10-20T12:00:00Z')
    expect(formatListDate('2026-10-08T15:00:00Z', now)).toBe('8 Oct')
    expect(formatDateTime('2026-10-08T15:00:00Z')).toMatch(/^Thu 8 Oct\b/)
  })

  it('takes the region of another language for an English page', () => {
    browser('de-DE', 'de')
    expect(dateLocale()).toBe('en-DE')
    expect(formatDate('2026-10-08', 'short')).toBe('8 Oct')
  })
})
