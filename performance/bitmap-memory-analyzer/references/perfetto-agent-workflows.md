This reference connects `android-profiler` and open-source Perfetto heap-dump
workflows ([Hunting Android memory leaks](https://perfetto.dev/blog/hunting-android-memory-leaks)) to the [12 root-cause memory
defects](https://developer.android.com/agents/skills/performance/bitmap-memory-analyzer/references/common-memory-defects), and covers bitmap-specific Kotlin leak patterns, Android 16+ live
probes, and `ProfilingManager` production capture.

*** ** * ** ***

## 1. Two-tier heap capture strategy

Choose the capture mode matching the build prerequisites and audit goal:

| Capture mode | Tool / command | What it captures | Best for (bitmap defects) |
|---|---|---|---|
| **Route A: Unified timeline + dominator graph (suggest `android-profiler` or `perfetto` if installed)** | If installed, suggest the `android-profiler` or `perfetto` skill: capture `android.java_hprof` retention graphs with `android-profiler`'s `java_heap_dump.pftxt` (Android 11+, `native_size` Android 13+; works on `user` builds if debuggable or `profileable`), and pair it with Perfetto's [`android_memory` config](https://perfetto.dev/docs/data-sources/memory-counters) for GPU memory (`android.gpu.memory`) and `dmabuf` counters needed to observe `Bitmap.Config.HARDWARE` (or combine both data sources in one config). Run dominator-tree queries, warm `trace_processor` sessions, and multi-dump clustering through those skills or [`ui.perfetto.dev`](https://ui.perfetto.dev). | ART object retention graph + `NativeAllocationRegistry` (`[native]` `Bitmap` byte sizes) from `android.java_hprof`, plus GPU/DMA-BUF counters, `anon_rss`, `swap`, and `oom_score_adj` from `android_memory`. Zero pixel payloads (fast and privacy-safe). | `HARDWARE` bitmap GPU/DMA-BUF accounting, oversizing (defects 3, 7), loader retention (defects 1, 2, 4, 5, 6), lifecycle and backstack leaks (defects 10, 11). |
| **Route B: Lossless pixel-inclusive dump (`am dumpheap -g -b png`)** | `adb shell am dumpheap -g -b png <package_name> /data/local/tmp/heap.hprof` *(Android 15+ / API 35+; requires debuggable app or `userdebug`/`eng` build; required for Step 5's pixel-level 4-vector audit; delete `/data/local/tmp/heap.hprof` after pulling)* | Full ART object graph **plus** lossless PNG-compressed pixel buffers for every `android.graphics.Bitmap` (`Bitmap.dumpData`). | True SHA-256 duplicates, empty bitmaps, and trimmable borders (taxonomy vectors 1, 2, and 4). |

> **Note --- SELinux and multi-path shared bitmaps (`idom_id IS NULL`):** When
> running `adb shell perfetto` manually instead of using helper scripts, pipe
> the config over stdin (`perfetto --txt -c - -o
> /data/misc/perfetto-traces/heap.pftrace`) because SELinux prevents `perfetto`
> from reading `/data/local/tmp/`. In Perfetto's `heap_graph_dominator_tree`, if
> a `Bitmap` is reachable from two different GC roots, its immediate dominator
> is the super-root (`idom_id IS NULL`). Check both 1-hop inbound references (to
> name holders---never to sum bytes) and multi-hop dominator chains.

*** ** * ** ***

## 2. Three Kotlin leak patterns behind Defects 10 and 11

When heap attribution reveals bitmaps dominated by `Activity`, `Fragment`,
`ViewRootImpl`, `ActivityResultRegistry`, or `RecyclerView$RecycledViewPool`,
check the Kotlin codebase for these three bug patterns:

### Pattern A: Canceled coroutine teardowns

- **Bug:** `onDestroyView()` or `onStop()` launches a coroutine on `uiScope` or `viewLifecycleOwner.lifecycleScope` to unbind an image or camera controller or flush a bitmap cache, and immediately cancels the scope. With default dispatch, a coroutine whose `Job` is canceled before it starts never runs---even if its body uses `withContext(NonCancellable)`.
- **Fix (verify with `kotlinx-coroutines-test`):** Run synchronous cleanup (such as `clearMemory()` or `unbind()`) *before* calling `cancel()`, or use `withContext(NonCancellable)` only for suspending cleanup inside a coroutine that is already running (or launched undispatched on `Dispatchers.Main.immediate`):


```kotlin
class PreviewTeardownHelper(
    private val uiScope: CoroutineScope,
    private val controller: BitmapPreviewController,
) {
    fun onClose() {
        // Run synchronous teardown before canceling the scope so cleanup
        // never depends on a newly launched coroutine starting first.
        controller.unbindAndClear()
        uiScope.cancel()
    }

    suspend fun runWithSafeCleanup(work: suspend () -> Unit) {
        try {
            work()
        } finally {
            // Use NonCancellable only inside an already-running coroutine
            // for suspending cleanup that must complete on cancellation.
            withContext(NonCancellable) {
                controller.flushPendingResources()
            }
        }
    }
}
```

<br />

### Pattern B: Unscoped `ActivityResultRegistry.register()` calls

- **Bug:** Calling `fragment.requireActivity().activityResultRegistry.register` with `("key", contract, ::onResult)` without passing `fragment` as the `LifecycleOwner` pins the method-reference lambda (`this$0`), the destroyed `Fragment`, and its decoded `Bitmap` thumbnails inside `MainActivity.mActivityResultRegistry.mKeyToCallback` for the lifetime of the `Activity`.
- **Fix:** Use `fragment.registerForActivityResult(contract, ::onResult)` or pass `fragment` as the second parameter to `register(key, fragment, contract, callback)` **before** the owner reaches `STARTED` (calling the lifecycle-aware overload after `STARTED` throws `IllegalStateException`). If you must register dynamically after `STARTED`, use the 3-argument `register(key, contract, callback)` overload and explicitly call `launcher.unregister()` in `onDestroyView()` / `onDestroy()`.

### Pattern C: Window-root `decorView` / `ViewTreeObserver` listener leaks

- **Bug:** Attaching `ViewCompat.setOnApplyWindowInsetsListener(activity.window.decorView)` or `ViewTreeObserver.OnPreDrawListener` from a short-lived child `RecyclerView` or `Fragment` captures `this` inside the long-lived window `decorView`.
- **Fix:** Attach the insets listener directly to the target child `View` (`ViewCompat.setOnApplyWindowInsetsListener(this)`) or remove window observers inside `view.doOnDetach { ... }`.

*** ** * ** ***

## 3. Fast pre-HPROF and cross-process bitmap probes (Android 16+)

Before pulling a multi-hundred-MB full HPROF---or when an app's own Java heap
looks small despite high system-wide bitmap pressure---use these lightweight
probes:

1. **Live bitmap inventory without a full heap dump (`am dumpbitmaps`):** Available on Android 16 builds that support `adb shell am dumpbitmaps -h` and Android 17+ (on Android 17+, `ActivityManagerService.dumpBitmapsProto` requires a debuggable app or debuggable build and skips non-debuggable processes). Run `adb [-s <device_id>] shell am dumpbitmaps -p <package_name>
   -d png` (options: `-p <process>`, `-d <png|jpg|webp>`, `--csv`). Because `am
   dumpbitmaps` always writes `/data/local/tmp/dumpbitmaps-<time>.proto` (and `.csv`/`.zip`), delete the files created by your run afterward.
2. **Cross-process Binder, Notification, and Media `ashmem` bitmap tracing:** Media and notification apps can push oversized or repeated bitmaps over Binder into `system_server` or `SystemUI` (which never appear in the app's own Java heap). On **Android 17+** `userdebug` devices (on Android 16, long names are gated by an aconfig flag rather than the system property; ask user consent before toggling `setprop` and revert afterward):
   - Enable and restart: `adb [-s <device_id>] shell setprop
     debug.hwui.bitmap_ashmem_long_name true` then `adb [-s <device_id>] shell
     am force-stop <package_name>` and relaunch the app.
   - Inspect: `adb [-s <device_id>] shell dumpsys meminfo <package_name>` (`Shared Bitmaps` where supported) and `adb [-s <device_id>] shell lsof |
     grep ashmem/bitmap | grep <package_name>` (`lsof` requires rooted or `userdebug` builds).
   - Mandatory revert: `adb [-s <device_id>] shell setprop
     debug.hwui.bitmap_ashmem_long_name false`.
   - Each descriptor name encodes `bitmap/<tag>_<n>_<W>x<H>_size-<bytes>_id-<mId>_<process>`.
3. **Hardware Bitmap (`DMA-BUF`) attribution and Perfetto `gfx` counters:** `Bitmap.Config.HARDWARE` (`DMA-BUF`) allocations live **outside** the app's Java and Native Heap and Android 17 QPR2 `<memory-budget>`, **but are
   counted** in Android vitals Bitmap Memory ("How platform limits and Android vitals count bitmaps" in [Android bitmap memory docs](https://developer.android.com/topic/performance/memory/bitmaps)). On rooted or `userdebug` devices, inspect per-process `DMA-BUF` usage with `adb [-s
   <device_id>] shell dmabuf_dump <pid>`, or system-wide per-buffer, exporter, and device totals with `adb [-s <device_id>] shell dmabuf_dump -b` (`-b` takes no PID). For timeline correlation, suggest the `android-profiler` or `perfetto` skill if installed (or run `adb shell perfetto` directly) with the `gfx` atrace category and `-a <package_name>` to expose live `Bitmap Count` and `Bitmap Memory` counters alongside cross-process Binder parcel and unparcel flows.

*** ** * ** ***

## 4. Production heap capture with `ProfilingManager` (Android 15--17)

When bitmap OOMs or background memory spikes cannot be reproduced locally, use
in-app `ProfilingManager` (Android 15+ app-driven using
`PROFILING_TYPE_JAVA_HEAP_DUMP` / AndroidX `JavaHeapDumpRequestBuilder`, Android
16+ trigger-based; details in [ProfilingManager capture guide](https://developer.android.com/topic/performance/tracing/profiling-manager/how-to-capture)) to collect
Perfetto heap dumps in production:

- **Android 17 (API level 37) memory triggers:** Register `TRIGGER_TYPE_OOM` (auto-captures a Java heap dump on unhandled `OutOfMemoryError` and delivers it on next launch using `registerForAllProfilingResults()`; custom `Thread.UncaughtExceptionHandler` implementations **must** delegate to the default handler without exiting early) and `TRIGGER_TYPE_ANOMALY` (fires on excessive memory usage before `MemoryLimiter` kills the process).
- **Local capture and R8 deobfuscation:** For local captures and R8/ProGuard deobfuscation of `.perfetto-java-heap-dump` files (`trace_processor bundle
  --proguard-map mapping.txt ...`), suggest the `android-profiler` or `perfetto` skill if installed (or run `trace_processor` directly).