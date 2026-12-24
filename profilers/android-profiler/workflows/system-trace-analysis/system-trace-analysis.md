Query Android Perfetto traces with `trace_processor` and PerfettoSQL, and find
the root cause of performance problems.

Follow the case that applies:

- **Writing or debugging a query without a trace:** Use the syntax, schema guidelines, and standard library practices in `$SKILL_ROOT/references/perfetto/sql.md`. A trace isn't needed; don't ask for one.
- **Querying a trace:** Set up `trace_processor` per `$SKILL_ROOT/references/perfetto/setup.md` and query the trace per `$SKILL_ROOT/references/perfetto/sql.md`. When the user asks only for specific data, return it; the diagnosis checks cost extra queries and don't change the answer to a data question.
- **Otherwise (for example, a symptom to diagnose):** If the user didn't provide a trace path, URL, or Perfetto UI link, ask for it before running any commands. Query the trace the same way and apply the diagnosis checks.

## Diagnosis checks

1. **Trace health first:** Before analyzing, check for data loss and memory
   kills, because dropped events leave gaps that hide what happened:

   ```sql
   INCLUDE PERFETTO MODULE android.memory.lmk;
   SELECT
     (SELECT COALESCE(SUM(st.value), 0) FROM stats AS st
      WHERE st.severity IN ('data_loss', 'error')) AS data_loss,
     (SELECT COUNT(*) FROM android_lmk_events) AS lmk_kills;
   ```

   If `data_loss > 0`, inspect `stats` (`value > 0`) and report what was
   dropped. `kswapd` or `kcompactd` activity alone doesn't prove memory
   exhaustion; check `MemAvailable` and report `lmk_kills`. Counter tracks (CPU
   and GPU frequency, memory) have samples only when emitted; consecutive values
   can repeat. On a CPU with no frequency track, or before a track's first
   sample, the value is unknown, not nominal. Report it as a data gap instead of
   assuming. `trace_start()` and `trace_end()` span every track, including ones
   starting long before `sched` or with unaligned timestamps. Take the window
   from `sched` or symptom slices, and clip intervals to it. Verify a track
   overlaps that window before joining or aggregating.
2. **Blocked threads (`S` and `D`):** For synchronous binder calls, join
   `android_monitor_contention` (`android.monitor_contention`) to
   `android_binder_txns` (`android.binder`) on `binder_reply_id` across all
   calls in the window to find lock contention in the server. For `D`, group by
   `io_wait` and `blocked_function` with prefix `GLOB` (for example,
   `'do_page_fault*'`), because kernel symbols carry compiler suffixes (`NULL`
   if `sched_blocked_reason` wasn't traced). `io_wait = 0` isn't disk I/O (for
   example, `mmap_lock` contention). For either state, the waker is the
   `waker_utid` of the `R` row that starts at the sleep's `ts + dur`. Inspect
   the waker's slices at that time to find what the thread waited for. A
   `Running` row there instead means the wakeup wasn't recorded. With
   `irq_context = 1`, an interrupt woke the thread and `waker_utid` is only the
   thread it interrupted; `NULL` means the trace can't tell.

3. **Runnable (`R` and `R+`):** Runnable time while other CPUs are idle points
   to affinity, cpuset, or scheduling-group limits, not CPU saturation.

4. **Display and GPU (UI, game, or video workloads, even when CPU or `kswapd`
   activity is present):** Query all thread tracks in
   `/system/bin/surfaceflinger` (main, `RenderEngine`, and `GPU completion`).
   Compare composition cycles (`composite *` or `present`, or
   `onMessageInvalidate *` on older Android) against `*drawLayers*` to see how
   often Hardware Composer falls back to GPU composition, and check shader
   compilation and `waiting for GPU completion *`. In those intervals, inspect
   slices at all depths (including `dur = 0` and sub-ms slices, with no minimum
   `dur` filter) to find the layer effects driving the work.

5. **Janky frames:** Count janky frames by `jank_type` (join `android_frames`
   to `actual_frame_timeline_slice` on `actual_frame_timeline_id = id`), not by
   a 16.7 ms duration cutoff. `jank_type` can list several labels, so match
   `GLOB '*App Deadline Missed*'`. Only those frames are late because of the
   app. `Buffer Stuffing` and `Prediction Error` frames aren't. `android_frames`
   and an app's rows in `actual_frame_timeline_slice` cover frames drawn
   through the UI toolkit. Games and other apps that draw from their own Vulkan
   or OpenGL ES thread usually have no rows there, even when they have
   `Choreographer#doFrame` slices, so an empty result isn't evidence of smooth
   rendering. Their present slices (`eglSwapBuffers*`, `QueuePresentKHR`) can
   nest inside one another, so one frame can produce more than one present
   slice.

6. **Compose:** When the app's main-thread time in the symptom window, in any
   state, is inside `Recomposer:*`, `Compose:*`, `AndroidOwner:*` or `compose:*`
   slices, also follow
   `$SKILL_ROOT/workflows/system-trace-analysis/references/compose.md`.

7. **GPU:** When earlier checks show an app rendering from its own Vulkan or
   OpenGL ES thread, long `waiting for GPU completion` waits,
   `SurfaceFlinger GPU Deadline Missed` frames, or render-thread buffer waits
   while frames drop, or the user asks about GPU load, clocks, or power, also
   follow `$SKILL_ROOT/workflows/system-trace-analysis/references/gpu.md`.

## Report

Cite the evidence (threads, states, durations, timestamps, and the queries
used). Separate what the trace shows from inferences, and name any data gaps.
For a diagnosis, also give the causal chain, each finding's share of the
symptom, and fixes or follow-up workflows. For example, suggest `recording` when
the trace lacks the data.