package io.github.murtazanasir.mailr.ui.notes

import io.github.murtazanasir.mailr.util.catching

import android.content.Context
import androidx.core.content.pm.ShortcutInfoCompat
import androidx.core.content.pm.ShortcutManagerCompat
import io.github.murtazanasir.mailr.data.auth.Session
import io.github.murtazanasir.mailr.data.settings.AppSettings
import io.github.murtazanasir.mailr.i18n.AppText
import io.github.murtazanasir.mailr.notes.HomeShortcuts
import io.github.murtazanasir.mailr.notes.R
import io.github.murtazanasir.mailr.notes.data.Note
import io.github.murtazanasir.mailr.notes.data.NotesRepository
import io.github.murtazanasir.mailr.ui.ask.AssistantSurfaces
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/**
 * Notes in the launcher, the rules alone (17 Dec 2026). "Add to app shortcuts" puts a note or list in
 * the app icon's long-press menu, after Ask and Dictate; "Add to home screen" pins one
 * (HomeShortcuts). Both use the id `note:<id>`, so a note in the menu and its pinned copy are one
 * entry with one label and icon.
 *
 * - The menu holds the chosen notes that are neither archived nor in Trash, in the order they were
 *   added, as many as the launcher's limit leaves after the app's other shortcuts ([slots]).
 * - A pinned note follows its note: a rename updates the label; archive, Trash or a note gone for good
 *   disables it with a line the launcher shows on a tap; a restore enables it again.
 * - A note missing from the phone's copy counts as gone only after the first sync ([Inputs.synced]):
 *   before it, a fresh sign-in has no notes yet.
 */
object NoteShortcuts {
    /** Ask is 0 and Dictate 1 (AssistantSurfaces); the notes follow. */
    const val FIRST_RANK = 2

    data class Messages(val trash: String, val archived: String, val gone: String) {
        companion object {
            fun current() = Messages(AppText.get(R.string.notes_shortcut_note_in_trash), AppText.get(R.string.notes_shortcut_note_archived),
                AppText.get(R.string.notes_shortcut_note_gone))
        }
    }

    /**
     * What to do with the launcher: [menu] the notes for the long-press menu with their ranks,
     * [remove] the menu's note entries to take out, [disable] pinned notes with their line, [enable]
     * pinned notes to enable again and relabel, and [keep] the chosen notes to remember (a note gone
     * for good drops out).
     */
    data class Plan(
        val menu: List<Pair<HomeShortcuts.Entry, Int>>,
        val remove: List<String>,
        val disable: Map<String, String>,
        val enable: List<HomeShortcuts.Entry>,
        val keep: List<String>,
    )

    fun isItem(id: String) = id.startsWith("note:") || id.startsWith("table:")

    private fun active(n: Note) = n.deletedAt == null && !n.state.archived

    /** How many notes fit: the launcher's [max] less the app's other shortcuts ([others]). */
    fun slots(max: Int, others: Int) = (max - others).coerceAtLeast(0)

    /** The chosen notes the menu would show now (not archived, not in Trash, on the phone). */
    fun shown(chosen: List<String>, notes: List<Note>): List<String> {
        val byId = notes.associateBy { it.id }
        return chosen.distinct().filter { id -> byId[id]?.let(::active) == true }
    }

    /** Whether [noteId] fits in the menu beside what is there. */
    fun fits(noteId: String, chosen: List<String>, notes: List<Note>, slots: Int) =
        noteId in chosen || shown(chosen, notes).size < slots

    /**
     * [chosen] note ids in the order added; [dynamic] and [pinned] the launcher's current ids;
     * [synced] whether the phone's copy has been read from the server once.
     */
    fun plan(chosen: List<String>, notes: List<Note>, synced: Boolean, slots: Int, dynamic: Collection<String>,
             pinned: Collection<String>, messages: Messages): Plan {
        val byId = notes.associateBy { it.id }
        val menu = shown(chosen, notes).take(slots).mapIndexed { i, id -> HomeShortcuts.entry(byId.getValue(id)) to FIRST_RANK + i }
        val inMenu = menu.map { HomeShortcuts.idOf("note", it.first.id) }.toSet()
        val remove = dynamic.filter { isItem(it) && it !in inMenu }
        val disable = LinkedHashMap<String, String>()
        val enable = ArrayList<HomeShortcuts.Entry>()
        for (sid in pinned) {
            if (!sid.startsWith("note:")) continue
            val n = byId[sid.removePrefix("note:")]
            when {
                n == null -> if (synced) disable[sid] = messages.gone
                n.deletedAt != null -> disable[sid] = messages.trash
                n.state.archived -> disable[sid] = messages.archived
                else -> enable += HomeShortcuts.entry(n)
            }
        }
        val keep = chosen.distinct().filter { id -> byId[id] != null || !synced }
        return Plan(menu, remove, disable, enable, keep)
    }
}

/**
 * The launcher side of [NoteShortcuts] for this app: the chosen notes in the settings
 * (Prefs.noteShortcuts), the menu entry's toggle, and the launcher kept in step with the Notes module's
 * copy while signed in. [start] runs when the app is first opened and at sign-in; a background wake
 * builds none of it. Sign-out takes the notes out of the menu (pinned ones stay; a tap opens sign-in).
 */
class NoteShortcutKeeper(
    private val context: Context,
    private val settings: AppSettings,
    private val session: StateFlow<Session?>,
    private val repo: () -> NotesRepository,
    private val scope: CoroutineScope,
) {
    /** The chosen notes, for the menus' "Add to app shortcuts" or "Remove from app shortcuts". */
    val chosen: StateFlow<Set<String>> by lazy {
        settings.prefs.map { it.noteShortcuts.toSet() }.distinctUntilChanged().stateIn(scope, SharingStarted.Eagerly, emptySet())
    }

    private var started = false
    private var last: NoteShortcuts.Plan? = null

    /** What the plan is made from, without the parts of a note the launcher does not show. */
    private data class Inputs(val signedIn: Boolean, val chosen: List<String>, val notes: List<Note>, val synced: Boolean)

    @Synchronized
    fun start() {
        if (started) return
        started = true
        val r = repo()
        scope.launch {
            combine(session.map { it != null }.distinctUntilChanged(), settings.prefs.map { it.noteShortcuts }.distinctUntilChanged(),
                r.notes.map { list -> list.map(::slim) }.distinctUntilChanged(), r.syncedAt.map { it != null }.distinctUntilChanged()) { s, c, n, y ->
                Inputs(s, c, n, y)
            }.distinctUntilChanged().collect { i -> withContext(Dispatchers.IO) { follow(i) } }
        }
    }

    /** Only what the launcher shows or the plan reads, so an edit to a note's text changes nothing. */
    private fun slim(n: Note) = Note(id = n.id, kind = n.kind, title = n.title, color = n.color, deletedAt = n.deletedAt, state = n.state)

    private fun slots(): Int {
        val max = catching { ShortcutManagerCompat.getMaxShortcutCountPerActivity(context) }.getOrDefault(4)
        val dynamic = catching { ShortcutManagerCompat.getDynamicShortcuts(context).map { it.id } }.getOrDefault(emptyList())
        val others = (dynamic.filterNot(NoteShortcuts::isItem) + AssistantSurfaces.ASK_ID + AssistantSurfaces.DICTATE_ID).toSet().size
        return NoteShortcuts.slots(max, others)
    }

    /**
     * ACT note.add_to_app_shortcuts @android.notes: in or out of the app icon's long-press menu. A note
     * that does not fit leaves the menu as it is and says so.
     */
    suspend fun toggle(noteId: String): String {
        if (noteId.startsWith("local-")) return AppText.get(R.string.notes_shortcut_not_saved)
        val cur = settings.prefs.first().noteShortcuts
        if (noteId in cur) {
            settings.update { p -> p.copy(noteShortcuts = p.noteShortcuts - noteId) }
            return AppText.get(R.string.notes_removed_from_app_shortcuts)
        }
        val notes = repo().notes.first()
        val slots = withContext(Dispatchers.IO) { slots() }
        if (!NoteShortcuts.fits(noteId, cur, notes, slots)) return AppText.get(R.string.notes_app_shortcuts_full)
        settings.update { p -> p.copy(noteShortcuts = p.noteShortcuts + noteId) }
        return AppText.get(R.string.notes_added_to_app_shortcuts)
    }

    private suspend fun follow(i: Inputs) {
        val dynamic = catching { ShortcutManagerCompat.getDynamicShortcuts(context).map { it.id } }.getOrDefault(emptyList())
        if (!i.signedIn) {
            last = null
            signedOut(context)
            return
        }
        val pinned = catching { context.getSystemService(android.content.pm.ShortcutManager::class.java).pinnedShortcuts.map { it.id } }
            .getOrDefault(emptyList())
        val p = NoteShortcuts.plan(i.chosen, i.notes, i.synced, slots(), dynamic, pinned, NoteShortcuts.Messages.current())
        if (p.keep != i.chosen) settings.update { s -> s.copy(noteShortcuts = s.noteShortcuts.filter { it in p.keep }) }
        if (p == last) return
        last = p
        catching {
            if (p.remove.isNotEmpty()) ShortcutManagerCompat.removeDynamicShortcuts(context, p.remove)
            p.disable.entries.groupBy({ it.value }, { it.key }).forEach { (message, ids) ->
                ShortcutManagerCompat.disableShortcuts(context, ids, message)
            }
            if (p.enable.isNotEmpty()) {
                val ranks = p.menu.associate { (e, rank) -> e.id to rank }
                val infos = p.enable.map { info(it, ranks[it.id] ?: 0) }
                ShortcutManagerCompat.enableShortcuts(context, infos)
                ShortcutManagerCompat.updateShortcuts(context, infos)
            }
            if (p.menu.isNotEmpty()) ShortcutManagerCompat.addDynamicShortcuts(context, p.menu.map { (e, rank) -> info(e, rank) })
        }
    }

    private fun info(e: HomeShortcuts.Entry, rank: Int): ShortcutInfoCompat =
        HomeShortcuts.info(context, e, mailrNoteIntent(context, e.kind, e.id), rank)

    companion object {
        /** Sign-out: the notes leave the long-press menu, also when the keeper never started in this process. */
        fun signedOut(context: Context) {
            val ours = catching { ShortcutManagerCompat.getDynamicShortcuts(context).map { it.id } }.getOrDefault(emptyList())
                .filter(NoteShortcuts::isItem)
            if (ours.isNotEmpty()) catching { ShortcutManagerCompat.removeDynamicShortcuts(context, ours) }
        }
    }
}
