package com.example.notes.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.notes.data.Note
import com.example.notes.data.NoteRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.launch

class NotesViewModel(private val notes: NoteRepository) : ViewModel() {
    val state = MutableStateFlow<List<Note>>(emptyList())

    fun load() = viewModelScope.launch { state.value = notes.all() }
}
