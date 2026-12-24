Read this when the trace or symptom implicates GPU timing, load, clocks, or
power. The following tracks exist only on some devices and trace configs; an
absent track means no events were recorded (for example, not configured or never
emitted), not that the GPU was idle. Work-period tracks have `NULL` names and
render-stage tracks carry producer-supplied queue names, so searching track
names for `gpu` misses work periods and can miss render stages.

- **Frequency (`android_gpu_frequency` in `android.gpu.frequency`):** One track per `gpu_id`, each a separate clock domain. Every track is named `gpufreq`, so querying by track name without `track_id` or `gpu_id` mixes domains. The track unit says kHz, but the value is whatever the driver wrote (for example, Hz or kHz). `0` is not a clock level; it marks the GPU as powered off or idle. A non-zero value is not GPU busy time, and on drivers that never write `0`, it persists while the GPU is powered off. Samples are not evenly spaced, so an average over samples is not a time average.
- **Work periods (`android_gpu_work_period_track` in
  `android.gpu.work_period`):** Lists a slice track per `uid` (not a counter track); the work periods are rows in `slice`. `slice.thread_dur`, not `slice.dur`, is the active GPU time. A `uid` can map to several processes, so joining those rows to `process` on `uid` duplicates them and multiplies sums.
- **Render stages (`gpu_slice` with `track.type = 'gpu_render_stage'`):** `gpu_slice` also holds CPU-side `vulkan_events`. Render stages on a GPU can overlap across tracks, so their summed duration overstates busy time and can exceed 100% of the window. `gpu_slice` has no GPU column; `ugpu` in `track.dimension_arg_set_id` identifies the GPU. Stages with `upid = 0` are GPU work from an unknown process.
- **Reading them together:** Work-period active time can be far less than merged render-stage time in the same window. `waiting for GPU completion` is fence wait (including time queued behind other GPU work), not GPU execution time alone. Some devices also log a GPU utilization counter in `counter_track` under a vendor-specific name.