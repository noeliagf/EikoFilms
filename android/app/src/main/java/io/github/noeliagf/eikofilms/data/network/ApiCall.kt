package io.github.noeliagf.eikofilms.data.network

import kotlinx.coroutines.CancellationException
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import retrofit2.Response
import java.io.IOException

/** An error worth showing to the user. [status] is null when the server couldn't be reached. */
class ApiException(val status: Int?, override val message: String) : Exception(message)

/**
 * Runs a Retrofit call and turns every outcome into a [Result]:
 * success, an HTTP error with the API's own message, or a network failure.
 */
suspend fun <T> apiCall(block: suspend () -> Response<T>): Result<T> = try {
    val response = block()
    if (response.isSuccessful) {
        @Suppress("UNCHECKED_CAST") // 204 No Content has no body: Unit for Response<Unit>
        Result.success((response.body() ?: Unit) as T)
    } else {
        Result.failure(ApiException(response.code(), errorMessage(response.code(), response.errorBody()?.string())))
    }
} catch (e: CancellationException) {
    throw e // never swallow coroutine cancellation
} catch (e: IOException) {
    Result.failure(ApiException(null, "Can't reach the server. Check your connection."))
} catch (e: SerializationException) {
    Result.failure(ApiException(null, "Unexpected response from the server."))
}

/**
 * FastAPI errors look like {"detail": "Some message"}, or for validation errors
 * {"detail": [{"loc": [...], "msg": "...", ...}]}.
 */
internal fun errorMessage(status: Int, body: String?): String {
    val detail = body?.let { runCatching { Json.parseToJsonElement(it).jsonObject["detail"] }.getOrNull() }
    val fromApi = when (detail) {
        is JsonPrimitive -> detail.contentOrNull
        is JsonArray -> (detail.firstOrNull() as? JsonObject)?.get("msg")?.jsonPrimitive?.contentOrNull
        else -> null
    }
    return fromApi ?: when (status) {
        401 -> "Your session has expired. Please log in again."
        404 -> "Not found."
        in 500..599 -> "Server error. Please try again later."
        else -> "Something went wrong ($status)."
    }
}
