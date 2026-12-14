// DateTimeField's value (fields.tsx): a day and minutes in the user's zone, the instant it names,
// and the future-only check that snooze, schedule send and reminders use.
import { describe, expect, it } from 'vitest'
import { dayTimeOf, instantOf, isAhead } from './fields'

const Z = 'America/Chicago'

describe('DayTime', () => {
  it('reads an instant in the user zone and back', () => {
    const v = dayTimeOf(new Date('2026-10-07T14:30:00Z'), Z)
    expect(v).toEqual({ day: '2026-10-07', minutes: 9 * 60 + 30 })
    expect(instantOf(v, Z)!.toISOString()).toBe('2026-10-07T14:30:00.000Z')
  })

  it('a day alone is its start; no day is no instant', () => {
    expect(instantOf({ day: '2026-10-07', minutes: null }, Z)!.toISOString()).toBe('2026-10-07T05:00:00.000Z')
    expect(instantOf({ day: null, minutes: null }, Z)).toBeNull()
  })

  it('a time in the spring-forward gap moves forward', () => {
    expect(instantOf({ day: '2027-03-14', minutes: 2 * 60 + 30 }, Z)!.toISOString()).toBe('2027-03-14T08:30:00.000Z')
  })

  it('is ahead only after now; a day alone counts until it ends', () => {
    const now = new Date('2026-10-07T15:00:00Z') // 10:00 in Chicago
    expect(isAhead({ day: '2026-10-07', minutes: 10 * 60 + 15 }, Z, now)).toBe(true)
    expect(isAhead({ day: '2026-10-07', minutes: 10 * 60 }, Z, now)).toBe(false)
    expect(isAhead({ day: '2026-10-07', minutes: null }, Z, now)).toBe(true)
    expect(isAhead({ day: '2026-10-06', minutes: null }, Z, now)).toBe(false)
    expect(isAhead({ day: null, minutes: null }, Z, now)).toBe(false)
  })
})
