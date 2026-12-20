package io.github.noeliagf.eikofilms.ui

import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performTextInput
import androidx.test.ext.junit.runners.AndroidJUnit4
import io.github.noeliagf.eikofilms.FakeAuthRepository
import io.github.noeliagf.eikofilms.MainDispatcherRule
import io.github.noeliagf.eikofilms.data.auth.Session
import io.github.noeliagf.eikofilms.ui.auth.LoginScreen
import io.github.noeliagf.eikofilms.ui.auth.LoginViewModel
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class LoginScreenTest {
    @get:Rule(order = 0) val main = MainDispatcherRule()
    @get:Rule(order = 1) val compose = createComposeRule()

    private val auth = FakeAuthRepository()

    private fun show() {
        val viewModel = LoginViewModel(auth)
        compose.setContent { LoginScreen(viewModel) }
    }

    @Test
    fun `log in is enabled only once both fields are filled`() {
        show()
        compose.onNodeWithText("Log in").assertIsNotEnabled()

        compose.onNodeWithText("Email").performTextInput("ana@example.com")
        compose.onNodeWithText("Log in").assertIsNotEnabled()
        compose.onNodeWithText("Password").performTextInput("secret")
        compose.onNodeWithText("Log in").assertIsEnabled().performClick()

        assertEquals(listOf("login ana@example.com"), auth.calls)
        assertEquals(Session.LoggedIn("token"), auth.session.value)
    }

    @Test
    fun `register mode asks for at least 8 characters`() {
        show()
        compose.onNodeWithText("New here? Create an account").performClick()
        compose.onNodeWithText("At least 8 characters").assertExists()

        compose.onNodeWithText("Email").performTextInput("ana@example.com")
        compose.onNodeWithText("Password").performTextInput("short")
        compose.onNodeWithText("Create account").assertIsNotEnabled()
        compose.onNodeWithText("Password").performTextInput("-but-long-now")
        compose.onNodeWithText("Create account").assertIsEnabled().performClick()

        assertEquals(listOf("register ana@example.com"), auth.calls)
    }

    @Test
    fun `shows the server's error message`() {
        auth.failWith = "Incorrect email or password"
        show()
        compose.onNodeWithText("Email").performTextInput("ana@example.com")
        compose.onNodeWithText("Password").performTextInput("wrong")
        compose.onNodeWithText("Log in").performClick()

        compose.onNodeWithText("Incorrect email or password").assertExists()
        assertEquals(Session.LoggedOut, auth.session.value)
    }
}
