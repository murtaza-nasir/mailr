package io.github.murtazanasir.mailr.data.cal

import io.github.murtazanasir.mailr.data.reminders.ReminderPlan
import java.time.Duration
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.time.temporal.ChronoUnit

/**
 * New times for a whole series ("All events") changed from one occurrence, as the web's
 * `shiftedMaster` (frontend/src/features/calendar/actions.ts). The series keeps its first date and
 * moves by the same wall-clock change as the occurrence: a move from the 3rd Tuesday to the 3rd
 * Wednesday at 10:00 moves the series one day and keeps its own start.
 */
object SeriesShift {
    data class Times(val start: String, val end: String?, val allDay: Boolean)

    /** True when [start], [end] and [allDay] are the occurrence's own times (a colour or reminder change). */
    fun sameTimes(occ: Times, start: String, end: String?, allDay: Boolean, zone: ZoneId): Boolean =
        allDay == occ.allDay && ReminderPlan.instant(start, zone) == ReminderPlan.instant(occ.start, zone) &&
            (end?.let { ReminderPlan.instant(it, zone) }) == (occ.end?.let { ReminderPlan.instant(it, zone) })

    /**
     * The master's times after the occurrence [occ] moved to [next]. Null when a time cannot be read.
     * An all-day result gives ISO dates (end exclusive); a timed one gives instants with the zone's offset.
     */
    fun shift(occ: Times, next: Times, master: Times, zone: ZoneId): Times? {
        val occStart = ReminderPlan.instant(occ.start, zone)?.let(Instant::ofEpochMilli) ?: return null
        val newStart = ReminderPlan.instant(next.start, zone)?.let(Instant::ofEpochMilli) ?: return null
        val masterStart = ReminderPlan.instant(master.start, zone)?.let(Instant::ofEpochMilli) ?: return null
        val occDay = if (occ.allDay) LocalDate.parse(occ.start.take(10)) else occStart.atZone(zone).toLocalDate()
        val newDay = if (next.allDay) LocalDate.parse(next.start.take(10)) else newStart.atZone(zone).toLocalDate()
        val masterDay = if (master.allDay) LocalDate.parse(master.start.take(10)) else masterStart.atZone(zone).toLocalDate()
        val days = ChronoUnit.DAYS.between(occDay, newDay)
        if (next.allDay) {
            // The series keeps the length the occurrence now has (at least one day).
            val span = next.end?.takeIf { it.length >= 10 }?.let { orNull { ChronoUnit.DAYS.between(newDay, LocalDate.parse(it.take(10))) } }
                ?.coerceAtLeast(1) ?: 1L
            val first = masterDay.plusDays(days)
            return Times(first.toString(), first.plusDays(span).toString(), true)
        }
        // A timed result: the same change of day and of time of day as the occurrence.
        val occMinutes = if (occ.allDay) 0 else minutesOfDay(occStart, zone)
        val masterMinutes = if (master.allDay) 0 else minutesOfDay(masterStart, zone)
        val minutes = minutesOfDay(newStart, zone) - occMinutes
        // Wall-clock arithmetic (LocalDateTime), so a series across a daylight-saving change keeps its hour.
        val start = masterDay.plusDays(days).atStartOfDay().plusMinutes((masterMinutes + minutes).toLong()).atZone(zone)
        val length = next.end?.let { ReminderPlan.instant(it, zone) }?.let { Duration.ofMillis(it - newStart.toEpochMilli()) }
            ?: Duration.ofHours(1)
        return Times(start.toOffsetDateTime().toString(), start.plus(length).toOffsetDateTime().toString(), false)
    }

    private fun minutesOfDay(t: Instant, zone: ZoneId): Int = t.atZone(zone).let { it.hour * 60 + it.minute }

    private inline fun <T> orNull(block: () -> T): T? = try { block() } catch (e: Exception) { null }
}
