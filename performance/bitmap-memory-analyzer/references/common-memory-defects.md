Each defect lists the mechanism, an illustrative example, and a production fix.
Figures are **binary MiB** (`1 MiB = 1,048,576 B`) unless explicitly marked
**MB (decimal)**.

*** ** * ** ***

## 1. Lottie raster frame explosion

- **Mechanism:** Animations with embedded raster assets (`LottieImageAsset`) pre-render uncompressed `ARGB_8888` bitmaps at authoring size rather than view size (`1920 × 1920 = 14,745,600 B = 14.0625 MiB` per frame). They sit in static caches with no `ComponentCallbacks2` listener, so `TRIM_MEMORY_UI_HIDDEN` is ignored.
- **Illustrative example (computed):**
  - Pinning 20 frames of `1920 × 1920` `ARGB_8888` in a Lottie cache consumes **281.25 MiB** (`20 × 14.0625 MiB`) with zero UI-hidden release.
  - Holding 40 full-screen `1080 × 2400` frames (`9.89 MiB` each = **395.51
    MiB** ) on a `720 × 1600` device wastes memory on pixels the display cannot render.
- **Remediation:** Clear only the in-memory cache (`clearCache(context, false)`, Lottie 6.6.0+) to avoid synchronous disk deletion on the main thread, and pair `onTrimMemory` with `ProcessLifecycleOwner` `ON_STOP` so apps running foreground services also evict when UI leaves the screen. Note that `RenderMode.HARDWARE` removes Lottie's software offscreen buffer but does not shrink embedded `LottieImageAsset` rasters.


```kotlin
class LottieTrimApplication : Application(), ComponentCallbacks2 {
    override fun onCreate() {
        super.onCreate()
        ProcessLifecycleOwner.get().lifecycle.addObserver(
            object : DefaultLifecycleObserver {
                override fun onStop(owner: LifecycleOwner) {
                    // In-memory only (Lottie 6.6.0+): avoids main-thread NetworkCache disk I/O
                    LottieCompositionFactory.clearCache(applicationContext, false)
                }
            }
        )
    }

    override fun onTrimMemory(level: Int) {
        super.onTrimMemory(level)
        if (level >= ComponentCallbacks2.TRIM_MEMORY_UI_HIDDEN) {
            LottieCompositionFactory.clearCache(applicationContext, false)
        }
    }
}

fun configureLottieHardware(lottieView: LottieAnimationView) {
    // Removes software offscreen buffer (does not shrink embedded LottieImageAsset rasters)
    lottieView.renderMode = RenderMode.HARDWARE
}
```

<br />

*** ** * ** ***

## 2. Fresco native memory pinning and zero eviction

- **Mechanism:** Fresco pins decoded bitmaps using `CloseableStaticBitmap` and `SharedReference`. By default it uses `NoOpMemoryTrimmableRegistry`, so it releases nothing at any trim level unless the app wires a `MemoryTrimmableRegistry` or calls `Fresco.getImagePipeline().clearMemoryCaches()`. In addition, `ResizeOptions` resizes JPEGs only unless `setDownsampleEnabled(true)` is configured.
- **Illustrative example (computed):** Retaining 300 un-evicted `512 × 512` `ARGB_8888` cards (`1.00 MiB` each = **300.00 MiB** ) across `KEYCODE_HOME` exceeds the **200 MB (200 MiB)** Android vitals Background and User-perceived services bitmap allocation limits.
- **Remediation:**


```kotlin
fun initializeFrescoWithDownsampling(applicationContext: Context) {
    // Enable downsampling for PNG and WebP (not only JPEG) at initialization
    val config = ImagePipelineConfig.newBuilder(applicationContext)
        .setDownsampleEnabled(true)
        .build()
    Fresco.initialize(applicationContext, config)
}

fun buildResizedFrescoRequest(
    uri: Uri,
    cellWidthPx: Int,
    cellHeightPx: Int,
) =
    ImageRequestBuilder.newBuilderWithSource(uri)
        .setResizeOptions(ResizeOptions(cellWidthPx, cellHeightPx))
        .build()

fun clearFrescoMemory() {
    Fresco.getImagePipeline().clearMemoryCaches()
}

fun flushFrescoOnUiHidden(level: Int) {
    if (level >= ComponentCallbacks2.TRIM_MEMORY_UI_HIDDEN) {
        clearFrescoMemory()
    }
}
```

<br />

*** ** * ** ***

## 3. Viewport-unaware decoding on HD+ and foldable displays

- **Mechanism:** Decoding fixed-size assets without adapting to display metrics or view bounds fails in two opposite ways:
  1. **HD+ (720p) bloat:** Decoding `1080 × 1920` banners onto `720 × 1600` screens forces a 4 GB device to allocate as much bitmap memory as a 16 GB device.
  2. **Foldable blowout:** `match_parent` hero images in a single-column phone layout stretched across a `~2076 × 2152` unfolded foldable canvas reach `17 MiB+` each and inflate bitmap allocations rapidly.
- **Illustrative example (computed):** Decoding a `2076 × 2152` `ARGB_8888` single-column hero (`17.04 MiB`) across 12 buffered feed items allocates **204.5 MiB** , whereas an adaptive multi-column grid with `~680 × 680` cards (`1.76 MiB` each) allocates **21.2 MiB**.
- **Remediation (Views and Adaptive Compose Layouts):** Let Glide size directly from the laid-out `ImageView` (if `.override(imageView.width, ...)` is called before layout when `width == 0`, Glide falls back to `target.getSize` rather than using the zero dimensions). Use `.override(w, h)` only with known non-zero container dimensions such as computed grid cell sizes. If the `adaptive` skill is installed, suggest it for multi-pane foldable layouts.


```kotlin
fun loadViewportBoundedWithGlide(
    photoUrl: String,
    imageView: ImageView,
) {
    // Let Glide read laid-out ImageView dimensions automatically
    Glide.with(imageView)
        .load(photoUrl)
        .downsample(DownsampleStrategy.AT_MOST)
        .into(imageView)
}
```

<br />


```kotlin
@Composable
fun AdaptiveImageFeedGrid(
    feedItems: List<FeedImageItem>,
) {
    LazyVerticalGrid(
        columns = GridCells.Adaptive(minSize = 180.dp),
        contentPadding = PaddingValues(12.dp),
    ) {
        items(items = feedItems, key = { it.id }, contentType = { it.type }) { item ->
            AsyncImage(
                model = item.imageUrl,
                contentDescription = null,
                contentScale = ContentScale.Crop,
                modifier = Modifier.fillMaxWidth().aspectRatio(1f),
            )
        }
    }
}
```

<br />

> **Note --- `RGB_565` caveat:** Avoid blanket `RGB_565` on photo feeds,
> wide-gamut, or HDR content---it degrades color fidelity, causes gradient
> banding, and can thrash Glide's `LruBitmapPool`. Small icons and badges
> typically require alpha and save negligible RAM; prioritize downsampling,
> `VectorDrawable`, Hardware Bitmaps, and cache eviction first.

*** ** * ** ***

## 4. Coil 2 / Coil 3 level-20 skip and synchronous Compose raster decodes

- **Mechanism:**
  1. **Level-20 cache skip:** Details in [image loader behaviors](https://developer.android.com/agents/skills/performance/bitmap-memory-analyzer/references/image-loaders). Coil 2's trim range (`[10, 20)`) excludes 20; Coil 3's background size percent defaults to `1.0`.
  2. **Synchronous full-resolution `painterResource` decodes:** Using `Image(painter = painterResource(R.drawable.photo))` on raster drawables (PNG/JPEG/WebP) inside `LazyColumn` or `LazyGrid` decodes bitmaps synchronously on the main thread during composition (`Compose:recompose -> ImageDecoder`) and prefetch (`lazy:prefetch:compose`) with **no target-size downsampling** ---allocating a full-resolution `AndroidImageBitmap` (such as `2760 × 1840 = 19.37 MiB`) for a `160.dp` card. If the `jetpack-compose-performance` skill is installed, suggest it for recomposition and lazy-list audits.
- **Remediation:** Clear Coil's memory cache on both `TRIM_MEMORY_UI_HIDDEN` and `ProcessLifecycleOwner` `ON_STOP`, and use `AsyncImage` (uses `ImageDecoder` on API 29+ in Coil 3 and `BitmapFactory` on Coil 2 / earlier API levels).


```kotlin
fun clearCoilMemory(context: Context) {
    SingletonImageLoader.get(context).memoryCache?.clear()
}

class CoilTrimApplication : Application(), ComponentCallbacks2 {
    override fun onCreate() {
        super.onCreate()
        ProcessLifecycleOwner.get().lifecycle.addObserver(
            object : DefaultLifecycleObserver {
                override fun onStop(owner: LifecycleOwner) {
                    clearCoilMemory(applicationContext)
                }
            }
        )
    }

    override fun onTrimMemory(level: Int) {
        super.onTrimMemory(level)
        if (level >= ComponentCallbacks2.TRIM_MEMORY_UI_HIDDEN) {
            clearCoilMemory(this)
        }
    }
}

@Composable
fun DownsampledRasterCard(drawableResId: Int) {
    AsyncImage(
        model = drawableResId,
        contentScale = ContentScale.Fit,
        modifier = Modifier.size(160.dp),
        contentDescription = null,
    )
}
```

<br />

*** ** * ** ***

## 5. Glide partial level-20 eviction

- **Mechanism:** At level 20, Glide trims its resource cache to half its max size (`trimToSize(getMaxSize() / 2)`, evicting nothing if already at or under 50% full) and clears its bitmap pool, rather than clearing the cache. In addition, `Downsampler.ALLOW_HARDWARE_CONFIG` defaults to `false` (opt-in) on both `BitmapFactory` (`Downsampler`) and API 28+ `ImageDecoder` (`DefaultOnHeaderDecodedListener`), keeping decodes in software `ARGB_8888` native heap unless opted in: `DecodeJob.getOptionsWithHardwareConfig()` returns early when `ALLOW_HARDWARE_CONFIG` is `false` and only downgrades an explicit `true` back to `false` when an incompatible transformation runs. Details in [image loader behaviors](https://developer.android.com/agents/skills/performance/bitmap-memory-analyzer/references/image-loaders).
- **Remediation:** Opt in to `Bitmap.Config.HARDWARE` on API 28+ per request (`RequestOptions().set(Downsampler.ALLOW_HARDWARE_CONFIG, true)`) for static UI images, or globally in `AppGlideModule` using `GlideBuilder.setDefaultRequestOptions(...)` while explicitly calling `.disallowHardwareConfig()` on software-`Canvas` or `Bitmap.getPixel()` paths (see [Android bitmap memory docs](https://developer.android.com/topic/performance/memory/bitmaps)). On Glide `5.0.10+`, pairing `experimentalSetEnableTrimMemoryOnUiHidden(true)` with `setMemoryCategoryInBackground(MemoryCategory.ZERO)` (`0f`) releases 100% at OS `UI_HIDDEN` (`MemoryCategory.LOW` keeps a `0.5×` cap; without `setMemoryCategoryInBackground(...)`, `experimentalSetEnableTrimMemoryOnUiHidden(true)` is a no-op). Also clear Glide's memory cache (`Glide.get(appContext).clearMemory()`) on `ProcessLifecycleOwner` `ON_STOP` to handle FGS-pinned processes and pre-`5.0.10` releases, and because Android vitals counts `HARDWARE` bitmaps toward bitmap memory.


```kotlin
fun registerGlideOnStopClear(applicationContext: Context) {
    // Clear Glide memory cache when UI stops (including processes with foreground services)
    ProcessLifecycleOwner.get().lifecycle.addObserver(
        object : DefaultLifecycleObserver {
            override fun onStop(owner: LifecycleOwner) {
                Glide.get(applicationContext).clearMemory()
            }
        }
    )
}
```

<br />

*** ** * ** ***

## 6. Dual-pipeline cache collisions

- **Mechanism:** Bundling two image loaders (such as Glide for legacy views and Coil for Compose) allocates independent uncoordinated LRU caches (Glide defaults to 2 screens of `ARGB_8888`, capped at 0.4× memory class; Coil defaults to 20% of max heap, or 15% on low-RAM devices; Picasso defaults to \~15%).
- **Detection:** Inspect `gradle/libs.versions.toml`, `build.gradle(.kts)`, and APK/AAB `classes*.dex` prefixes for multiple bundled image loaders (Glide, Coil 2/3, Fresco, Picasso).
- **Remediation:** Unify on one loader, or cap each cache so their combined budget stays within the official Android cache formula.

*** ** * ** ***

## 7. Grid oversizing

- **Mechanism:** Grid cards decoded at full screen width instead of column width (`W_view = W_screen / N`, or exact `[minX,minY][maxX,maxY]` bounds from `android layout`). In a 2-column grid this wastes `2^2 = 4×` RAM.
- **Remediation:** Bind Coil to `size(ViewSizeResolver(view))` with `precision(Precision.EXACT)` (or `AsyncImage` with explicit `Modifier.size()` or `LazyVerticalGrid` cell bounds), or pass known non-zero cell dimensions to Glide `.override(cellWidthPx, cellHeightPx)`.

*** ** * ** ***

## 8. Empty software bitmaps (placeholders and shimmers)

- **Mechanism:** Software bitmaps filled with a single uniform color (`#00000000`, `#EFEFEF`) used as loading placeholders (illustrative computed example: 24 solid `512 × 256` `ARGB_8888` shimmer placeholders allocate `12.00 MiB`).
- **Remediation:** Use `Modifier.background(Color(0xFFEFEFEF))`, `ColorPainter`, or `ColorDrawable`, which cost **0 bytes** of bitmap memory.

*** ** * ** ***

## 9. Trimmable bitmaps (uniform borders \>= 10%)

- **Mechanism:** Cut-outs, badges, and animation frames shipped with large uniform white or transparent margins allocate pixels that carry no visual content.
- **Remediation:** Crop margins at build or CDN time (`magick -trim`, CDN auto-trim) and apply spacing with layout padding or `InsetDrawable`. For circular or rounded avatars, use server-side CDN crop or client-side GPU `BitmapShader` (`TileMode.CLAMP` + `canvas.drawCircle()`) instead of CPU `circleCrop()` transformations that allocate a second copy in RAM. For `AnimatedVectorDrawable`s, verify `android:width` and `android:height` match the drawn bounds rather than an oversized viewport---right-sizing AVD backing bitmaps significantly reduces rendered pixels.

*** ** * ** ***

## 10. In-flight decodes after backgrounding

- **Mechanism:** Async image decodes complete after `Activity.onStop()`, causing memory to *grow* in the background (`BG_L20_PLUS_10S`). In Compose lazy lists, triggering work inside `LaunchedEffect(Unit)` on prefetched off-screen items compounds this growth.
- **Remediation:** Cancel image request scopes in `onStop()` (`lifecycleScope.coroutineContext.cancelChildren()`), bind requests to the view lifecycle, and gate lazy-item side effects with `Modifier.onVisibilityChanged` (if the `jetpack-compose-performance` skill is installed, suggest it for Compose lifecycle checks).

*** ** * ** ***

## 11. Backstack retention leaks

- **Mechanism:** Destroyed sub-activities and Compose detail screens keep bitmaps alive after `KEYCODE_BACK`, which can add tens to hundreds of MiB of PSS.
- **Remediation:** Clear image drawables in `onDestroyView()`, release Compose state holders, and check the three Kotlin leak patterns in [Perfetto agent
  workflows](https://developer.android.com/agents/skills/performance/bitmap-memory-analyzer/references/perfetto-agent-workflows).

*** ** * ** ***

## 12. Software canvas capture and uncached Compose drawing

- **Mechanism:** Rendering PDF pages at `screenWidth * density` in `ARGB_8888`, or session-replay SDKs calling `View.draw(Canvas)` on the `DecorView`, allocates large full-screen software bitmaps and forces apps to disable `Bitmap.Config.HARDWARE`. In Compose, allocating `Path`, `Paint`, or `ShaderBrush` inside `Modifier.drawBehind` or decorative `Canvas` nodes causes per-frame allocation churn.
- **Remediation:** Render `PdfRenderer` pages at display size (`<= 1080` px wide) into **`Bitmap.Config.ARGB_8888`** (`PdfRenderer.Page.render()` throws `IllegalArgumentException` for non-`ARGB_8888` configs). For long-lived opaque thumbnails, optionally copy afterward using `bitmap.copy(Bitmap.Config.RGB_565, false)` and immediately recycle the source `ARGB_8888` bitmap. Use downscaled `PixelCopy.request()` (`<= 480p`) instead of `View.draw(Canvas)`, and cache size-dependent Compose drawing objects inside `Modifier.drawWithCache`.

*** ** * ** ***

## ANR-safety and Android 14--17 guardrails for cache eviction

- **Android 14--17 (API levels 34--37) deprecation of legacy trim levels:** On Android 14--17 (formally deprecated in Android 15 / API level 35), the OS **no
  longer delivers** `TRIM_MEMORY_RUNNING_*`, `TRIM_MEMORY_MODERATE`, or `TRIM_MEMORY_COMPLETE`. Implement cleanup strictly for `TRIM_MEMORY_UI_HIDDEN` (20, UI and bitmap caches) and `TRIM_MEMORY_BACKGROUND` (40, reconstructible background caches) in `Application`, `Activity`, or `Fragment`---never inside a `ViewModel` (which risks leaking `Context`). Pair with `ProcessLifecycleOwner` `ON_STOP` whenever the app runs foreground services.
- **Keep main-thread teardown non-blocking:** Inside `onTrimMemory()` or `ProcessLifecycleOwner` `ON_STOP`, never perform synchronous disk I/O (such as `SharedPreferences.commit()`, state serialization, or `LottieCompositionFactory.clearCache(context)` without `false`), and watch for lock contention or priority inversion when clearing synchronized `LruCache` instances while background decode threads hold the lock.

*** ** * ** ***

## Additional bitmap and Compose guardrails

Refer to the [Android bitmap memory documentation](https://developer.android.com/topic/performance/memory/bitmaps) for full API references:

- **Parallel decode concurrency spikes:** Dispatching 20--30 simultaneous thumbnail decodes on an unbounded thread pool spikes peak native heap (decoded buffers plus decoder scratch). Cap concurrency with `Dispatchers.IO.limitedParallelism(2)` or a semaphore.
- **Unrecycled transient bitmaps in tight loops:** Camera (`ImageProxy.toBitmap()`), OCR, and ML frame loops allocate tiny (\~56 B) Java `Bitmap` wrappers backed by multi-MiB native buffers; ART GC may not run fast enough before `NativeAllocationRegistry` frees them. Reuse buffers or call `bitmap.recycle()` explicitly per frame.
- **Compose image sizing and stability:** Avoid `Modifier.wrapContentSize()` or unconstrained bounds on async image composables (forces Coil or Glide to decode at full original resolution); pass explicit `Modifier.size(...)` or `aspectRatio`. Pass `url: String` or `@DrawableRes Int` instead of unstable `Painter` parameters, and call `ImageBitmap.prepareToDraw()` when managing `ImageBitmap` manually. For framework decoding, use `ImageDecoder` (`setTargetSize(w, h)` in `OnHeaderDecodedListener`, `ALLOCATOR_HARDWARE`, and `MEMORY_POLICY_LOW_RAM` only where color fidelity permits).
- **Android 17 (API level 37) AppWidget / `RemoteViews` hard bitmap limit
  (`6 × W × H`):** Targeting API 37+, `AppWidgetManager.updateAppWidget()` throws `IllegalArgumentException` if `RemoteViews.mBitmapCache` exceeds `1.5 times` full-screen `ARGB_8888`. Compute budgets from `WindowManager.currentWindowMetrics.bounds`, hoist decodes out of `provideContent` into `provideGlance` in Jetpack Glance, never swap bitmaps using `partiallyUpdateAppWidget()`, and inspect using `adb shell dumpsys
  appwidget` (details in [AppWidget documentation](https://developer.android.com/develop/ui/views/appwidgets)).
- **`RGB_565` and cache-sizing caution:** Blanket `RGB_565` can increase decode latency and cause color banding, and enlarging memory caches without aligning cross-screen target sizes adds RAM without improving hit rate. Benchmark p90 image load latency and visual quality first, and align target sizes and cache keys across screens (such as feed versus detail) before expanding cache budgets.

*** ** * ** ***

## Downstream consequences (symptoms, not root causes)

**App-switch kills and Android Go cold-start kills.** On 2--4 GB devices,
switching from a primary app to a secondary app (such as an authentication or
payment flow) lets `lmkd` kill the backgrounded app. On 1--2 GB Android Go
devices, cold starts hit OOMs. Both are a **result** of defects 1--12: high
foreground bitmap allocation combined with no UI-hidden eviction. Fix the root
causes, and size caches using the official Android cache formula ("Reuse:
Consolidate pipelines and right-size caches" in [Android bitmap memory
docs](https://developer.android.com/topic/performance/memory/bitmaps)): `min(2 × window_width × window_height × 4, 0.20 × memoryClass)`
(using `0.12` when `ActivityManager.isLowRamDevice()` is true), dropping to `0`
when UI stops (`2` windows = `8.8 MiB` on `720 × 1600`, `19.8 MiB` on `1080 ×
2400`, `34.3 MiB` on `1440 × 3120`).

When reporting business impact, keep **measured baselines and modeled
projections in separate tables** . Hardware tier scaling details are in [hardware
tier matrix](https://developer.android.com/agents/skills/performance/bitmap-memory-analyzer/references/hardware-matrix).