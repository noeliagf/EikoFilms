package io.github.noeliagf.eikofilms

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.lifecycle.ViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.hilt.navigation.compose.hiltViewModel
import dagger.hilt.android.AndroidEntryPoint
import dagger.hilt.android.lifecycle.HiltViewModel
import io.github.noeliagf.eikofilms.data.auth.Session
import io.github.noeliagf.eikofilms.data.repository.AuthRepository
import io.github.noeliagf.eikofilms.ui.auth.LoginScreen
import io.github.noeliagf.eikofilms.ui.navigation.MainScaffold
import io.github.noeliagf.eikofilms.ui.theme.EikoFilmsTheme
import javax.inject.Inject

@HiltViewModel
class MainViewModel @Inject constructor(auth: AuthRepository) : ViewModel() {
    val session = auth.session
}

@AndroidEntryPoint
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            EikoFilmsTheme {
                val viewModel: MainViewModel = hiltViewModel()
                val session by viewModel.session.collectAsStateWithLifecycle()
                // The session decides the whole UI: no token → login; token → the app.
                // Logging out (or a 401) clears the token and this switches back by itself.
                when (session) {
                    Session.Loading -> Box(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background))
                    Session.LoggedOut -> LoginScreen()
                    is Session.LoggedIn -> MainScaffold()
                }
            }
        }
    }
}
