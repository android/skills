## 1. GlanceWearWidget and GlanceWearWidgetService

Every Wear OS widget requires two classes:

1. A `GlanceWearWidget` subclass overriding `provideWidgetData(context, params)` and returning a `WearWidgetDocument`.
2. A `GlanceWearWidgetService` subclass annotated with `@AssociateWithGlanceWearWidget` so build tools, linters, and `GlanceWearWidgetManager` resolve the widget provider statically without reflective instantiation.

```kotlin
import android.content.Context
import androidx.compose.remote.creation.compose.layout.RemoteBox
import androidx.compose.remote.creation.compose.modifier.RemoteModifier
import androidx.compose.remote.creation.compose.modifier.background
import androidx.compose.remote.creation.compose.modifier.fillMaxSize
import androidx.compose.remote.creation.compose.state.rc
import androidx.compose.ui.graphics.Color
import androidx.glance.wear.AssociateWithGlanceWearWidget
import androidx.glance.wear.GlanceWearWidget
import androidx.glance.wear.GlanceWearWidgetService
import androidx.glance.wear.WearWidgetData
import androidx.glance.wear.WearWidgetDocument
import androidx.glance.wear.core.ContainerInfo
import androidx.glance.wear.core.WearWidgetParams


@AssociateWithGlanceWearWidget(MyWidget::class)
class MyWidgetService : GlanceWearWidgetService() {
    override val widget: GlanceWearWidget = MyWidget()
}

class MyWidget : GlanceWearWidget() {
    override suspend fun provideWidgetData(
        context: Context,
        params: WearWidgetParams,
    ): WearWidgetData {
        val isLarge = params.containerType == ContainerInfo.CONTAINER_TYPE_LARGE
        return WearWidgetDocument(
            background = {
                RemoteBox(
                    modifier =
                        RemoteModifier.fillMaxSize()
                            .background(Color(0xFF1C1B1F).rc)
                )
            }
        ) {
            MyWidgetContent(isLarge = isLarge)
        }
    }
}
```

## 2. AndroidManifest.xml registration

Register the `GlanceWearWidgetService` subclass in
`app/src/main/AndroidManifest.xml`. The `<service>` tag **MUST** declare the
`com.google.android.wearable.permission.BIND_TILE_PROVIDER` permission and the
`androidx.glance.wear.action.BIND_WIDGET_PROVIDER` intent filter. Include the
`androidx.glance.wear.widget.provider` `<meta-data>` pointing to the `@xml/`
provider configuration file:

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

## 3. Provider XML (`res/xml/<widget_name>_info.xml`)

Create the `<wearwidget-provider>` XML resource in `app/src/main/res/xml/`
declaring `SMALL` and `LARGE` `<container>` elements with `@drawable/` picker
preview images:

```xml
<wearwidget-provider
    xmlns:android="http://schemas.android.com/apk/res/android"
    label="@string/app_name"
    description="@string/app_name"
    preferredType="LARGE">
    <container
        type="SMALL"
        previewImage="@drawable/my_widget_preview_small" />
    <container
        type="LARGE"
        previewImage="@drawable/my_widget_preview_large" />
</wearwidget-provider>
```

## 4. Migrating a legacy ProtoLayout TileService

When migrating a legacy `androidx.wear.tiles.TileService` (or
`Material3TileService`) to a Glance Wear widget:

1. **Choose a migration strategy** :
   - **Dual-service coexistence (default for apps supporting Wear OS 6 and
     earlier or non-partial-height Wear OS 7 watches)** : Keep the existing `TileService` class, its manifest `<service>` entry, and required ProtoLayout dependencies so older watches and non-partial-height Wear OS 7 devices continue serving the tile with zero tile loss. Register a new `GlanceWearWidgetService` with `BIND_WIDGET_PROVIDER` only and set `group="<FullyQualifiedLegacyTileService>"` on `<wearwidget-provider>`. Because `TileService` defaults its group to its own fully qualified class name, add `<meta-data android:name="androidx.wear.tiles.GROUP">` on the legacy `<service>` only when using a custom group name. Wear OS 7+ partial-height hosts deduplicate both services and migrate the user's carousel slot automatically.
   - **Single-service in-place compatibility replacement (when consolidating on
     one service while preserving Wear OS 4-6 carousel slots)** : Replace the `TileService` class in place with a `GlanceWearWidgetService` using the **exact same fully qualified class name** so Wear OS 4-6 keeps the user's existing carousel slot on upgrade. Declare **both** `androidx.glance.wear.action.BIND_WIDGET_PROVIDER` and `androidx.wear.tiles.action.BIND_TILE_PROVIDER`, retain `androidx.wear.tiles.PREVIEW`, set `group` on `<wearwidget-provider>` to that same class name, and add `<meta-data>` entries for `tiles_schema_major_version` (`1`) and `tiles_schema_minor_version` (`600`) so hosts with renderer versions earlier than `1.6` don't bind it. Wear OS 3 watches and devices on renderer versions earlier than `1.6` lose the tile on upgrade.
   - **Widget-only replacement (only when explicitly requested or targeting
     partial-height Wear OS 7+ devices exclusively)** : Remove the legacy `TileService` class and replace its `<service>` registration (`BIND_TILE_PROVIDER` and `androidx.wear.tiles.PREVIEW`) in `app/src/main/AndroidManifest.xml` with the `GlanceWearWidgetService` declaration. Remove unused `androidx.wear.tiles` and `androidx.wear.protolayout.*` dependencies from `app/build.gradle.kts` only after confirming no other tiles, previews, or source sets depend on them.
2. **Add rectangular widget picker PNGs alongside existing assets** : Don't delete existing `res/drawable*/` image assets such as legacy tile preview PNGs. Add new `448x168` and `464x288` `res/drawable-nodpi/` widget picker PNGs depicting the migrated widget's actual UI layout, such as contact avatar badges with initials and a bottom action button. **NEVER** render generic `"Small"` or `"Large"` text labels as preview images.
3. **Verify compilation and lint** : Keep existing Android and Kotlin Gradle plugin configurations intact unless upgrading for AGP 9.1.0+ compatibility. Run `./gradlew :app:assembleDebug` and `./gradlew :app:lintDebug` to confirm the project compiles and passes widget lint without deleting unrelated app features.