// ACT-SURFACES: android.calendar
package io.github.murtazanasir.mailr

import android.app.Application
import io.github.murtazanasir.mailr.ui.calendar.CalendarViewModel
import kotlinx.coroutines.launch
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

/**
 * A drag of one occurrence of a series (event.reschedule): "This event" and "All events" offer
 * Undo; "This and following" splits the series, so moving it back would split it again: no Undo.
 */
@RunWith(RobolectricTestRunner::class)
@Config(application = Application::class, sdk = [34])
class CalendarDragUndoTest {
    private val h = CalendarHarness()

    @Before fun setUp() { h.start() }
    @After fun tearDown() = h.stop()

    private fun dragAndAnswer(scope: String): io.github.murtazanasir.mailr.ui.mail.UiMessage {
        val vm = h.vm { CalendarViewModel(h.g) }
        val series = h.event.copy(recurring = true, rrule = "FREQ=WEEKLY", occurrenceId = h.event.start)
        val got = java.util.concurrent.CopyOnWriteArrayList<io.github.murtazanasir.mailr.ui.mail.UiMessage>()
        val watch = kotlinx.coroutines.CoroutineScope(kotlinx.coroutines.Dispatchers.Unconfined).launch { vm.messages.collect { got += it } }
        try {
            val start = h.start.toLocalDateTime().plusHours(1)
            vm.requestTimes(series, start, start.plusHours(1))
            vm.answerScope(scope)
            h.until("the move's message") { got.isNotEmpty() }
            return got.first()
        } finally {
            watch.cancel()
        }
    }

    @Test fun thisAndFollowingHasNoUndo() {
        val m = dragAndAnswer("following")
        assertNull(m.actionLabel)
        assertNull(m.action)
    }

    @Test fun thisEventKeepsItsUndo() {
        val m = dragAndAnswer("this")
        assertEquals("Undo", m.actionLabel)
        assertNotNull(m.action)
    }
}
