Classify connected devices into the **4 RAM tiers** defined in [Android bitmap
memory docs](https://developer.android.com/topic/performance/memory/bitmaps) ("Scaling across device RAM tiers": `4 GB and low-RAM`,
`6-8 GB`, `12 GB`, and `16 GB+`) plus two behavioral capability flags
(`is_low_ram` and `is_large_screen`) using `adb` probes without querying or
printing OEM brand or device model names.
> **Important --- OEM neutrality:** Always describe test devices strictly by their
> **RAM tier, form factor (`phone`, `tablet`, or `foldable`), approximate
> display resolution, and RAM**---never by OEM brand or device model name.

## 1. RAM tier classification rules

Open [Android bitmap memory docs](https://developer.android.com/topic/performance/memory/bitmaps) ("Scaling across device RAM tiers") **IF**
you need full-screen `ARGB_8888` frame sizes and primary failure modes per tier.
Parse `MemTotal` from `adb shell cat /proc/meminfo` in binary GiB
(`total_ram_kb / 1024 / 1024`), display resolution from `adb shell wm size`,
density from `adb shell wm density`, and Go status from `adb shell getprop
ro.config.low_ram`, accounting for kernel, modem, GPU, and TrustZone RAM
carve-outs (for example, marketed 4 GB devices typically report 3.5--3.8 GiB
`MemTotal`):

| Condition (evaluated in order) | Assigned RAM tier |
|---|---|
| `total_ram_kb == 0`, `w == 0`, or `density_dpi == 0` | `Unknown (Missing meminfo or display probe)` |
| `ro.config.low_ram == true` or `MemTotal < 5.0 GiB` | `4 GB and low-RAM` |
| `5.0 GiB <= MemTotal < 10.0 GiB` | `6-8 GB` |
| `10.0 GiB <= MemTotal < 14.0 GiB` | `12 GB` |
| `MemTotal >= 14.0 GiB` | `16 GB+` |

### Behavioral capability flags

Two orthogonal flags govern code-level recommendations independently of RAM
bucket:

| Flag | Probe rule | Agent action |
|---|---|---|
| `is_low_ram` | `ro.config.low_ram == true` (Android Go edition) | Use the tighter `0.12 × memoryClass` cache multiplier instead of `0.20 × memoryClass`. |
| `is_large_screen` | `sw_dp >= 600` (`w * 160 / density_dpi`); `form_factor` is `foldable` if `dumpsys device_state` reports a fold/hinge signal, else `tablet` | Trigger adaptive multi-column layout checks (`GridCells.Adaptive` / pane-bounded decode width) to prevent full-width buffer spikes. |

Clamshell flips unfold to a tall handheld viewport (`sw_dp < 600`), so they
report `is_large_screen: false` and `form_factor: "phone"`.

## 2. Equivalent Android Studio AVDs

If physical devices are unavailable for a tier, create AVDs with Device Manager,
`avdmanager`, or `android emulator create` (if the `android-cli` skill is
installed). Remember that **emulators distort GPU memory** (often reporting
`Graphics: 0.0` or lower totals because GPU work is offloaded to the host). Use
them for attribution and CUJ scripting, not for footprint comparisons.

| RAM tier | AVD profile | Resolution | `config.ini` | Notes |
|---|---|---|---|---|
| `4 GB and low-RAM` (Android Go) | Small phone, HD+ | `~720 × 1600` | `hw.ramSize=2048` (or `1024`) | Use an Android Go system image (or physical Go hardware) so `ro.config.low_ram=true` |
| `4 GB and low-RAM` (standard) | Small phone, HD+ | `~720 × 1600` | `hw.ramSize=4096` | `ro.config.low_ram=false` |
| `6-8 GB` | Medium phone, FHD+ | `~1080 × 2400` | `hw.ramSize=8192` (or `6144`) |   |
| `12 GB` | Large phone, QHD+ | `~1344 × 2992` | `hw.ramSize=12288` | Match native resolution using Settings or `adb shell wm size <native WxH>` (revert with `wm size reset`) |
| `16 GB+` (large screen) | Foldable phone profile, unfolded | `~2076 × 2152` (`sw >= 600dp`) | `hw.ramSize=16384` | Test the unfolded state (`is_large_screen: true`) |

Because `ro.config.low_ram` is a write-once `ro.*` property and `emulator -prop`
only accepts `qemu_prop`-labeled names, use an Android Go system image (or
physical Android Go hardware) to test `is_low_ram: true`.

## 3. Physical device setup traps

- **QHD+ panels running in 1080p mode:** Check `adb shell dumpsys display | grep
  -iE "mBaseDisplayInfo|defaultMode|supportedModes"` and switch **Settings →
  Display** to full resolution (`wm size reset` only clears temporary overrides).
- **Heap dump build requirements (split by route):**
  - **Route A (Perfetto `android.java_hprof`, Android 11+ / `native_size`
    Android 13+):** Works on `user` builds when the app is debuggable OR declares `<profileable android:shell="true"/>`.
  - **Route B (`am dumpheap`, including `-g -b png` on Android 15+):** Requires a debuggable app OR a `userdebug`/`eng` system image (`ro.debuggable=1`); `profileable` is not sufficient.
- **Why kernel-clamped flagships and emulators hide 4 GB failures:** Kernel RAM caps and emulators keep flagship memory-bus bandwidth and fast storage, which masks ZRAM paging contention and frame-time stalls on physical entry-level 4 GB hardware. Validate `4 GB and low-RAM` eviction and downsampling on physical entry-level devices whenever possible.
- **Android 17+ `MemoryLimiter` hygiene:** Android 17 (API level 37)+ enforces per-app cgroup v2 `memory.high` and `memory.swap.max` limits that can throttle or terminate heavy apps mid-benchmark (details in [Android MemoryLimiter
  documentation](https://source.android.com/docs/core/perf/memory-limiter)). Before two-arm runs on API 37+, inspect status (`adb shell
  am memory-limiter status`). With explicit user consent, temporarily exclude the target UID (`adb shell am memory-limiter ignore <uid>`) and restore it immediately afterward (`adb shell am memory-limiter ignore none`). For live per-process RSS and swap reads, inspect `/proc/<pid>/status` (`RssAnon`, `VmSwap`).