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
import io.github.murtazanasir.mailr.notes.ui.ScreenShortcut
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
 * Notes and screens in the launcher, the rules alone (17-18 Dec 2026). "Add to app shortcuts" puts a
 * note or list in the app icon's long-press menu, after Ask and Dictate; "Add to home screen" pins one
 * (HomeShortcuts). Both use the id `note:<id>`, so a note in the menu and its pinned copy are one
 * entry with one label and icon. The Notes, Tasks and Calendar screens join the same menu from their
 * ⋮ menus (`screen:<name>`, ScreenShortcuts.kt).
 *
 * - The menu holds the chosen screens first, then the chosen notes that are neither archived nor in
 *   Trash, each in the order they were added, as many as the launcher's limit leaves after the app's
 *   other shortcuts ([slots]): screens and notes share those places.
 * - A pinned note follows its note: a rename updates the label; archive, Trash or a note gone for good
 *   disables it with a line the launcher shows on a tap; a restore enables it again.
 * - A note missing from the phone's copy counts as gone only after the first sync ([Inputs.synced]):
 *   before it, a fresh sign-in has no notes yet.
 */
object NoteShortcuts {
    /** Ask is 0 and Dictate 1 (AssistantSurfaces); the screens follow, then the notes. */
    const val FIRST_RANK = 2

    data class Messages(val trash: String, val archived: String, val gone: String) {
        companion object {
            fun current() = Messages(AppText.get(R.string.notes_shortcut_note_in_trash), AppText.get(R.string.notes_shortcut_note_archived),
                AppText.get(R.string.notes_shortcut_note_gone))
        }
    }

    /**
     * What to do with the launcher: [screens] the screens for the long-press menu with their ranks,
     * [menu] the notes for it with theirs, [remove] the menu's note and screen entries to take out,
     * [disable] pinned notes with their line, [enable] pinned notes to enable again and relabel,
     * [relabel] pinned screens to draw again (a new language), and [keep] the chosen notes to
     * remember (a note gone for good drops out).
     */
    data class Plan(
        val screens: List<Pair<String, Int>>,
        val menu: List<Pair<HomeShortcuts.Entry, Int>>,
        val remove: List<String>,
        val disable: Map<String, String>,
        val enable: List<HomeShortcuts.Entry>,
        val keep: List<String>,
        val relabel: List<String> = emptyList(),
    )

    /** An entry this file looks after: a note, a table, or a screen. */
    fun isItem(id: String) = id.startsWith("note:") || id.startsWith("table:") || ScreenShortcuts.isScreen(id)

    private fun active(n: Note) = n.deletedAt == null && !n.state.archived

    /** How many notes and screens fit: the launcher's [max] less the app's other shortcuts ([others]). */
    fun slots(max: Int, others: Int) = (max - others).coerceAtLeast(0)

    /** The chosen notes the menu would show now (not archived, not in Trash, on the phone). */
    fun shown(chosen: List<String>, notes: List<Note>): List<String> {
        val byId = notes.associateBy { it.id }
        return chosen.distinct().filter { id -> byId[id]?.let(::active) == true }
    }

    /** Whether [noteId] fits in the menu beside what is there (the chosen [screens] included). */
    fun fits(noteId: String, chosen: List<String>, notes: List<Note>, slots: Int, screens: List<String> = emptyList()) =
        noteId in chosen || ScreenShortcuts.valid(screens).size + shown(chosen, notes).size < slots

    /** Whether [screen] fits in the menu beside the chosen [screens] and notes. */
    fun fitsScreen(screen: String, screens: List<String>, chosen: List<String>, notes: List<Note>, slots: Int) =
        screen in screens || ScreenShortcuts.valid(screens).size + shown(chosen, notes).size < slots

    /**
     * [chosen] note ids in the order added; [dynamic] and [pinned] the launcher's current ids;
     * [synced] whether the phone's copy has been read from the server once; [screens] the chosen
     * screens in the order added.
     */
    fun plan(chosen: List<String>, notes: List<Note>, synced: Boolean, slots: Int, dynamic: Collection<String>,
             pinned: Collection<String>, messages: Messages, screens: List<String> = emptyList()): Plan {
        val byId = notes.associateBy { it.id }
        val screenMenu = ScreenShortcuts.valid(screens).take(slots).mapIndexed { i, s -> s to FIRST_RANK + i }
        val first = FIRST_RANK + screenMenu.size
        val menu = shown(chosen, notes).take(slots - screenMenu.size).mapIndexed { i, id -> HomeShortcuts.entry(byId.getValue(id)) to first + i }
        val inMenu = menu.map { HomeShortcuts.idOf("note", it.first.id) }.toSet() + screenMenu.map { ScreenShortcuts.idOf(it.first) }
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
        val relabel = pinned.filter(ScreenShortcuts::isScreen).map { it.removePrefix("screen:") }.filter { it in ScreenShortcuts.ALL }
        return Plan(screenMenu, menu, remove, disable, enable, keep, relabel)
    }
}

/**
 * The launcher side of [NoteShortcuts] for this app: the chosen notes and screens in the settings
 * (Prefs.noteShortcuts, Prefs.screenShortcuts), the menu entries' toggles, and the launcher kept in
 * step with the Notes module's copy while signed in. [start] runs when the app is first opened and at
 * sign-in; a background wake builds none of it. Sign-out takes the notes and screens out of the menu
 * (pinned ones stay; a tap opens sign-in).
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

    /** The chosen screens (ScreenShortcuts.kt), in the order added. */
    private val screensChosen: StateFlow<List<String>> by lazy {
        settings.prefs.map { it.screenShortcuts }.distinctUntilChanged().stateIn(scope, SharingStarted.Eagerly, emptyList())
    }
    private val screenFlows = java.util.concurrent.ConcurrentHashMap<String, StateFlow<Boolean>>()

    /**
     * The ⋮ entries of the Notes, Tasks or Calendar screen ([screen], ScreenShortcuts): "Add to home
     * screen" where the home screen can pin, and "Add to app shortcuts" or "Remove from app shortcuts".
     */
    fun screen(screen: String): ScreenShortcut = ScreenShortcut(
        screenFlows.getOrPut(screen) {
            screensChosen.map { screen in it }.distinctUntilChanged().stateIn(scope, SharingStarted.Eagerly, screen in screensChosen.value)
        },
        toggle = { toggleScreen(screen) },
        addToHome = if (!ShortcutManagerCompat.isRequestPinShortcutSupported(context)) null else ({ ScreenShortcuts.pin(context, screen) }),
    )

    private var started = false
    private var last: NoteShortcuts.Plan? = null

    /** What the plan is made from, without the parts of a note the launcher does not show. */
    private data class Inputs(val signedIn: Boolean, val chosen: List<String>, val notes: List<Note>, val synced: Boolean,
                              val screens: List<String>)

    @Synchronized
    fun start() {
        if (started) return
        started = true
        val r = repo()
        scope.launch {
            combine(session.map { it != null }.distinctUntilChanged(), settings.prefs.map { it.noteShortcuts }.distinctUntilChanged(),
                r.notes.map { list -> list.map(::slim) }.distinctUntilChanged(), r.syncedAt.map { it != null }.distinctUntilChanged(),
                settings.prefs.map { it.screenShortcuts }.distinctUntilChanged()) { s, c, n, y, sc ->
                Inputs(s, c, n, y, sc)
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
        val screens = settings.prefs.first().screenShortcuts
        if (!NoteShortcuts.fits(noteId, cur, notes, slots, screens)) return AppText.get(R.string.notes_app_shortcuts_full)
        settings.update { p -> p.copy(noteShortcuts = p.noteShortcuts + noteId) }
        return AppText.get(R.string.notes_added_to_app_shortcuts)
    }

    /**
     * The Notes, Tasks or Calendar screen in or out of the app icon's long-press menu (18 Dec 2026). It
     * shares the menu's places with the notes there: a full menu stays as it is and says so.
     */
    suspend fun toggleScreen(screen: String): String {
        val p0 = settings.prefs.first()
        if (screen in p0.screenShortcuts) {
            settings.update { p -> p.copy(screenShortcuts = p.screenShortcuts - screen) }
            return AppText.get(R.string.notes_removed_from_app_shortcuts)
        }
        val notes = repo().notes.first()
        val slots = withContext(Dispatchers.IO) { slots() }
        if (!NoteShortcuts.fitsScreen(screen, p0.screenShortcuts, p0.noteShortcuts, notes, slots)) return AppText.get(R.string.notes_app_shortcuts_full)
        settings.update { p -> p.copy(screenShortcuts = p.screenShortcuts + screen) }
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
        val p = NoteShortcuts.plan(i.chosen, i.notes, i.synced, slots(), dynamic, pinned, NoteShortcuts.Messages.current(), i.screens)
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
            if (p.relabel.isNotEmpty()) {
                val ranks = p.screens.toMap()
                ShortcutManagerCompat.updateShortcuts(context, p.relabel.map { ScreenShortcuts.info(context, it, ranks[it] ?: 0) })
            }
            val add = p.screens.map { (sc, rank) -> ScreenShortcuts.info(context, sc, rank) } + p.menu.map { (e, rank) -> info(e, rank) }
            if (add.isNotEmpty()) ShortcutManagerCompat.addDynamicShortcuts(context, add)
        }
    }

    private fun info(e: HomeShortcuts.Entry, rank: Int): ShortcutInfoCompat =
        HomeShortcuts.info(context, e, mailrNoteIntent(context, e.kind, e.id), rank)

    companion object {
        /** Sign-out: the notes and screens leave the long-press menu, also when the keeper never started in this process. */
        fun signedOut(context: Context) {
            val ours = catching { ShortcutManagerCompat.getDynamicShortcuts(context).map { it.id } }.getOrDefault(emptyList())
                .filter(NoteShortcuts::isItem)
            if (ours.isNotEmpty()) catching { ShortcutManagerCompat.removeDynamicShortcuts(context, ours) }
        }
    }
}
