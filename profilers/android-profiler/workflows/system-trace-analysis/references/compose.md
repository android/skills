Read this when an app's main-thread time in the symptom window is inside Jetpack
Compose slices, Running or blocked inside them. It adds to the thread-state and
causality checks; it doesn't replace them. A Running main thread is where this
starts, not where it ends: split the time by phase, then by composable.

- Compose emits phase slices with no extra library: `Recomposer:recompose` and `Compose:recompose` (composition), `AndroidOwner:measureAndLayout`, `AndroidOwner:onMeasure`, `AndroidOwner:onLayout`, `AndroidOwner:draw`, `Compose:onRemembered` and `Compose:onForgotten` (effects), and `compose:lazy:prefetch:*`.
- Per-composable slices (`com.example.Feed (Feed.kt:42)`, `GLOB '*(*.kt:*)'`) need `androidx.compose.runtime:runtime-tracing` and composition tracing on. Without them, report the phase, list the composable as a data gap, and suggest recording again with `compose.composition` through `recording`.

Replace `<utid>` (main thread), `<start_ts>` and `<end_ts>`. Compare the
`Recomposer:recompose` count with the window's `android_frames` count. Don't add
up nested rows: `Compose:recompose` runs inside other phase slices,
`Record View#draw()` holds `AndroidOwner:draw` and sometimes a layout pass, and
prefetch slices nest.

```sql
SELECT s.name, COUNT(*) AS count, ROUND(SUM(s.dur) / 1e6, 1) AS total_ms,
  ROUND(MAX(s.dur) / 1e6, 1) AS max_ms
FROM slice AS s JOIN thread_track AS tt ON s.track_id = tt.id
WHERE tt.utid = <utid> AND s.dur >= 0
  AND s.ts < <end_ts> AND s.ts + s.dur > <start_ts>
  AND (s.name IN ('Recomposer:recompose', 'Compose:recompose',
      'AndroidOwner:measureAndLayout', 'AndroidOwner:onMeasure',
      'AndroidOwner:onLayout', 'AndroidOwner:draw', 'Record View#draw()',
      'Compose:onRemembered', 'Compose:onForgotten')
    OR s.name GLOB 'compose:lazy:prefetch:*')
GROUP BY s.name ORDER BY total_ms DESC;
```

Composables: `count` is how often each ran (skipped calls emit no slice), and
`dur` includes nested composables, so rank by self time:

```sql
INCLUDE PERFETTO MODULE slices.self_dur;
SELECT s.name, COUNT(*) AS count, ROUND(SUM(sd.self_dur) / 1e6, 2) AS self_ms,
  ROUND(MAX(s.dur) / 1e6, 2) AS max_ms
FROM slice AS s JOIN slice_self_dur AS sd ON sd.id = s.id
JOIN thread_track AS tt ON s.track_id = tt.id
WHERE tt.utid = <utid> AND s.name GLOB '*(*.kt:*)' AND s.dur >= 0
  AND s.ts < <end_ts> AND s.ts + s.dur > <start_ts>
GROUP BY s.name ORDER BY self_ms DESC LIMIT 20;
```

- **Recomposition on nearly every frame of a gesture** , with one composable running once per frame, means it reads fast-changing state (scroll offset, animated value) in composition; `Record View#draw()` often grows too. Fix direction: read it in layout or draw (`Modifier.offset {}`, `graphicsLayer {}`). Lazy items entering the screen compose under `AndroidOwner:measureAndLayout` or prefetch: normal scroll cost.
- **Effects in lazy items:** `binder transaction` (or other blocking work) whose `ancestor_slice` includes `Compose:onRemembered` or `Compose:onForgotten` is an effect making the call, repeated as items scroll in and out. The main thread is Sleeping here, not Running.
- **Per-item subscriptions:** every visible item's composable runs together at each data emission, even without scrolling. Minor unless items are heavy.
- Prefetch and effect disposal mostly run between frames, outside `Choreographer#doFrame`, so a frame-only breakdown misses them. They cost a frame when still running past the next vsync (`expected_frame_timeline_slice.ts`), delaying `doFrame`. `compose:lazy:prefetch:execute:urgent` is prefetch forced for the next frame; check its children for nested lazy lists (`compose:lazy:prefetch:nested`, e.g. a `LazyRow` inside a `LazyColumn`) vs. per-item `compose:lazy:prefetch:compose` / `measure` cost.
- `JIT compiling *` slices run on `Jit thread pool*` threads (filter by process `upid`, not main-thread `<utid>`). Heavy JIT during the interaction means no Baseline Profile was applied: until JIT catches up, the main thread runs slower interpreted code (JIT-thread time isn't the main-thread cost; the trace doesn't isolate interpreter overhead). Because Compose ships a library profile by default, heavy `androidx.compose.*` JIT points to an uncompiled profile on device, while app-only JIT points to missing profile coverage. Treat JIT as a contributor when missed frames have substantial main-thread `Running` work, not when they wait on RenderThread or binder. R8-minified builds obfuscate `androidx.compose.*` names in JIT slices, and `kind=Baseline` is a JIT tier, not a Baseline Profile.

Guard rails:

- Compose screens also drop frames for non-Compose reasons: `postAndWait` for RenderThread GPU work, binder, GC or locks. A lot of Compose work in a process doesn't make it the cause. Before blaming RenderThread, compare `postAndWait` with the main thread's own Running work in the same frames (`Recomposer:recompose`, `Record View#draw()`) and report both shares.
- Don't name code patterns the trace can't show (unstable parameters, missing `key` or `contentType`, sorting or logging in composition) unless slices show their cost; label such ideas as guesses.
- Say how many `App Deadline Missed` frames each finding explains; a few frames is minor.
- For code fixes, suggest the `jetpack-compose-performance` skill if it is available (never require it) with the category: per-frame recomposition → state and stability or animation; effects and subscriptions → effects and threading; prefetch → lazy layouts; measure/layout → layouts or `Modifier.Node`; draw → graphics; JIT → Baseline Profiles.