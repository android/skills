---
name: ml-kit-genai-prompt-api
description: Analyzes Android codebases to implement the ML Kit GenAI Prompt API.
  Use this skill to send natural language requests on-device to Gemini Nano, configure
  sampling parameters such as topP, use structured output, implement prefix caching,
  invoke AppFunctions or dynamic tools with function calling, or optimize prompts.
  Don't use for multi-step agentic tool loops (suggest Agent API) or cloud Gemini
  APIs.
license: Complete terms in LICENSE.txt
metadata:
  author: Google LLC
  last-updated: '2026-12-05'
  keywords:
  - ML Kit
  - Prompt API
  - Structured Output
  - Prefix Caching
  - Function Calling
  - AppFunctionTools
  - Gemini Nano
---

This skill provides step-by-step guidance for integrating and optimizing the ML
Kit GenAI Prompt API in Android apps.

## Prerequisites

- Android API level must be 26 or higher. If `minSdk` is below 26, update it to 26.
- Add the ML Kit GenAI Prompt API dependency (`com.google.mlkit:genai-prompt`) to the app-level `build.gradle` file, with version at least `1.0.0`.
- If `com.google.mlkit:genai-schema-compiler` is used, update its version to at least `1.0.0` (with KSP plugin `2.3.6` or higher).
- If function calling is used, add `com.google.mlkit:genai-schema:1.0.0`.
- Inform the developer that the [ML Kit GenAI API Additional Terms of Service](https://developers.google.com/ml-kit/genai-terms) apply to using the ML Kit GenAI Prompt API. Developers are solely responsible for the safety of their API client and app user experience.

## Detailed steps

### 1. Prompt optimization

To optimize prompts for use with the ML Kit Prompt API, follow the
[prompt optimization guide](references/prompt-optimization.md).

### 2. Prefix caching optimization

If the prompt is more than 200 words, implement the [prefix caching API](references/prefix-caching.md).

### 3. Lifecycle and best practices

- The model must be fully downloaded and available before calling the first inference. Follow the guide on [implementing a generative model](references/get-started.md) to check that the `FeatureStatus` of a model is `AVAILABLE` before making an inference.
- Release ML Kit instances by calling `close()` when an `Activity`,
  `Fragment`, or `ViewModel` is destroyed. Example:


  ```kotlin
  // Instantiating model in activity, fragment, or ViewModel
      val generativeModel = Generation.getClient()

  // When activity, fragment, or ViewModel is destroyed
      generativeModel.close()
  ```

  <br />

### 4. Structured output

When implementing or refactoring a prompt to use structured output, follow
these rules:

1. **Check for API availability:** Verify the Structured Output feature is available on the device with `generativeModel.getAvailableFeatures().contains(Feature.STRUCTURED_OUTPUT)` before using it. Refer to the [Structured Output API guide](references/structured-output.md) for full instructions.
2. **Return type:** Return the `@Generable` typed object from the function
   signature instead of a `String` or JSON string.

   For example:

   ```kotlin
   fun parseEmail(email: String): String {
       ... 
   }
   ```

   Refactor to:

   ```kotlin
   fun parseEmail(email: String): ParsedEmail? {
       ...
   }
   ```
3. **Example:**

   This is the example code before refactoring:


   ```kotlin
   suspend fun parseEmail(email: String): String {
       val parseEmailPrompt = "Parse this email and return the sender, title, and short summary of the email less than 10 words: "

       val parsedEmail = generativeModel.generateContent(parseEmailPrompt + email)

       return parsedEmail.candidates[0].text
   }
   ```

   <br />

   This is the example code after using Structured Output API:


   ```kotlin
   @Generable
   data class ParsedEmail(
       @Guide(description = "Sender of the email")
       var sender: String = "",

       @Guide(description = "Title of the email")
       var title: String = "",

       @Guide(description = "Summary of the email less than 10 words")
       var summary: String = ""
   )

   suspend fun parseEmail(email: String): ParsedEmail? {
       val parseEmailPrompt =
           "Parse this email: $email"

       val baseRequest = GenerateContentRequest.Builder(TextPart(parseEmailPrompt)).build()
       val typedRequest = generateTypedContentRequest(baseRequest, ParsedEmail::class)
       val typedResponse = generativeModel.generateContent(typedRequest)
       return typedResponse.candidates[0].response
   }
   ```

   <br />

### 5. Function calling

Verify function calling availability with
`generativeModel.getAvailableFeatures().contains(Feature.FUNCTION_CALLING)`.
Use `AppFunctionTools` (`com.google.mlkit.genai.prompt.AppFunctionTools`,
marked `@ExperimentalGenAiApi`) to discover and execute Android
`@AppFunctionDeclaration` tools, or construct runtime `FunctionDeclaration`
schemas. Consult the [function calling guide](references/function-calling.md) for single-turn and
multi-turn execution recipes.
