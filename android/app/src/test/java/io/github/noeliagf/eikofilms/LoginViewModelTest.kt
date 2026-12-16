package io.github.noeliagf.eikofilms

import io.github.noeliagf.eikofilms.data.auth.Session
import io.github.noeliagf.eikofilms.ui.auth.LoginViewModel
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

class LoginViewModelTest {
    @get:Rule val mainDispatcher = MainDispatcherRule()
    private val auth = FakeAuthRepository()
    private val viewModel by lazy { LoginViewModel(auth) }

    @Test
    fun `cannot submit until the form is plausible`() {
        assertFalse(viewModel.state.value.canSubmit)
        viewModel.onEmailChange("ada@example.com")
        viewModel.onPasswordChange("x")
        assertTrue(viewModel.state.value.canSubmit)

        viewModel.toggleMode() // registering needs 8+ characters, like the API
        assertFalse(viewModel.state.value.canSubmit)
        viewModel.onPasswordChange("long-enough")
        assertTrue(viewModel.state.value.canSubmit)
    }

    @Test
    fun `successful login logs the user in`() {
        viewModel.onEmailChange("ada@example.com")
        viewModel.onPasswordChange("secret")
        viewModel.submit()

        assertEquals(listOf("login ada@example.com"), auth.calls)
        assertEquals(Session.LoggedIn("token"), auth.session.value)
        assertNull(viewModel.state.value.error)
        assertFalse(viewModel.state.value.isLoading)
    }

    @Test
    fun `register mode calls register`() {
        viewModel.toggleMode()
        viewModel.onEmailChange("ada@example.com")
        viewModel.onPasswordChange("long-enough")
        viewModel.submit()
        assertEquals(listOf("register ada@example.com"), auth.calls)
    }

    @Test
    fun `api error is shown and cleared when typing`() {
        auth.failWith = "Incorrect email or password"
        viewModel.onEmailChange("ada@example.com")
        viewModel.onPasswordChange("wrong")
        viewModel.submit()
        assertEquals("Incorrect email or password", viewModel.state.value.error)

        viewModel.onPasswordChange("wrong2")
        assertNull(viewModel.state.value.error)
    }
}
