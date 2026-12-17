package io.github.noeliagf.eikofilms

import io.github.noeliagf.eikofilms.api.infrastructure.Serializer
import io.github.noeliagf.eikofilms.api.models.ChatResponse
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.int
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * Decodes API responses with the same Json the app's Retrofit uses. Guards against models the
 * generator can't serialize (a free-form `input` once broke the build as Map<String, Any>).
 */
class ApiModelsTest {
    private val json = Serializer.kotlinxSerializationJson

    @Test
    fun `assistant reply with tool calls decodes`() {
        val body = """
            {
              "reply": "Try Stardew Valley.",
              "recommendations": [],
              "tool_calls": [
                {"name": "get_my_diary",
                 "input": {"type": null, "status": "completed", "min_rating": 8, "limit": 20},
                 "is_error": false},
                {"name": "get_my_stats", "input": {}}
              ]
            }
        """.trimIndent()

        val response = json.decodeFromString(ChatResponse.serializer(), body)

        assertEquals("Try Stardew Valley.", response.reply)
        val diary = response.toolCalls[0]
        assertEquals("get_my_diary", diary.name)
        assertEquals(JsonPrimitive("completed"), diary.input["status"])
        assertEquals(8, diary.input["min_rating"]!!.jsonPrimitive.int)
        assertTrue(response.toolCalls[1].input.isEmpty())
        assertEquals(false, response.toolCalls[1].isError) // default when missing
        assertNull(diary.input["missing"])
    }
}
