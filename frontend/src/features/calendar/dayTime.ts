// A day with an optional time of day, as the date-and-time field edits it (fields.tsx).
import { gridInstant } from './geometry'
import { minutesOfDay, toISODate, todayISO, type ISODate } from '../../lib/dates'

export interface DayTime {
  day: ISODate | null
  minutes: number | null
}

export function dayTimeOf(d: Date, zone: string): DayTime {
  return { day: toISODate(d, zone), minutes: minutesOfDay(d, zone) }
}

/** The instant a DayTime names (a day alone: its start); null without a day. A time in the
 *  spring-forward gap moves forward. */
export function instantOf(v: DayTime, zone: string): Date | null {
  return v.day ? gridInstant(v.day, v.minutes ?? 0, zone) : null
}

/** Still ahead of now: a moment after now, or a day alone that is today or later. */
export function isAhead(v: DayTime, zone: string, now: Date): boolean {
  if (!v.day) return false
  if (v.minutes == null) return v.day >= todayISO(zone, now)
  return instantOf(v, zone)!.getTime() > now.getTime()
}
