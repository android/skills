Runtime failures in `DecisionMaker.checkStatus()`, `download()`, `warmup()`, and
`decide()` throw `com.google.mlkit.genai.common.GenAiException` (exact casing:
lowercase `i` in `GenAi`, never `GenAIException`).

## Critical rules for exception handling

1. **Preserve structured concurrency** : When catching broad `Exception` or `Throwable`, catch and rethrow `kotlinx.coroutines.CancellationException` first. Cancelling a `viewModelScope` cancels active AICore inference.
2. **Honor `e.retryDelay` on `ErrorCode.BUSY` (`9`)** : `GenAiException.retryDelay` returns a non-null `java.time.Duration` (`Duration.ZERO` when unspecified). Device-wide battery quota restrictions are surfaced as `ErrorCode.BUSY`. When `e.errorCode == GenAiException.ErrorCode.BUSY`, delay for `e.retryDelay.toMillis().takeIf { it > 0L } ?: defaultBackoffMs` before retrying up to a bounded limit.
3. **Cooldown without spin-retrying on `PER_APP_BATTERY_USE_QUOTA_EXCEEDED`
   (`27`)** : Long-duration (for example, daily) per-UID battery quota is exhausted. Do not retry in a loop. Record a cooldown until `Instant.now().plus(cooldown)` using `e.retryDelay` (or a default window such as 1 hour if `e.retryDelay` is zero or negative), pause non-essential triage, and use fallback logic.
4. **Pause background queues on `ErrorCode.BACKGROUND_USE_BLOCKED` (`30`)** : AICore allows inference only when the app is the top foreground app (even a foreground service is blocked if the app UI is backgrounded). Pause background or prefetch queues and wait until `ProcessLifecycleOwner.get().lifecycle.currentState` reaches at least `Lifecycle.State.STARTED`, defer bulk triage using `WorkManager` with charging and device-idle constraints, or fall back to non-AICore logic.
5. **Shorten context on `ErrorCode.REQUEST_TOO_LARGE` (`12`)** : AICore enforces a 32,768-token context budget across `state` and `questions`. Truncate oversized input text and retry once.
6. **Provide deterministic or server fallback on `NOT_AVAILABLE` and
   `AICORE_INCOMPATIBLE`** : Devices without Gemini Nano support or clients configured with `ModelReleaseStage.PREVIEW` fail with `ErrorCode.NOT_AVAILABLE` or `ErrorCode.AICORE_INCOMPATIBLE`. Degrade gracefully to local rule heuristics or cloud endpoints.

## `GenAiException.ErrorCode` recovery matrix

| `GenAiException.ErrorCode` | Cause | Required recovery action |
|---|---|---|
| `BUSY` (`9`) | Per-app rate limit, concurrent inference contention, or device-wide battery quota restrictions surfaced as `ErrorCode.BUSY` | Delay by `e.retryDelay` (or bounded exponential backoff starting at `500ms` if `Duration.ZERO`) and retry up to a bounded limit. |
| `REQUEST_TOO_LARGE` (`12`) | Combined `Content` + `Question` text/images exceed context window | Truncate `TextPart` state (for example, head + tail excerpt) and retry once. |
| `NOT_AVAILABLE` (`8`) | Device lacks Gemini Nano or Decisions API support, config not yet synced, or `ModelReleaseStage.PREVIEW` used | Do not retry in a tight loop; fall back to deterministic heuristics or cloud API. |
| `AICORE_INCOMPATIBLE` | AICore APK missing or older than required version | Fall back to non-AICore path; optionally prompt system update when applicable. |
| `NEEDS_SYSTEM_UPDATE` | Android OS build older than required level | Fall back to non-AICore path. |
| `NOT_ENOUGH_DISK_SPACE` | Insufficient storage during `download()` | Surface a non-blocking storage notice and keep fallback behavior active. |
| `PER_APP_BATTERY_USE_QUOTA_EXCEEDED` (`27`) | Daily per-UID battery budget exhausted | Do not spin-retry; record a cooldown using `e.retryDelay` (default 1 hour if `Duration.ZERO`), pause non-essential triage, and use fallback logic. |
| `BACKGROUND_USE_BLOCKED` (`30`) | App is not the top foreground app (including foreground services while UI is backgrounded) | Wait until `ProcessLifecycleOwner` is at least `Lifecycle.State.STARTED`, defer bulk work using `WorkManager` (charging + device idle), or fall back. |
| `REQUEST_PROCESSING_ERROR` (`4`) / `RESPONSE_PROCESSING_ERROR` (`11`) / `RESPONSE_GENERATION_ERROR` (`15`) | Input or output blocked by on-device safety policy or malformed response | Do not retry identical input; return a neutral fallback state. |
| `INVALID_INPUT_IMAGE` | Corrupted or undecodable `Bitmap` in `ImagePart` | Validate bitmap dimensions before building `Content`; fall back to text-only state or prompt user to retake photo. |
| `CANCELLED` (`7`) | Calling coroutine or `ListenableFuture` was cancelled | Treat as normal cancellation; do not log as an application crash. |

## Resilient Kotlin wrapper pattern

```kotlin
import com.google.mlkit.genai.common.GenAiException
import com.google.mlkit.genai.decision.BooleanQuestion
import com.google.mlkit.genai.decision.DecisionMaker
import java.time.Duration
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.delay

sealed interface GateOutcome {
    data class Decided(val isFlagged: Boolean, val probability: Float) : GateOutcome
    data class Cooldown(val retryDelay: Duration) : GateOutcome
    data class Fallback(
        val reasonCode: Int,
        val retryDelay: Duration = Duration.ZERO,
    ) : GateOutcome
}

suspend fun decideWithResilience(
    decisionMaker: DecisionMaker,
    rawText: String,
    question: BooleanQuestion,
    maxCharsOnOverflow: Int = 4_000,
    defaultBusyDelayMs: Long = 500L,
    defaultQuotaCooldown: Duration = Duration.ofHours(1),
): GateOutcome {
    if (rawText.isBlank()) return GateOutcome.Decided(isFlagged = false, probability = 0f)

    try {
        val result = decisionMaker.decide(rawText, question)
        return GateOutcome.Decided(result.value, result.probabilityTrue)
    } catch (e: CancellationException) {
        throw e
    } catch (e: GenAiException) {
        when (e.errorCode) {
            GenAiException.ErrorCode.BUSY -> {
                val waitMs = e.retryDelay.toMillis().takeIf { it > 0L } ?: defaultBusyDelayMs
                delay(waitMs)
                return try {
                    val retry = decisionMaker.decide(rawText, question)
                    GateOutcome.Decided(retry.value, retry.probabilityTrue)
                } catch (ce: CancellationException) {
                    throw ce
                } catch (retryEx: GenAiException) {
                    GateOutcome.Fallback(retryEx.errorCode, retryEx.retryDelay)
                }
            }
            GenAiException.ErrorCode.REQUEST_TOO_LARGE -> {
                val shortened = rawText.take(maxCharsOnOverflow)
                return try {
                    val retry = decisionMaker.decide(shortened, question)
                    GateOutcome.Decided(retry.value, retry.probabilityTrue)
                } catch (ce: CancellationException) {
                    throw ce
                } catch (retryEx: GenAiException) {
                    GateOutcome.Fallback(retryEx.errorCode, retryEx.retryDelay)
                }
            }
            GenAiException.ErrorCode.PER_APP_BATTERY_USE_QUOTA_EXCEEDED -> {
                val cooldown = e.retryDelay.takeIf { !it.isZero && !it.isNegative }
                    ?: defaultQuotaCooldown
                return GateOutcome.Cooldown(cooldown)
            }
            else -> return GateOutcome.Fallback(e.errorCode, e.retryDelay)
        }
    }
}
```