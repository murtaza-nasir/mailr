package io.github.murtazanasir.mailr

import android.app.Application
import androidx.test.core.app.ApplicationProvider
import io.github.murtazanasir.mailr.data.auth.SessionStore
import io.github.murtazanasir.mailr.data.repo.MailView
import io.github.murtazanasir.mailr.testing.eventually
import io.github.murtazanasir.mailr.ui.mail.MailboxViewModel
import okhttp3.mockwebserver.Dispatcher
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okhttp3.mockwebserver.RecordedRequest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

/** Back from a search or a folder in the Mail tab returns to the view before it, then to the Inbox. */
@RunWith(RobolectricTestRunner::class)
@Config(application = Application::class, sdk = [34])
class MailBackTest {
    @get:Rule(order = Int.MIN_VALUE) val graphs = TestGraph()
    private lateinit var server: MockWebServer
    private lateinit var g: AppGraph

    @Before fun setUp() {
        server = MockWebServer()
        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest) = MockResponse().setResponseCode(404).setBody("""{"detail":"not here"}""")
        }
        server.start()
        val ctx = ApplicationProvider.getApplicationContext<Application>()
        SessionStore(ctx).apply {
            server = this@MailBackTest.server.url("/").toString()
            save("tok", "csrf", "me@example.com", "Me")
        }
        g = graphs.graph(ctx)
    }

    @After fun tearDown() {
        graphs.close()
        server.shutdown()
    }

    @Test fun backFromASearchReturnsToTheViewItWasRunFrom() {
        val vm = graphs.vm { MailboxViewModel(g) }
        assertFalse(vm.canGoBack.value)
        vm.open(MailView("sent", title = "Sent"))
        vm.open(MailView("all", q = "budget", title = "Search results"))
        eventually("search shown") { vm.canGoBack.value }
        vm.back()
        assertEquals("sent", vm.view.value.view)
        assertTrue(vm.canGoBack.value)
        vm.back()
        assertEquals("inbox", vm.view.value.view)
        eventually("at home") { !vm.canGoBack.value }
    }

    @Test fun aSecondSearchStillReturnsToTheFirstView() {
        val vm = graphs.vm { MailboxViewModel(g) }
        vm.open(MailView("all", q = "budget", title = "Search results"))
        vm.open(MailView("all", q = "budget 2027", title = "Search results"))
        vm.back()
        assertEquals("inbox", vm.view.value.view)
        assertEquals(null, vm.view.value.q)
    }
}
