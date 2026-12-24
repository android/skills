This guide covers Tier 1 migrations, including Silent Theme Mismatches and safe
M2/M3 theme bridges. It also covers `ContentAlpha`, 1:1 leaf swaps to
`androidx.compose.material3`, and ripple API updates.

## 1. Silent theme mismatch and theme boundary rule

Material 2 (`androidx.compose.material.MaterialTheme`) and Material 3
(`androidx.compose.material3.MaterialTheme`) read different `CompositionLocal`
instances. Rendering an M3 component under an M2-only theme causes it to fall
back to uncustomized M3 baseline colors and typography. Rendering an M2
component under an M3-only theme causes it to fall back to M2 purple baseline
colors.

Every M2 component MUST render under an M2 provision, and every M3 component
MUST render under an M3 provision. Theme wrappers and `CompositionLocalProvider`
overlays both count as provisions.

### Direction A: keeping an M2 Compose theme bridge while consumers remain

In this guide, an M2/M3 theme bridge means temporarily nesting an M2
`MaterialTheme` (or M2 `CompositionLocalProvider`) inside an M3 `MaterialTheme`
during incremental Compose migration (see the [M2 to M3 migration guide](https://developer.android.com/develop/ui/compose/designsystems/material2-material3)).
Do NOT use deprecated XML-to-Compose theme adapter libraries
(`accompanist-themeadapter-material`, `accompanist-themeadapter-material3`, or
`compose-theme-adapter*`).

Before removing an M2 `MaterialTheme(...)` or M2 `CompositionLocalProvider`
(such as `androidx.compose.material.LocalContentColor provides ...`):

1. Search the project for every M2 file that composes under that theme or overlay (both inside and outside the current module).
2. If any M2 consumer remains, or if callers outside the current module cannot be verified, keep the M2 provision nested inside the new M3 provision.
3. Add a `TODO` comment on the kept M2 provision stating it can be removed once all M2 consumers migrate.
4. Keep the `androidx.compose.material:material` Gradle dependency on the theme module while the bridge remains.

Use a fully qualified name (`androidx.compose.material.MaterialTheme` or
`androidx.compose.material.LocalContentColor`) or an import alias (`import
androidx.compose.material.MaterialTheme as M2MaterialTheme`) for the kept M2
provision so it does not collide with Material 3 `MaterialTheme`.

### Direction B: leaf code under an M2-only host theme

When migrating a leaf screen whose enclosing host theme provides only M2
`MaterialTheme`:

- **If the host theme is in scope:** Migrate the host theme first in the same change to `androidx.compose.material3.MaterialTheme(colorScheme = ...)` and keep the M2 `MaterialTheme` bridge nested inside per Direction A.
- **If the host theme is out of scope:** Leave the leaf screen unmigrated and report an order dependency naming the host theme file that MUST be migrated first.

## 2. Replacing ContentAlpha and LocalContentAlpha

Material 3 removed `ContentAlpha` and `LocalContentAlpha`. Replace them using
Material 3 semantic roles (`onSurfaceVariant` for medium-emphasis secondary text
on surfaces) or preserve explicit alpha overrides where custom alpha styling was
applied.

| Material 2 pattern | Material 3 replacement | Action to Take |
|---|---|---|
| `ContentAlpha.high` | `1.0f` or default `LocalContentColor.current` | Remove `.copy(alpha = ContentAlpha.high)` and use the base color directly. |
| `ContentAlpha.medium` | `MaterialTheme.colorScheme.onSurfaceVariant` (or `.copy(alpha = 0.6f)` for custom non-surface colors) | Use `onSurfaceVariant` for secondary text on surface backgrounds, or `.copy(alpha = 0.6f)` when preserving a custom base color. |
| `ContentAlpha.disabled` | `.copy(alpha = 0.38f)` | Apply `.copy(alpha = 0.38f)` on the base color (or rely on component disabled defaults). |
| `CompositionLocalProvider(LocalContentAlpha provides alpha) { ... }` | `CompositionLocalProvider(LocalContentColor provides LocalContentColor.current.copy(alpha = alpha)) { ... }` | Replace the provider with `androidx.compose.material3.LocalContentColor`. |
| `LocalContentColor.current.copy(alpha = LocalContentAlpha.current)` | `LocalContentColor.current` | Remove the redundant `.copy(...)` call after migrating the enclosing alpha provider. |

If the app uses a custom `CompositionLocal` palette and fills
`MaterialTheme.colorScheme` with placeholder debug colors (such as
`debugColors`), replace `ContentAlpha.medium` with
`LocalContentColor.current.copy(alpha = 0.6f)` instead of
`MaterialTheme.colorScheme.onSurfaceVariant` so debug colors do not leak into
text.

## 3. One-to-one leaf component swaps

These components keep the same parameter names in Material 3. Replace each
`androidx.compose.material.*` import with `androidx.compose.material3.*`:

| Component or API | Legacy M2 import | Material 3 import |
|---|---|---|
| `Text` | `androidx.compose.material.Text` | `androidx.compose.material3.Text` |
| `Icon` | `androidx.compose.material.Icon` | `androidx.compose.material3.Icon` |
| `IconButton` | `androidx.compose.material.IconButton` | `androidx.compose.material3.IconButton` |
| `DropdownMenu` | `androidx.compose.material.DropdownMenu` | `androidx.compose.material3.DropdownMenu` |
| `LocalContentColor` | `androidx.compose.material.LocalContentColor` | `androidx.compose.material3.LocalContentColor` |
| `LocalTextStyle` | `androidx.compose.material.LocalTextStyle` | `androidx.compose.material3.LocalTextStyle` |
| `ProvideTextStyle` | `androidx.compose.material.ProvideTextStyle` | `androidx.compose.material3.ProvideTextStyle` |
| `contentColorFor` | `androidx.compose.material.contentColorFor` | `androidx.compose.material3.contentColorFor` |

Preserve any explicit `modifier`, `color`, `tint`, `style`, or `offset`
arguments passed at the call site, and let omitted parameters use Material 3
defaults. Flag any `androidx.compose.material.icons.*` usages for migration to
Material Symbols vector drawables instead of keeping the unmaintained icon
artifacts long-term.

## 4. Ripple API migration

Material 3 components read ripple configuration from
`androidx.compose.material3` rather than `androidx.compose.material.ripple`.

| Legacy M2 ripple API | Material 3 replacement | Action to Take |
|---|---|---|
| `androidx.compose.material.ripple.rememberRipple(...)` | `androidx.compose.material3.ripple(...)` | Replace call with `ripple(bounded = ..., radius = ..., color = ...)`. |
| `androidx.compose.material.LocalRippleConfiguration` | `androidx.compose.material3.LocalRippleConfiguration` | Update import; keep M2 provision as a bridge if M2 children still render beneath it. |
| `androidx.compose.material.ripple.RippleTheme` | `androidx.compose.material3.RippleConfiguration` | Provide `LocalRippleConfiguration provides RippleConfiguration(color = ...)` (or `null` to disable ripple); add `@OptIn(ExperimentalMaterial3Api::class)` on M3 `1.3.x`--`1.4.x`. On M3 `1.5+`, `rippleAlpha` is deprecated; use `RippleConfiguration(focus = ..., color = ...)`, `LocalRippleThemeConfiguration` (for focus style), or `ripple(...)` indication flags instead. |
| `Modifier.clickable(indication = rememberRipple(), ...)` | `Modifier.clickable(...)` | Omit `indication` when default bounded ripple is wanted, because `MaterialTheme` supplies `LocalIndication`. |

`androidx.compose.material3.ripple(...)` and `LocalRippleConfiguration` require
Material 3 `1.3.0` or newer (Compose BOM `2024.09.00`+). On Material 3 `1.5.0+`,
`androidx.compose.material3:material3-ripple` replaces
`androidx.compose.material:material-ripple`. On Material 3 `1.2.x` projects
where the BOM is not bumped, use `LocalIndication.current` (or an M3
`IconButton` for unbounded icon targets) instead of calling
`androidx.compose.material3.ripple(...)`. When migrating custom `RippleTheme`
or `Indication` implementations, you MUST follow
[Migrate to Indication and Ripple APIs](https://developer.android.com/develop/ui/compose/touch-input/user-interactions/migrate-indication-ripple).