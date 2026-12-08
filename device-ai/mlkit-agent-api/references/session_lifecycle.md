This reference details conversation lifecycle management and memory hygiene with
the **ML Kit GenAI Agent API**.

*** ** * ** ***

## 1. Multi-turn session persistence

Multi-turn conversation history resides in RAM indexed by `sessionId` by
default. Optionally configure an `AgentSessionStore` on `Agent.Builder` to
persist history across process restarts:

- Obtain a scoped `AgentSession` using `runner.getOrCreateSession(sessionId)`.
- Store `sessionId` in `SavedStateHandle` to preserve multi-turn context across Android configuration changes (for example, screen rotation) or across restarts when `AgentSessionStore` is configured.
- Calling `session.runAsync(content)` automatically continues the conversation thread.
- Call `suspend fun getHistory(): List<Content>` on `AgentSession` to read an immutable chronological snapshot of `USER` and `MODEL` turns (lazy-loading persisted history from `AgentSessionStore` when present).

```kotlin
import com.google.mlkit.genai.prompt.Content

class ChatViewModel(
    private val runner: AgentRunner,
    savedStateHandle: SavedStateHandle
) : ViewModel() {
    private val KEY_SESSION = "session_id"
    val sessionId: String =
        savedStateHandle[KEY_SESSION] ?: UUID.randomUUID().toString().also {
            savedStateHandle[KEY_SESSION] = it
        }
    val session: AgentSession = runner.getOrCreateSession(sessionId)

    fun sendMessage(prompt: String): Flow<AgentEvent> {
        val content = Content.builder().text(prompt).build()
        return session.runAsync(content)
    }

    override fun onCleared() {
        super.onCleared()
        // Evict specific session when user exits chat
        session.close() // or runner.deleteSession(sessionId)
    }
}
```

*** ** * ** ***

## 2. Ephemeral single-turn execution

For tasks where conversation history isn't needed (for example, photo editing
macros, one-off text summaries), invoke `runner.runSingleTurnAsync(content)`
directly:

```kotlin
val content = Content.builder().text("Summarize this document: ...").build()
runner.runSingleTurnAsync(content)
    .textTokens()
    .collect { token ->
        showSummary(token)
    }
```

When executing in single-turn mode using `runner.runSingleTurnAsync(content)`,
`AgentRunner` allocates an ephemeral session ID internally and evicts it from
memory automatically upon Flow completion.

*** ** * ** ***

## 3. Explicit RAM cleanup and disposal

- `session.close`: Non-suspending; idempotently evicts in-memory history and cancels in-flight coroutines in `ViewModel.onCleared` while preserving any persisted history in `AgentSessionStore`.
- `session.delete` or `runner.deleteSession(sessionId)`: Suspending function that permanently deletes the session from both RAM and `AgentSessionStore`.
- `runner.clearAllSessions`: Suspending function that permanently deletes all sessions from both RAM and `AgentSessionStore`.
- `runner.close`: `AgentRunner` implements `AutoCloseable`. Calling `runner.close` closes all active sessions, cancels in-flight coroutines, and releases the underlying model client while preserving persisted history in `AgentSessionStore`.

*** ** * ** ***

## 4. Concurrent multi-session management

`AgentRunner` supports multiple ongoing conversation sessions simultaneously:

- Each unique `sessionId` isolates its own dialogue history in memory.
- Calls across distinct session IDs execute concurrently without contention.
- Requests within the same `sessionId` are safely serialized.
- Calling `deleteSession(sessionId)` frees only that session's memory and stored payload without affecting other active conversations.

*** ** * ** ***

## 5. Cross-restart persistence with AgentSessionStore

Implement `AgentSessionStore` and pass it to `Agent.Builder.setSessionStore`
to persist multi-turn `AgentSession` histories across app restarts:

```kotlin
import com.google.mlkit.genai.agent.Agent
import com.google.mlkit.genai.agent.AgentSessionStore
import java.io.File
import java.nio.file.Files
import java.nio.file.StandardCopyOption

class FileSessionStore(
    private val dir: File,
) : AgentSessionStore {
    private fun sessionFile(sessionId: String): File {
        require(sessionId.matches(Regex("[A-Za-z0-9_-]+"))) {
            "Invalid sessionId: $sessionId"
        }
        return File(dir, "$sessionId.json")
    }

    override suspend fun read(sessionId: String): String? {
        val file = sessionFile(sessionId)
        return if (file.exists()) file.readText() else null
    }

    override suspend fun write(sessionId: String, serializedSession: String) {
        dir.mkdirs()
        val target = sessionFile(sessionId)
        val tempFile = File.createTempFile(target.name, ".tmp", dir)
        try {
            tempFile.writeText(serializedSession)
            Files.move(
                tempFile.toPath(),
                target.toPath(),
                StandardCopyOption.REPLACE_EXISTING,
                StandardCopyOption.ATOMIC_MOVE,
            )
        } finally {
            tempFile.delete()
        }
    }

    override suspend fun delete(sessionId: String) {
        sessionFile(sessionId).delete()
    }

    override suspend fun clear() {
        dir.listFiles()?.forEach { file ->
            if (file.isFile && file.name.endsWith(".json")) file.delete()
        }
    }
}

val agent = Agent.builder()
    .setInstructions("You are a helpful on-device assistant.")
    .setSessionStore(FileSessionStore(File(context.filesDir, "agent_sessions")))
    .build()
```

- **Dispatcher and atomicity** : All `AgentSessionStore` methods run on `AgentRunner.coroutineDispatcher` (defaults to `Dispatchers.IO`). Write updated payloads atomically so partial writes don't corrupt saved state.
- **Security and privacy** : Serialized payloads contain prompts, responses, and tool data in plaintext JSON. Store payloads in app-private storage (`context.filesDir`, Room/SQLite using `getDatabasePath`, or DataStore) and encrypt sensitive conversations at rest.
- **History inspection** : Call `session.getHistory()` inside a coroutine to load UI message lists. If `AgentSessionStore` is configured and the session isn't in RAM yet, `getHistory()` lazy-loads it from storage.

*** ** * ** ***

## 6. Automatic history compaction with AgentCompactionConfig

Long multi-turn conversations grow toward the device context limit. Pass an
`AgentCompactionConfig` to `Agent.Builder.setCompactionConfig` to bound prompt
size automatically:

- **Token-based trigger (`withTokenThreshold`)** : Runs before each inference once prompt tokens reach `tokenThreshold`, preserving the most recent `eventRetentionSize` (`>= 1`, default `4`) events raw.
- **Turn-based trigger (`withTurnInterval`)** : Runs post-turn once `compactionInterval` completed user turns accumulate, retaining `overlapSize` recent turns (`0 <= overlapSize < compactionInterval` for `Strategy.SLIDING_WINDOW`).
- **Strategies** : `Strategy.SUMMARIZATION` (default) uses the agent's model to summarize older events; `Strategy.SLIDING_WINDOW` evicts older events with zero extra inference latency.

```kotlin
import com.google.mlkit.genai.agent.Agent
import com.google.mlkit.genai.agent.AgentCompactionConfig
import com.google.mlkit.genai.agent.AgentCompactionConfig.Strategy

val compactionConfig = AgentCompactionConfig.withTurnInterval(
    compactionInterval = 4,
    overlapSize = 1,
    strategy = Strategy.SLIDING_WINDOW,
)

val agent = Agent.builder()
    .setInstructions("You are a helpful on-device assistant.")
    .setCompactionConfig(compactionConfig)
    .build()
```

- **Token ceiling alignment** : Device NPU context windows vary across chipsets. Query `generativeModel.getTokenLimit()` and set `tokenThreshold` under that ceiling (for example, `75%` of the device limit).
- **KV prefix caching stride** : Compaction invalidates the multi-turn session KV cache (static system instructions and tool caches stay intact). For turn-based compaction, configure a stride of at least 2 turns between compactions (for example, `compactionInterval = 4, overlapSize = 1` for `Strategy.SLIDING_WINDOW`, or `compactionInterval >= 2` for `Strategy.SUMMARIZATION`) so consecutive turns reuse the session KV cache.