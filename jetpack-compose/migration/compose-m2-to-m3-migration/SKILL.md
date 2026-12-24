---
name: compose-m2-to-m3-migration
description: Migrates Android Jetpack Compose code, themes, tokens, and UI components
  from Material 2 (androidx.compose.material) to Material 3 (androidx.compose.material3)
  in an Android project, adopting Material 3 styling defaults while preserving explicit
  developer overrides. Use this skill when migrating Compose UI from Material 2 to
  Material 3, removing legacy androidx.compose.material imports or Gradle dependencies,
  resolving M2 and M3 theme mismatches, or updating M2 components such as Surface,
  Card, Scaffold, ModalBottomSheetLayout, PullRefresh, ContentAlpha, Typography, and
  Colors. Don't use for migrating Android XML Views to Jetpack Compose, Wear OS, TV,
  Android XR, or Glance surfaces.
license: Complete terms in LICENSE.txt
metadata:
  author: Google LLC
  last-updated: '2026-12-23'
  keywords:
  - Android
  - Jetpack Compose
  - Material 2
  - Material 3
  - migration
  - androidx.compose.material
  - androidx.compose.material3
  - Compose UI
  - Gradle
---

Migrate Android Jetpack Compose modules from Material 2
(`androidx.compose.material`) to Material 3 (`androidx.compose.material3`) using
a deterministic three-phase workflow. This skill adopts Material 3 styling and
component defaults while preserving explicit developer overrides. Existing
`androidx.compose.material3` code stays unchanged.

## Prerequisites and scope

- **Target library:** `androidx.compose.material3` (`androidx.compose.material3:material3`, managed through the Compose BOM in Gradle).
- **Material icons:** `androidx.compose.material.icons.*` (`material-icons-core` and `material-icons-extended`) is no longer maintained. Flag those icons for migration to Material Symbols vector drawables rather than adding new `material-icons-*` dependencies (unless the user explicitly defers icon migration to keep an incremental change compiling).
- **Non-mobile Compose platforms:** Stop before editing if the module uses Wear OS (`androidx.wear.compose.material*`), TV (`androidx.tv.material*`), Android XR (`androidx.xr.compose.material*`), or Glance (`androidx.glance.material*`). Ask the user to confirm the target platform first; in non-interactive sessions, still stop without editing and report that platform confirmation is required.
- **Project health validation:** Run `./gradlew assembleDebug` (or the module's compile task) before editing files to confirm the project builds before migration.
- **Repo-wide Gradle files:** Ask the user for confirmation before editing `settings.gradle.kts`, root `build.gradle.kts`, or `gradle/libs.versions.toml`, unless already requested or running non-interactively.

## Critical mandates: Material 3 adoption and override preservation

1. **Adopt Material 3 defaults when M2 used defaults:** When an M2 call site omitted `contentPadding`, `colors`, `shape`, `elevation`, `windowInsets`, `strokeCap`, or `typography`, let the Material 3 component use its Material 3 defaults. Do not inject synthetic M2 parity constants or wrapper files to reproduce legacy M2 spacing, heights, or shapes.
2. **Preserve explicit developer overrides:** Keep every explicit M2 override (such as `contentPadding`, sizing modifiers, `colors`, `shape`, `elevation`, `backgroundColor`, `typography`, or `shapes`). Carry those exact custom values into the matching Material 3 parameters.
3. **Enforce the theme boundary rule in both directions:** Every M2 component MUST render under an M2 theme provision, and every M3 component MUST render under an M3 `MaterialTheme(colorScheme = ...)`. A Compose M2/M3 theme bridge means temporarily nesting an M2 `MaterialTheme` (or M2 `CompositionLocalProvider` overlay) inside an M3 `MaterialTheme` while any M2 consumer still renders beneath it (Direction A; see the [M2 to M3 migration guide](references/android/develop/ui/compose/designsystems/material2-material3.md)). Do NOT use deprecated XML-to-Compose theme adapter libraries (`accompanist-themeadapter-material`, `accompanist-themeadapter-material3`, or `compose-theme-adapter*`). Keep the nested M2 provision with a `TODO` until all M2 consumers migrate. Never migrate leaf screens to M3 under an M2-only host theme (Direction B).
4. **Keep children of no-equivalent M2 containers on M2 until confirmed:** When an M2 container has no 1:1 Material 3 equivalent (`BackdropScaffold` or `BottomDrawer`), ask the user to confirm the UX replacement (`Scaffold` or `BottomSheetScaffold` for `BackdropScaffold`; `ModalBottomSheet` for `BottomDrawer`). In non-interactive sessions, keep the container on M2 and report the required UX decision. Until confirmed, leave only that container and the M2 child calls inside its lambdas on `androidx.compose.material`, while still migrating sibling composables outside the container in the same file to `androidx.compose.material3`.
5. **Migrate one Gradle module at a time:** For modules with more than 15 active M2 files or multiple modules, finish building and testing each module before moving to the next.

## Step 1: triage the module

Run the bundled classifier script [classify-m2-usage.py](references/classify-m2-usage.py) on the target
directory before reading or editing Kotlin files:

`python3 <skill-dir>/references/classify-m2-usage.py <path/to/module>`

Pass multiple module directories (and `gradle/libs.versions.toml` when checking
version catalogs) in a single invocation when theme bridges live in one module
and consumers live in another. Act on the classifier output:

- **Tiers and references:** Load only the tier reference files named in the report's Mandatory Next Step.
- **Theme findings:** Check for Silent Theme Mismatches, custom M2 themes, kept theme bridges, and `No theme in scope` warnings.
- **Non-mobile platform warnings:** Stop and confirm with the user if Wear, TV, XR, or Glance imports appear.
- **Blocked APIs:** Leave no-equivalent M2 containers (`BackdropScaffold`, `BottomDrawer`) intact until the user confirms the UX replacement, and report them.
- **Tier 0 modules:** If no Kotlin files use M2, skip Kotlin edits and remove only the unused Gradle dependency in Step 3.

**Host theme check (Direction B):** If the classifier reports no theme in scope,
search the app module for the host theme wrapping this screen. If the host theme
provides only M2 `MaterialTheme`, migrate the host theme first (keeping its M2
provision per Direction A) or stop and report that the host theme MUST be
migrated first.

## Step 2: load targeted references and migrate

Load only the reference guides required by the Step 1 report before editing
files:

- For Tier 1, hybrid files, `ContentAlpha`, leaf swaps, theme mismatches, or ripples, you MUST follow [tier1-hybrid-and-theme-mismatch](references/tier1-hybrid-and-theme-mismatch.md) (and [Migrate to Indication and Ripple APIs](references/android/develop/ui/compose/touch-input/user-interactions/migrate-indication-ripple.md) when migrating custom ripples or `material-ripple`).
- When the report flags Tier 2, typography or color tokens, or parameter-shifted components, you MUST follow [tier2-pure-m2-tokens-and-components](references/tier2-pure-m2-tokens-and-components.md) (and [Migrate to state-based text fields](references/android/develop/ui/compose/text/migrate-state-based.md) when migrating M2 value-based `TextField` or `OutlinedTextField` composables).
- When the report flags Tier 3, `ModalBottomSheetLayout`, `pullrefresh`, `Scaffold`, `BottomNavigation`, `BottomSheetScaffold`, or custom M2 themes, you MUST follow [tier3-structural-and-custom-themes](references/tier3-structural-and-custom-themes.md).

If a file uses an M2 symbol not listed in the tier guides, inspect the
`androidx.compose.material3` API signature before migrating it and note that
symbol in the final report.

## Step 3: verify, update Gradle, and report

Before finishing, you MUST follow [verification-and-summary](references/verification-and-summary.md) to:

1. Verify every migrated import uses `androidx.compose.material3.*` and note any remaining `androidx.compose.material.icons.*` usages for migration to Material Symbols vector drawables.
2. Update module Gradle dependencies (`build.gradle` or `build.gradle.kts`, and `gradle/libs.versions.toml` after user confirmation).
3. Build and test the migrated module with `./gradlew`.
4. Re-run [classify-m2-usage.py](references/classify-m2-usage.py) and confirm a `PASS` (or expected `BLOCKED`) verdict.
5. Run existing screenshot tests or list screens requiring before-and-after visual verification (human review).

## Reporting guidelines

Include these sections in the final migration summary (see full template in
[verification-and-summary](references/verification-and-summary.md)):

- **Files migrated** and **Remaining M2 files or blocked containers**
- **Kept M2/M3 Compose theme bridges** (nested M2 `MaterialTheme` or `CompositionLocalProvider` wrappers) and the remaining M2 consumers under them
- **Preserved custom overrides** and **Material 3 defaults adopted**
- **Symbols migrated using Material 3 API inspection** (not covered by a tier recipe)
- **Gradle dependency changes** and **Build and test results**
- **Visual verification checklist** (human developer action items, including Material Theme Builder follow-up whenever a custom M2 theme was migrated)
- **Classifier false positives** (or `None`)

## Antipatterns

- **NEVER** migrate leaf UI components to `androidx.compose.material3` while the enclosing host theme provides only M2 `MaterialTheme`.
- **NEVER** remove an M2 `MaterialTheme` or `CompositionLocalProvider` bridge while any M2 consumer still renders beneath it.
- **NEVER** drop explicit developer overrides (`contentPadding`, custom `colors`, `shape`, `elevation`, custom `Typography`, or sizing `Modifier` calls) when converting to Material 3.
- **NEVER** add synthetic M2 size, padding, or typography overrides on call sites that used M2 defaults.
- **NEVER** leave `ModalBottomSheetLayout` empty-height placeholder workarounds when moving to M3 `ModalBottomSheet`.
- **NEVER** approve or overwrite changed screenshot goldens without explicit user confirmation.

## Best practices

- **MUST** run [classify-m2-usage.py](references/classify-m2-usage.py) before editing and again after migrating to verify no unmigrated M2 symbols remain.
- **MUST** let components adopt Material 3 defaults wherever the M2 code relied on defaults.
- **MUST** separate agent execution steps from post-implementation human visual review items.
