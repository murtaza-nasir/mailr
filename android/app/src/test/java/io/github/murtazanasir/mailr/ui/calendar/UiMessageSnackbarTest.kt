package io.github.murtazanasir.mailr.ui.calendar

import androidx.compose.material3.SnackbarDuration
import androidx.compose.material3.SnackbarHostState
import io.github.murtazanasir.mailr.ui.mail.UiMessage
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.yield
import org.junit.Assert.assertEquals
import org.junit.Test

/**
 * A plain JVM test, without Robolectric: a SnackbarHostState written outside a Compose screen in a
 * Robolectric JVM leaves Compose's main dispatcher stuck for every Compose test after it.
 */
class UiMessageSnackbarTest {
    /** The Undo snackbar of a delete goes when the window ends; shown later, it has no button. */
    @Test fun aLateUndoSnackbarHasNoButton() = runBlocking {
        val host = SnackbarHostState()
        var ran = false
        val late = UiMessage("Event deleted", "Undo") { ran = true }.until(1_000L)
        val show = launch { host.showUiMessage(late, SnackbarDuration.Long, now = { 2_000L }) }
        yield()
        assertEquals(null, host.currentSnackbarData?.visuals?.actionLabel)
        assertEquals("Event deleted", host.currentSnackbarData?.visuals?.message)
        host.currentSnackbarData?.dismiss()
        show.join()
        assertEquals(false, ran)
    }
}
