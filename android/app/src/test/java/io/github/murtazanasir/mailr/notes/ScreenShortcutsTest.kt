// ACT-SURFACES: android.notes android.tasks android.calendar
package io.github.murtazanasir.mailr.notes

import android.app.Application
import android.content.Intent
import android.content.pm.ShortcutManager
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.core.content.pm.ShortcutManagerCompat
import androidx.test.core.app.ApplicationProvider
import io.github.murtazanasir.mailr.CalendarHarness
import io.github.murtazanasir.mailr.data.settings.ThemeMode
import io.github.murtazanasir.mailr.notes.data.Note
import io.github.murtazanasir.mailr.notes.data.ViewerState
import io.github.murtazanasir.mailr.notes.ui.NotesRoute
import io.github.murtazanasir.mailr.notes.ui.NotesViewModel
import io.github.murtazanasir.mailr.testing.createComposeRule
import io.github.murtazanasir.mailr.testing.eventually
import io.github.murtazanasir.mailr.testing.waitForNode
import io.github.murtazanasir.mailr.ui.Destination
import io.github.murtazanasir.mailr.ui.MainActivity
import io.github.murtazanasir.mailr.ui.notes.NoteShortcuts
import io.github.murtazanasir.mailr.ui.notes.ScreenShortcuts
import io.github.murtazanasir.mailr.ui.notes.notesHost
import io.github.murtazanasir.mailr.ui.parseDeepLink
import io.github.murtazanasir.mailr.ui.theme.MailrTheme
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import androidx.compose.runtime.getValue
import androidx.compose.runtime.setValue
import androidx.compose.material.icons.outlined.MoreVert
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config

/**
 * Whole screens in the launcher (nav.screen_to_app_shortcuts, nav.screen_to_home, 18 Dec 2026): the
 * rules alone (screens after Ask and Dictate and before the notes, one shared limit), the tap's route
 * (`mailr://notes`, `mailr://tasks`, `mailr://calendar` to the tab), the keeper (a full menu said, sign-out
 * empties it), and the ⋮ entries (the Notes grid's own ⋮; the entries Tasks and Calendar add to theirs).
 */
@RunWith(RobolectricTestRunner::class)
@Config(application = Application::class, sdk = [34], qualifiers = "w411dp-h891dp")
class ScreenShortcutsTest {
    @get:Rule val compose = createComposeRule()
    private val h = CalendarHarness()
    private val ctx get() = ApplicationProvider.getApplicationContext<Application>()
    private val sm get() = ctx.getSystemService(ShortcutManager::class.java)
    private val msgs = NoteShortcuts.Messages("trash", "archived", "gone")

    @Before fun setUp() {
        h.start()
        // The settings' DataStore lives as long as the JVM: start with nothing chosen.
        runBlocking { h.g.settings.update { it.copy(noteShortcuts = emptyList(), screenShortcuts = emptyList()) } }
    }

    @After fun tearDown() = h.stop()

    private fun n(id: String, archived: Boolean = false) = Note(id = id, title = id, state = ViewerState(archived = archived))

    private fun dynamic() = ShortcutManagerCompat.getDynamicShortcuts(ctx).associateBy { it.id }
    private fun pinned() = sm.pinnedShortcuts.associateBy { it.id }

    // ---------------------------------------------------------------- the rules alone

    @Test fun screensComeBeforeTheNotesAndShareTheirPlaces() {
        val notes = listOf(n("a"), n("b"), n("c"))
        val p = NoteShortcuts.plan(listOf("a", "b", "c"), notes, synced = true, slots = 4,
            dynamic = listOf("ask-assistant", "screen:notes", "note:c"), pinned = listOf("screen:calendar", "screen:mail"),
            messages = msgs, screens = listOf("tasks", "calendar", "mail", "tasks"))
        // Ask 0, Dictate 1, then the screens in the order added (an unknown name and a repeat dropped), then the notes.
        assertEquals(listOf("tasks" to 2, "calendar" to 3), p.screens)
        assertEquals(listOf("a" to 4, "b" to 5), p.menu.map { it.first.id to it.second })
        // Screens and notes that are no longer in the menu leave it.
        assertEquals(listOf("screen:notes", "note:c"), p.remove)
        // A pinned screen is drawn again (its label in the current language); an unknown one is left alone.
        assertEquals(listOf("calendar"), p.relabel)
        assertTrue(p.disable.isEmpty())
    }

    @Test fun aFullMenuKeepsTheScreensFirst() {
        val notes = listOf(n("a"), n("b"))
        val p = NoteShortcuts.plan(listOf("a", "b"), notes, synced = true, slots = 2, dynamic = emptyList(), pinned = emptyList(),
            messages = msgs, screens = listOf("notes", "tasks", "calendar"))
        assertEquals(listOf("notes" to 2, "tasks" to 3), p.screens)
        assertTrue(p.menu.isEmpty())
        // Nothing to add beside two notes in two places; an archived note leaves its place free.
        assertFalse(NoteShortcuts.fitsScreen("tasks", emptyList(), listOf("a", "b"), notes, 2))
        assertTrue(NoteShortcuts.fitsScreen("tasks", emptyList(), listOf("a", "b"), listOf(n("a"), n("b", archived = true)), 2))
        assertTrue(NoteShortcuts.fitsScreen("tasks", listOf("tasks", "notes"), emptyList(), emptyList(), 2))
        // A note does not fit beside two screens in two places.
        assertFalse(NoteShortcuts.fits("a", emptyList(), notes, 2, screens = listOf("notes", "tasks")))
        assertTrue(NoteShortcuts.fits("a", emptyList(), notes, 3, screens = listOf("notes", "tasks")))
    }

    // ---------------------------------------------------------------- the tap

    @Test fun eachScreenOpensItsTab() {
        val want = mapOf(
            ScreenShortcuts.NOTES to Destination.Notes("grid", ""),
            ScreenShortcuts.TASKS to Destination.Task(null, null),
            ScreenShortcuts.CALENDAR to Destination.Event(null, null),
        )
        for ((screen, dest) in want) {
            val i = ScreenShortcuts.intent(ctx, screen)
            assertEquals(Intent.ACTION_VIEW, i.action)
            assertEquals("mailr://$screen", i.dataString)
            assertEquals(MainActivity::class.java.name, i.component!!.className)
            assertTrue(i.flags and Intent.FLAG_ACTIVITY_NEW_TASK != 0)
            // From the launcher: not one of the app's own links, and any signed-in server (or none).
            assertEquals(dest, parseDeepLink(i))
            assertEquals(dest, parseDeepLink(i, serverHost = "mail.example.com", internal = false))
        }
    }

    // ---------------------------------------------------------------- the keeper

    @Test fun aScreenJoinsTheMenuAndAFullMenuIsSaid() {
        // Room for one entry beside Ask and Dictate.
        shadowOf(sm).setMaxShortcutCountPerActivity(3)
        h.g.noteShortcuts.start()
        assertEquals("Added to app shortcuts", runBlocking { h.g.noteShortcuts.toggleScreen(ScreenShortcuts.TASKS) })
        h.until("the dynamic shortcut") { dynamic().containsKey("screen:tasks") }
        val sc = dynamic().getValue("screen:tasks")
        assertEquals("Tasks", sc.shortLabel.toString())
        assertEquals(2, sc.rank)
        assertEquals("mailr://tasks", sc.intent!!.dataString)
        // The second does not fit: said, and the menu stays as it is.
        assertEquals("App shortcuts are full. Remove a note from them first.",
            runBlocking { h.g.noteShortcuts.toggleScreen(ScreenShortcuts.CALENDAR) })
        assertEquals(listOf("tasks"), runBlocking { h.g.settings.prefs.first() }.screenShortcuts)
        // Out again: its place is free.
        assertEquals("Removed from app shortcuts", runBlocking { h.g.noteShortcuts.toggleScreen(ScreenShortcuts.TASKS) })
        h.until("out of the menu") { !dynamic().containsKey("screen:tasks") }
        assertEquals("Added to app shortcuts", runBlocking { h.g.noteShortcuts.toggleScreen(ScreenShortcuts.CALENDAR) })
        h.until("the calendar in the menu") { dynamic().containsKey("screen:calendar") }
    }

    @Test fun signOutTakesTheScreensOutOfTheMenu() {
        h.g.noteShortcuts.start()
        runBlocking { h.g.noteShortcuts.toggleScreen(ScreenShortcuts.NOTES) }
        h.until("the dynamic shortcut") { dynamic().containsKey("screen:notes") }
        // Sign-out forgets the chosen screens with the chosen notes (MailrApp runs forgetContent).
        runBlocking { h.g.settings.forgetContent() }
        assertTrue(runBlocking { h.g.settings.prefs.first() }.screenShortcuts.isEmpty())
        runBlocking { h.g.noteShortcuts.toggleScreen(ScreenShortcuts.NOTES) }
        h.until("back in the menu") { dynamic().containsKey("screen:notes") }
        h.g.sessions.clear()
        h.until("out of the menu") { dynamic().keys.none { it.startsWith("screen:") } }
    }

    // ---------------------------------------------------------------- the ⋮ menus

    private fun more(cd: String, entry: String) {
        compose.eventually("the ⋮ button") { compose.onAllNodes(hasContentDescription(cd)).fetchSemanticsNodes().isNotEmpty() }
        compose.onNodeWithContentDescription(cd).performClick()
        compose.waitForNode(hasText(entry))
        compose.onNodeWithText(entry).performClick()
    }

    /**
     * The ⋮ of Tasks and Calendar as those screens build it (TasksRoute, CalendarRoute): their routes
     * need the app's own Application, so the menu is shown here on its own with the same entries.
     */
    @androidx.compose.runtime.Composable
    private fun ScreenMenu(screen: String) {
        val sc = androidx.compose.runtime.remember { h.g.noteShortcuts.screen(screen) }
        val snackbar = androidx.compose.runtime.remember { androidx.compose.material3.SnackbarHostState() }
        val scope = androidx.compose.runtime.rememberCoroutineScope()
        var more by androidx.compose.runtime.remember { androidx.compose.runtime.mutableStateOf(false) }
        androidx.compose.foundation.layout.Column {
            androidx.compose.foundation.layout.Box {
                androidx.compose.material3.IconButton(onClick = { more = true }) {
                    androidx.compose.material3.Icon(androidx.compose.material.icons.Icons.Outlined.MoreVert, "More")
                }
                io.github.murtazanasir.mailr.look.DropdownMenu(more, { more = false }) {
                    io.github.murtazanasir.mailr.notes.ui.ScreenShortcutMenuItems(sc, { more = false }) { work ->
                        scope.launch { snackbar.showSnackbar(work()) }
                    }
                }
            }
            androidx.compose.material3.SnackbarHost(snackbar)
        }
    }

    @Test fun theTasksMenuAddsTheScreen() {
        h.g.noteShortcuts.start()
        compose.setContent { MailrTheme(ThemeMode.LIGHT, dynamic = false) { ScreenMenu(ScreenShortcuts.TASKS) } }
        // ACT nav.screen_to_app_shortcuts @android.tasks
        more("More", "Add to app shortcuts")
        compose.eventually("the line") { compose.onAllNodes(hasText("Added to app shortcuts")).fetchSemanticsNodes().isNotEmpty() }
        compose.eventually("the dynamic shortcut") { dynamic().containsKey("screen:tasks") }
        more("More", "Remove from app shortcuts")
        compose.eventually("out of the menu") { !dynamic().containsKey("screen:tasks") }
        // ACT nav.screen_to_home @android.tasks: pinned with the same id.
        more("More", "Add to home screen")
        compose.eventually("the pinned shortcut") { pinned().containsKey("screen:tasks") }
        assertEquals("Tasks", pinned().getValue("screen:tasks").shortLabel.toString())
    }

    @Test fun theCalendarMenuAddsTheScreen() {
        h.g.noteShortcuts.start()
        compose.setContent { MailrTheme(ThemeMode.LIGHT, dynamic = false) { ScreenMenu(ScreenShortcuts.CALENDAR) } }
        // ACT nav.screen_to_app_shortcuts @android.calendar
        more("More", "Add to app shortcuts")
        compose.eventually("the dynamic shortcut") { dynamic().containsKey("screen:calendar") }
        assertEquals("mailr://calendar", dynamic().getValue("screen:calendar").intent!!.dataString)
        // ACT nav.screen_to_home @android.calendar
        more("More", "Add to home screen")
        compose.eventually("the pinned shortcut") { pinned().containsKey("screen:calendar") }
    }

    @Test fun theNotesGridMenuAddsTheScreen() {
        h.g.noteShortcuts.start()
        val vm = h.vm { NotesViewModel(h.g.notes.repo) }
        compose.setContent {
            MailrTheme(ThemeMode.LIGHT, dynamic = false) { NotesRoute(vm, notesHost(ctx, h.g, false, null, {}, {})) }
        }
        // ACT nav.screen_to_app_shortcuts @android.notes
        more("More options", "Add to app shortcuts")
        compose.eventually("the dynamic shortcut") { dynamic().containsKey("screen:notes") }
        assertEquals("Notes", dynamic().getValue("screen:notes").shortLabel.toString())
        // ACT nav.screen_to_home @android.notes
        more("More options", "Add to home screen")
        compose.eventually("the pinned shortcut") { pinned().containsKey("screen:notes") }
    }

    @Test fun addToHomeScreenHidesWhereTheHomeScreenCannotPin() {
        shadowOf(sm).setIsRequestPinShortcutSupported(false)
        compose.setContent { MailrTheme(ThemeMode.LIGHT, dynamic = false) { ScreenMenu(ScreenShortcuts.CALENDAR) } }
        compose.onNodeWithContentDescription("More").performClick()
        compose.waitForNode(hasText("Add to app shortcuts"))
        assertTrue(compose.onAllNodes(hasText("Add to home screen")).fetchSemanticsNodes().isEmpty())
    }
}
