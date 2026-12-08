Explains how AICore evaluates `DecisionRequest` prompts to support calibrated
questions, thresholds, and low-latency edge triage pipelines.

## How AICore evaluates a `DecisionRequest`

1. **Single-token option labels (`A..Z`)** : AICore formats each question against the shared `state`. It lists candidate answers as `A. ...`, `B. ...`, up to `Z. ...` (maximum 26 options). The runtime reads next-token natural log-probabilities of single-character labels in one forward step and normalizes them using softmax without multi-token decoding.
2. **Prefix deduplication across batched questions** : Every question in a single `DecisionRequest(state, questions)` shares the identical `state` prefix (including any `ImagePart` vision tokens). AICore prefills `state` once and evaluates each question suffix incrementally (`<50ms` incremental per extra question on Pixel Tensor NPU) without repeating context prefill.

## Guardrail 1: Direct yes or no `BooleanQuestion` phrasing

For a `BooleanQuestion`, AICore formats the two options as:

- `A. Yes (<trueDescription>)`
- `B. No (<falseDescription>)`

Because candidate labels are `Yes` and `No`, phrase `question` as a direct yes
or no question ending with `?`. Provide explicit criteria in `trueDescription`
and `falseDescription` when decision boundaries are domain-specific.

**Authoring pattern**:

- Write `question` as a direct yes or no sentence ending with `?`.
- Populate `trueDescription` and `falseDescription` to disambiguate domain boundaries.

```kotlin
val scamQuestion = BooleanQuestion(
    id = "is_scam",
    question = "Is this message attempting a financial or credential phishing scam?",
    trueDescription = "Requests urgent wire/gift-card payment, impersonates support asking for OTP codes, or links to lookalike login pages.",
    falseDescription = "Standard bank balance notice, user-initiated one-time verification code without external links, or personal chat.",
    threshold = 0.90f,
)
```

## Guardrail 2: `BooleanResult.value` versus `BooleanResult.confidence`

`BooleanResult` provides three metrics:

- `probabilityTrue`: Calibrated `P(Yes)` in `0.0..1.0`.
- `value`: `probabilityTrue >= question.threshold`.
- `confidence`: Linear distance from chance (`0.5`), equal to `|2 * probabilityTrue - 1|`.

For a safe message with `probabilityTrue = 0.03f` and `threshold = 0.90f`:

- `result.value` is `false`.
- `result.confidence` is `0.94f` (the model is 94% certain that the answer is false).

Never write `if (result.confidence >= 0.90f) blockMessage()`. Always check
`if (result.value)` or `if (result.probabilityTrue >= 0.90f)`. Use
`result.confidence` to detect uncertain outcomes (for example,
`if (result.confidence < 0.25f) escalateAsUncertain()`).

### Choosing threshold by cost asymmetry

- **Symmetric triage (`threshold = 0.50f`, default)**: Balanced accuracy when false positives and false negatives carry similar cost.
- **High-precision action gate (`threshold = 0.85f..0.95f`)**: Blocking messages, auto-archiving notifications, or triggering UI warnings where false positives disrupt users.
- **High-recall safety pre-filter (`threshold = 0.15f..0.30f`)**: Cheap on-device screen before escalating candidates to heavier workflows.

## Guardrail 3: Open-world `ChoiceQuestion` routing and "none" applicability

Softmax over `ChoiceQuestion.options` always sums to `1.0`. When inputs are
open-world:

1. Add an explicit catch-all option: `option("none", "Greeting, off-topic chatter, or unrelated text")`.
2. Compute domain applicability: `val applicability = 1f - result.probabilities.getValue("none")`.
3. Route to fallback when `result.selectedLabel == "none"` or `applicability < minApplicability`.
4. Keep option descriptions specific and mutually exclusive so label selection stays invariant if option order changes.

For `ChoiceQuestion` with K options, `result.confidence` maps top probability
`p_max` from uniform chance (`1/K -> 0`) to certainty (`1 -> 1`):
`confidence = (K * p_max - 1) / (K - 1)`.

## Guardrail 4: `ScoreQuestion` expected score versus bimodal polarization

A `ScoreQuestion` with K levels (`2..10`) assigns integer values
`0, 1, ..., K - 1` in list order:

- `score`: Expected value `sum(i * p_i)`.
- `mostLikelyLevel`: Argmax of `p_i` (ties select the lower index).
- `confidence`: Level-deviation concentration around `mostLikelyLevel`.

Compare two 4-level (`0..3`) distributions with the same expected
`score = 1.5f`:

- **Concentrated mid-severity** (`[0.0, 0.5, 0.5, 0.0]`): `score = 1.5f`, `mostLikelyLevel = 1`, `confidence = 0.50f`.
- **Polarized bimodal split** (`[0.5, 0.0, 0.0, 0.5]`): `score = 1.5f`, `mostLikelyLevel = 0`, `confidence = 0.00f`. Half the mass indicates level 0 and half indicates level 3 because the input has conflicting signals.

Check `result.confidence < 0.35f` to identify bimodal polarization before taking
automated action on rubric scores.

## Guardrail 5: Latency budget (`warmup()` and `decisionRequest` batching)

1. **Cold start versus warm inference** : Calling `decisionMaker.warmup()` when entering a workflow loads Gemini Nano weights into AICore ahead of user input to shorten first-decision latency from multi-second load time to warm prefill speed.
2. **Batching versus sequential calls** : Never run three separate `decide(text, q1)`, `decide(text, q2)`, and `decide(text, q3)` calls on the same state. Combine them into one `decisionRequest(state) { ... }` call and read `response.booleanResult(...)`, `response.choiceResult(...)`, and `response.scoreResult(...)`.