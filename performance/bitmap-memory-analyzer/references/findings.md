Use these methodology signatures to sanity-check a benchmark or heap audit run
(for example, whether a Graphics drop is genuine bitmap eviction or OS window
surface teardown). Every figure is **binary MiB** (`1 MB = 1,024 KiB = 1 MiB =
1,048,576 B`) unless explicitly marked **MB (decimal)** (`10^6` bytes).

## Graphics versus native heap after HOME and at `TRIM_MEMORY_BACKGROUND`

- **Graphics** (`Gfx dev + EGL mtrack + GL mtrack`) drops sharply after `KEYCODE_HOME` because the OS tears down GPU window surfaces and system `UI_HIDDEN` trims HWUI GPU caches, and falls near zero at `TRIM_MEMORY_BACKGROUND` (40) or higher when HWUI destroys its GPU rendering context (`L80` is never sent on API 34+).
- **Native heap** holds software `Bitmap` pixel buffers since Android 8.0 (API level 26) and stays high unless image caches explicitly evict on `onTrimMemory()` or `ProcessLifecycleOwner` `ON_STOP`.
- Always report **bitmap allocations** (`Native Allocations` → `Bitmap
  (malloced)` + `Bitmap (nonmalloced)` on **Android 16 / API level 36+** ) alongside **native heap** (and label Graphics as GPU-surface and hardware bitmap pressure).

## HOME and UI-hidden release

Pressing `KEYCODE_HOME` triggers OS `TRIM_MEMORY_UI_HIDDEN` (20) automatically
once the UI stops (verified in `dumpsys activity processes` using
`hasShownUi=true` and `pendingUiClean` cleared---printed as `pendingUiClean=false`
on Android 14--16 and omitted when false on Android 17+, confirming OS
`UI_HIDDEN` delivery). It also releases foreground window surfaces and
trims HWUI GPU caches, causing a large Graphics drop. Measure **UI-hidden
release** strictly as `T0_FG - HOME_5S` on bitmap allocations (API 36+; falling
back to Native Heap PSS + SwapPss on API 35 and lower). Treat a subsequent shell
`am send-trim-memory <pkg> 20` (`BG_L20`) strictly as an informational
**Repeat-L20 probe**, never as a PASS/FAIL gate.

## Two-arm trim diagnostic patterns

- **UI-hidden (`TRIM_MEMORY_UI_HIDDEN`) deafness:** Apps whose image loaders skip level 20, default background cache retention to 100%, or defer eviction to higher levels fail UI-hidden eviction verification. On API 36+, flag eviction deafness when UI-hidden bitmap release (`T0_FG - HOME_5S`) is under 15% and background bitmaps exceed the `max(2.0 MiB, 5% of T0)` noise floor (on API 35 and lower, when Native Heap release is within the noise floor).
- **Single ascending pass understates level 20:** `ActivityManagerService` throws `IllegalArgumentException` if a shell-sent trim level is less than or equal to (`<=`) the last shell-sent level, and refuses any level `>= 20` while `procState <= 6` (`TOP`, `FGS`, `BFGS`, `IMPORTANT_FOREGROUND`). Sending foreground trim levels (`L5`/`L10`/`L15`) before backgrounding shifts eviction work out of the level-20 step. Always measure UI-hidden release on a fresh relaunch (Arm A).
- **Android 14--17 level-40 max trim trap:** On Android 14--17 (API levels 34--37), the system delivers only `TRIM_MEMORY_UI_HIDDEN` (20, when UI leaves the screen) and `TRIM_MEMORY_BACKGROUND` (40, when the process becomes cached); it never sends `60` or `80`. If an app only evicts significantly between `BG_L40` and `BG_L80` (`>= 5.0 MiB`), its caches remain pinned until low-memory kill.
- **Synthetic legacy levels:** Because Android 14--17 (API levels 34--37) never send `L5`, `L10`, `L15`, `L60`, or `L80` (deprecated in Android 15), treat those Arm B stages as synthetic probes. Use them only to reveal caches gated on legacy levels; do not flag apps for ignoring `L5`/`L10`/`L15` on API 34--37, and move cleanup to `UI_HIDDEN`, `BACKGROUND`, or `ProcessLifecycleOwner` `ON_STOP`.
- **Negative eviction (background growth):** Native heap or bitmap allocations *growing* at `BG_L20_PLUS_10S` flag uncanceled in-flight image decodes completing after `onStop()` (Defect 10).

## Threshold basis and inferred Play state mapping

Only the **200 MiB** (User-perceived services and Background) and **400 MiB**
(Cached) bitmap allocation ceilings come from Google Play Android vitals. All
other numeric cutoffs used by this skill---the `max(2.0 MiB, 5% of T0)` noise
floor, the `<= max(1.0 MiB, 2%)` settle delta across 3 polls, the `>= 15%`
UI-hidden eviction check, the `BG_L40 - BG_L80 >= 5.0 MiB` level-40 trap delta,
and the `>= 10%` trimmable border threshold---are this skill's engineering
heuristics (judgment calls, not AOSP platform constants).

In lab runs, infer the Android vitals app state from `cur=` (`oom_score_adj`)
in `adb shell dumpsys activity oom`:

| `cur=` (`oom_score_adj`) | Android vitals app state | Bitmap allocation ceiling |
|---|---|---|
| `0`--`199` | Foreground | Diagnostic only (no ceiling) |
| `200`--`249` | User-perceived services | **200 MiB** |
| `250`--`699`, `800`--`899` | Background | **200 MiB** |
| `700`--`799`, `900`--`999` | Cached (`LAST_ACTIVITY` settles at `700`) | **400 MiB** |

`HOME_5S` (`LAST_ACTIVITY`) settles at `cur=700` (Cached, 400 MiB). A 200 MiB
check at `HOME_5S` is a stricter lab gate, not the Play Background ceiling.

## Landing screen versus CUJ

Measuring a static landing or search screen can under-report real scrolled-feed
bitmap memory by an order of magnitude. Always drive a realistic multi-screen
scroll and content CUJ before capturing `T0_FG`.

## Settle protocol failure

Skipping the discarded warm-up pass, the 20-second settle dwell, and
three-metric stability re-reads (up to 3 consecutive reads 2 seconds apart until
Native Heap, Graphics, and Total PSS deltas are each `<= max(1.0 MiB, 2%)`)
causes wide run-to-run variance and can invert before-and-after conclusions on
the same build.

## Entry-gate detection

Do not filter login, onboarding, or consent gates using memory thresholds (such
as bitmap count or bitmap MiB): gated screens can still allocate hundreds of
MiB of splash or onboarding bitmaps, and filtering on a memory metric conditions
on the outcome variable. Detect entry gates strictly from UI evidence (`android
layout`, `android screen`, `topResumedActivity`, or `uiautomator`).

## Worked duplicate and same-size example

**Illustrative example (computed):** In an animation-heavy journey, 32 redundant
copies of an identical `1920 × 1920` `ARGB_8888` buffer (`14,745,600 B` =
`14.0625 MiB` each) consume `450.00 MiB` in native heap (`435.94 MiB`
reclaimable once frames are deduplicated or scaled to view bounds). Per-frame
byte size is deterministic across devices; total count varies with the CUJ.

## Same-size proxy false positives

Grouping bitmaps by `native_size` or pixel dimensions alone clusters *distinct*
images that share a uniform card or grid layout. For example, 6 different
`512 × 512` `ARGB_8888` feed cards (`1.00 MiB` each) produce `5.00 MiB` of proxy
"duplicates" when true pixel-identical waste is `0.00 MiB`. Always require
lossless `am dumpheap -g -b png` SHA-256 pixel hashes before claiming duplicate
bitmaps.

## Structural defect patterns to check

- **FGS-pinned background footprint:** Check whether a backgrounded process remains in **User-perceived services** (`FGS`, `BFGS`, or `IMPF`: `procState` 4--6, with `oom_score_adj` 50 during the 15 s `TOP_TO_FGS_GRACE_DURATION` window or 200--249 afterward) after `KEYCODE_HOME`. Because the OS withholds `TRIM_MEMORY_UI_HIDDEN` and `TRIM_MEMORY_BACKGROUND` while a foreground service keeps the process perceptible, bitmap caches stay pinned and can exceed the **200 MB (200 MiB)** User-perceived services Android vitals bitmap threshold. Remediate with a `ProcessLifecycleOwner` `ON_STOP` observer (open [Android bitmap memory
  docs](https://developer.android.com/topic/performance/memory/bitmaps) **IF** you need the "Defeat the `ForegroundService` trap with `ProcessLifecycleOwner`" section).
- **Dual-pipeline cache overlap:** Bundling two or more image loaders (for example Glide alongside Coil) allocates independent uncoordinated LRU caches and increases duplicate bitmap waste.
- **Dual-axis hardware scaling:** Large screens and unfolded foldables (`is_large_screen: true`, `sw >= 600dp`) amplify viewport-scaled bitmap allocations when single-column feeds stretch across wide canvases, whereas entry-level and mainstream `720p`/`1080p` phones (`4 GB and low-RAM` and `6-8 GB` RAM tiers) amplify `Oversized > Screen` waste when unscaled high-DPI assets are decoded without viewport downsampling.
- **Unbounded generic collection retainers:** Custom `HashMap`, `WeakHashMap`, and unbounded `LruCache` holders can retain a large share of bitmap bytes alongside un-evicted Lottie raster caches.
- **Soft, weak, and phantom reference exclusion:** Matching Perfetto's `heap_graph_tracker`, strong GC-root reachability excludes `java.lang.ref.*` (`SoftReference`, `WeakReference`, and `PhantomReference`) referents. A bitmap retained only through a `SoftReference` still consumes native memory in Step 3 `dumpsys meminfo` until the collector clears it, even though Step 5 excludes it from strong live attribution.

## Glossary

| Term | Definition |
|---|---|
| **CUJ** | Critical User Journey: a repeatable sequence of user actions (scrolling a feed, opening a detail view). |
| **Trim levels (L5--L80)** | `ComponentCallbacks2.onTrimMemory(level)` constants. On Android 14--17 (API levels 34--37), the OS delivers only `TRIM_MEMORY_UI_HIDDEN` (20) and `TRIM_MEMORY_BACKGROUND` (40). |
| **`T0_FG` / `HOME_5S`** | Settled foreground snapshot (`T0_FG`) and post-HOME snapshot 5 s after `KEYCODE_HOME` (`HOME_5S`) once OS `UI_HIDDEN` completes. |
| **UI-hidden release** | Primary background eviction metric: `T0_FG - HOME_5S` on bitmap allocations (API 36+) or Native Heap PSS + SwapPss (API 35 and lower). |
| **OS `UI_HIDDEN` delivery check** | Verified from `dumpsys activity processes` (`hasShownUi=true` and `pendingUiClean` cleared: `pendingUiClean=false` on Android 14--16, omitted on Android 17+) confirming OS `UI_HIDDEN` delivery. |
| **Repeat-L20 probe (`BG_L20`)** | Informational shell `am send-trim-memory <pkg> 20` check after `HOME_5S`; never used as a PASS/FAIL gate. |
| **Two-arm benchmark** | Arm A (fresh relaunch → `T0_FG` → `HOME_5S` → Repeat-L20 probe → +10 s inflation check) paired with Arm B (fresh relaunch → full trim ladder, treating API 34+ legacy levels as synthetic probes). |
| **PSS / SwapPss** | Proportional Set Size (private pages plus proportional share of shared pages) and its compressed ZRAM swap component (`SwapPss`). |
| **Native heap / Graphics** | Native malloc heap (`HEAP_NATIVE`) versus GPU/DMA-BUF/window-surface memory (`Gfx dev + EGL mtrack + GL mtrack`). |
| **HPROF** | ART Java heap dump format (`.hprof`). |
| **Dominator / GC root** | An object `D` dominates `B` if every path from a GC root to `B` passes through `D`; collecting `D` frees `B`. |
| **FGS-pinned background footprint** | Condition where a foreground service keeps `procState` 4--6 (`oom_score_adj` 50 during the 15-second `TOP_TO_FGS_GRACE_DURATION` window, or 200--249 afterward) after `KEYCODE_HOME`, blocking OS `UI_HIDDEN` and `BACKGROUND` trim delivery. |
| **LMK (`lmkd`)** | Android Low Memory Killer daemon that terminates background or cached processes under memory pressure. |