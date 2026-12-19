package io.github.murtazanasir.mailr.ui.notes

import io.github.murtazanasir.mailr.util.catching

import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Canvas
import android.net.Uri
import android.widget.Toast
import androidx.core.content.ContextCompat
import androidx.core.content.pm.ShortcutInfoCompat
import androidx.core.content.pm.ShortcutManagerCompat
import androidx.core.graphics.drawable.IconCompat
import io.github.murtazanasir.mailr.R
import io.github.murtazanasir.mailr.i18n.AppText
import io.github.murtazanasir.mailr.ui.MainActivity

/**
 * Whole screens in the launcher (18 Dec 2026): Notes, Tasks and Calendar, each from its ⋮ menu.
 * "Add to app shortcuts" puts the screen in the app icon's long-press menu, after Ask and Dictate and
 * before the notes there (NoteShortcuts.plan); "Add to home screen" pins it. Both use the id
 * `screen:<name>`, so a screen in the menu and its pinned copy are one entry. A tap opens the app on
 * that tab through the usual deep links (`mailr://notes`, `mailr://tasks`, `mailr://calendar`,
 * ui/DeepLinks.kt); signed out, the sign-in screen comes first and the tab after it.
 */
object ScreenShortcuts {
    const val NOTES = "notes"
    const val TASKS = "tasks"
    const val CALENDAR = "calendar"

    /** The screens there can be shortcuts to, in the bottom bar's order. */
    val ALL = listOf(CALENDAR, TASKS, NOTES)

    fun idOf(screen: String) = "screen:$screen"

    fun isScreen(id: String) = id.startsWith("screen:")

    /** [screens] as kept in the settings: known names only, each once, in the order added. */
    fun valid(screens: List<String>) = screens.distinct().filter { it in ALL }

    /** The tab's own name in the bottom bar. */
    fun label(screen: String): String = AppText.get(when (screen) {
        TASKS -> R.string.ui_shell_tab_tasks
        CALENDAR -> R.string.ui_shell_tab_calendar
        else -> R.string.ui_shell_tab_notes
    })

    private fun glyph(screen: String) = when (screen) {
        TASKS -> R.drawable.ic_shortcut_screen_tasks
        CALENDAR -> R.drawable.ic_shortcut_screen_calendar
        else -> R.drawable.ic_shortcut_screen_notes
    }

    /** The address that opens [screen]: the same `mailr://` links the app already answers. */
    fun uri(screen: String): String = "mailr://$screen"

    fun intent(context: Context, screen: String): Intent =
        Intent(Intent.ACTION_VIEW, Uri.parse(uri(screen)), context, MainActivity::class.java)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP)

    fun info(context: Context, screen: String, rank: Int = 0): ShortcutInfoCompat =
        ShortcutInfoCompat.Builder(context, idOf(screen))
            .setShortLabel(label(screen).take(25))
            .setLongLabel(label(screen).take(60))
            .setIcon(icon(context, screen))
            .setIntent(intent(context, screen))
            .setRank(rank)
            .build()

    /** The tab's glyph in white on the app's blue, drawn as the note shortcuts draw theirs (HomeShortcuts.icon). */
    fun icon(context: Context, screen: String): IconCompat {
        val size = (108 * context.resources.displayMetrics.density).toInt().coerceAtLeast(108)
        val bmp = Bitmap.createBitmap(size, size, Bitmap.Config.ARGB_8888)
        val c = Canvas(bmp)
        c.drawColor(ContextCompat.getColor(context, R.color.brand))
        ContextCompat.getDrawable(context, glyph(screen))?.mutate()?.let { d ->
            val inset = size * 33 / 100
            d.setBounds(inset, inset, size - inset, size - inset)
            d.draw(c)
        }
        return IconCompat.createWithAdaptiveBitmap(bmp)
    }

    /** Add to home screen (nav.screen_to_home): ask the launcher to pin [screen]; where it cannot, a short line says so. */
    fun pin(context: Context, screen: String) {
        val ok = ShortcutManagerCompat.isRequestPinShortcutSupported(context) &&
            catching { ShortcutManagerCompat.requestPinShortcut(context, info(context, screen), null) }.getOrDefault(false)
        if (!ok) Toast.makeText(context, AppText.get(io.github.murtazanasir.mailr.notes.R.string.notes_shortcut_unsupported), Toast.LENGTH_SHORT).show()
    }
}
