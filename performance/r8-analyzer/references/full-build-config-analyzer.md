Short progress updates are fine while Gradle runs; the final message is the
report only. Run every command from the project root; `<skill_dir>` is this
skill's directory.

## 1. Setup

For AGP versions earlier than 9.3.0 (AGP \< 9.3.0), update the local copy of R8
to the latest version. This enables Configuration Analyzer report generation. If
`tmp/r8analysis/settings.gradle.kts.orig` (or `settings.gradle.orig`) is left
over from an earlier run, restore it first (Step 7). If `settings.gradle` or
`settings.gradle.kts` already adds `com.android.tools:r8` 9.4.34 or later to the
classpath, skip the rest of this step.

This temporary change is the only file edit the skill makes. When running
interactively, ask for user confirmation before modifying `settings.gradle` or
`settings.gradle.kts` (skip confirmation when running non-interactively). If the
user declines, or asks you not to edit build or source files, don't edit the
file. Skip Steps 2 to 7, and report rule-level and build file findings without
scores. Say in one line that measuring them needs this temporary R8 change.
Never print `N/A%` as a score.

Back up the file before you edit it (use `settings.gradle` for Groovy):

```bash
mkdir -p tmp/r8analysis
cp settings.gradle.kts tmp/r8analysis/settings.gradle.kts.orig
```

Add R8 tools to a classpath dependency inside the project's `settings.gradle`
or `settings.gradle.kts` file.

```kotlin
pluginManagement {
    buildscript {
        repositories {
            google()
            mavenCentral()
        }
        dependencies {
            // Update to a more recent R8 version.
            classpath("com.android.tools:r8:9.4.34")
        }
    }
}
```

## 2. Generate proto

The report and files must be generated at `{project_root}/tmp/r8analysis`. If
the folder isn't present, create it. For example:

```bash
mkdir -p "$PWD/tmp/r8analysis"
```

## 3. Remove existing files

Remove `analysis_result.md` and the proto files in the
`{project_root}/tmp/r8analysis` folder, so this invocation doesn't source data
from previous runs. Run the following Bash commands:

```bash
rm -f tmp/r8analysis/analysis_result.md
find tmp/r8analysis -name '*.pb' -delete
```

## 4. Generate the Configuration Analyzer report

Run R8 for the module and variant found in Step 2 of the skill. Pass the system
property `-Dcom.android.tools.r8.dumpkeepradiustodirectory=$PWD/tmp/r8analysis`
to generate the Configuration Analyzer report. The property isn't a Gradle task
input. Use `--rerun` and `--no-build-cache` to make R8 run even when the release
build is up to date or cached. For example, the task for module `app` and
variant `release` is `:app:minifyReleaseWithR8`:

```bash
./gradlew :<module>:minify<Variant>WithR8 --rerun --no-build-cache \
  -Dcom.android.tools.r8.dumpkeepradiustodirectory=$PWD/tmp/r8analysis
```

## 5. Analyze

Run the following analysis script on the generated report to get the impact of
the keep rules and sort it. The script reads the newest `.pb` file in
`{project_root}/tmp/r8analysis` and imports `keep_radius_pb2.py`, which sits
next to it in `<skill_dir>/scripts/`.

```bash
python3 <skill_dir>/scripts/analyze.py \
  tmp/r8analysis \
  tmp/r8analysis/analysis_result.md
```

Outputs `analysis_result.md`, the scores and rule impacts laid out for the
report.

## 6. Report high-impact rules

The `analyze.py` script from Step 5 already calculates the highest impact rules,
subsumed rules, and identical rules. It records where each rule comes from and
writes them to `tmp/r8analysis/analysis_result.md`. Read that file and use its
numbers and sources directly. Don't query the R8 report or `analyze.py`
yourself.

## 7. Revert the settings change

If you changed `settings.gradle` or `settings.gradle.kts` in Step 1, restore it
after Step 5. If any step fails, restore it immediately (use `settings.gradle`
for Groovy):

```bash
mv tmp/r8analysis/settings.gradle.kts.orig settings.gradle.kts
```