// ACT-SURFACES: android.notes
package io.github.murtazanasir.mailr.notes

import android.app.Application
import android.content.pm.ShortcutManager
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performTouchInput
import androidx.compose.ui.test.longClick
import androidx.compose.ui.test.hasTestTag
import androidx.core.content.pm.ShortcutManagerCompat
import androidx.test.core.app.ApplicationProvider
import io.github.murtazanasir.mailr.AppGraph
import io.github.murtazanasir.mailr.TestGraph
import io.github.murtazanasir.mailr.data.auth.SessionStore
import io.github.murtazanasir.mailr.data.settings.ThemeMode
import io.github.murtazanasir.mailr.notes.data.Note
import io.github.murtazanasir.mailr.notes.data.ViewerState
import io.github.murtazanasir.mailr.notes.ui.NotesPage
import io.github.murtazanasir.mailr.notes.ui.NotesRoute
import io.github.murtazanasir.mailr.notes.ui.NotesViewModel
import io.github.murtazanasir.mailr.testing.createComposeRule
import io.github.murtazanasir.mailr.testing.eventually
import io.github.murtazanasir.mailr.testing.waitForNode
import io.github.murtazanasir.mailr.ui.MainActivity
import io.github.murtazanasir.mailr.ui.notes.NoteShortcuts
import io.github.murtazanasir.mailr.ui.notes.notesHost
import io.github.murtazanasir.mailr.ui.theme.MailrTheme
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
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
 * Notes in the launcher (note.add_to_app_shortcuts, 17 Dec 2026): the rules alone ([NoteShortcuts.plan]),
 * then through the Notes tab's menus: a note in the app icon's long-press menu after Ask and Dictate,
 * opening it in this app; its label following a rename; out of the menu (and a pinned copy disabled)
 * in Trash or the archive, back on restore; a full menu said, not dropped; gone at sign-out. "Add to
 * home screen" (note.add_to_home) shows only where the home screen can pin.
 */
@RunWith(RobolectricTestRunner::class)
@Config(application = Application::class, sdk = [34], qualifiers = "w411dp-h891dp")
class NoteShortcutsTest {
    @get:Rule(order = Int.MIN_VALUE) val graphs = TestGraph()
    @get:Rule val compose = createComposeRule()
    private lateinit var fake: FakeNotesServer
    private lateinit var g: AppGraph
    private lateinit var vm: NotesViewModel
    private val ctx get() = ApplicationProvider.getApplicationContext<Application>()
    private val sm get() = ctx.getSystemService(ShortcutManager::class.java)
    private val msgs = NoteShortcuts.Messages("trash", "archived", "gone")

    @Before fun setUp() {
        fake = graphs.closeLast(object : AutoCloseable {
            val f = FakeNotesServer().start()
            override fun close() = f.close()
        }).f
        SessionStore(ctx).apply {
            server = fake.server.url("/").toString().trimEnd('/')
            save("tok-1", "csrf-1", "me@example.com", "Me")
        }
        g = graphs.graph(ctx)
        vm = graphs.vm { NotesViewModel(g.notes.repo) }
        // The settings' DataStore lives as long as the JVM: start with no notes chosen.
        runBlocking { g.settings.update { it.copy(noteShortcuts = emptyList()) } }
    }

    private fun n(id: String, title: String = id, archived: Boolean = false, trash: Boolean = false) =
        Note(id = id, title = title, state = ViewerState(archived = archived), deletedAt = if (trash) "2026-12-17T10:00:00Z" else null)

    // ---------------------------------------------------------------- the rules alone

    @Test fun thePlanFollowsTheNotes() {
        val notes = listOf(n("a", "Shopping"), n("b", archived = true), n("c", trash = true))
        val p = NoteShortcuts.plan(listOf("a", "b", "c", "d"), notes, synced = true, slots = 13,
            dynamic = listOf("ask-assistant", "note:x", "note:a"), pinned = listOf("note:a", "note:b", "note:c", "note:d", "table:t"), messages = msgs)
        // Only the active note is in the menu, after Ask (0) and Dictate (1).
        assertEquals(listOf("a" to 2), p.menu.map { it.first.id to it.second })
        assertEquals("Shopping", p.menu.single().first.title)
        assertEquals(listOf("note:x"), p.remove)
        assertEquals(mapOf("note:b" to "archived", "note:c" to "trash", "note:d" to "gone"), p.disable)
        assertEquals(listOf("a"), p.enable.map { it.id })
        // A note gone for good drops out; archived and trashed ones wait for a restore.
        assertEquals(listOf("a", "b", "c"), p.keep)
    }

    @Test fun beforeTheFirstSyncNothingCountsAsGone() {
        val p = NoteShortcuts.plan(listOf("d"), emptyList(), synced = false, slots = 13, dynamic = emptyList(),
            pinned = listOf("note:d"), messages = msgs)
        assertTrue(p.disable.isEmpty())
        assertEquals(listOf("d"), p.keep)
    }

    @Test fun theLimitHoldsAndRanksFollowTheOrderAdded() {
        assertEquals(13, NoteShortcuts.slots(16, 3))
        assertEquals(0, NoteShortcuts.slots(2, 3))
        val notes = listOf(n("a"), n("b"), n("c"), n("old", archived = true))
        val chosen = listOf("a", "old", "b", "c")
        val p = NoteShortcuts.plan(chosen, notes, synced = true, slots = 2, dynamic = emptyList(), pinned = emptyList(), messages = msgs)
        assertEquals(listOf("a" to 2, "b" to 3), p.menu.map { it.first.id to it.second })
        // The archived note does not take a place.
        assertTrue(NoteShortcuts.fits("c", listOf("a", "old"), notes, 2))
        assertFalse(NoteShortcuts.fits("c", listOf("a", "b"), notes, 2))
        assertTrue(NoteShortcuts.fits("a", listOf("a", "b"), notes, 2))
    }

    // ---------------------------------------------------------------- through the Notes tab

    private fun show() {
        compose.setContent {
            MailrTheme(ThemeMode.LIGHT, dynamic = false) { NotesRoute(vm, notesHost(ctx, g, false, null, {}, {})) }
        }
        compose.waitForIdle()
    }

    private fun menu(entry: String) {
        compose.eventually("the ⋮ button") { compose.onAllNodes(hasContentDescription("More options")).fetchSemanticsNodes().isNotEmpty() }
        compose.onNodeWithContentDescription("More options").performClick()
        compose.onNodeWithText(entry).performClick()
    }

    private fun dynamic() = ShortcutManagerCompat.getDynamicShortcuts(ctx).associateBy { it.id }
    private fun pinned() = sm.pinnedShortcuts.associateBy { it.id }

    @Test fun aNoteJoinsTheLongPressMenuAndFollowsItsNote() {
        val shop = fake.note("checklist", "Shopping", listOf("milk"))
        runBlocking { g.notes.repo.pull() }
        g.noteShortcuts.start()
        show()
        compose.runOnIdle { vm.open(NotesPage.OpenNote(shop.id)) }
        val id = "note:${shop.id}"
        // ACT note.add_to_app_shortcuts @android.notes: the note in the menu, after Ask and Dictate.
        menu("Add to app shortcuts")
        compose.eventually("the line") { compose.onAllNodes(hasText("Added to app shortcuts")).fetchSemanticsNodes().isNotEmpty() }
        compose.eventually("the dynamic shortcut") { dynamic().containsKey(id) }
        val sc = dynamic().getValue(id)
        assertEquals("Shopping", sc.shortLabel.toString())
        assertEquals(2, sc.rank)
        assertEquals("mailr://notes/n/${shop.id}", sc.intent!!.dataString)
        assertEquals(MainActivity::class.java.name, sc.intent!!.component!!.className)
        // A rename: the menu's label follows.
        runBlocking { g.notes.repo.editNote(shop.id, title = "Groceries") }
        compose.eventually("the new label") { dynamic()[id]?.shortLabel?.toString() == "Groceries" }
        // In Trash: out of the menu; a restore brings it back.
        runBlocking { g.notes.repo.trash(shop.id) }
        compose.eventually("out of the menu") { !dynamic().containsKey(id) }
        runBlocking { g.notes.repo.restore(shop.id, isTable = false) }
        compose.eventually("back in the menu") { dynamic().containsKey(id) }
        // The menu entry now takes it out.
        compose.runOnIdle { vm.home(); vm.open(NotesPage.OpenNote(shop.id)) }
        menu("Remove from app shortcuts")
        compose.eventually("out of the menu") { !dynamic().containsKey(id) }
        assertTrue(runBlocking { g.settings.prefs.first() }.noteShortcuts.isEmpty())
        // ACT note.add_to_home @android.notes: pinned, with the same id; its label follows a rename.
        menu("Add to home screen")
        compose.eventually("the pinned shortcut") { pinned().containsKey(id) }
        runBlocking { g.notes.repo.editNote(shop.id, title = "Costco run") }
        compose.eventually("the pinned label") { pinned()[id]?.shortLabel?.toString() == "Costco run" }
        // In Trash the pinned copy is disabled with its line (Robolectric's launcher keeps no disabled
        // state on the entry, so the plan is what is checked here).
        runBlocking { g.notes.repo.trash(shop.id) }
        val plan = NoteShortcuts.plan(emptyList(), runBlocking { g.notes.repo.notes.first() }, synced = true, slots = 13,
            dynamic = emptyList(), pinned = pinned().keys, messages = NoteShortcuts.Messages.current())
        assertEquals(mapOf(id to "Note is in Trash"), plan.disable)
    }

    @Test fun theCardMenuAddsAndAFullMenuIsSaid() {
        val a = fake.note("checklist", "Shopping", listOf("milk"))
        val b = fake.note("text", "Ideas")
        runBlocking { g.notes.repo.pull() }
        // Room for one note beside Ask and Dictate.
        shadowOf(sm).setMaxShortcutCountPerActivity(3)
        g.noteShortcuts.start()
        show()
        compose.eventually("the card") { compose.onAllNodes(hasTestTag("card-${a.id}")).fetchSemanticsNodes().isNotEmpty() }
        compose.onNode(hasTestTag("card-${a.id}")).performTouchInput { longClick() }
        compose.onNodeWithText("Add to app shortcuts").performClick()
        compose.eventually("the dynamic shortcut") { dynamic().containsKey("note:${a.id}") }
        // The second does not fit: said, and the menu stays as it is.
        assertEquals("App shortcuts are full. Remove a note from them first.", runBlocking { g.noteShortcuts.toggle(b.id) })
        assertEquals(listOf(a.id), runBlocking { g.settings.prefs.first() }.noteShortcuts)
        // Archived: out of the menu, and its place is free.
        runBlocking { g.notes.repo.setState(a.id, archived = true, label = "Archived") }
        compose.eventually("out of the menu") { !dynamic().containsKey("note:${a.id}") }
        assertEquals("Added to app shortcuts", runBlocking { g.noteShortcuts.toggle(b.id) })
        compose.eventually("the second in the menu") { dynamic().containsKey("note:${b.id}") }
    }

    @Test fun signOutTakesTheNotesOutOfTheMenu() {
        val a = fake.note("text", "Plan")
        runBlocking { g.notes.repo.pull() }
        g.noteShortcuts.start()
        assertEquals("Added to app shortcuts", runBlocking { g.noteShortcuts.toggle(a.id) })
        eventually("the dynamic shortcut") { dynamic().containsKey("note:${a.id}") }
        g.sessions.clear()
        eventually("out of the menu") { dynamic().keys.none { it.startsWith("note:") } }
    }

    @Test fun addToHomeScreenHidesWhereTheHomeScreenCannotPin() {
        val a = fake.note("text", "Plan")
        runBlocking { g.notes.repo.pull() }
        shadowOf(sm).setIsRequestPinShortcutSupported(false)
        show()
        compose.runOnIdle { vm.open(NotesPage.OpenNote(a.id)) }
        compose.eventually("the ⋮ button") { compose.onAllNodes(hasContentDescription("More options")).fetchSemanticsNodes().isNotEmpty() }
        compose.onNodeWithContentDescription("More options").performClick()
        compose.waitForNode(hasText("Add to app shortcuts"))
        assertTrue(compose.onAllNodes(hasText("Add to home screen")).fetchSemanticsNodes().isEmpty())
    }
}
