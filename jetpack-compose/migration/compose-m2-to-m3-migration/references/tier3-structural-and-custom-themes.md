This guide covers Tier 3 migrations: `ModalBottomSheetLayout`, `pullrefresh`,
`Scaffold` with `SnackbarHostState` or drawers, `BottomNavigation`,
`BottomSheetScaffold`, and custom app-wide Material 2 theme definitions.

## 1. ModalBottomSheetLayout to ModalBottomSheet

Material 2 `ModalBottomSheetLayout` wraps screen content as a parent container.
Material 3 `ModalBottomSheet` is a conditional sibling dialog rendered only
when the sheet is open.

1. Render the screen body directly without a parent sheet wrapper.
2. Replace `rememberModalBottomSheetState` with Material 3 `rememberModalBottomSheetState(skipPartiallyExpanded = ...)` from `androidx.compose.material3` (on M3 `1.5+`, `rememberBottomSheetState` uses `initialValue = SheetValue.Hidden` and `enabledValues` instead of `skipPartiallyExpanded`).
3. Track sheet visibility with a boolean state (such as `showBottomSheet`) or non-null selected item state.
4. Render `ModalBottomSheet(onDismissRequest = { showBottomSheet = false },
   sheetState = sheetState)` as a sibling inside `if (showBottomSheet) { ... }`.
5. Remove any M2 empty-sheet placeholder workarounds (such as `Spacer(Modifier.height(1.dp))` inside `sheetContent`), because M3 `ModalBottomSheet` is only composed while visible.
6. When hiding programmatically, call `sheetState.hide()` inside a coroutine and set `showBottomSheet = false` inside `invokeOnCompletion` when `!sheetState.isVisible`.
7. Annotate the calling composable with `@OptIn(ExperimentalMaterial3Api::class)` (replacing obsolete `@OptIn(ExperimentalMaterialApi::class)`).

| M2 `ModalBottomSheetLayout` parameter | M3 `ModalBottomSheet` equivalent | Action to Take |
|---|---|---|
| `sheetShape` | `shape` | Rename parameter when explicitly set; omit to adopt M3 sheet shape. |
| `sheetBackgroundColor` | `containerColor` | Rename parameter when explicitly set; omit to adopt M3 surface container. |
| `sheetContentColor` | `contentColor` | Rename parameter when explicitly set; use `contentColorFor(containerColor)` if derived from container color. |
| `scrimColor` | `scrimColor` | Preserve explicit override if set; omit to adopt M3 scrim. |
| `sheetElevation` | `tonalElevation` | Preserve explicit override if needed; otherwise adopt M3 defaults. |
| Drag handle | `dragHandle` | Adopt M3's default drag handle unless the app explicitly disables it (`dragHandle = null`). |

## 2. PullRefresh to PullToRefreshBox

Material 2 `androidx.compose.material.pullrefresh.*`
(`rememberPullRefreshState`, `Modifier.pullRefresh`, `PullRefreshIndicator`) is
replaced by Material 3 `PullToRefreshBox`
(`androidx.compose.material3.pulltorefresh`), which requires Material 3 `1.3.0`
or newer (Compose BOM `2024.09.00`+). On Material 3 `1.2.x` projects, upgrade
the Compose BOM first or leave `pullrefresh` on Material 2 until upgraded.

1. Remove `rememberPullRefreshState`, `Modifier.pullRefresh(state)`, and the manual `PullRefreshIndicator` overlay inside `Box`.
2. Wrap the scrollable content directly in `PullToRefreshBox(isRefreshing =
   isRefreshing, onRefresh = onRefresh, modifier = modifier) { ... }`.
3. If custom indicator colors were set on `PullRefreshIndicator`, hoist `val state = rememberPullToRefreshState()`, pass `state = state` to `PullToRefreshBox`, and pass a custom `indicator` lambda using `PullToRefreshDefaults.Indicator(state = state, isRefreshing = isRefreshing,
   modifier = Modifier.align(Alignment.TopCenter), containerColor = ..., color =
   ...)` (use `PullToRefreshDefaults.IndicatorBox` for custom shapes).
4. Annotate the calling composable with `@OptIn(ExperimentalMaterial3Api::class)` if required by the project's Material 3 version.

## 3. Scaffold, SnackbarHostState, and drawers

Material 3 `Scaffold` removes `ScaffoldState` and `drawerContent`.

| M2 `Scaffold` feature | M3 replacement | Action to Take |
|---|---|---|
| `rememberScaffoldState()` | `remember { SnackbarHostState() }` | Create `SnackbarHostState` directly and pass `snackbarHost = { SnackbarHost(hostState = snackbarHostState) }`. |
| `scaffoldState.snackbarHostState.showSnackbar(...)` | `snackbarHostState.showSnackbar(...)` | Call `showSnackbar` on the standalone `SnackbarHostState`. |
| `backgroundColor` | `containerColor` | Rename parameter when explicitly set; omit to adopt M3 background default. |
| `drawerContent`, `drawerState` | `ModalNavigationDrawer` | Wrap `Scaffold` inside `ModalNavigationDrawer(drawerState = rememberDrawerState(DrawerValue.Closed), drawerContent = { ModalDrawerSheet { ... } })`. |
| `Scaffold` content lambda `innerPadding` | `Modifier.padding(innerPadding)` | Apply `innerPadding` to the content container so top bars and bottom bars do not overlap content. |
| `SnackbarData` in custom `SnackbarHost` | `SnackbarData` + `SnackbarVisuals` | Update `data.message`, `data.actionLabel`, and `data.duration` to `data.visuals.message`, `data.visuals.actionLabel`, and `data.visuals.duration`. |

For `SwipeToDismiss` (`rememberDismissState`, `DismissDirection`,
`DismissValue`), migrate to `SwipeToDismissBox`
(`rememberSwipeToDismissBoxState`, `SwipeToDismissBoxValue.Settled`,
`StartToEnd`, `EndToStart`, `enableDismissFromStartToEnd`,
`enableDismissFromEndToStart`, `backgroundContent`, and `content`). Add
`@OptIn(ExperimentalMaterial3Api::class)` if required by the project's Material
3 version. On Material 3 `1.4+`, move M2 `confirmStateChange` dismiss actions
to `SwipeToDismissBox(onDismiss = ...)` (`confirmValueChange` is deprecated on
M3 `1.4+`; use `confirmValueChange` only on M3 `1.2.x`--`1.3.x`). Guard
`dismissState.requireOffset()` against pre-layout calls (for example, using
`runCatching { ... }`) so initial composition does not throw
`IllegalStateException`.

## 4. BottomNavigation, BottomSheetScaffold, and no-equivalent containers

- **`BottomNavigation` and `BottomNavigationItem`:** Replace with `androidx.compose.material3.NavigationBar` and `NavigationBarItem` (see [Bottom navigation and the navigation bar](https://developer.android.com/develop/ui/compose/designsystems/material2-material3#bottom-navigation)). Rename explicit `backgroundColor` to `containerColor` and `elevation` to `tonalElevation` on `NavigationBar`. Move explicit `selectedContentColor` and `unselectedContentColor` into `NavigationBarItemDefaults.colors(...)`; omit color overrides to adopt Material 3 defaults.
- **`BottomSheetScaffold`:** Replace with `androidx.compose.material3.BottomSheetScaffold` and `rememberBottomSheetScaffoldState` (annotating with `@OptIn(ExperimentalMaterial3Api::class)`). Rename explicit `sheetBackgroundColor` to `sheetContainerColor`, `backgroundColor` to `containerColor`, `sheetGesturesEnabled` to `sheetSwipeEnabled`, and `sheetElevation` to `sheetShadowElevation` or `sheetTonalElevation`. Map `BottomSheetValue.Collapsed` to `SheetValue.PartiallyExpanded` (using `rememberStandardBottomSheetState` on M3 `< 1.5` or `rememberBottomSheetState` on M3 `1.5+`), and move removed `floatingActionButton` slots into content or a nested `Scaffold`.
- **`Modifier.swipeable` (`SwipeableState`):** Material 3 has no `swipeable` equivalent; migrate to `androidx.compose.foundation.gestures.anchoredDraggable` (`AnchoredDraggableState`).
- **No 1:1 Material 3 equivalent (`BackdropScaffold`, `BottomDrawer`):** Both components require a UX and layout change (`BackdropScaffold` to `Scaffold` or `BottomSheetScaffold`; `BottomDrawer` to `ModalBottomSheet`; see [Components and layouts](https://developer.android.com/develop/ui/compose/designsystems/material2-material3#components-and)). Ask the user to confirm the target layout before replacing the container. In non-interactive sessions, keep the container on M2 and report the required UX decision. Until confirmed, leave only the container and its inner M2 children on `androidx.compose.material`, while still migrating unrelated sibling composables outside the container in the same file to `androidx.compose.material3`.

## 5. Custom app-wide M2 themes

When migrating a custom theme defining `lightColors(...)`, `darkColors(...)`,
`Typography(...)`, or `Shapes(...)`:

1. Replace `androidx.compose.material.lightColors` and `darkColors` with `androidx.compose.material3.lightColorScheme` and `darkColorScheme`.
2. **Generate a complete tonal `ColorScheme`:** There is no 1:1 role mapping between Material 2 `Colors` and Material 3 `ColorScheme` (see [Color in the
   M2 to M3 migration guide](https://developer.android.com/develop/ui/compose/designsystems/material2-material3#color)). Setting only M2 brand colors while leaving other M3 roles (`primaryContainer`, `onPrimaryContainer`, `surfaceContainer*`, `surfaceVariant`, `outline`) on M3 defaults mixes brand colors with M3's baseline purple palette and risks contrast issues.
   - Generate a complete light and dark `ColorScheme` with Material Theme Builder (mapping M2 `primary` to Primary, `primaryVariant` to Secondary, `secondary` to Tertiary, and `surface`/`background` to Neutral), or configure Material 3 dynamic color with `dynamicLightColorScheme` and `dynamicDarkColorScheme` on Android 12+.
   - If a full Theme Builder palette is not yet available during an automated code migration, map explicitly configured M2 brand colors into `lightColorScheme` and `darkColorScheme` only as a temporary compile-safe step, and flag the theme in the visual verification checklist so the developer generates a complete tonal `ColorScheme` before shipping.
3. Migrate custom `androidx.compose.material.Typography(...)` overrides to `androidx.compose.material3.Typography(...)` on the mapped semantic slots (see `tier2-pure-m2-tokens-and-components`), letting uncustomized slots adopt Material 3 defaults.
4. Migrate custom `androidx.compose.material.Shapes(...)` overrides to `androidx.compose.material3.Shapes(...)` (`small`, `medium`, `large`), letting uncustomized slots adopt Material 3 shape defaults.
5. Wrap the root composition in `androidx.compose.material3.MaterialTheme(
   colorScheme = ..., typography = ..., shapes = ...)`. Keep the M2 `MaterialTheme` nested inside as a Compose bridge if any M2 consumers remain (see `tier1-hybrid-and-theme-mismatch`).