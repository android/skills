Live `android.graphics.Bitmap` instances in an ART heap dump are classified
across four inefficiency vectors.
> **Important --- Units:** Figures from `dumpsys meminfo` (KiB / 1,024) and
> `heap_graph_object.native_size` (bytes / 1,048,576) are **binary MiB** (`1 MB
> = 1,024 KiB = 1 MiB`). Android vitals reports **bitmap allocations** (not
> `dumpsys` Graphics) in binary MB, with thresholds of **200 MB (200 MiB)** for
> User-perceived services, **200 MB (200 MiB)** for Background, and **400 MB
> (400 MiB)** for Cached (there is no threshold for Foreground; see [Android
> vitals bitmap memory usage](https://developer.android.com/google/play/vitals/bitmap-memory-usage) for details). Label raw pixel arithmetic
> (`W × H × bpp / 10^6`) explicitly as **MB (decimal)**.
> **Important --- Tooling split:** Perfetto `android.java_hprof` proto traces have
> no primitive fields (`mWidth`/`mHeight`) and no pixels (`native_size / 4`
> estimates pixel area only, requires Android 13+, and is near zero for
> `ashmem`/`hardware` bitmaps). For exact `width`, `height`, `density`, and
> `bitmap_storage_type` (`heap`/`ashmem`/`hardware`) from ART `.hprof` files,
> suggest the `perfetto` skill (`android.memory.heap_graph.bitmap`) if
> installed, or parse the pulled `.hprof` file directly.
>
> Vectors 1, 2, and 4 are best-effort and require an Android 15+ pixel dump:
> `adb shell am dumpheap -g -b png <package_name> /data/local/tmp/heap.hprof`,
> pulled to the host and inspected for each reachable `android.graphics.Bitmap`
> instance's embedded PNG bytes (`Bitmap.dumpData` or `Bitmap.mBuffer`, using
> Android Studio Memory Profiler, `ahat` when available, or a custom HPROF/PNG
> parser). If the dump cannot be parsed or lacks pixel buffers, omit pixel
> claims and report sizes only (vector 3 and same-size proxy clusters). Delete
> `/data/local/tmp/heap.hprof` immediately after pulling.

    flowchart TD
        A["Heap dump with pixels (am dumpheap -g -b png)"] --> B["1. Duplicate: identical SHA-256 pixel hashes"]
        A --> C["2. Empty: one uniform ARGB color"]
        A --> D["3. Oversized: decoded larger than display or view"]
        A --> E["4. Trimmable: uniform borders >= 10%"]

*** ** * ** ***

## 1. Duplicate bitmaps

- **Definition:** Two or more reachable `Bitmap` instances with byte-identical pixels (matching SHA-256 hashes).
- **Waste:** `sum((N_i - 1) * S_i)` over each group `i` of `N_i` copies of size `S_i`.
- **Same-size proxy warning:** Grouping by `native_size` or dimensions alone clusters *distinct* images that share a grid size. For example, 6 distinct `512 × 512` `ARGB_8888` feed cards (`1.00 MiB` each) produce `5.00 MiB` of same-size proxy "waste" when true pixel-identical waste is `0.00 MiB`. Always report same-size proxy clusters and SHA-256 confirmed duplicates separately.
- **Illustrative example (computed):**
  - 40 identical copies of a `1920 × 1920` `ARGB_8888` animation frame (`14.0625 MiB` each) = **548.44 MiB** duplicate waste (`(40 - 1) × 14.0625`; `20` copies = **267.19 MiB**).
  - 12 copies of a `512 × 512` `ARGB_8888` badge asset held in separate state slots = **11.00 MiB** reclaimable waste.
- **Remediation:** Key Lottie compositions with `LottieCompositionFactory.fromAsset(context, assetName, cacheKey)` and deduplicate keyframes. Share one `Painter` or `VectorDrawable` for repeated list icons instead of decoding one bitmap per row.

## 2. Empty bitmaps

- **Definition:** Reachable bitmaps larger than `1 × 1` where every pixel has the same ARGB value (or `alpha == 0` everywhere).
- **Illustrative example (computed):**
  - 8 fully transparent `1920 × 1920` `ARGB_8888` animation frames = **112.50 MiB**.
  - 24 solid gray or white `512 × 256` shimmer placeholders = **12.00 MiB**.
- **Remediation:** Strip blank `LottieImageAsset` layers at export time. Replace empty bitmaps with `ColorDrawable`, a `<color>` resource, or Compose `Modifier.background()` / `ColorPainter`.

## 3. Oversized bitmaps

- **Definition:** Decoded width exceeds the display (`W_decode > W_screen`) or the container (`W_decode > W_view`, measured using `android layout` bounds `[minX,minY][maxX,maxY]` or column count).
- **Quadratic waste:** For width-constrained fit scaling, `S = W_decode /
  W_view` and the RAM multiplier is `M = S^2`. A full-width decode in a 2-column grid has `S = 2.0`, or **4×** RAM. For 2D fill or crop scaling (`ContentScale.Crop` / `centerCrop`), compute the 2D scale factor against exact view bounds (`S = min(W_decode / W_view, H_decode / H_view)` and `M = S^2` after aspect-fill scaling; for `[36,420][522,1068]` and `1080 × 1350`, 2D crop gives `M = 4.34×` versus `4.94×` for width-only).
- **Illustrative example (computed):**
  - A `3000 × 3000` `ARGB_8888` hero photo (`34.33 MiB`) displayed in a `1080 × 1080` container (`4.45 MiB`) wastes roughly `7.7×` the required pixel area.
  - 40 full-screen `1080 × 2400` `ARGB_8888` animation frames (`9.89 MiB` each = **395.51 MiB** ) decoded on a `720 × 1600` display (`4.39 MiB` per frame).
- **Remediation:** Decode to view bounds (refer to defects 3, 4, and 7 in [12
  root-cause memory defects](https://developer.android.com/agents/skills/performance/bitmap-memory-analyzer/references/common-memory-defects)).

## 4. Trimmable bitmaps

- **Definition:** Non-empty bitmaps whose top and bottom or left and right margins are a uniform color (or transparent) for at least 10% of width or height.
- **Illustrative example (computed):**
  - 20 `1024 × 1024` `ARGB_8888` frames (`4.00 MiB` each = **80.00 MiB** ) whose central graphic occupies only `512 × 512` (`1.00 MiB` each = **20.00 MiB** ), leaving **60.00 MiB** of transparent padding.
- **Remediation:** Crop at build or CDN time (`magick -trim`, CDN auto-trim) and position with layout padding (`Modifier.padding()`).