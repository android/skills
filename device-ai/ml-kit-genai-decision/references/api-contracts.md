Reference signatures for `com.google.mlkit:genai-decision:1.0.0-alpha1` and
`com.google.mlkit.genai.common`. Every signature reflects the public SDK
surface. Do not invent builders, annotations, or extra constructor parameters.

## Entry point and client configuration

### DecisionMaking (`com.google.mlkit.genai.decision`)

```kotlin
object DecisionMaking {
    @JvmStatic
    @JvmOverloads
    fun getClient(options: DecisionMakerOptions = decisionMakerOptions {}): DecisionMaker
}
```

### `DecisionMakerOptions` and `ModelConfig`

```kotlin
class DecisionMakerOptions @JvmOverloads constructor(
    val workerExecutor: ExecutorService? = null,
    val modelConfig: ModelConfig = ModelConfig.DEFAULT,
) {
    class Builder {
        var workerExecutor: ExecutorService?
        var modelConfig: ModelConfig
        fun build(): DecisionMakerOptions
    }
    companion object {
        @JvmStatic fun builder(): Builder
    }
}

fun decisionMakerOptions(init: DecisionMakerOptions.Builder.() -> Unit): DecisionMakerOptions

class ModelConfig @JvmOverloads constructor(
    @ModelReleaseStage val releaseStage: Int = ModelReleaseStage.STABLE,
) {
    companion object {
        @JvmStatic val DEFAULT: ModelConfig
    }
}

annotation class ModelReleaseStage {
    companion object {
        const val STABLE = 0
        const val PREVIEW = 1
    }
}
```

Keep `ModelReleaseStage.STABLE` (`ModelConfig.DEFAULT`) in production and tests.
In `1.0.0-alpha1`, `ModelReleaseStage.PREVIEW` has no backing AICore feature.
Calling `checkStatus()` returns `FeatureStatus.UNAVAILABLE`. Calls to
`download()`, `warmup()`, and `decide()` throw `GenAiException` with
`GenAiException.ErrorCode.NOT_AVAILABLE`.

## `DecisionMaker` client interface

`DecisionMaker` extends `AutoCloseable`. Cancelling the calling Kotlin coroutine
cancels the active inference in AICore.

```kotlin
interface DecisionMaker : AutoCloseable {
    suspend fun checkStatus(): @FeatureStatus Int
    fun download(): Flow<DownloadStatus>
    suspend fun warmup()
    suspend fun decide(request: DecisionRequest): DecisionResponse
    suspend fun decide(state: String, question: BooleanQuestion): BooleanResult
    suspend fun decide(state: String, question: ChoiceQuestion): ChoiceResult
    suspend fun decide(state: String, question: ScoreQuestion): ScoreResult
    override fun close()
    // In genai-decision-1.0.0-alpha1.aar, JVM bytecode retains an obfuscated
    // `public abstract java.util.concurrent.Executor zza()` method that is omitted
    // from @kotlin.Metadata descriptors.
}
```

Single-question convenience overloads throw `IllegalArgumentException` when
`state` is empty (`""`). Use these overloads directly with `BooleanQuestion`,
`ChoiceQuestion`, or `ScoreQuestion` for single text-only questions; use
`decide(request: DecisionRequest)` built using the
`decisionRequest(state) { ... }` DSL for multimodal inputs or batched questions
over shared state.

### Unit testing `DecisionMaker` (gateway versus non-override `fun zza()`)

In `genai-decision-1.0.0-alpha1.aar` (`classes.jar`), `DecisionMaker` retains an
obfuscated `public abstract java.util.concurrent.Executor zza();` method in
JVM bytecode (used by `DecisionMakerFutures`) that is omitted from
`@kotlin.Metadata` descriptors:

- In **Kotlin** , writing `override fun zza()` fails compilation with `'zza' overrides nothing`. Implementing only the 8 public methods compiles for Kotlin `suspend` callers. Adding non-`override` `fun zza(): Executor = Executor { it.run() }` compiles without errors and satisfies `DecisionMakerFutures.from(fake)` at runtime without `AbstractMethodError`.
- In **Java** , `implements DecisionMaker` requires `@Override public Executor zza()` at compile time.

**Gateway wrapper pattern (app-owned interface)** :
Wrap `DecisionMaker` behind a focused domain interface in a repository or
`ViewModel` so local JVM tests never couple to internal AAR bytecode names:

```kotlin
interface DecisionClientGateway : AutoCloseable {
    suspend fun decideScore(state: String, question: ScoreQuestion): ScoreResult
}

class MlKitDecisionClientGateway(
    private val delegate: DecisionMaker = DecisionMaking.getClient(),
) : DecisionClientGateway {
    override suspend fun decideScore(state: String, question: ScoreQuestion): ScoreResult =
        delegate.decide(state, question)

    override fun close() = delegate.close()
}
```

**Direct FakeDecisionMaker pattern (compiles against 1.0.0-alpha1 AAR)**:

```kotlin
import com.google.mlkit.genai.common.DownloadStatus
import com.google.mlkit.genai.common.FeatureStatus
import com.google.mlkit.genai.decision.BooleanQuestion
import com.google.mlkit.genai.decision.BooleanResult
import com.google.mlkit.genai.decision.ChoiceQuestion
import com.google.mlkit.genai.decision.ChoiceResult
import com.google.mlkit.genai.decision.Content
import com.google.mlkit.genai.decision.DecisionMaker
import com.google.mlkit.genai.decision.DecisionRequest
import com.google.mlkit.genai.decision.DecisionResponse
import com.google.mlkit.genai.decision.ScoreQuestion
import com.google.mlkit.genai.decision.ScoreResult
import com.google.mlkit.genai.decision.TextPart
import java.util.concurrent.Executor
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flowOf

class FakeDecisionMaker(
    private val handler: suspend (DecisionRequest) -> DecisionResponse,
) : DecisionMaker {
    var isClosed: Boolean = false
        private set

    override suspend fun checkStatus(): Int = FeatureStatus.AVAILABLE
    override fun download(): Flow<DownloadStatus> = flowOf(DownloadStatus.DownloadCompleted)
    override suspend fun warmup() = Unit
    override suspend fun decide(request: DecisionRequest): DecisionResponse = handler(request)

    override suspend fun decide(state: String, question: BooleanQuestion): BooleanResult =
        checkNotNull(decide(DecisionRequest(Content(TextPart(state)), listOf(question))).booleanResult(question.id))

    override suspend fun decide(state: String, question: ChoiceQuestion): ChoiceResult =
        checkNotNull(decide(DecisionRequest(Content(TextPart(state)), listOf(question))).choiceResult(question.id))

    override suspend fun decide(state: String, question: ScoreQuestion): ScoreResult =
        checkNotNull(decide(DecisionRequest(Content(TextPart(state)), listOf(question))).scoreResult(question.id))

    override fun close() {
        isClosed = true
    }

    // Non-override fun zza() satisfies the obfuscated abstract Executor zza() JVM bytecode
    // method in genai-decision-1.0.0-alpha1.aar. This enables DecisionMakerFutures.from(fake)
    // without triggering Kotlin's "'zza' overrides nothing" compiler error.
    fun zza(): Executor = Executor { it.run() }
}
```

## Multimodal state (Content and Part)

```kotlin
class Content(val parts: List<Part>) {
    constructor(vararg parts: Part)
}

sealed class Part // Non-exhaustive: always include an else branch in when (part)
class TextPart(val text: String) : Part() // Throws IllegalArgumentException if text.isEmpty()
class ImagePart(val bitmap: Bitmap) : Part()
```

### Bitmap lifecycle rules

- **Caller owns bitmap** : `ImagePart(bitmap)` does not recycle `bitmap`. The SDK creates internal downsized copies when needed.
- **Safe UI sharing** : Keep `bitmap` alive across `decide(request)`. Never call `bitmap.recycle()` before `decide(request)` completes. Never recycle a bitmap referenced by Compose UI state.
- **State is passive evidence** : Put decision criteria in `Question` and option or level descriptions. Do not embed instructions in `TextPart`.

## Typed questions (question hierarchy)

`Question` is a non-exhaustive `sealed class`. Always include an `else` branch
in `when (question)`.

- `id: String`: Non-blank, case-sensitive key unique within a `DecisionRequest`, echoed verbatim as `DecisionResult.questionId`.
- `question: String`: Non-blank question evaluated against `Content`.

### 1. `BooleanQuestion`

```kotlin
class BooleanQuestion @JvmOverloads constructor(
    id: String,
    question: String,
    val trueDescription: String? = null,
    val falseDescription: String? = null,
    val threshold: Float = 0.5f, // Must be in 0.0f..1.0f
) : Question(id, question)
```

### 2. `ChoiceQuestion` (2..26 mutually exclusive options)

```kotlin
class ChoiceQuestion(
    id: String,
    question: String,
    val options: List<Option>, // Size must be in 2..ChoiceQuestion.MAX_OPTIONS (26), unique labels
) : Question(id, question) {
    class Option @JvmOverloads constructor(
        val label: String, // Non-blank, unique within question
        val description: String? = null,
    )
    companion object {
        const val MAX_OPTIONS: Int = 26
    }
}
```

### 3. `ScoreQuestion` (2..10 ordered rubric levels)

```kotlin
class ScoreQuestion(
    id: String,
    question: String,
    val levels: List<Level>, // Size must be in 2..ScoreQuestion.MAX_LEVELS (10), lowest (0) to highest (K-1)
) : Question(id, question) {
    class Level(val description: String) // Single String parameter ONLY (non-blank)
    companion object {
        const val MAX_LEVELS: Int = 10
    }
}
```

`ScoreQuestion.Level` accepts one `description` parameter. Passing two arguments
fails compilation.

## `DecisionRequest` and Kotlin DSL

Use `decisionRequest(state) { ... }` in Kotlin when batching multiple questions
or passing multimodal `Content`. Reserve `DecisionRequest(state, questions)` and
`DecisionRequest.Builder` for dynamically assembled lists or Java callers. For a
single text-only question, call `decide(state, Question)` directly.

```kotlin
class DecisionRequest(
    val state: Content,
    val questions: List<Question>, // Non-empty, unique question ids
) : BaseRequest() {
    class Builder(state: Content) {
        fun addQuestion(question: Question): Builder
        fun build(): DecisionRequest
    }
}

fun decisionRequest(state: Content, init: DecisionRequest.Builder.() -> Unit): DecisionRequest
fun decisionRequest(state: String, init: DecisionRequest.Builder.() -> Unit): DecisionRequest

fun DecisionRequest.Builder.booleanQuestion(
    id: String,
    question: String,
    trueDescription: String? = null,
    falseDescription: String? = null,
    threshold: Float = 0.5f,
): DecisionRequest.Builder

fun DecisionRequest.Builder.choiceQuestion(
    id: String,
    question: String,
    init: ChoiceQuestionScope.() -> Unit,
): DecisionRequest.Builder

fun DecisionRequest.Builder.scoreQuestion(
    id: String,
    question: String,
    init: ScoreQuestionScope.() -> Unit, // level(description: String) accepts 1 arg only
): DecisionRequest.Builder
```

## `DecisionResponse` and `DecisionResult`

`DecisionResult` is a non-exhaustive `sealed class`. Always include an `else`
branch in `when (result)`.

```kotlin
class DecisionResponse(val results: List<DecisionResult>) {
    fun booleanResult(id: String): BooleanResult?
    fun choiceResult(id: String): ChoiceResult?
    fun scoreResult(id: String): ScoreResult?
}

sealed class DecisionResult(val questionId: String, val confidence: Float)

class BooleanResult(
    questionId: String,
    confidence: Float,
    val value: Boolean,          // true iff probabilityTrue >= question.threshold
    val probabilityTrue: Float,  // Calibrated P(true) in 0.0f..1.0f
) : DecisionResult(questionId, confidence)

class ChoiceResult(
    questionId: String,
    confidence: Float,
    val selectedLabel: String,               // Highest-probability Option.label (ties pick first)
    val probabilities: Map<String, Float>,   // Preserves ChoiceQuestion.options iteration order
) : DecisionResult(questionId, confidence)

class ScoreResult(
    questionId: String,
    confidence: Float,
    val score: Float,                // Expected level sum(i * probabilities[i]) on 0..K-1
    val mostLikelyLevel: Int,        // Index in 0..K-1 with highest probability
    val probabilities: List<Float>,  // Calibrated probability per level index 0..K-1
) : DecisionResult(questionId, confidence)
```

## Java interoperability (`DecisionMakerFutures`)

Java callers wrap `DecisionMaker` with
`com.google.mlkit.genai.decision.java.DecisionMakerFutures` to receive Guava
`ListenableFuture` results. Cancelling a `ListenableFuture` cancels the AICore
inference. Close the client (`futures.getDecisionMaker().close()`) when
finished.

```java
import com.google.common.util.concurrent.ListenableFuture;
import com.google.mlkit.genai.common.DownloadCallback;
import com.google.mlkit.genai.decision.BooleanQuestion;
import com.google.mlkit.genai.decision.BooleanResult;
import com.google.mlkit.genai.decision.DecisionMaker;
import com.google.mlkit.genai.decision.DecisionMaking;
import com.google.mlkit.genai.decision.java.DecisionMakerFutures;

public final class JavaUrgencyGate {
  private final DecisionMaker decisionMaker = DecisionMaking.getClient();
  private final DecisionMakerFutures futures = DecisionMakerFutures.from(decisionMaker);

  public ListenableFuture<BooleanResult> checkUrgent(String emailText) {
    BooleanQuestion question =
        new BooleanQuestion(
            "is_urgent",
            "Does this email require a human reply within one hour?",
            "Production outage, security incident, or executive deadline within 60 minutes.",
            "Newsletter, automated receipt, FYI thread, or routine scheduling.",
            0.85f);
    return futures.decide(emailText, question);
  }

  public ListenableFuture<Void> downloadIfNeeded(DownloadCallback callback) {
    return futures.download(callback);
  }

  public void close() {
    futures.getDecisionMaker().close();
  }
}
```