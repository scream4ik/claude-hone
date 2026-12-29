package com.example.notes.data

data class Note(val id: Long, val text: String)

interface NoteRepository {
    suspend fun all(): List<Note>
    suspend fun save(note: Note)
}
