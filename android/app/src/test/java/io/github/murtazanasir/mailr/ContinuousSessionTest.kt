package io.github.murtazanasir.mailr

import io.github.murtazanasir.mailr.data.voice.ContinuousSession
import io.github.murtazanasir.mailr.data.voice.Dictation
import io.github.murtazanasir.mailr.data.voice.SpeechEngine
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** Dictation with the phone's recognizer stays open across pauses (ContinuousSession). */
class ContinuousSessionTest {
    private var clock = 0L
    private val log = mutableListOf<String>()
    private val timers = mutableListOf<Triple<Long, () -> Unit, BooleanArray>>()  // due, block, cancelled

    private val platform = object : ContinuousSession.Platform {
        override fun restart() { log += "restart" }
        override fun stop() { log += "stop" }
        override fun schedule(delayMs: Long, block: () -> Unit): () -> Unit {
            val cancelled = booleanArrayOf(false)
            timers += Triple(clock + delayMs, block, cancelled)
            return { cancelled[0] = true }
        }
    }

    private val events = object : SpeechEngine.Events {
        override fun ready() {}
        override fun level(rms: Float) {}
        override fun partial(text: String) { log += "partial:$text" }
        override fun final(text: String) { log += "final:$text" }
        override fun error(code: Int) { log += "error:$code" }
    }

    private fun session(handsFree: Boolean = false) = ContinuousSession(platform, events, handsFree) { clock }

    private fun advance(ms: Long) {
        clock += ms
        timers.filter { it.first <= clock && !it.third[0] }.forEach { it.third[0] = true; it.second() }
    }

    private val finals get() = log.filter { it.startsWith("final:") || it.startsWith("error:") }

    @Test
    fun aPauseMidSentenceListensAgainAndKeepsTheText() {
        val s = session()
        s.partial("Add eggs")
        s.utteranceEnded("Add eggs")  // the recognizer stopped at a pause
        assertEquals("restart", log.last())
        s.partial("and berries")
        assertEquals("partial:Add eggs and berries", log.last())
        s.utteranceEnded("and berries to the list")
        s.stop()
        s.utteranceEnded("")
        assertEquals(listOf("final:Add eggs and berries to the list"), finals)
    }

    @Test
    fun aSegmentedSessionJoinsItsSegmentsAndEndsAtStop() {
        val s = session()
        s.segment("Remind me to call Dana")
        s.partial("tomorrow")
        assertEquals("partial:Remind me to call Dana tomorrow", log.last())
        s.segment("tomorrow morning")
        s.stop()
        s.sessionEnded()
        assertEquals(listOf("final:Remind me to call Dana tomorrow morning"), finals)
        assertTrue("restart" !in log)
    }

    @Test
    fun aSilenceErrorAfterARestartIsAPauseNotTheEnd() {
        val s = session()
        s.utteranceEnded("Book a table")
        s.error(Dictation.ERROR_SPEECH_TIMEOUT)  // no speech yet in the new utterance
        assertEquals(listOf("restart", "restart"), log.filter { it == "restart" })
        s.utteranceEnded("for four")
        s.stop()
        s.error(Dictation.ERROR_NO_MATCH)
        assertEquals(listOf("final:Book a table for four"), finals)
    }

    @Test
    fun handsFreeEndsAfterThreeSecondsOfQuiet() {
        val s = session(handsFree = true)
        s.utteranceEnded("Add milk")
        advance(2_000)
        s.speechBegan()  // speech again inside the window: keep going
        s.partial("and bread")
        advance(2_000)
        s.utteranceEnded("and bread")
        advance(ContinuousSession.QUIET_MS)
        assertEquals("stop", log.last())
        s.error(Dictation.ERROR_NO_MATCH)
        assertEquals(listOf("final:Add milk and bread"), finals)
    }

    @Test
    fun aHandsFreeSegmentedSessionEndsWhenTheRecognizerReportsTheQuiet() {
        val s = session(handsFree = true)
        s.segment("What is on my calendar")
        s.sessionEnded()
        assertEquals(listOf("final:What is on my calendar"), finals)
    }

    @Test
    fun anErrorBeforeAnyTextKeepsItsCodeAndOneAfterKeepsTheText() {
        session().error(Dictation.ERROR_LANGUAGE_UNAVAILABLE)
        assertEquals(listOf("error:${Dictation.ERROR_LANGUAGE_UNAVAILABLE}"), finals)
        log.clear()
        val s = session()
        s.utteranceEnded("Send the report")
        s.error(Dictation.ERROR_AUDIO)
        assertEquals(listOf("final:Send the report"), finals)
    }

    @Test
    fun stopEndsEvenWhenTheRecognizerReportsNothing() {
        val s = session()
        s.utteranceEnded("Call the bank")
        s.stop()
        advance(ContinuousSession.STOP_GRACE_MS)
        assertEquals(listOf("final:Call the bank"), finals)
        s.utteranceEnded("late")  // after the end: ignored
        assertEquals(1, finals.size)
    }

    @Test
    fun noDictationRunsLongerThanTwoMinutes() {
        val s = session()
        s.utteranceEnded("A long message")
        advance(ContinuousSession.MAX_MS)
        assertEquals("stop", log.last())
        s.utteranceEnded("")
        assertEquals(listOf("final:A long message"), finals)
    }

    @Test
    fun cancelEndsWithoutAResult() {
        val s = session()
        s.utteranceEnded("Never mind")
        s.cancel()
        s.utteranceEnded("more")
        assertEquals(emptyList<String>(), finals)
    }
}
