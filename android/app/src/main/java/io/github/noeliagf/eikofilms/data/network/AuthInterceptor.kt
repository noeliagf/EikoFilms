package io.github.noeliagf.eikofilms.data.network

import io.github.noeliagf.eikofilms.data.auth.TokenSource
import io.github.noeliagf.eikofilms.di.ApplicationScope
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.launch
import okhttp3.Interceptor
import okhttp3.Response
import javax.inject.Inject

/**
 * Adds "Authorization: Bearer <token>" to every request. If the API answers 401 to a
 * request that carried a token, the token is no longer valid (expired, user deleted...):
 * forget it, and the app goes back to the login screen.
 */
class AuthInterceptor @Inject constructor(
    private val tokenStore: TokenSource,
    @ApplicationScope private val scope: CoroutineScope,
) : Interceptor {
    override fun intercept(chain: Interceptor.Chain): Response {
        val token = tokenStore.currentToken()
        val request = chain.request().newBuilder().apply {
            if (token != null) header("Authorization", "Bearer $token")
        }.build()
        val response = chain.proceed(request)
        if (response.code == 401 && token != null) {
            scope.launch { tokenStore.clear() }
        }
        return response
    }
}
