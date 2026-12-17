package io.github.noeliagf.eikofilms.data.auth

import android.content.Context
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import com.google.crypto.tink.Aead
import com.google.crypto.tink.KeyTemplates
import com.google.crypto.tink.RegistryConfiguration
import com.google.crypto.tink.aead.AeadConfig
import com.google.crypto.tink.integration.android.AndroidKeysetManager
import dagger.hilt.android.qualifiers.ApplicationContext
import io.github.noeliagf.eikofilms.di.ApplicationScope
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import java.util.Base64
import javax.inject.Inject
import javax.inject.Singleton

sealed interface Session {
    data object Loading : Session
    data object LoggedOut : Session
    data class LoggedIn(val token: String) : Session
}

private val Context.authDataStore by preferencesDataStore(name = "auth")
private val TOKEN_KEY = stringPreferencesKey("access_token")
private val ASSOCIATED_DATA = "eikofilms-access-token".toByteArray()

/**
 * Keeps the JWT on disk, encrypted.
 *
 * The token is encrypted with AES-256-GCM (Tink). The AES key itself is wrapped by a master
 * key that lives in the Android Keystore, in hardware when the device has it, and can never
 * be read out of it. Without the device, the stored token is useless.
 */
/** What the HTTP layer needs from the token storage; an interface so it can be faked in tests. */
interface TokenSource {
    fun currentToken(): String?
    suspend fun clear()
}

@Singleton
class TokenStore @Inject constructor(
    @ApplicationContext private val context: Context,
    @ApplicationScope scope: CoroutineScope,
) : TokenSource {
    private val aead: Aead by lazy {
        AeadConfig.register()
        AndroidKeysetManager.Builder()
            .withSharedPref(context, "eikofilms_keyset", "eikofilms_crypto")
            .withKeyTemplate(KeyTemplates.get("AES256_GCM"))
            .withMasterKeyUri("android-keystore://eikofilms_master_key")
            .build()
            .keysetHandle
            .getPrimitive(RegistryConfiguration.get(), Aead::class.java)
    }

    /** Loading until the first read from disk; the UI shows login or the app from there. */
    val session: StateFlow<Session> = context.authDataStore.data
        .map { prefs -> prefs[TOKEN_KEY]?.let(::decrypt)?.let { Session.LoggedIn(it) } ?: Session.LoggedOut }
        .catch { emit(Session.LoggedOut) }
        .stateIn(scope, SharingStarted.Eagerly, Session.Loading)

    /** Synchronous read for the HTTP interceptor. */
    override fun currentToken(): String? = (session.value as? Session.LoggedIn)?.token

    suspend fun save(token: String) {
        val encrypted = Base64.getEncoder().encodeToString(aead.encrypt(token.toByteArray(), ASSOCIATED_DATA))
        context.authDataStore.edit { it[TOKEN_KEY] = encrypted }
    }

    override suspend fun clear() {
        context.authDataStore.edit { it.remove(TOKEN_KEY) }
    }

    // A token we can't decrypt (e.g. the Keystore was reset) just means "logged out".
    private fun decrypt(value: String): String? = runCatching {
        String(aead.decrypt(Base64.getDecoder().decode(value), ASSOCIATED_DATA))
    }.getOrNull()
}
