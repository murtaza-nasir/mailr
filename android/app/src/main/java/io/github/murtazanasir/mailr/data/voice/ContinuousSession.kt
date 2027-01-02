package io.github.murtazanasir.mailr.data.voice

/**
 * One dictation with the phone's recognizer, kept open across pauses. A platform recognizer ends
 * its session at its own end-of-speech, often at the first short pause in a sentence; here the
 * session lasts until Stop (or, hands-free, until [QUIET_MS] of quiet), and at most [MAX_MS].
 *
 * Two ways the recognizer may behave, both handled:
 * - a segmented session (Android 13+, RecognizerIntent.EXTRA_SEGMENTED_SESSION): the text comes
 *   in segments ([segment]) and the session ends once ([sessionEnded]);
 * - a single utterance: [utteranceEnded] with its text, after which listening is started again
 *   ([Platform.restart]) and the text of the next utterance is added to it.
 *
 * The heard text goes to [events] as one growing partial, and as one final when the session ends.
 * An error before any text keeps its code (the capture may fall back to the server); after some
 * text, the session ends with what was heard. All calls come on the main thread.
 */
class ContinuousSession(
    private val platform: Platform,
    private val events: SpeechEngine.Events,
    private val handsFree: Boolean,
    private val now: () -> Long,
) {
    /** What the session needs from the recognizer and the main thread. */
    interface Platform {
        /** Start listening again (posted: a recognizer refuses a start from its own callback). */
        fun restart()
        /** Stop listening; the recognizer then reports the last text. */
        fun stop()
        /** Run [block] after [delayMs] on the main thread; the returned function cancels it. */
        fun schedule(delayMs: Long, block: () -> Unit): () -> Unit
    }

    private val done = mutableListOf<String>()
    private var current = ""
    private var stopping = false
    /** Listening was started again at least once (a silence error then is a pause, not "nothing heard"). */
    private var restarted = false
    private var finished = false
    private val startedAt = now()
    private var quietTimer: (() -> Unit)? = null
    private var maxTimer: (() -> Unit)? = platform.schedule(MAX_MS) { stop() }

    val text: String get() = (done + current).filter { it.isNotBlank() }.joinToString(" ").trim()

    /** Stop (the button): the session ends when the recognizer reports its last text. */
    fun stop() {
        if (finished) return
        stopping = true
        platform.stop()
        // A recognizer that reports nothing after stopListening (it was between utterances).
        platform.schedule(STOP_GRACE_MS) { finish { events.final(text) } }
    }

    fun speechBegan() = clearQuiet()

    fun partial(text: String) {
        if (finished || text.isBlank()) return
        clearQuiet()
        current = text
        events.partial(this.text)
    }

    /** A segment of a segmented session is final. */
    fun segment(text: String) {
        if (finished) return
        current = ""
        if (text.isNotBlank()) done += text.trim()
        if (this.text.isNotEmpty()) events.partial(this.text)
    }

    /** A segmented session ended: by Stop, by the quiet a hands-free session asked for, or early. */
    fun sessionEnded() = ended(quiet = handsFree)

    /** A single utterance ended with [text]. */
    fun utteranceEnded(text: String) {
        if (finished) return
        current = ""
        if (text.isNotBlank()) done += text.trim()
        ended(quiet = false)
    }

    fun error(code: Int) {
        if (finished) return
        val silence = code == Dictation.ERROR_NO_MATCH || code == Dictation.ERROR_SPEECH_TIMEOUT
        when {
            text.isEmpty() && !(silence && restarted) -> finish { events.error(code) }
            silence -> { current = ""; ended(quiet = false) }
            else -> finish { events.final(text) }  // keep what was heard
        }
    }

    /** Ends without a result (Cancel). */
    fun cancel() = finish {}

    private fun ended(quiet: Boolean) {
        if (finished) return
        if (stopping || quiet || now() - startedAt >= MAX_MS) { finish { events.final(text) }; return }
        // The recognizer ended by itself: listen again. Hands-free, the dictation ends when no
        // speech starts within the quiet window.
        restarted = true
        if (handsFree && quietTimer == null) quietTimer = platform.schedule(QUIET_MS) { stop() }
        platform.restart()
    }

    private fun clearQuiet() {
        quietTimer?.invoke()
        quietTimer = null
    }

    private fun finish(report: () -> Unit) {
        if (finished) return
        finished = true
        clearQuiet()
        maxTimer?.invoke()
        maxTimer = null
        report()
    }

    companion object {
        /** Hands-free: this much quiet after speech ends the dictation. */
        const val QUIET_MS = 3_000L
        /** No dictation runs longer (as the server clips, ServerSpeechEngine). */
        const val MAX_MS = 120_000L
        /** How long Stop waits for the recognizer's last text. */
        const val STOP_GRACE_MS = 1_500L
    }
}
