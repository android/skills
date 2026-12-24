Follow this checklist in Step 3 after editing Kotlin files, or directly for
Tier 0 modules that only need Gradle dependency updates.

## 1. Import policy for migrated files

- Import all migrated UI components, `*Defaults` objects, `MaterialTheme`, `LocalContentColor`, `LocalTextStyle`, `ProvideTextStyle`, `Typography`, `Shapes`, `lightColorScheme`, `darkColorScheme`, `LocalRippleConfiguration`, and `ripple` from `androidx.compose.material3.*`.
- Note any remaining `androidx.compose.material.icons.*` usages for migration to Material Symbols vector drawables rather than adding new `material-icons-*` dependencies.
- Remove every other `androidx.compose.material.*` import from fully migrated files, along with obsolete `@OptIn(ExperimentalMaterialApi::class)` annotations.
- For kept theme bridges and blocked no-recipe M2 containers, leave only the exact M2 imports needed by the bridge or blocked container.

## 2. Gradle dependency updates

Ask the user before modifying repo-wide `settings.gradle.kts`, root
`build.gradle.kts`, or `gradle/libs.versions.toml` unless already requested or
running non-interactively.

1. **Add Material 3:** Add `implementation(libs.androidx.compose.material3)` or `implementation("androidx.compose.material3:material3")` (versioned using the Compose BOM `platform("androidx.compose:compose-bom:...")`) to the module's `build.gradle.kts` or `build.gradle`.
2. **Update ripple dependency if declared:** On Material 3 `1.5.0+`, replace explicit `androidx.compose.material:material-ripple` dependencies with `androidx.compose.material3:material3-ripple` (see [Migrate to Indication
   and Ripple APIs](https://developer.android.com/develop/ui/compose/touch-input/user-interactions/migrate-indication-ripple)).
3. **Remove Material 2 when clear:** Remove `androidx.compose.material:material` from the module's `build.gradle.kts` or `build.gradle` only when zero active M2 usages, kept theme bridges, or blocked containers remain in both `src/main` and `src/test` / `src/androidTest`.
4. **Keep Material 2 when bridged or blocked:** If a kept M2/M3 Compose theme bridge or no-equivalent M2 container remains in the module, keep `androidx.compose.material:material` and document why in the final summary.

## 3. Build, test, and re-classify

1. Run the module's compile and unit test tasks: `./gradlew
   :<module>:assembleDebug :<module>:testDebugUnitTest` (or the project's configured Gradle tasks).
2. Re-run the classifier script on the migrated module directories (include `gradle/libs.versions.toml` when checking version catalogs): `python3 <skill-dir>/references/classify-m2-usage.py <path/to/module>`
3. Confirm the final verdict is `PASS` (or `BLOCKED` when a documented theme bridge or no-recipe container was intentionally kept).
4. Never edit code or comments solely to satisfy the classifier. If a classifier finding is a false positive, record it under Classifier false positives in the summary and continue.

## 4. Visual and screenshot verification

- **Agent execution:** Run existing screenshot test tasks if configured in the project (for example `./gradlew :<module>:validateDebugScreenshotTest`, `verifyRoborazziDebug`, or `verifyPaparazziDebug`). Report any changed goldens without approving or overwriting them unless the user explicitly requested recording new baselines.
- **Post-implementation human warnings:** Material 3 defaults update spacing, heights, shapes, and typography where M2 used defaults. List every migrated screen so the developer checks layouts visually (using Compose Previews or a device build) before merging. When a custom M2 theme was migrated, state that there is no 1:1 M2-to-M3 `ColorScheme` mapping. Instruct the developer to generate a complete tonal `ColorScheme` with Material Theme Builder (or enable dynamic color) before shipping so uncustomized M3 roles do not mix with baseline defaults.

## 5. Final summary template

Include these sections in the final response:

1. **Migrated files:** List every edited Kotlin file.
2. **Remaining M2 files and blocked containers:** List every unmigrated file with its no-recipe M2 symbols or host-theme order dependency.
3. **Shared theme bridges kept:** Name every kept M2 theme or `CompositionLocalProvider` bridge and the M2 consumers that still render under it.
4. **Preserved custom overrides and M3 defaults adopted:** Note explicit M2 overrides that were carried over and key M3 defaults adopted per screen.
5. **Symbols migrated using Material 3 API inspection:** List any M2 symbol not covered by the tier guides.
6. **Gradle and test results:** State added or removed Gradle dependencies and exact `./gradlew` command results.
7. **Visual verification checklist:** List changed screenshot goldens, screens needing manual before-and-after review, and (when a custom M2 theme was migrated) the Material Theme Builder or dynamic color follow-up noting there is no 1:1 M2-to-M3 `ColorScheme` mapping.
8. **Classifier false positives:** List any false positives, or write `None`.