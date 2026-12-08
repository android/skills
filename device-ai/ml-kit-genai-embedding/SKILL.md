---
name: ml-kit-genai-embedding
description: Implements on-device text and multimodal vector embeddings and AppSearch
  semantic search in Android apps with ML Kit GenAI Embeddings (com.google.mlkit:genai-embedding:1.0.0-alpha2,
  EmbeddingGemma). Use this skill when configuring EmbeddingGeneration.getEmbeddingModels(),
  EmbeddingModel lifecycles, TaskConfig retrieval or similarity tasks, Matryoshka
  Representation Learning (MRL) outputDimension truncation, countTokens() or REQUEST_TOO_LARGE
  input budgeting, modelSignature or deprecationDate reindexing, or WorkManager and
  quota handling for embeddings. Don't use for free-form text generation or @Generable
  JSON (suggest the ML Kit GenAI Prompt API), typed boolean, choice, or score decisions
  (suggest the ML Kit GenAI Decisions API), multi-turn tool-calling agents (suggest
  the ML Kit GenAI Agent API), or cloud Vertex AI embeddings.
license: Complete terms in LICENSE.txt
metadata:
  author: Google LLC
  last-updated: '2026-12-05'
  keywords:
  - Android
  - ML Kit
  - Embeddings API
  - EmbeddingGemma
  - Semantic Search
  - AppSearch
  - Matryoshka Representation Learning
  - AICore
---

Implement on-device text and multimodal embeddings in Android apps with
`com.google.mlkit:genai-embedding:1.0.0-alpha2`. This SDK runs on AICore and
EmbeddingGemma. See [Gemini Nano on Android](references/android/ai/gemini-nano/index.md) for AICore architecture and
hybrid fallback patterns. See the [Embeddings API developer guide](https://developers.google.com/ml-kit/genai/embedding/android) for
AppSearch schema setup.

## Prerequisites and dependencies

- **Minimum SDK:** `minSdk = 26` or higher.
- **Minimum Kotlin:** `Kotlin 2.0.0` or higher.
- **Dependencies (`app/build.gradle.kts`):**

```kotlin
dependencies {
    implementation("com.google.mlkit:genai-embedding:1.0.0-alpha2")
    // Optional: store and query embeddings with AndroidX AppSearch
    implementation("androidx.appsearch:appsearch:1.2.0-alpha01")
    implementation("androidx.appsearch:appsearch-local-storage:1.2.0-alpha01")
    implementation("androidx.concurrent:concurrent-futures-ktx:1.3.0")
}
```

- **Terms of Service:** Inform the developer that the [ML Kit GenAI API Additional Terms of Service](https://developers.google.com/ml-kit/genai-terms) apply to using this API. Developers are solely responsible for the safety of their API client and app user experience.

## Model discovery and handle lifecycle

`EmbeddingGeneration.getEmbeddingModels()` allocates an active client handle for
each matching model on the device. Call `close()` immediately on all unused
`EmbeddingModel` instances. Also call `close()` on the selected model when
finished, such as in `ViewModel.onCleared()`:

```kotlin
import com.google.mlkit.genai.common.FeatureStatus
import com.google.mlkit.genai.embedding.EmbeddingGeneration
import com.google.mlkit.genai.embedding.EmbeddingModel
import kotlinx.coroutines.flow.collect

private val PREFERRED_SIGNATURES = listOf("embedding_gemma_v2", "embedding_gemma_v1")

suspend fun acquireReadyEmbeddingModel(): EmbeddingModel? {
    val models = EmbeddingGeneration.getEmbeddingModels()
    val selected = PREFERRED_SIGNATURES.firstNotNullOfOrNull { target ->
        models.firstOrNull { target in it.getModelSignature() }
    } ?: models.firstOrNull()

    // Close unused EmbeddingModel handles immediately to avoid leaking bindings.
    models.filter { it !== selected }.forEach { it.close() }
    if (selected == null) return null

    return try {
        when (selected.checkStatus()) {
            FeatureStatus.UNAVAILABLE -> {
                selected.close()
                null
            }
            FeatureStatus.DOWNLOADABLE, FeatureStatus.DOWNLOADING -> {
                selected.download().collect()
                selected.warmup()
                selected
            }
            FeatureStatus.AVAILABLE -> {
                selected.warmup()
                selected
            }
            else -> {
                selected.close()
                null
            }
        }
    } catch (t: Throwable) {
        selected.close()
        throw t
    }
}
```

## `TaskConfig` selection without manual prefixes

Specify a `TaskConfig` matching your task, and pass raw unformatted text in
`TextPart`. Never prepend manual prefixes such as
`"task: search result | query: "` when setting `TaskConfig`.

- **Asymmetric retrieval tasks:**
  - Query: `TaskConfig.RetrievalQuery()`, `TaskConfig.QuestionAnswering()`, `TaskConfig.FactVerification()`, or `TaskConfig.CodeRetrieval()`
  - Document: `TaskConfig.RetrievalDocument(title = optionalTitle)`
- **Symmetric tasks (apply the same `TaskConfig` to all compared inputs):**
  - `TaskConfig.SemanticSimilarity()`
  - `TaskConfig.Classification()`
  - `TaskConfig.Clustering()`

## MRL output dimension truncation

EmbeddingGemma models support Matryoshka Representation Learning (MRL) to
request truncated, L2-normalized vectors smaller than `768` floats (for example,
`128`, `256`, or `512`).

Check `model.getMetadata()?.supportedOutputDimensions` before setting
`EmbeddingRequest.Builder.setOutputDimension()`:

- If `supportedOutputDimensions` contains only `[dimension]` (or is empty), leave `outputDimension` `null` so AICore returns full-length vectors. Earlier AICore versions reject any non-null value with `ErrorCode.NOT_SUPPORTED`.
- Passing an unsupported positive dimension fails with `GenAiException` (`ErrorCode.NOT_SUPPORTED`). Passing `<= 0` throws `IllegalArgumentException`.
- Store the chosen `outputDimension` alongside `modelSignature`. `model.getModelSignature()` doesn't include `outputDimension`, so mixing dimensions in the same index breaks similarity comparisons.

```kotlin
import com.google.mlkit.genai.embedding.Content
import com.google.mlkit.genai.embedding.EmbeddingModel
import com.google.mlkit.genai.embedding.EmbeddingRequest
import com.google.mlkit.genai.embedding.TaskConfig
import com.google.mlkit.genai.embedding.TextPart

suspend fun embedWithMrl(
    model: EmbeddingModel,
    text: String,
    title: String?,
    targetDimension: Int = 256,
): Pair<FloatArray, Int> {
    val metadata = model.getMetadata()
    val supported = metadata?.supportedOutputDimensions.orEmpty()
    val requestedDimension = targetDimension.takeIf { supported.size > 1 && it in supported }
    val request = EmbeddingRequest.Builder(Content(listOf(TextPart(text))))
        .setTaskConfig(TaskConfig.RetrievalDocument(title))
        .setOutputDimension(requestedDimension)
        .build()
    val result = model.generateEmbedding(request)
    val actualDimension = requestedDimension ?: result.embedding.vector.size
    return result.embedding.vector to actualDimension
}
```

## Token counting, image cleanup, and overflow backoff

Inspect token usage before generating embeddings and guard against overflow:

- Call `model.countTokens(request).totalTokens` and compare with `model.getTokenLimit()` (`256` tokens on `embedding_gemma_v2`, `-1` if unknown, or `Int.MAX_VALUE` when there is no limit; skip pre-truncation when `Int.MAX_VALUE`). `countTokens()` throws `GenAiException` with `ErrorCode.NOT_SUPPORTED` on earlier AICore versions, so keep a `REQUEST_TOO_LARGE` (`12`) fallback loop when `countTokens()` could not confirm the token budget.
- `ErrorCode.REQUEST_TOO_LARGE` (`12`) also triggers when a request includes too many images or exceeds Binder IPC payload limits. Only shrink text when `countTokens()` could not confirm the budget; otherwise downscale bitmaps or split images across separate requests.
- On multimodal models (`Modality.IMAGE` in `model.getMetadata()?.supportedModalities`), each `ImagePart` uses `140` tokens. This leaves `116` tokens for text on a `256`-token limit.
- `ImagePart(uri)` decodes the full-resolution image on the calling thread (roughly `48` MB for a 12 MP photo). Decode on `Dispatchers.IO` to a bounded size first, pass the `Bitmap` to `ImagePart(bitmap)`, and wrap it in `imagePart.use { ... }`. Slice text only on UTF-16 surrogate boundaries:

```kotlin
import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import com.google.mlkit.genai.common.GenAiException
import com.google.mlkit.genai.embedding.Content
import com.google.mlkit.genai.embedding.EmbeddingModel
import com.google.mlkit.genai.embedding.EmbeddingRequest
import com.google.mlkit.genai.embedding.EmbeddingResult
import com.google.mlkit.genai.embedding.ImagePart
import com.google.mlkit.genai.embedding.TaskConfig
import com.google.mlkit.genai.embedding.TextPart
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

fun truncateSurrogateSafe(text: String, maxChars: Int): String {
    if (text.length <= maxChars) return text
    var end = maxChars.coerceAtLeast(0)
    if (end > 0 && Character.isHighSurrogate(text[end - 1])) {
        end -= 1
    }
    return text.substring(0, end).trimEnd()
}

suspend fun embedWithBackoff(
    model: EmbeddingModel,
    rawText: String,
    taskConfig: TaskConfig,
    imagePart: ImagePart? = null,
    outputDimension: Int? = null,
    maxRetries: Int = 4,
): EmbeddingResult {
    val rawLimit = model.getTokenLimit()
    val hasNoLimit = rawLimit == Int.MAX_VALUE
    val limit = rawLimit.takeIf { it > 0 && !hasNoLimit } ?: 256
    var candidate = if (hasNoLimit) {
        rawText.trim()
    } else {
        val textBudget = if (imagePart != null) (limit - 140).coerceAtLeast(16) else limit
        truncateSurrogateSafe(rawText.trim(), textBudget * 4)
    }

    fun buildRequest(text: String): EmbeddingRequest {
        val parts = listOfNotNull(imagePart, text.takeIf { it.isNotEmpty() }?.let { TextPart(it) })
        return EmbeddingRequest.Builder(Content(parts))
            .setTaskConfig(taskConfig)
            .setOutputDimension(outputDimension)
            .build()
    }

    var budgetConfirmed = false
    if (!hasNoLimit) {
        while (candidate.length > 32) {
            val fits = try {
                model.countTokens(buildRequest(candidate)).totalTokens <= limit
            } catch (e: GenAiException) {
                if (e.errorCode == GenAiException.ErrorCode.NOT_SUPPORTED) break
                throw e
            }
            if (fits) {
                budgetConfirmed = true
                break
            }
            candidate = truncateSurrogateSafe(candidate, (candidate.length * 3) / 4)
        }
    }

    repeat(maxRetries) {
        try {
            return model.generateEmbedding(buildRequest(candidate))
        } catch (e: GenAiException) {
            if (
                e.errorCode != GenAiException.ErrorCode.REQUEST_TOO_LARGE ||
                budgetConfirmed ||
                candidate.length <= 32
            ) {
                throw e
            }
            candidate = truncateSurrogateSafe(candidate, (candidate.length * 3) / 4)
        }
    }
    return model.generateEmbedding(buildRequest(candidate))
}

suspend fun decodeBoundedBitmap(
    context: Context,
    imageUri: Uri,
    maxDimensionPx: Int = 1024,
): Bitmap = withContext(Dispatchers.IO) {
    val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
    context.contentResolver.openInputStream(imageUri)?.use { input ->
        BitmapFactory.decodeStream(input, null, bounds)
    }
    var sampleSize = 1
    while (bounds.outWidth / sampleSize > maxDimensionPx ||
        bounds.outHeight / sampleSize > maxDimensionPx
    ) {
        sampleSize *= 2
    }
    val decodeOpts = BitmapFactory.Options().apply { inSampleSize = sampleSize }
    val bitmap = context.contentResolver.openInputStream(imageUri)?.use { input ->
        BitmapFactory.decodeStream(input, null, decodeOpts)
    }
    requireNotNull(bitmap) { "Unable to decode bitmap from $imageUri" }
}

suspend fun embedImageWithCaption(
    context: Context,
    model: EmbeddingModel,
    imageUri: Uri,
    caption: String,
    taskConfig: TaskConfig,
): EmbeddingResult {
    val bitmap = decodeBoundedBitmap(context, imageUri)
    return ImagePart(bitmap).use { imagePart ->
        embedWithBackoff(model, caption, taskConfig, imagePart = imagePart)
    }
}
```

## Model signature persistence and deprecation reindexing

`generateEmbedding()` returns an `EmbeddingResult` containing
`result.embedding.vector` and `result.modelSignature`. Vectors from different
signatures or `outputDimension` values reside in incompatible vector spaces:

1. Store `result.modelSignature` and the active `outputDimension` alongside each persisted vector (for example, `EmbeddingVector(result.embedding.vector,
   result.modelSignature)` in AppSearch). Never hardcode a signature string.
2. Wiping and re-indexing your vector store is mandatory whenever `model.getModelSignature()` or `outputDimension` changes, or when `model.isDeprecated()` returns `true`.

## Quota handling and `WorkManager` background indexing

Unlike generative text APIs, `genai-embedding` supports background indexing, and
AICore provides more permissive quota when the device is charging:

- Schedule bulk indexing using `WorkManager` with `Constraints.Builder().setRequiresCharging(true).setRequiresDeviceIdle(true).build()`.
- When catching `Exception` or `Throwable`, rethrow `CancellationException` first. On `ErrorCode.BUSY`, wait for `e.retryDelay` when positive, or use exponential backoff (up to three retries) when `e.retryDelay` is `Duration.ZERO`. On `ErrorCode.PER_APP_BATTERY_USE_QUOTA_EXCEEDED`, pause batch indexing until `e.retryDelay` passes (or one hour if `Duration.ZERO`) instead of spin-retrying. See [ML Kit GenAI quota and background usage](https://developers.google.com/ml-kit/genai#quota-per) for full quota rules.

## Antipatterns

- Leaving unselected `EmbeddingModel` instances open after calling `EmbeddingGeneration.getEmbeddingModels()`.
- Prepending manual task prompt prefixes to `TextPart` alongside `TaskConfig`.
- Requesting a non-null `outputDimension` without checking `EmbeddingMetadata.supportedOutputDimensions` first, or omitting `outputDimension` tracking alongside `modelSignature`.
- Slicing overflowing strings inside UTF-16 surrogate pairs, or omitting a `NOT_SUPPORTED` and `REQUEST_TOO_LARGE` fallback around `countTokens()`.
- Spin-retrying `PER_APP_BATTERY_USE_QUOTA_EXCEEDED`, scheduling bulk background indexing without charging and idle constraints, or hardcoding `modelSignature`.

## Best practices

- Verify `FeatureStatus`, call `warmup()`, and call `close()` in `ViewModel.onCleared()`.
- Check `supportedOutputDimensions` before applying MRL `setOutputDimension()`.
- Wrap decoded `Uri` or `ByteArray` `ImagePart` instances in `.use { ... }`.
- Trigger full re-indexing whenever `model.getModelSignature()`, `outputDimension`, or `model.isDeprecated()` indicates vector space drift.
