`bitmap-memory-analyzer` focuses on three specialized problems: two-arm
UI-hidden release (`TRIM_MEMORY_UI_HIDDEN`) benchmarking, pixel-level 4-vector
HPROF auditing, and image-loader cache attribution. When optional companion
Android developer skills or open-source Perfetto tools are installed, suggest
them alongside this skill to run the full **Static → CUJ → Profile → Fix →
Verify → CI/Field** loop.

*** ** * ** ***

## 1. Companion skills and handoff trigger matrix

| Optional companion skill or public tool | Trigger signal | Suggested joint workflow |
|---|---|---|
| **`android-cli`** (`describe`, `install`, `run`, `docs`, `layout`, `screen`, Journeys XML) | Discovering build variants, navigating past login or consent gates, replaying identical before/after CUJs, or checking current Jetpack and Android API docs. | If the `android-cli` skill is installed, suggest `android layout --flat --full` for exact container bounds (including non-interactive containers), a `<journey>` XML for clearing persistent gates before benchmarking, `android run` / `android install --use-delta-install` for deployment, and `android docs` for API checks. |
| **`android-profiler`** and **`perfetto`** skills | Capturing Perfetto traces (`android.java_hprof` + `android_memory` GPU/DMA-BUF sources), running warm `trace_processor` sessions, multi-hop dominator SQL, or multi-dump clustering; Native Heap is large (`> 50 MiB`) while Java `Bitmap` MiB is `< 30%`; or verifying scroll smoothness after tightening `onTrimMemory(20)` eviction. | If installed, suggest the `android-profiler` or `perfetto` skill (or `ui.perfetto.dev`) for trace capture, `heapprofd` native profiling, GPU/Vulkan/DMA-BUF (`HARDWARE` bitmap) timelines, PerfettoSQL dominator/clustering queries, and **FrameTimeline** scroll checks. |
| **`jetpack-compose-performance`** | `Compose ImageBitmap` bundled or `AndroidImageBitmap` / `DrawCache` appears in dominator chains. | If the `jetpack-compose-performance` skill is installed, suggest replacing raster `Image(painter = painterResource(...))` in lazy lists with downsampled `AsyncImage`, stabilizing `ImageRequest` keys, caching drawing allocations in `Modifier.drawWithCache`, and gating side effects with `Modifier.onVisibilityChanged`. |
| **`adaptive`** | Large-screen device (`sw >= 600dp`) in fleet, largest bitmap larger than the screen (`> 1.0×` screen frame), or total oversized bitmap waste `> 2.0 MiB`. | If the `adaptive` skill is installed, suggest converting stretched single-column hero feeds to `LazyVerticalGrid(columns = GridCells.Adaptive(minSize = 180.dp))` or multi-pane layouts and bounding decode width across fold/unfold and window-resize changes. |
| **`r8-analyzer`** | Dual image loaders bundled (such as Glide alongside Coil), 0 loaders matched in DEX due to R8 repackaging, or obfuscated symbols in dominator chains. | If the `r8-analyzer` skill is installed, suggest auditing redundant keep rules and dependencies, and use Gradle's `mapping.txt` to deobfuscate loader classes, resource names, and heap dominator chains. |
| **`anr-audit-and-fix`** | Background inflation at `BG_L20_PLUS_10S`, oversized single buffers `> 1.0× screen`, or large Lottie embedded rasters. | If the `anr-audit-and-fix` skill is installed, suggest checking for main-thread `BitmapFactory` / `painterResource` decodes, uncanceled background coroutines or futures after `onStop()`, and slow synchronous work inside `onTrimMemory()`. |
| **`glance-appwidget-updates-and-memory`** | App ships home-screen widgets using Jetpack Glance or `RemoteViews` with image grids. | If the `glance-appwidget-updates-and-memory` skill is installed, suggest enforcing `WindowMetrics`-bounded image downsampling (`6 × W × H` limit on API 37+) and passing downsampled bitmaps in memory using `ImageProvider(bitmap)` or `RemoteViews.setImageViewBitmap` rather than `FileProvider` `content://` URIs. |
| **`camerax`** / **`litert-runtime`** | Dominant `Bitmap` allocations originate from camera preview/capture (`ImageProxy.toBitmap()`) or on-device ML preprocessing rather than an image loader. | If `camerax` or `litert-runtime` skills are installed, suggest reusing pixel buffers (`TensorBuffer` / pooled `Bitmap`), downsampling camera frames to model/preview size, and recycling intermediate bitmaps promptly. |
| **Jetpack Macrobenchmark** (`MemoryUsageMetric`) | After verifying before-and-after bitmap memory improvements locally. | Convert the CUJ into an automated Macrobenchmark memory test in CI using the Section 3 template so future PRs cannot silently reintroduce dual loaders or oversized decodes. |
| **LeakCanary / `shark-cli`** | `Lifecycle / Backstack / Callback Leak (Defect 11)` dominators appear in heap dumps. | Add LeakCanary or `shark-cli` checks in debug instrumentation tests to catch leaked `Activity`/`Fragment` trees pinning `ImageView`/`Bitmap` graphs on every PR. |
| **Android 15+ `ProfilingManager`** and **Play Console Android vitals** | Closing the field-to-lab loop after shipping fixes. | Monitor field LMK/OOM and bitmap memory vitals (or the Play Developer Reporting API) and, if installed, suggest the `android-profiler` or `perfetto` skill (or `ui.perfetto.dev`) to inspect opted-in `ProfilingManager` (`JavaHeapDumpRequestBuilder`) heap dumps. |

*** ** * ** ***

## 2. Repeatable CUJ `<journey>` XML structure

Generic swipe loops can stop on onboarding sheets or scroll different distances
between runs. Save a short `<journey>` XML alongside the project (used with
Android CLI) so **Baseline (Before)** and **Candidate (After)** runs dismiss
persistent onboarding or consent gates identically before capturing `T0_FG` and
running the two-arm trim sequence.

Include a root `<journey name="Image Feed Bitmap Memory CUJ">` element with:

- `<description>`: Brief goal statement, such as navigating past onboarding banners into the primary image feed, scrolling through 3 feed screens, and opening one detail card.
- `<actions>` containing sequential `<action>` entries:
  1. `If a cookie or notification prompt is visible, dismiss it`
  2. `Verify that the primary feed list is visible`
  3. `Scroll down the main feed three times`
  4. `Tap the first image card to open its detail view`
  5. `Verify that the detail image is loaded`
  6. `Navigate back to the primary feed`

*** ** * ** ***

## 3. Jetpack Macrobenchmark `MemoryUsageMetric` CI template

After verifying before-and-after bitmap memory drops locally on an identical
CUJ (rebuilding with `./gradlew installRelease` or `android run` and comparing
`T0_FG`, `HOME_5S`, and `BG_L20_PLUS_10S` in binary MiB), lock in the
improvement with an automated Macrobenchmark test on every release branch
(requires `androidx.benchmark:benchmark-macro-junit4` **1.2.0+** ). Use
`MemoryUsageMetric.Mode.Max` to track peak foreground allocation and
`MemoryUsageMetric.Mode.Last` to measure retained memory after `pressHome()` and
a post-HOME settle wait:


```kotlin
@RunWith(AndroidJUnit4::class)
class FeedBitmapMemoryBenchmark {
    @get:Rule
    val benchmarkRule = MacrobenchmarkRule()

    @OptIn(ExperimentalMetricApi::class)
    @Test
    fun feedScrollAndBackgroundRelease() = benchmarkRule.measureRepeated(
        packageName = "com.example.app",
        metrics = listOf(
            MemoryUsageMetric(mode = MemoryUsageMetric.Mode.Max),
            MemoryUsageMetric(mode = MemoryUsageMetric.Mode.Last),
            FrameTimingMetric(), // Catches scroll frame-drop regressions alongside memory
        ),
        iterations = 5,
        setupBlock = {
            pressHome()
            startActivityAndWait()
        },
    ) {
        val feed = device.findObject(By.scrollable(true))
        repeat(3) {
            feed?.fling(Direction.DOWN)
            device.waitForIdle()
        }
        // Background the app and wait for OS TRIM_MEMORY_UI_HIDDEN cache release
        pressHome()
        device.waitForIdle()
        Thread.sleep(5_000)
    }
}
```

<br />