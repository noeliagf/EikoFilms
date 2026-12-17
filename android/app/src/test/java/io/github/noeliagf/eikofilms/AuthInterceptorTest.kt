package io.github.noeliagf.eikofilms

import io.github.noeliagf.eikofilms.data.auth.TokenSource
import io.github.noeliagf.eikofilms.data.network.AuthInterceptor
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import okhttp3.OkHttpClient
import okhttp3.Protocol
import okhttp3.Request
import okhttp3.Response
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** Runs the interceptor in a real OkHttp chain whose last link answers instead of the network. */
class AuthInterceptorTest {
    private class FakeTokens(var token: String?) : TokenSource {
        var cleared = false
        override fun currentToken() = token
        override suspend fun clear() { cleared = true; token = null }
    }

    private var sent: Request? = null

    private fun call(tokens: FakeTokens, status: Int) {
        val client = OkHttpClient.Builder()
            .addInterceptor(AuthInterceptor(tokens, CoroutineScope(UnconfinedTestDispatcher())))
            .addInterceptor { chain ->
                sent = chain.request()
                Response.Builder().request(chain.request()).protocol(Protocol.HTTP_1_1)
                    .code(status).message("status $status").body("{}".toResponseBody()).build()
            }
            .build()
        client.newCall(Request.Builder().url("http://localhost:8000/users/me").build()).execute().close()
    }

    @Test
    fun `adds the bearer token`() {
        call(FakeTokens("abc"), 200)
        assertEquals("Bearer abc", sent?.header("Authorization"))
    }

    @Test
    fun `sends no header when logged out`() {
        call(FakeTokens(null), 200)
        assertNull(sent?.header("Authorization"))
    }

    @Test
    fun `a 401 with a token logs the user out`() {
        val tokens = FakeTokens("expired")
        call(tokens, 401)
        assertTrue(tokens.cleared)
    }

    @Test
    fun `a 401 without a token, or another error, keeps the session`() {
        val loggedOut = FakeTokens(null)
        call(loggedOut, 401)
        assertFalse(loggedOut.cleared)

        val loggedIn = FakeTokens("abc")
        call(loggedIn, 500)
        assertFalse(loggedIn.cleared)
    }
}
