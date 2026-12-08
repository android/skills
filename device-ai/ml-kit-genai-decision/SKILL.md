---
name: ml-kit-genai-decision
description: Implements fast (under 50ms incremental per batched question), calibrated
  on-device structured decisions in Android apps using the ML Kit GenAI Decisions
  API (com.google.mlkit:genai-decision:1.0.0-alpha1) backed by AICore and Gemini Nano.
  Use this skill when adding DecisionMaking.getClient(), DecisionMaker, BooleanQuestion,
  ChoiceQuestion, ScoreQuestion, decisionRequest batching over shared text or multimodal
  ImagePart(Bitmap) state, calibrated probability thresholds, out-of-domain intent
  routing, ordered rubric scoring, warmup(), or GenAiException retry and fallback
  logic. Don't use for free-form text generation or @Generable JSON extraction (suggest
  the ML Kit GenAI Prompt API), multi-turn autonomous tool-calling loops or AppFunctions
  orchestration (suggest the ML Kit GenAI Agent API), or custom .tflite or .litertlm
  model weights (suggest LiteRT or LiteRT-LM).
license: Complete terms in LICENSE.txt
metadata:
  author: Google LLC
  last-updated: '2026-12-05'
  keywords:
  - Android
  - ML Kit
  - GenAI Decisions API
  - DecisionMaker
  - BooleanQuestion
  - ChoiceQuestion
  - ScoreQuestion
  - Calibrated Probabilities
  - AICore
  - Gemini Nano
---

Integrates the on-device ML Kit GenAI Decisions API
(`com.google.mlkit:genai-decision:1.0.0-alpha1`). Evaluates typed propositions,
single-select choices, and ordered rubrics with calibrated probabilities. AICore
evaluates single-token option log-probabilities (`A..Z`) in one prefill pass. It
does not decode multi-token text.

## Scope boundaries and API selection

Select the on-device AI SDK that matches the task before writing code:

| Task pattern | Target SDK | Why |
|---|---|---|
| Yes or no gating, closed or open-world routing (`2..26` options), ordered rubric scoring (`2..10` levels), calibrated probabilities, `<50ms` incremental edge triage | `com.google.mlkit:genai-decision` (this skill) | Single-step next-token logprob softmax with calibrated confidence and zero JSON parsing overhead. |
| Free-form text generation, summarization, rewriting, or `@Generable` multi-field extraction | `com.google.mlkit:genai-prompt` | Autoregressive token decoding is required when outputs are open-ended strings or structured records. |
| Multi-turn dialogue state (`AgentSession`) or autonomous tool invocation using Android AppFunctions | `com.google.mlkit:genai-agent` | Manages multi-step reasoning loops, tool dispatch, and session persistence. |
| Running custom `.tflite` or `.litertlm` model weights bundled by the app | LiteRT / LiteRT-LM | Executes developer-supplied model files outside AICore's system-managed Gemini Nano runtime. |

## Prerequisites and Gradle setup

- Confirm with the developer before changing Gradle dependencies, SDK levels, or Kotlin compiler arguments unless those edits were already requested.
- Set `minSdk = 26` (or higher) and `compileSdk = 36` in `app/build.gradle.kts`.
- Add the Decisions API artifact to `app/build.gradle.kts`:

```kotlin
dependencies {
    implementation("com.google.mlkit:genai-decision:1.0.0-alpha1")
}
```

- If consuming the `1.0.0-alpha1` AAR on Kotlin `< 2.4`, add `-Xskip-metadata-version-check`:

```kotlin
tasks.withType<org.jetbrains.kotlin.gradle.tasks.KotlinCompile>().configureEach {
    compilerOptions.freeCompilerArgs.add("-Xskip-metadata-version-check")
}
```

- Keep `ModelConfig.DEFAULT` (`ModelReleaseStage.STABLE`). In `1.0.0-alpha1`, `ModelReleaseStage.PREVIEW` lacks backing AICore features. Calling `checkStatus()` returns `FeatureStatus.UNAVAILABLE`. Calls to `download()`, `warmup()`, and `decide()` throw `GenAiException` with `ErrorCode.NOT_AVAILABLE`.
- Inform the developer that the [ML Kit GenAI API Additional Terms of Service](https://developers.google.com/ml-kit/genai-terms) apply to using this API. Developers are solely responsible for the safety of their API client and app user experience.

## Hard guardrails for code generation

Follow every guardrail:

- **Pass a single `description` argument to `ScoreQuestion.Level`** : In `1.0.0-alpha1`, `ScoreQuestion.Level(description: String)` accepts one argument only. The `scoreQuestion` DSL helper `level(description: String)` also accepts one argument. Never pass two arguments. List 2 to 10 levels in ascending order from index 0 to K - 1.
- **Phrase `BooleanQuestion.question` as a direct yes or no question** : Write `BooleanQuestion.question` as a direct yes or no question ending in `?`. Provide `trueDescription` and `falseDescription` for domain-specific boundaries. AICore formats boolean options as `A. Yes (<trueDescription>)` and `B. No (<falseDescription>)`.
- **Add `option("none", ...)` to open-world `ChoiceQuestion` routers** : `ChoiceQuestion` normalizes probabilities across 2 to 26 options to sum to 1.0. For open-world inputs, include an explicit catch-all option: `option("none", "None of the above")`. Compute domain applicability as `val applicability = 1f - result.probabilities.getValue("none")`.
- **Separate `BooleanResult.value` from `confidence`** : For `BooleanQuestion`, `confidence` equals `|2 * probabilityTrue - 1|`. A safe message with `probabilityTrue = 0.02f` produces `value = false` and `confidence = 0.96f`. Gate positive actions on `result.value` or `probabilityTrue >= threshold`. Never gate positive actions on `confidence >= threshold`. For `ScoreQuestion`, bimodal distributions produce mid-scale scores with near-zero confidence. Check `result.confidence < 0.35f` for bimodal splits.
- **Match call pattern to single text versus batched or multimodal input** : For a single text-only question, call `decide(state, BooleanQuestion(...))`, `decide(state, ChoiceQuestion(...))`, or `decide(state, ScoreQuestion(...))` directly rather than wrapping one question in `DecisionRequest`. Use the `decisionRequest(state) { ... }` Kotlin DSL whenever batching multiple questions or supplying `ImagePart` state.
- **Pre-warm with `warmup()`, batch questions, and `close()` in
  `ViewModel.onCleared()`** : Call `decisionMaker.warmup()` once `checkStatus() == FeatureStatus.AVAILABLE`. Group related questions about the same state into one `decisionRequest(state) { ... }`. AICore prefills context once for all batched questions. Call `decisionMaker.close()` in `ViewModel.onCleared()`. Never call `bitmap.recycle()` on bitmaps still in flight or displayed in UI.
- **Use exact `GenAiException` casing and honor `e.retryDelay` and quota
  rules** : Import `com.google.mlkit.genai.common.GenAiException` with lowercase `i`. Always catch and rethrow `CancellationException` first. On `ErrorCode.BUSY`, delay for `e.retryDelay.toMillis().takeIf { it > 0L } ?: defaultBackoffMs`. On `ErrorCode.PER_APP_BATTERY_USE_QUOTA_EXCEEDED` (`27`), record an `e.retryDelay` cooldown without spin-retrying. On `ErrorCode.BACKGROUND_USE_BLOCKED` (`30`), pause background queues until `ProcessLifecycleOwner` reaches `Lifecycle.State.STARTED` or fall back. On `ErrorCode.REQUEST_TOO_LARGE`, truncate input and retry once. On `ErrorCode.NOT_AVAILABLE` or `ErrorCode.AICORE_INCOMPATIBLE`, trigger fallback logic.
- **Handle obfuscated `zza()` when unit-testing `DecisionMaker`** : In `genai-decision-1.0.0-alpha1.aar`, `DecisionMaker` retains an obfuscated `public abstract Executor zza()` method in JVM bytecode that is omitted from Kotlin metadata. Kotlin compilers reject `override fun zza()`. Omitting `zza()` throws `AbstractMethodError` if passed to `DecisionMakerFutures`. Wrap `DecisionMaker` behind an app-owned gateway interface (`DecisionClientGateway`). For test doubles implementing `DecisionMaker` directly, declare non-`override` `fun zza(): Executor = Executor { it.run() }`.

## Core implementation workflow

### 1. Client lifecycle, readiness check, download, and warmup

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.google.mlkit.genai.common.DownloadStatus
import com.google.mlkit.genai.common.FeatureStatus
import com.google.mlkit.genai.common.GenAiException
import com.google.mlkit.genai.decision.DecisionMaker
import com.google.mlkit.genai.decision.DecisionMaking
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch

class TriageViewModel(
    private val decisionMaker: DecisionMaker = DecisionMaking.getClient(),
) : ViewModel() {

    fun prepareModel(onStatusChanged: (String) -> Unit) {
        viewModelScope.launch {
            try {
                when (decisionMaker.checkStatus()) {
                    FeatureStatus.AVAILABLE -> {
                        decisionMaker.warmup()
                        onStatusChanged("Ready")
                    }
                    FeatureStatus.DOWNLOADABLE -> {
                        decisionMaker.download().collect { status ->
                            when (status) {
                                is DownloadStatus.DownloadStarted ->
                                    onStatusChanged("Downloading ${status.bytesToDownload} bytes")
                                is DownloadStatus.DownloadProgress ->
                                    onStatusChanged("Downloaded ${status.totalBytesDownloaded} bytes")
                                DownloadStatus.DownloadCompleted -> {
                                    decisionMaker.warmup()
                                    onStatusChanged("Ready")
                                }
                                is DownloadStatus.DownloadFailed ->
                                    onStatusChanged("Download failed: ${status.e.message}")
                            }
                        }
                    }
                    FeatureStatus.DOWNLOADING -> onStatusChanged("Download in progress")
                    FeatureStatus.UNAVAILABLE -> onStatusChanged("Unavailable on this device")
                }
            } catch (e: CancellationException) {
                throw e
            } catch (e: GenAiException) {
                onStatusChanged("Decision setup error (${e.errorCode}): ${e.message}")
            }
        }
    }

    override fun onCleared() {
        decisionMaker.close()
        super.onCleared()
    }
}
```

### 2. Batched multimodal or text triage in one `decisionRequest`

```kotlin
import android.graphics.Bitmap
import com.google.mlkit.genai.decision.Content
import com.google.mlkit.genai.decision.DecisionMaker
import com.google.mlkit.genai.decision.ImagePart
import com.google.mlkit.genai.decision.TextPart
import com.google.mlkit.genai.decision.booleanQuestion
import com.google.mlkit.genai.decision.choiceQuestion
import com.google.mlkit.genai.decision.decisionRequest
import com.google.mlkit.genai.decision.scoreQuestion

data class ReceiptDecision(
    val isCompliant: Boolean,
    val complianceProbability: Float,
    val category: String,
    val domainApplicability: Float,
    val legibilityScore: Float,
    val needsManualReview: Boolean,
)

suspend fun evaluateReceipt(
    decisionMaker: DecisionMaker,
    receiptBitmap: Bitmap,
    policySummary: String,
): ReceiptDecision {
    val state = Content(
        ImagePart(receiptBitmap), // Caller retains ownership; do not recycle if UI still renders it.
        TextPart(policySummary),
    )
    val request = decisionRequest(state) {
        booleanQuestion(
            id = "policy_compliant",
            question = "Does this receipt satisfy the itemized expense policy?",
            trueDescription = "Shows merchant name, date, itemized lines, and total within policy limits.",
            falseDescription = "Missing merchant or date, non-itemized summary slip, or prohibited item.",
            threshold = 0.85f,
        )
        choiceQuestion(
            id = "expense_category",
            question = "Which expense category applies to this image?",
        ) {
            option("meals", "Restaurant, cafe, or catering receipt")
            option("lodging", "Hotel folio or nightly accommodation invoice")
            option("transit", "Flight, rail, taxi, rideshare, or parking receipt")
            option("none", "None of the above or unrelated non-receipt photo")
        }
        scoreQuestion(
            id = "legibility",
            question = "How legible are the merchant, date, and line-item amounts?",
        ) {
            level("Unreadable blur, severe glare, or cropped total")
            level("Partially readable text with ambiguous digits")
            level("Crisp, fully readable merchant, date, and line items")
        }
    }

    val response = decisionMaker.decide(request)
    val compliant = checkNotNull(response.booleanResult("policy_compliant"))
    val category = checkNotNull(response.choiceResult("expense_category"))
    val legibility = checkNotNull(response.scoreResult("legibility"))

    val noneProb = category.probabilities.getValue("none")
    return ReceiptDecision(
        isCompliant = compliant.value,
        complianceProbability = compliant.probabilityTrue,
        category = category.selectedLabel,
        domainApplicability = 1f - noneProb,
        legibilityScore = legibility.score,
        needsManualReview = legibility.confidence < 0.35f || category.selectedLabel == "none",
    )
}
```

## Detailed reference guides

Open the matching reference file when a task requires these details:

- When checking exact class constructors, Kotlin DSL builders, Java `DecisionMakerFutures` callers, `DecisionMaker` test doubles, `Bitmap` ownership rules, or non-exhaustive sealed class `when` handling, read [API contracts and Java interop](references/api-contracts.md).
- When phrasing `BooleanQuestion` prompts, configuring open-world `ChoiceQuestion` `"none"` routing, tuning `ScoreQuestion` confidence checks for bimodal splits, or batching requests for prefix deduplication, read [Edge triage and calibration](references/edge-triage-and-calibration.md).
- When implementing `GenAiException.ErrorCode` recovery, `e.retryDelay` backoff on `BUSY`, input truncation on `REQUEST_TOO_LARGE`, or battery-quota and background-use fallbacks, read [Error handling and fallbacks](references/error-handling.md).
