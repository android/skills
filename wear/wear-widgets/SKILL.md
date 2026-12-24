---
name: wear-widgets
description: Creates, migrates, updates, and verifies Wear OS widgets using Glance
  Wear and Remote Compose in an Android project. Use this skill when implementing
  GlanceWearWidget, GlanceWearWidgetService, WearWidgetDocument, Remote Compose UI
  primitives (RemoteColumn, RemoteRow, RemoteBox, RemoteText, RemoteImage, RemoteButton),
  local state with MutableRemoteInt and valueChangeAction, click actions with rememberPendingIntentAction,
  widget provider XML containers (SMALL and LARGE), rectangular widget picker PNG
  previews, or migrating legacy ProtoLayout TileService tiles to Wear OS widgets.
  Don't use for mobile home screen AppWidgetProvider or GlanceAppWidget implementations,
  watch face complications, or full-screen Wear OS activities.
license: Complete terms in LICENSE.txt
metadata:
  author: Google LLC
  last-updated: '2026-12-22'
  keywords:
  - Wear OS
  - Widgets
  - GlanceWearWidget
  - Remote Compose
  - TileService
---

Wear OS widgets use `androidx.glance.wear` (`GlanceWearWidget` and
`GlanceWearWidgetService`) with `androidx.compose.remote` (Remote Compose).
The app builds a UI and state document, then sends it to the watch host
process to render.

## Prerequisites and setup

1. **Resolve library versions** : Find the latest versions of `{GLANCE_WEAR_VERSION}` (`androidx.glance.wear`), `{COMPOSE_REMOTE_VERSION}` (`androidx.compose.remote`), and `{WEAR_COMPOSE_REMOTE_VERSION}` (`androidx.wear.compose.remote`). Include `-alpha`, `-beta`, or `-rc` releases when no stable version exists yet. Use a dependency lookup tool if one is available, or read Google Maven metadata ([Glance Wear](https://dl.google.com/dl/android/maven2/androidx/glance/wear/wear/maven-metadata.xml), [Compose Remote](https://dl.google.com/dl/android/maven2/androidx/compose/remote/remote-creation-compose/maven-metadata.xml), [Wear Compose Remote](https://dl.google.com/dl/android/maven2/androidx/wear/compose/remote/remote-material3/maven-metadata.xml)). Avoid running `./gradlew dependencies` just to look up versions.
2. **Configure SDK and Gradle** : Ask before changing repo-wide Gradle files unless the user asked for widget setup or migration. Set `compileSdk = 37` or higher and enable `buildFeatures { compose = true }`. Leave existing AGP and Kotlin plugin declarations alone unless the developer confirms an upgrade to AGP 9.1.0 or higher.

```kotlin
dependencies {
    implementation("androidx.glance.wear:wear:{GLANCE_WEAR_VERSION}")
    implementation("androidx.glance.wear:wear-core:{GLANCE_WEAR_VERSION}")
    implementation("androidx.glance.wear:wear-tooling-preview:{GLANCE_WEAR_VERSION}")
    implementation("androidx.compose.remote:remote-creation-compose:{COMPOSE_REMOTE_VERSION}")
    implementation("androidx.compose.remote:remote-creation:{COMPOSE_REMOTE_VERSION}")
    implementation("androidx.compose.remote:remote-core:{COMPOSE_REMOTE_VERSION}")
    implementation("androidx.compose.remote:remote-tooling-preview:{COMPOSE_REMOTE_VERSION}")
    implementation("androidx.wear.compose.remote:remote-material3:{WEAR_COMPOSE_REMOTE_VERSION}")
}
```

We verified these steps against `androidx.glance.wear` `1.0.0-alpha24`,
`androidx.compose.remote` `1.0.0-alpha25`, and `androidx.wear.compose.remote`
`1.0.0-alpha17`. Because these libraries are pre-release, newer versions may
rename or remove APIs. Trust compiler errors and resolved library signatures
over older examples. Downgrade to the verified versions only if a breaking
change blocks you and the developer agrees.

## Workflow and references

First, scan the module for existing `TileService` or `GlanceWearWidget` classes,
`<service>` entries in `AndroidManifest.xml`, and `@drawable/` preview files. On
unfamiliar projects, run `./gradlew :app:assembleDebug` to confirm the baseline
builds before editing.

| Task or API surface | Reference guide |
|---|---|
| `GlanceWearWidget`, `GlanceWearWidgetService`, `@AssociateWithGlanceWearWidget`, `AndroidManifest.xml`, `<wearwidget-provider>`, config activities, R8 rules, `TileService` migration | [Widget service and manifest reference](references/widget-service-and-manifest.md) |
| `RemoteBox`, `RemoteColumn`, `RemoteRow`, `RemoteText`, `RemoteImage`, `SMALL`/`LARGE` layouts, unmasked full-bleed backgrounds, 400 KB payload cap | [Remote Compose layouts reference](references/remote-compose-layouts.md) |
| `RemoteButton`, `MutableRemoteInt`, `valueChangeAction`, `rememberPendingIntentAction`, safe `triggerUpdate*` refreshes, avoiding `continuousSeconds` idle drain | [State and actions reference](references/state-and-actions.md) |
| `WearWidgetPreview` (`Squircle`/`Round`/`Rectangular`), `res/drawable-nodpi/` picker PNGs (`448x168` SMALL, `464x288` LARGE), Robolectric `captureRawContent` tests | [Previews and testing reference](references/previews-and-testing.md) |

Core service and manifest wiring:

```kotlin
// WRONG: Mobile GlanceAppWidget API (don't use on Wear OS)
class BrokenWidget : GlanceAppWidget() {
    override suspend fun provideGlance(context: Context, id: GlanceId) {}
}

// CORRECT: Wear OS GlanceWearWidget + GlanceWearWidgetService
@AssociateWithGlanceWearWidget(MyWidget::class)
class MyWidgetService : GlanceWearWidgetService() {
    override val widget: GlanceWearWidget = MyWidget()
}

class MyWidget : GlanceWearWidget() {
    override suspend fun provideWidgetData(
        context: Context,
        params: WearWidgetParams,
    ): WearWidgetData =
        WearWidgetDocument(
            background = {
                RemoteBox(
                    modifier =
                        RemoteModifier.fillMaxSize()
                            .background(Color(0xFF1C1B1F).rc)
                )
            }
        ) {
            MyWidgetContent(params = params)
        }
}
```

```xml
<service
    android:name=".snippets.widget.skill.MyWidgetService"
    android:exported="true"
    android:permission="com.google.android.wearable.permission.BIND_TILE_PROVIDER">
    <intent-filter>
        <action android:name="androidx.glance.wear.action.BIND_WIDGET_PROVIDER" />
    </intent-filter>
    <meta-data
        android:name="androidx.glance.wear.widget.provider"
        android:resource="@xml/my_widget_info" />
</service>
```

## Key gotchas

- **State runs in the watch host** : Client Compose state (`mutableStateOf`, `mutableIntStateOf`) and normal click lambdas cannot recompose on tap. Use `remember { MutableRemoteInt(...) }` with `valueChangeAction`, and wrap values with `.rs`, `.rc`, `.rdp`, and `.ri`. Call zero-argument `remoteInt.toRemoteString()` as a member method; import the top-level extension only for `DecimalFormat` overloads.
- **Pass a lambda for PendingIntents** : Always pass a `(Context) ->
  PendingIntent` lambda to `rememberPendingIntentAction { ctx -> ... }`, not a bare `PendingIntent`.
- **Use Wear widget base classes** : Extend `GlanceWearWidget` and `GlanceWearWidgetService`. Avoid mobile `GlanceAppWidget`, `AppWidgetProvider`, and deprecated `GlanceTileService`. Keep a legacy `TileService` only when migrating with backward compatibility.
- **Keep backgrounds unclipped and small** : Put full-bleed images in `WearWidgetDocument`'s `background` slot without `CircleShape` or `RoundedCornerShape` clipping. The host clips the edges to match the watch. Downscale bitmaps so serialized payloads stay under 300 KB (Glance throws `WearWidgetContentTooLargeException` over 400 KB).
- **Use real rectangular picker PNGs** : Save unmasked PNGs in `res/drawable-nodpi/` (`448x168` for `SMALL`, `464x288` for `LARGE`) showing real widget UI. Avoid 1:1 tile previews and solid-color placeholders.
- **Protect release builds and push updates** : Add R8 keep rules for `@AssociateWithGlanceWearWidget` and `GlanceWearWidget` subclasses in `proguard-rules.pro`. Reuse one singleton widget instance for `triggerUpdate*` calls, serialize concurrent pushes, and run them on an app-level scope or `WorkManager`. See [Widget service and manifest reference](references/widget-service-and-manifest.md) and [State and actions reference](references/state-and-actions.md).

## Verification

1. Run `./gradlew :app:assembleDebug` to verify compilation, manifest merging, and `<wearwidget-provider>` resources.
2. Run `./gradlew :app:lintDebug` to run bundled `androidx.glance.wear.lint` checks and fix all reported widget errors.
3. Run `./gradlew :app:testDebugUnitTest` when unit tests exist or are added. Use `provideWidgetData` and `captureRawContent` to verify serialization.
