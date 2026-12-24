This guide covers Tier 2 migrations: replacing Material 2 typography and color
tokens and updating components whose parameter signatures changed in Material 3.
Adopt Material 3 defaults whenever the M2 call site used defaults, and preserve
every explicit override the developer passed.

## 1. Typography token mapping

Material 3 replaces the numbered M2 typography scale with five semantic groups
(`display`, `headline`, `title`, `body`, `label`). Map tokens to Material 3
defaults unless the app defined custom `TextStyle` overrides in its theme:

| M2 token | M3 token | Typical usage in Material 3 |
|---|---|---|
| `h1` | `displayLarge` | Hero numbers and display text |
| `h2` | `displayMedium` | Promotional headers |
| `h3` | `displaySmall` | Display sub-headers |
| `h4` | `headlineMedium` | High-emphasis section headings |
| `h5` | `headlineSmall` | Dialog titles and card headers |
| `h6` | `titleLarge` | Top app bar titles and primary screen titles |
| `subtitle1` | `titleMedium` | List item titles and subheadings |
| `subtitle2` | `titleSmall` | Medium-emphasis compact titles |
| `body1` | `bodyLarge` | Primary body copy |
| `body2` | `bodyMedium` | Secondary body copy and supporting text |
| `button` | `labelLarge` | Button labels and interactive tab text |
| `caption` | `bodySmall` (or `labelMedium`) | Captions, timestamps, and helper text |
| `overline` | `labelSmall` | Overlines, badges, and metadata tags |

- **Default M2 typography:** Adopt `androidx.compose.material3.Typography()` defaults without overriding metrics.
- **Custom M2 typography:** When the app's M2 theme explicitly defined custom `fontFamily`, `fontSize`, `fontWeight`, `lineHeight`, or `letterSpacing` values, carry those explicit overrides into Material 3 `Typography` on the mapped slots and leave uncustomized slots on Material 3 defaults.

## 2. Color token mapping

Access colors through `MaterialTheme.colorScheme` instead of
`MaterialTheme.colors`. Because M2 and M3 color systems have no 1:1 mapping
(see [Color in the M2 to M3 migration guide](https://developer.android.com/develop/ui/compose/designsystems/material2-material3#color)), generate custom theme
palettes with Material Theme Builder. Do not copy M2 hexes and leave other M3
roles on baseline defaults. Use the following table to update call-site token
references:

| M2 color role | Material 3 replacement | Action to Take |
|---|---|---|
| `colors.primary` | `colorScheme.primary` | Direct rename. |
| `colors.primaryVariant` | `colorScheme.primaryContainer` | Map to `primaryContainer` (or `primary` where foreground contrast requires it). |
| `colors.onPrimary` | `colorScheme.onPrimary` | Direct rename (use `onPrimaryContainer` on `primaryContainer` surfaces). |
| `colors.secondary` | `colorScheme.secondary` | Direct rename. |
| `colors.secondaryVariant` | `colorScheme.secondaryContainer` | Map to `secondaryContainer`. |
| `colors.onSecondary` | `colorScheme.onSecondary` | Direct rename (use `onSecondaryContainer` on `secondaryContainer` surfaces). |
| `colors.background` | `colorScheme.background` | Direct rename (or `surface` for standard M3 screen backgrounds). |
| `colors.onBackground` | `colorScheme.onBackground` | Direct rename. |
| `colors.surface` | `colorScheme.surface` | Direct rename (or `surfaceContainer*` roles where M3 surface elevation hierarchy fits). |
| `colors.onSurface` | `colorScheme.onSurface` | Direct rename; preserve explicit `.copy(alpha = ...)` overrides if customized, or use `onSurfaceVariant` for secondary text. |
| `colors.error` | `colorScheme.error` | Direct rename. |
| `colors.onError` | `colorScheme.onError` | Direct rename. |
| `colors.isLight` | Removed in M3 | No 1:1 mapping. Model theme-dependent decisions at the theme level (for example, provide `darkTheme` or derived values using a custom `CompositionLocal` from `AppTheme`). Avoid replacing directly with `isSystemInDarkTheme()`, which returns the wrong value when an app forces light or dark theme or supports an in-app theme toggle. |

## 3. Component parameter and signature shifts

Import all migrated components and their `*Defaults` objects from
`androidx.compose.material3.*`. Keep any explicit `contentPadding`, `shape`,
`colors`, `elevation`, or `Modifier` size overrides that the M2 call site set,
and let omitted parameters adopt Material 3 defaults.

| M2 component or API | M3 replacement | Action to Take |
|---|---|---|
| `Surface(color, elevation)` | `Surface(color, shadowElevation, tonalElevation)` | Rename `elevation` to `shadowElevation` (or `tonalElevation` for M3 tonal surfaces). Keep explicit `color`, `shape`, and `border` arguments. |
| `Card(backgroundColor, contentColor, elevation)` | `Card(colors, elevation)` | Pass `colors = CardDefaults.cardColors(containerColor = ..., contentColor = ...)` and `elevation = CardDefaults.cardElevation(defaultElevation = ...)` only when the M2 call passed explicit values; omit to adopt M3 card defaults. |
| `Divider(color, thickness, startIndent)` | `HorizontalDivider(color, thickness)` | Rename to `HorizontalDivider` (or `VerticalDivider` for vertical lines). Move explicit `startIndent` to `Modifier.padding(start = ...)` (removed in M3). Preserve explicit `color` and `thickness`; omit `color` when M2 `Divider()` omitted it to adopt M3 `outlineVariant`. |
| `TextField` / `OutlinedTextField` | `TextField(state = ...)` / `OutlinedTextField(state = ...)` and `TextFieldDefaults.colors(...)` / `OutlinedTextFieldDefaults.colors(...)` | M2 value-based `TextField` and `OutlinedTextField` (`value`, `onValueChange`) are deprecated in Compose 1.13. On Material 3 `1.4.0+`, migrate directly to M3 `TextFieldState`-based overloads (see [Migrate to state-based text fields](https://developer.android.com/develop/ui/compose/text/migrate-state-based)); on M3 `< 1.4.0`, bump the Compose BOM to M3 `1.4.0+` or use M3's `value`/`onValueChange` overload until upgraded. For custom color overrides, replace `TextFieldDefaults.textFieldColors(...)` with `TextFieldDefaults.colors(...)` and `TextFieldDefaults.outlinedTextFieldColors(...)` with `OutlinedTextFieldDefaults.colors(...)`, renaming `backgroundColor` to `focusedContainerColor` / `unfocusedContainerColor`, `textColor` to `focusedTextColor` / `unfocusedTextColor`, `focusedIndicatorColor` / `unfocusedIndicatorColor`, and `focusedBorderColor` / `unfocusedBorderColor`. |
| `DropdownMenuItem(onClick) { ... }` | `DropdownMenuItem(text = { ... }, onClick = ...)` | Move the trailing content lambda into the `text` slot; move leading or trailing icons into `leadingIcon` and `trailingIcon`. Preserve explicit `contentPadding` if passed; otherwise adopt M3 defaults. |
| `ExposedDropdownMenuBox` | `ExposedDropdownMenuBox` | Add `@OptIn(ExperimentalMaterial3Api::class)` if required by the project's Material 3 version. Pass `Modifier.menuAnchor(ExposedDropdownMenuAnchorType.PrimaryNotEditable)` (or `PrimaryEditable`) on M3 `1.4+`, `MenuAnchorType` on M3 `1.3.x`, or parameterless `Modifier.menuAnchor()` on M3 `1.2.x`. |
| `Button`, `OutlinedButton`, `TextButton` | Same names in `androidx.compose.material3` | Preserve any explicit `contentPadding`, `shape`, `colors`, or `elevation` overrides. Rename `backgroundColor` and `disabledBackgroundColor` to `containerColor` and `disabledContainerColor` in `ButtonDefaults.buttonColors(...)`, `outlinedButtonColors(...)`, and `textButtonColors(...)`, and replace `ButtonDefaults.elevation(...)` with `ButtonDefaults.buttonElevation(...)`. When omitted, adopt M3 button defaults. |
| `FloatingActionButton` / `ExtendedFloatingActionButton` | `FloatingActionButton` / `ExtendedFloatingActionButton` | Rename explicit `backgroundColor` to `containerColor` on both FABs. For text-only `ExtendedFloatingActionButton` without an icon, use the content lambda overload instead of passing an empty `icon` lambda. |
| `LinearProgressIndicator(progress = p)` | `LinearProgressIndicator(progress = { p })` | Wrap `progress` in a lambda (`() -> Float`). Rename `backgroundColor` to `trackColor` when explicitly set. If `p` came from a `@Composable` call, hoist that call before the lambda. Adopt M3 indicator defaults when `strokeCap` or `trackColor` was omitted. |
| `CircularProgressIndicator(progress = p)` | `CircularProgressIndicator(progress = { p })` | Wrap `progress` in a lambda (`() -> Float`). Rename explicit `backgroundColor` to `trackColor`. Adopt M3 defaults when `strokeCap` or `trackColor` was omitted; preserve explicit overrides. |
| `TopAppBar(title, backgroundColor, contentColor, elevation)` | `TopAppBar(title, colors, ...)` | Move any freeform `content` lambda into `title`, and add `@OptIn(ExperimentalMaterial3Api::class)` if required by the project's Material 3 version. Replace nullable `navigationIcon = null` (or nullable wrapper lambdas) with `{}` because M3 requires non-nullable `navigationIcon: @Composable () -> Unit = {}`. Map explicit `backgroundColor` and `contentColor` into `TopAppBarDefaults.topAppBarColors(containerColor = ..., titleContentColor = ..., navigationIconContentColor = ..., actionIconContentColor = ...)`. Remove `elevation`. When `backgroundColor` and `windowInsets` were omitted, adopt M3 `TopAppBar` defaults, and check for an adjacent manual status bar `Spacer` (`windowInsetsTopHeight(WindowInsets.statusBars)`) that double-pads top insets. |
| `TabRow`, `ScrollableTabRow`, and `TabRowDefaults.Indicator` | `SecondaryTabRow`, `SecondaryScrollableTabRow`, and `TabRowDefaults.SecondaryIndicator` | Replace M2 `TabRowDefaults.Indicator` with `TabRowDefaults.SecondaryIndicator`, and add `@OptIn(ExperimentalMaterial3Api::class)` if required by the project's Material 3 version. Update custom `indicator` lambdas from `(List<TabPosition>) -> Unit` to `TabIndicatorScope.() -> Unit` using `Modifier.tabIndicatorOffset(selectedTabIndex)`. Preserve explicit indicator `height` and `color` overrides; otherwise adopt M3 defaults. Leave pre-existing M3 `TabRow` unchanged. |
| `Snackbar(backgroundColor, elevation)` | `Snackbar(containerColor)` | Rename explicit `backgroundColor` to `containerColor` and remove the dropped `elevation` parameter. |
| `AlertDialog(buttons = { ... })` | `AlertDialog(confirmButton = { ... }, dismissButton = { ... })` | Split M2 `buttons` into `confirmButton` and `dismissButton`. Rename explicit `backgroundColor` to `containerColor`, and map explicit `contentColor` to `titleContentColor` and `textContentColor`. |
| `Checkbox`, `RadioButton`, `Switch`, `Slider` | Same component names in `androidx.compose.material3` | Update breaking `*Defaults.colors(...)` parameters: split `disabledColor` into `disabledCheckedColor` / `disabledUncheckedColor` (`CheckboxDefaults.colors`) and `disabledSelectedColor` / `disabledUnselectedColor` (`RadioButtonDefaults.colors`), and replace `checkedTrackAlpha` / `uncheckedTrackAlpha` (`SwitchDefaults.colors`) by applying `.copy(alpha = ...)` directly to track colors; omit to adopt M3 defaults. On M3 `1.5.0+`, stateless `Slider(value, onValueChange)` is deprecated: hoist `val sliderState = rememberSliderState(value, steps, trackRange = valueRange)`, update `sliderState.value = it` inside `onValueChange` alongside any existing callback, and sync external `value` updates when `!sliderState.isDragging` (or hoist `SliderState` into the caller). |

## 4. Expected Material 3 visual changes

Because Material 3 defaults are adopted where the M2 code did not specify
overrides, flag these expected visual updates for human review:

- Updated default button padding (`24.dp` horizontal on filled and outlined buttons, `12.dp` on text buttons), `40.dp` height, and pill-shaped corners.
- Updated `TopAppBar` height (`64.dp`), edge-to-edge system bar `windowInsets`, surface container styling, and removal of the default `4.dp` shadow.
- Updated `Card` shape and container tones, `Divider` (`outlineVariant`) color, progress indicator rounded caps and stop indicator, and `3.dp` tab indicator height.
- Updated Material 3 typography scale, state layers, and control internals (`Checkbox`, `RadioButton`, `Switch`).