Bitmaps are often the largest memory-consuming objects in an app. Decoding and
scaling operations are frequently on the critical path for frame rendering.
Optimizing bitmap memory usage provides significant improvements in UI
responsiveness, battery life, and overall stability by reducing jank, ANRs, and
OOM-related process kills.

> [!NOTE]
> **Note:** For information on how to diagnose and resolve this issue, see [Bitmap memory usage](https://developer.android.com/topic/performance/issues/bitmap-memory-usage).

## Identify high bitmap memory usage

Android vitals measures your app's bitmap memory footprint on devices running
Android 16 (API level 36) and higher. By default, the Android vitals metric
details page displays a 28-day rolling summary and also offers a 7-day rolling
view. It pairs that summary with daily percentile timelines broken down by
process state, device RAM bucket, Android version, and artifact.

While the metric details summary reflects the selected 28-day or 7-day rolling
view, Play Console generates bad behavior findings from daily 90th-percentile
(P90) values over a rolling 7-day period. Google Play evaluates each process
state with a [bad behavior threshold](https://developer.android.com/google/play/vitals#core-vitals) independently. For full
evaluation details, see [Memory usage optimization](https://support.google.com/googleplay/android-developer/answer/18852573#Memory)
in Google Play Product Requirements.

Unlike anonymous RSS + swap, the daily P90 bad behavior thresholds for bitmap
memory usage apply identically to apps and games across all device RAM tiers:

- **Foreground**: No bad behavior threshold (diagnostic signal).
- **User-perceived services**: 200 MB (90th percentile).
- **Background**: 200 MB (90th percentile).
- **Cached**: 400 MB (90th percentile).

Android vitals shares your app's bitmap memory usage broken down by the
following [process states](https://developer.android.com/guide/components/activities/process-lifecycle):

- **Foreground**: The app's process is visible. It's expected for the P99 to be significantly higher in foreground versus in other process states, but developers should investigate if the P99/P50 ratio is significant (e.g. higher than 3.5x), as this often points to a bitmap memory leak. You can identify this by looking for a divergence between typical usage (P50) and outlier usage (P99); while general asset bloat inflates memory uniformly across all percentiles, memory leaks compound over time, heavily skewing the tail-end data (P99). Ensure that foreground bitmap allocations don't persist unnecessarily after the app transitions to other states.
- **User-perceived services** : The app's process is running in a [perceptible](https://developer.android.com/reference/android/app/ActivityManager.RunningAppProcessInfo#IMPORTANCE_PERCEPTIBLE) state. This includes [foreground services](https://developer.android.com/develop/background-work/services/fgs), expedited jobs, and [user-initiated data](https://developer.android.com/develop/background-work/background-tasks/uidt) transfer jobs. Apps must not retain heavy foreground bitmap allocations when transitioning to these states. Because these services are designed for long-running tasks, holding onto large assets degrades the overall user experience and forces the Low Memory Killer Daemon (LMKD) to reclaim memory by terminating lower-priority processes.
- **Background** : The app is running a background service or other non-perceptible background work (a recently backgrounded app with no active service transitions into **Cached**). Because this process state is less important than foreground or perceptible processes, apps should explicitly release large bitmap assets here to reduce memory pressure.
- **Cached**: The app is in a cached state. This state is highly sensitive to system memory pressure such as LMKs. Apps must proactively reduce bitmap memory usage in this state to avoid eviction by the OS.

### Contributors to high bitmap memory usage

> [!NOTE]
> **Note:** Bitmap memory usage is sampled after garbage collection and doesn't always correlate with [anonymous RSS + swap memory usage](https://developer.android.com/google/play/vitals/memory-usage). Bitmap memory usage counts native-heap software bitmaps allocated with `malloc`, [shared-memory software bitmaps](https://developer.android.com/topic/performance/memory/guide/bitmaps#shared-bitmaps) (`ashmem` or `memfd`), and [hardware
> bitmaps](https://developer.android.com/topic/performance/memory/guide/bitmaps#hardware-bitmaps) (`Bitmap.Config.HARDWARE`) backed by graphics buffers. Among these bitmap types, anonymous RSS + swap includes only native-heap bitmaps allocated with `malloc`.