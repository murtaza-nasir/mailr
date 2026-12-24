package io.github.murtazanasir.mailr.ui.calendar

import androidx.compose.material3.SnackbarDuration
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.SnackbarResult
import io.github.murtazanasir.mailr.time.AppClock
import io.github.murtazanasir.mailr.ui.mail.UiMessage
import kotlinx.coroutines.withTimeoutOrNull

/**
 * Shows [m] and runs its action when tapped. A message with [UiMessage.until] (a delete's Undo)
 * stays until that time and then goes; when its turn comes after that time (behind another
 * snackbar), it shows without the button, since the action no longer works.
 */
suspend fun SnackbarHostState.showUiMessage(m: UiMessage, duration: SnackbarDuration, now: () -> Long = AppClock::millis) {
    val until = m.until
    val label = m.actionLabel?.takeIf { until == null || until > now() }
    val r = if (until != null && label != null) {
        withTimeoutOrNull(until - now()) { showSnackbar(m.text, label, duration = SnackbarDuration.Indefinite) }
    } else {
        showSnackbar(m.text, label, withDismissAction = label == null, duration = if (label == null) SnackbarDuration.Short else duration)
    }
    if (r == SnackbarResult.ActionPerformed) m.action?.invoke()
}
