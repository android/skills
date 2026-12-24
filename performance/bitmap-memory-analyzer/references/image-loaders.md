Source-verified behavior of common image loaders and bitmap-heavy SDKs across
versions, including `TRIM_MEMORY_UI_HIDDEN` (level 20) defaults and
version-gated memory improvements. Check this reference before claiming what a
loader does or recommending a config flag that requires a later version. Loose
paraphrases ("Glide does nothing on UI_HIDDEN") are inaccurate.

Detect bundled loaders, exact versions (from `gradle/libs.versions.toml`,
`build.gradle(.kts)`, `META-INF/*.version`, and `*.properties`), R8-resilient
DEX descriptor prefixes in `classes*.dex`, and `targetSdk` in
`AndroidManifest.xml` (deobfuscating with Gradle's `mapping.txt` when
obfuscated).

## Version and memory-improvement matrix

| Loader / SDK | DEX descriptor prefix | Version milestone | Memory / trim improvement | Default at level 20 (`UI_HIDDEN`) | Upgrade versus config guidance |
|---|---|---|---|---|---|
| **Glide** | `Lcom/bumptech/glide/` | **\< 5.0.10** (`4.x`, `5.0.0-5.0.9`) | `5.0.6+` adds `setMemoryCategoryInBackground` (applies higher than level 20 only); lacks `experimentalSetEnableTrimMemoryOnUiHidden` (`5.0.10+`) | **Partial**: trims resource cache to half max size and clears bitmap pool | **Upgrade to 5.0.10+** (or wire `ProcessLifecycleOwner` `ON_STOP` / `ComponentCallbacks2` L20 `clearMemory()` to release more than 50%) |
| **Glide** | `Lcom/bumptech/glide/` | **5.0.10+** | Adds `experimentalSetEnableTrimMemoryOnUiHidden(true)` and `MemoryCategory.ZERO` (`0f`) for `setMemoryCategoryInBackground(...)` (alongside `MemoryCategory.LOW` `0.5×` cap) | **Partial** unless opted in (`false` by default) | **Opt in** to `experimentalSetEnableTrimMemoryOnUiHidden(true)` + `setMemoryCategoryInBackground(MemoryCategory.ZERO)` (`0f`) to zero cache and pool `maxSize` (`0`) at `UI_HIDDEN` and restore `NORMAL` (`1.0×`) on resume (`MemoryCategory.LOW` is an optional `0.5×` cap); call `Glide.get(appContext).clearMemory()` on `ProcessLifecycleOwner` `ON_STOP` for FGS-pinned processes; opt in to `Downsampler.ALLOW_HARDWARE_CONFIG` (`false` by default) on API 28+ |
| **Coil 2** | `Lcoil/` | **2.x** | `StrongMemoryCache` exclusive `until TRIM_MEMORY_UI_HIDDEN` (`[10, 20)`) range bug skips L20 | **Skipped** | **Upgrade to Coil 3.5.0+ and set `memoryCacheMaxSizePercentWhileInBackground(0.0)`** (or add manual `ComponentCallbacks2` L20 clear) |
| **Coil 3** | `Lcoil3/` | **3.0.0--3.2.x** | Migrated to `coil3`, but lacks `memoryCacheMaxSizePercentWhileInBackground` | **Halves cache** on 3.2.0 (`level >= TRIM_MEMORY_RUNNING_LOW` includes 20; 3.3.0 changed level 20 to an early-return no-op unless configured) | **Upgrade to Coil 3.5.0+ and opt in** : set `memoryCacheMaxSizePercentWhileInBackground(0.0)` (or `<= 0.25`) --- upgrading to 3.3.0+ without opting in regresses level-20 eviction to a no-op |
| **Coil 3** | `Lcoil3/` | **3.3.0+** (exp.) / **3.5.0+** (stable) | Adds `ImageLoader.Builder.memoryCacheMaxSizePercentWhileInBackground(...)` | **No-op by default** (defaults to `1.0` / 100%) | **Opt in** : set `memoryCacheMaxSizePercentWhileInBackground(0.0)` (or `<= 0.25`) |
| **Fresco** | `Lcom/facebook/imagepipeline/`, `Lcom/facebook/fresco/` | **2.x** versus **3.x** (Vito `com.facebook.fresco.vito`) | Fresco 3.x / Vito modernizes pipeline and Kotlin support; supports `BitmapMemoryCacheTrimStrategy` and `MemoryTrimmableRegistry` | **None by default** (`NoOpMemoryTrimmableRegistry` unless wired by the app) | **Configure** `MemoryTrimmableRegistry` + `BitmapMemoryCacheTrimStrategy` to trim on `UI_HIDDEN`; evaluate Fresco 3.x Vito or unifying on Coil/Glide |
| **Lottie** | `Lcom/airbnb/lottie/` | **\< 6.1.0** versus **6.1.0+** | **6.1.0+** adds `AsyncUpdates` (off-main-thread update phase) and rendering improvements | **None** (implements no `ComponentCallbacks2`) | **Upgrade to 6.1.0+** , clear in-memory cache (`clearCache(context, false)`, 6.6.0+) on `UI_HIDDEN` / `ON_STOP`, and replace embedded base64 rasters |
| **Picasso** | `Lcom/squareup/picasso/` | **2.7.x / 2.8** | Maintenance mode; lacks hardware-bitmap and background trim controls | Varies by version | **Migrate** to Coil 3.5.0+ or Glide 5.0.10+ (or cap `LruCache` and clear on `UI_HIDDEN`) |
| **Compose** | `Landroidx/compose/ui/graphics/AndroidImageBitmap` | `androidx.compose.ui` (`META-INF`) | Holds `ImageBitmap` in composition state; eviction depends on backing loader | Depends on backing loader | Keep `androidx.compose.ui` current and configure backing loader (Coil 3.5+ / Glide 5.0.10+) |
| **Android OS version** | `ro.build.version.sdk` (device runtime) | **API 34+ (Android 14+)** | AMS caps production background `onTrimMemory` at `TRIM_MEMORY_BACKGROUND (40)` for all apps running on Android 14+, regardless of `targetSdk` (`USE_MODERN_TRIM`; constants deprecated in API 35)---`L60`/`L80` never fire in production | Must evict at **L20** (`UI_HIDDEN`) | Move any `L60`/`L80`-only cache eviction logic to `TRIM_MEMORY_UI_HIDDEN (20)` |

## Glide

- **Glide is not inert at level 20.** At `>= UI_HIDDEN` on Android M+, `LruResourceCache` calls `trimToSize(getMaxSize() / 2)` and `LruBitmapPool` calls `clearMemory()`. If the cache is already at or under 50% of its max size, `trimToSize(getMaxSize() / 2)` evicts nothing.
- **`Downsampler.ALLOW_HARDWARE_CONFIG` defaults to `false` (opt-in).** Both `BitmapFactory` (`Downsampler`) and API 28+ `ImageDecoder` (`DefaultOnHeaderDecodedListener`) keep hardware bitmaps off by default. `DecodeJob.getOptionsWithHardwareConfig()` returns early when `ALLOW_HARDWARE_CONFIG` is `false` (the default) and only downgrades an explicit `true` back to `false` when an incompatible transformation runs. Opt in per request: `RequestOptions().set(Downsampler.ALLOW_HARDWARE_CONFIG, true)` for static UI images, or globally in `AppGlideModule` using `GlideBuilder.setDefaultRequestOptions(...)` while explicitly calling `.disallowHardwareConfig()` on software-`Canvas` or `Bitmap.getPixel()` paths (`clearMemory()` on `ON_STOP` is still needed because Android vitals counts `HARDWARE` bitmaps toward bitmap memory).
- `GlideBuilder.setMemoryCategoryInBackground(MemoryCategory)` (Glide **5.0.6+** , applies higher than level 20 only) and `GlideBuilder.experimentalSetEnableTrimMemoryOnUiHidden(boolean)` (Glide **5.0.10+** ) are opt-in and default to disabled. Glide **5.0.10+** provides `MemoryCategory.ZERO` (`0f`), so pairing `experimentalSetEnableTrimMemoryOnUiHidden(true)` with `setMemoryCategoryInBackground(MemoryCategory.ZERO)` sets memory cache and bitmap pool `maxSize` to `0` on `TRIM_MEMORY_UI_HIDDEN` (and restores `NORMAL` / `1.0×` on `onActivityResumed`), while `MemoryCategory.LOW` (`0.5×`) is an optional cap that keeps half the cache warm.
- Processes pinned by a foreground service on Glide **5.0.10** (and apps on older Glide releases) still miss OS `TRIM_MEMORY_UI_HIDDEN`, so call `Glide.get(appContext).clearMemory()` in a `ProcessLifecycleOwner` `ON_STOP` observer to evict background caches reliably.

## Coil 2 and Coil 3

- **Coil 2 (`Lcoil/`):** `StrongMemoryCache.kt` trims for `level in TRIM_MEMORY_RUNNING_LOW until TRIM_MEMORY_UI_HIDDEN`. Because `until` is exclusive (`[10, 20)`), **level 20 is skipped** . Coil 2 uses `BitmapFactory` on earlier API levels.
- **Coil 3 (`Lcoil3/`):** On **Coil 3.2.0** , `SystemCallbacks.onTrimMemory` clears at `level >= TRIM_MEMORY_BACKGROUND` and halves the cache at `level >= TRIM_MEMORY_RUNNING_LOW` (which includes level 20). Starting in **Coil 3.3.0** (experimental; stabilized in **3.5.0** ), `memoryCacheMaxSizePercentWhileInBackground` was introduced and `coil3/util/SystemCallbacks.kt` reacts at `level >= TRIM_MEMORY_UI_HIDDEN` by calling `activityCallbacks.register()`, which returns early because `backgroundMaxSizePercent` defaults to `1.0` (no-op at level 20). Apps upgrading to **3.3.0+ / 3.5.0+** must explicitly set a lower percentage (such as `0.0`) or level-20 eviction regresses to a no-op. `AsyncImage` uses `ImageDecoder` on Android 10 (API level 29)+ with default options.

## Bitmap-heavy third-party and platform SDKs

Also check `META-INF/*.version`, `*.properties`, Gradle files, and DEX
signatures for common bitmap-allocating SDKs (Google Mobile Ads, AppLovin, Meta
Audience Network, Unity Ads, Google Maps, Mapbox, Media3/ExoPlayer, AndroidX
WebKit) so SDK-owned bitmaps in heap dumps are attributed accurately rather than
blamed on app UI code.

## Fresco

Fresco uses `NoOpMemoryTrimmableRegistry` by default, so it releases nothing at
any trim level unless the app registers a `MemoryTrimmableRegistry` or calls
`Fresco.getImagePipeline().clearMemoryCaches()` in `onTrimMemory()` / `ON_STOP`.
Fresco pins decoded pixels using `CloseableStaticBitmap` and `SharedReference`,
and `ResizeOptions` resizes JPEGs only unless
`ImagePipelineConfig.Builder.setDownsampleEnabled(true)` is configured.

## Dual pipelines and cache sizing

Each loader allocates its own independent LRU cache: **Glide** defaults to 2
screens of `ARGB_8888` capped at 0.4× memory class (\~20 MiB on `1080 × 2400`),
**Coil** defaults to 20% of max heap (15% on low-RAM devices), and **Picasso**
defaults to \~15% of max heap. Bundling two loaders (for example Glide for legacy
views and Coil for Compose) allocates uncoordinated duplicate caches. Unify on
one loader, or size the combined cache using the official Android cache formula
("Reuse: Consolidate pipelines and right-size caches" in [Android bitmap memory
docs](https://developer.android.com/topic/performance/memory/bitmaps)): `min(2 × window_width × window_height × 4, 0.20 × memoryClass)`
(using `0.12` when `isLowRamDevice()` is true), dropping to `0` when UI stops
(`2` windows = `8.8 MiB` on `720 × 1600`, `19.8 MiB` on `1080 × 2400`, `34.3
MiB` on `1440 × 3120`). Kotlin fixes are in [12 root-cause memory defects](https://developer.android.com/agents/skills/performance/bitmap-memory-analyzer/references/common-memory-defects).