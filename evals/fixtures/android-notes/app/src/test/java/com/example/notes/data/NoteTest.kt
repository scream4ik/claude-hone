package com.example.notes.data

import org.junit.Assert.assertEquals
import org.junit.Test

class NoteTest {
    @Test
    fun keepsItsText() = assertEquals("milk", Note(1, "milk").text)
}
