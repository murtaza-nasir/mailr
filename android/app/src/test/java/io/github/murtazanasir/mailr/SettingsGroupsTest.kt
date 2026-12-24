// ACT-SURFACES: android.settings
package io.github.murtazanasir.mailr

import android.app.Application
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollToNode
import androidx.compose.ui.test.hasText
import io.github.murtazanasir.mailr.data.settings.Prefs
import io.github.murtazanasir.mailr.testing.createComposeRule
import io.github.murtazanasir.mailr.ui.settings.SettingsCallbacks
import io.github.murtazanasir.mailr.ui.settings.SettingsGroup
import io.github.murtazanasir.mailr.ui.settings.SettingsScreen
import io.github.murtazanasir.mailr.ui.theme.MailrTheme
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

/**
 * Settings opens on its groups, named as on the web; each group is its own page. Back on a group
 * returns to the groups, and a group opened from elsewhere in the app leaves Settings on Back.
 */
@RunWith(RobolectricTestRunner::class)
@Config(application = Application::class, sdk = [34])
class SettingsGroupsTest {
    @get:Rule val compose = createComposeRule()

    private var backs = 0

    private fun show(group: SettingsGroup? = null) = compose.setContent {
        MailrTheme {
            SettingsScreen(Prefs(), "Alex Morgan", "me@example.com", "https://mail.example.com", emptyList(),
                SettingsCallbacks(back = { backs++ }, update = {}, revoke = {}, signOut = {}, openWeb = {}, openMemory = {}), group = group)
        }
    }

    @Test fun theFirstPageListsTheGroupsAndEachOpensItsPage() {
        show()
        listOf("You", "Look", "Mail", "Calendar & tasks", "Notifications", "Ambrose").forEach { name ->
            compose.onNodeWithTag("settings-groups").performScrollToNode(hasText(name))
            compose.onNodeWithText(name).assertIsDisplayed()
        }
        compose.onNodeWithTag("settings-group-notifications").performClick()
        // Reminder alerts sit with the other notifications.
        compose.onNodeWithTag("settings-notifications").performScrollToNode(hasText("Full-screen alerts"))
        compose.onNodeWithText("Full-screen alerts").assertIsDisplayed()
    }

    @Test fun backOnAGroupReturnsToTheGroups() {
        show()
        compose.onNodeWithTag("settings-group-calendar").performClick()
        compose.onNodeWithText("Events without a reminder").assertIsDisplayed()
        compose.onNodeWithText("Calendar & tasks").assertIsDisplayed()
        compose.onNode(androidx.compose.ui.test.hasContentDescription("Back")).performClick()
        compose.onNodeWithTag("settings-groups").assertExists()
        assertEquals(0, backs)
    }

    @Test fun aGroupOpenedFromElsewhereLeavesSettingsOnBack() {
        show(SettingsGroup.MAIL)
        compose.onNodeWithTag("settings-mail").assertExists()
        compose.onNode(androidx.compose.ui.test.hasContentDescription("Back")).performClick()
        assertEquals(1, backs)
    }
}
