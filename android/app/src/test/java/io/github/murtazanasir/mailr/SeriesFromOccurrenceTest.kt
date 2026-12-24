// ACT-SURFACES: android.calendar android.editor
package io.github.murtazanasir.mailr

import android.app.Application
import io.github.murtazanasir.mailr.data.api.CalendarEvent
import io.github.murtazanasir.mailr.data.api.MailrJson
import io.github.murtazanasir.mailr.data.cal.SeriesShift
import io.github.murtazanasir.mailr.data.db.CalEventEntity
import io.github.murtazanasir.mailr.data.db.CalMasterEntity
import io.github.murtazanasir.mailr.ui.calendar.toDraft
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.jsonPrimitive
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import java.time.OffsetDateTime
import java.time.ZoneId
import java.time.ZonedDateTime

/**
 * A change to "All events" made from one occurrence of a weekly series. A colour or a reminder
 * leaves the series' times alone; a move shifts the series by the same change, from its own first date
 * (as the web's shiftedMaster). The occurrence's own times would make its date the series' first date.
 */
@RunWith(RobolectricTestRunner::class)
@Config(application = Application::class, sdk = [34])
class SeriesFromOccurrenceTest {
    private val f = FakeCalendarServer()
    private val zone = ZoneId.systemDefault()

    @Before fun setUp() { f.start() }
    @After fun tearDown() = f.stop()

    private fun at(day: Int, h: Int, m: Int = 0) = ZonedDateTime.of(2026, 12, day, h, m, 0, 0, zone)
    private fun iso(t: ZonedDateTime) = t.toOffsetDateTime().toString()
    private fun instant(s: String) = OffsetDateTime.parse(s).toInstant()

    /** A weekly series on Tuesdays 10:00–11:00 from 1 Dec, and its 3rd occurrence (15 Dec) on the phone. */
    private fun seed(): CalendarEvent = runBlocking {
        val rule = "FREQ=WEEKLY;BYDAY=TU"
        val master = CalendarEvent("s1", "Standup", iso(at(1, 10)), iso(at(1, 11)), recurring = true, rrule = rule, etag = "\"v1\"")
        val occ = master.copy(start = iso(at(15, 10)), end = iso(at(15, 11)), occurrenceId = iso(at(15, 10)))
        f.db.calendar().putMasters(listOf(CalMasterEntity("s1", null, null, "\"v1\"", MailrJson.encodeToString(CalendarEvent.serializer(), master))))
        f.db.calendar().putEvents(listOf(CalEventEntity(occ.key, "s1", at(15, 10).toInstant().toEpochMilli(), at(15, 11).toInstant().toEpochMilli(),
            false, null, MailrJson.encodeToString(CalendarEvent.serializer(), occ))))
        f.on("PATCH", "calendar/events/s1") { _, _ -> f.json(MailrJson.encodeToString(CalendarEvent.serializer(), master.copy(etag = "\"v2\""))) }
        occ
    }

    @Test fun aColourOrReminderForAllEventsLeavesTheSeriesTimes() = runBlocking {
        val occ = seed()
        f.repo.updateEvent(occ, occ.toDraft().copy(color = "#d50000"), "all", false)
        f.repo.updateEvent(occ, occ.toDraft().copy(reminders = listOf(15), sendReminders = true), "all", false)
        val patches = f.sent("PATCH", "calendar/events/s1").map(f::body)
        assertEquals(2, patches.size)
        for (b in patches) {
            assertFalse("no start: $b", "start" in b)
            assertFalse("no end: $b", "end" in b)
            assertFalse("no all_day: $b", "all_day" in b)
            assertEquals("all", b["scope"]!!.jsonPrimitive.content)
        }
        assertEquals("#d50000", patches[0]["color"]!!.jsonPrimitive.content)
    }

    @Test fun aMoveForAllEventsShiftsTheSeriesFromItsFirstDate() = runBlocking {
        val occ = seed()
        // The 3rd Tuesday dragged to Wednesday 11:30 (an hour long), answered "All events".
        f.repo.updateEvent(occ, occ.toDraft().copy(start = iso(at(16, 11, 30)), end = iso(at(16, 12, 30))), "all", false)
        val b = f.body(f.sent("PATCH", "calendar/events/s1").single())
        assertEquals(at(2, 11, 30).toInstant(), instant(b["start"]!!.jsonPrimitive.content))
        assertEquals(at(2, 12, 30).toInstant(), instant(b["end"]!!.jsonPrimitive.content))
        assertEquals(false, b["all_day"]!!.jsonPrimitive.content.toBoolean())
        // The master on the phone moved too, so the Undo (back to the 15th) puts the series back on 1 Dec.
        val moved = occ.copy(start = iso(at(16, 11, 30)), end = iso(at(16, 12, 30)))
        f.repo.updateEvent(moved, moved.toDraft().copy(start = occ.start, end = occ.end), "all", false)
        val back = f.body(f.sent("PATCH", "calendar/events/s1").last())
        assertEquals(at(1, 10).toInstant(), instant(back["start"]!!.jsonPrimitive.content))
    }

    @Test fun aMoveForThisEventStillSendsTheOccurrencesTimes() = runBlocking {
        val occ = seed()
        f.repo.updateEvent(occ, occ.toDraft().copy(start = iso(at(16, 11, 30)), end = iso(at(16, 12, 30))), "this", false)
        val b = f.body(f.sent("PATCH", "calendar/events/s1").single())
        assertEquals(at(16, 11, 30).toInstant(), instant(b["start"]!!.jsonPrimitive.content))
        assertEquals("this", b["scope"]!!.jsonPrimitive.content)
    }

    @Test fun allDayShifts() {
        val z = ZoneId.of("America/Chicago")
        val occ = SeriesShift.Times("2026-12-15", "2026-12-16", true)
        val master = SeriesShift.Times("2026-12-01", "2026-12-02", true)
        // Two days later and two days long.
        assertEquals(SeriesShift.Times("2026-12-03", "2026-12-05", true),
            SeriesShift.shift(occ, SeriesShift.Times("2026-12-17", "2026-12-19", true), master, z))
        // A timed occurrence made all-day: the series becomes all-day from its own first date.
        val timedOcc = SeriesShift.Times("2026-12-15T10:00-06:00", "2026-12-15T11:00-06:00", false)
        val timedMaster = SeriesShift.Times("2026-12-01T10:00-06:00", "2026-12-01T11:00-06:00", false)
        assertEquals(SeriesShift.Times("2026-12-01", "2026-12-02", true),
            SeriesShift.shift(timedOcc, SeriesShift.Times("2026-12-15", "2026-12-16", true), timedMaster, z))
        assertTrue(SeriesShift.sameTimes(timedOcc, "2026-12-15T16:00Z", "2026-12-15T17:00Z", false, z))
    }
}
