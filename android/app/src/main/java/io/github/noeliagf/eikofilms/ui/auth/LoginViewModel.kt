package io.github.noeliagf.eikofilms.ui.auth

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import dagger.hilt.android.lifecycle.HiltViewModel
import io.github.noeliagf.eikofilms.data.repository.AuthRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

data class LoginUiState(
    val email: String = "",
    val password: String = "",
    val isRegister: Boolean = false,
    val isLoading: Boolean = false,
    val error: String? = null,
) {
    // Mirrors the backend's rules, so obvious mistakes are caught before a request.
    val canSubmit: Boolean
        get() = !isLoading && email.contains('@') && password.length >= (if (isRegister) 8 else 1)
}

@HiltViewModel
class LoginViewModel @Inject constructor(private val auth: AuthRepository) : ViewModel() {
    private val _state = MutableStateFlow(LoginUiState())
    val state: StateFlow<LoginUiState> = _state.asStateFlow()

    fun onEmailChange(value: String) = _state.update { it.copy(email = value, error = null) }
    fun onPasswordChange(value: String) = _state.update { it.copy(password = value, error = null) }
    fun toggleMode() = _state.update { it.copy(isRegister = !it.isRegister, error = null) }

    fun submit() {
        val current = _state.value
        if (!current.canSubmit) return
        _state.update { it.copy(isLoading = true, error = null) }
        viewModelScope.launch {
            val result = if (current.isRegister) {
                auth.register(current.email, current.password)
            } else {
                auth.login(current.email, current.password)
            }
            // On success the session changes and MainActivity swaps to the app: nothing to do here.
            _state.update { it.copy(isLoading = false, error = result.exceptionOrNull()?.message) }
        }
    }
}
