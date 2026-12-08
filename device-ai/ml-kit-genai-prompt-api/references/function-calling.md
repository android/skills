Use direct function calling in the Prompt API when the app manages tool dispatch
and follow-up turns manually. For automated multi-turn agent loops, use the ML
Kit GenAI Agent API.

For full API details, see the [`AppFunctionTools` reference](https://developers.google.com/android/reference/kotlin/com/google/mlkit/genai/prompt/AppFunctionTools) and the
[function calling guide](https://developers.google.com/ml-kit/genai/prompt/android/function-calling).

## Prerequisites

- Set `minSdk` to `26` or higher.
- Add `com.google.mlkit:genai-prompt:1.0.0` and `com.google.mlkit:genai-schema:1.0.0`.
- Check feature support before sending tool-enabled requests:

```kotlin
import com.google.mlkit.genai.prompt.Feature

val supportsTools =
    generativeModel.getAvailableFeatures().contains(Feature.FUNCTION_CALLING)
```

## Use AppFunctionTools for AppFunction declarations

`AppFunctionTools` (`com.google.mlkit.genai.prompt.AppFunctionTools`) is marked
`@ExperimentalGenAiApi`. It discovers `@AppFunctionDeclaration` functions in
the host package (or specified packages) and executes predicted calls:

```kotlin
import com.google.mlkit.genai.prompt.AppFunctionTools
import com.google.mlkit.genai.prompt.Content
import com.google.mlkit.genai.prompt.FunctionCallPart
import com.google.mlkit.genai.prompt.FunctionResponsePart
import com.google.mlkit.genai.prompt.GenerateContentRequest
import com.google.mlkit.genai.prompt.TextPart
import com.google.mlkit.genai.prompt.content

val appFunctions = AppFunctionTools.getClient()
val appFunctionTools = appFunctions.getAppFunctions()

val history = mutableListOf(
    content(Content.Role.USER) { addPart(TextPart(prompt)) }
)
val request = GenerateContentRequest.Builder(history)
    .setTools(appFunctionTools)
    .build()
val response = generativeModel.generateContent(request)

val candidate = response.candidates.firstOrNull()
if (candidate?.functionCalls?.isNotEmpty() == true) {
    val responseParts = mutableListOf<FunctionResponsePart>()
    for (call in candidate.functionCalls) {
        if (appFunctions.isAppFunction(call.name)) {
            responseParts.add(appFunctions.executeAppFunction(call))
        }
    }

    history.add(
        content(Content.Role.MODEL) {
            for (call in candidate.functionCalls) {
                addPart(FunctionCallPart(call))
            }
        }
    )
    history.add(
        content(Content.Role.USER) {
            for (part in responseParts) {
                addPart(part)
            }
        }
    )
    val finalResponse = generativeModel.generateContent(
        GenerateContentRequest.Builder(history).build()
    )
}
```

- `AppFunctionTools.getClient()` uses `MlKitContext` and defaults `filteredPackageNames` to the calling app's package name. Pass `getClient(context, filteredPackageNames)` to scope custom packages or pass `null` to query across all packages.
- Calling `appFunctions.isAppFunction(call.name)` before `executeAppFunction(call)` guards against unrecognized tool names emitted by unconstrained decoding.

## Define programmatic runtime tools

For dynamic runtime schemas without compile-time `@AppFunctionDeclaration`
annotations, construct `FunctionDeclaration` objects with `FunctionSchema` and
`FunctionType`, pass them to `setTools(...)`, and inspect
`candidate.functionCalls` using `FunctionArgValue`:

```kotlin
import com.google.mlkit.genai.common.FunctionArgValue
import com.google.mlkit.genai.schema.tools.FunctionDeclaration
import com.google.mlkit.genai.schema.tools.FunctionSchema
import com.google.mlkit.genai.schema.tools.FunctionType

val turnOnLightTool = FunctionDeclaration(
    name = "turnOnLight",
    description = "Turn on the lights in a room and set brightness",
    parameters = FunctionSchema(
        type = FunctionType.OBJECT,
        properties = mapOf(
            "room" to FunctionSchema(
                type = FunctionType.STRING,
                description = "The room name",
            )
        ),
        required = listOf("room"),
    ),
)
```

- Return a `FunctionResponsePart` error payload naming available tools when a predicted `call.name` doesn't match any declared tool so the model can recover on the next turn.
- `responseSchema` cannot be combined with `setTools(...)` in the same `GenerateContentRequest`.