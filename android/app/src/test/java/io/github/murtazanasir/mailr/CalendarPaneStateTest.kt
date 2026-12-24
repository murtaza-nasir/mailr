// ACT-SURFACES: android.calendar android.tasks android.editor
package io.github.murtazanasir.mailr

import android.app.Application
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.StateRestorationTester
import androidx.compose.ui.test.performTextInput
import io.github.murtazanasir.mailr.data.api.CalendarEvent
import io.github.murtazanasir.mailr.testing.createComposeRule
import io.github.murtazanasir.mailr.testing.eventually
import io.github.murtazanasir.mailr.time.AppClock
import io.github.murtazanasir.mailr.ui.calendar.CalPane
import io.github.murtazanasir.mailr.ui.calendar.CalendarViewModel
import io.github.murtazanasir.mailr.ui.calendar.EditorFor
import io.github.murtazanasir.mailr.ui.calendar.CalPaneSaver
import io.github.murtazanasir.mailr.ui.calendar.TaskEditorState
import io.github.murtazanasir.mailr.ui.calendar.TaskPane
import io.github.murtazanasir.mailr.ui.calendar.TaskPaneSaver
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import java.time.LocalDate
import java.time.LocalDateTime

/**
 * The event and task editors across a recreated activity (a font size or language change, or the
 * system ending the process): the open pane and the typed fields come back.
 */
@RunWith(RobolectricTestRunner::class)
@Config(application = Application::class, sdk = [34], qualifiers = "w900dp-h700dp")
class CalendarPaneStateTest {
    @get:Rule val compose = createComposeRule()
    private val h = CalendarHarness()
    private val tomorrow: LocalDate = AppClock.today().plusDays(1)

    @Before fun setUp() { h.start() }
    @After fun tearDown() = h.stop()

    private fun settle(what: String, cond: () -> Boolean) = eventually(what, idle = {
        compose.mainClock.advanceTimeBy(100)
        compose.waitForIdle()
        h.idle()
    }, check = cond)

    private fun iso(t: LocalDateTime) = t.atZone(java.time.ZoneId.systemDefault()).toOffsetDateTime().toString()
    private val design get() = CalendarEvent("g1", "Design review", iso(tomorrow.atTime(10, 0)), iso(tomorrow.atTime(11, 0)))

    private fun exists(text: String) = compose.onAllNodes(hasText(text)).fetchSemanticsNodes().isNotEmpty()

    /** A new event's typed title outlives a recreated activity (the system ending the process restores the same way). */
    @Test fun aNewEventsTitleOutlivesARecreatedActivity() {
        val vm = h.vm { CalendarViewModel(h.g) }
        val tester = StateRestorationTester(compose)
        tester.setContent {
            MaterialTheme {
                EditorFor(vm, CalPane.Edit(null, tomorrow.atTime(10, 0)), emptyList(), null, null, 9, saving = false,
                    onClose = {}, onSave = { _, _, _, _, _ -> }, onDelete = { _, _ -> })
            }
        }
        compose.onAllNodes(hasSetTextAction())[0].performTextInput("Planning lunch")
        compose.waitForIdle()
        tester.emulateSavedInstanceStateRestore()
        settle("the title is back") { exists("Planning lunch") }
    }

    /** The open pane outlives a recreated activity: an event's editor comes back on the same event and start. */
    @Test fun theOpenPaneIsKept() {
        val edit = CalPane.Edit(design, tomorrow.atTime(10, 0), allDay = true)
        val back = with(CalPaneSaver) { restore(androidx.compose.runtime.saveable.SaverScope { true }.save(edit)!!) }
        assertEquals(edit, back)
        val detail = CalPane.Detail("g1|x", prep = true)
        assertEquals(detail, with(CalPaneSaver) { restore(androidx.compose.runtime.saveable.SaverScope { true }.save(detail)!!) })
        val task = TaskPane.Edit("t1", parent = "p1")
        assertEquals(task, with(TaskPaneSaver) { restore(androidx.compose.runtime.saveable.SaverScope { true }.save(task)!!) })
    }

    /** A new task's typed title and due date come back after a recreated activity. */
    @Test fun aNewTasksFieldsAreKept() {
        val s = TaskEditorState(null, null, null, "n1")
        s.title = "Book the venue"
        s.dueDate = tomorrow
        val again = TaskEditorState(null, null, null, "n1").apply { restoreKept(s.keptFields()) }
        assertEquals("Book the venue", again.title)
        assertEquals(tomorrow, again.dueDate)
    }
}
