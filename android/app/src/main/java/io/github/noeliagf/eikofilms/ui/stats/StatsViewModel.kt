package io.github.noeliagf.eikofilms.ui.stats

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import dagger.hilt.android.lifecycle.HiltViewModel
import io.github.noeliagf.eikofilms.api.models.StatsRead
import io.github.noeliagf.eikofilms.data.repository.StatsRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

data class StatsUiState(
    val stats: StatsRead? = null,
    val isLoading: Boolean = true,
    val error: String? = null,
    /** The month picked in the monthly chart (index into completedByMonth); the latest by default. */
    val selectedMonth: Int? = null,
)

@HiltViewModel
class StatsViewModel @Inject constructor(private val repository: StatsRepository) : ViewModel() {
    private val _state = MutableStateFlow(StatsUiState())
    val state: StateFlow<StatsUiState> = _state.asStateFlow()

    init {
        load()
    }

    fun load() {
        _state.update { it.copy(isLoading = true, error = null) }
        viewModelScope.launch {
            val result = repository.mine()
            _state.update { state ->
                result.fold(
                    onSuccess = { StatsUiState(stats = it, isLoading = false, selectedMonth = it.completedByMonth.lastIndex) },
                    onFailure = { state.copy(isLoading = false, error = it.message ?: "Couldn't load your stats") },
                )
            }
        }
    }

    fun selectMonth(index: Int) = _state.update { it.copy(selectedMonth = index) }
}
