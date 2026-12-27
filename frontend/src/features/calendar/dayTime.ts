// A day with an optional time of day, as the date-and-time field edits it (fields.tsx).
import { addDaysISO, fromZoned, minutesOfDay, parseISODate, toISODate, todayISO, type ISODate } from '../../lib/dates'

/** The UTC instant for `minutes` into `day` in `zone`. Kept here so date-time fields do not
 *  statically import the full calendar layout geometry module. */
export function gridInstant(day: ISODate, minutes: number, zone: string, later = false): Date {
  const extra = Math.floor(minutes / 1440)
  const m = minutes - extra * 1440
  const { year, month, day: d } = parseISODate(addDaysISO(day, extra))
  return fromZoned({ year, month, day: d, hour: Math.floor(m / 60), minute: m % 60 }, zone, later ? 'later' : 'compatible')
}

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
