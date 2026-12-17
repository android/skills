Download the Perfetto helper script the task uses (`heap_profile` or
`record_android_trace`) from
`https://raw.githubusercontent.com/google/perfetto/v59.1/tools/<script>` and
make it executable. The helpers are Python 3 scripts; where `./<script>` doesn't
run (for example, native Windows), invoke them as `python <script> ...`.

Always pass `-n` to `record_android_trace`; without it, the script serves the
trace to a browser and blocks until the browser fetches it. With more than one
device connected, set `ANDROID_SERIAL=<serial>` before running a helper.

## Native C/C++ heap profile (heapprofd)

Docs: [Native heap profiler](https://perfetto.dev/docs/data-sources/native-heap-profiler).

```bash
./heap_profile -n YOUR_APP_PACKAGE_NAME -d 30000
```

`-i` sets the sampling interval in bytes (default 4096); lower it for finer
sampling. Without `-d`, `heap_profile` records until Ctrl-C. Ask the user to use
the app during the recording: if no allocation is sampled, the script exits with
a traceback ("no profile found"). Otherwise, the trace is `raw-trace` in the
directory the script prints.

## CPU callstack sampling (traced_perf)

Docs: [CPU profiling](https://perfetto.dev/docs/getting-started/cpu-profiling).

Copy `cpu_profile.pftxt` from
`$SKILL_ROOT/workflows/recording/references/example-configs/` to
`./cpu_profile.pftxt`, set the package name (and `frequency` or `duration_ms` if
needed), then record it:

```bash
./record_android_trace -c cpu_profile.pftxt -n -o ./cpu.perfetto-trace
```

Don't use Perfetto's `cpu_profile` helper: it exits with "No profiles
generated." and leaves the trace in a temporary directory.

If native frames lack function names, set up the bundled `trace_processor` per
`$SKILL_ROOT/references/perfetto/setup.md`, then symbolize the trace with
`trace_processor bundle --symbol-paths <dir> <trace> <out>.tar`, where `<dir>`
holds the unstripped `.so` files and `llvm-symbolizer` is on `PATH`. The output
is a TAR file that holds the trace and its symbols.

## Memory counters, older devices, and other configs

Docs: [Perfetto data sources](https://perfetto.dev/docs/data-sources/).

Write a Perfetto text config and record it:

```bash
./record_android_trace -c config.pftxt -n -o ./trace.perfetto-trace
```

For memory counters (RSS, swap, low-memory kills), start from
`memory_counters.pftxt` in
`$SKILL_ROOT/workflows/recording/references/example-configs/`. Set
`duration_ms`; without it, the recording runs until Ctrl-C, even with `-n`. For
a quick system trace on older devices, pass `-t <duration>` and atrace
categories (for example, `-t 5s sched freq idle gfx view wm am`) instead of
`-c`.