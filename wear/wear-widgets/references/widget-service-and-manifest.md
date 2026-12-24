## 1. GlanceWearWidget and GlanceWearWidgetService

Every Wear OS widget needs two classes:

- A `GlanceWearWidget` subclass that overrides `provideWidgetData(context,
  params)` and returns a `WearWidgetDocument`.
- A `GlanceWearWidgetService` subclass annotated with `@AssociateWithGlanceWearWidget`. This annotation lets build tools, `:app:lintDebug`, and `GlanceWearWidgetManager` find the widget without instantiating the service.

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

## 2. AndroidManifest.xml, provider XML, and config activities

Register `GlanceWearWidgetService` in `app/src/main/AndroidManifest.xml` with:

- Permission: `com.google.android.wearable.permission.BIND_TILE_PROVIDER`.
- Intent action: `androidx.glance.wear.action.BIND_WIDGET_PROVIDER`.
- Metadata: `androidx.glance.wear.widget.provider` pointing to an `@xml/` `<wearwidget-provider>` file with `SMALL` and `LARGE` `<container>` entries.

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

- **Configuration activities** : If `<wearwidget-provider>` declares `configIntentAction`, add an exported `<activity>` in `AndroidManifest.xml` matching that action. Its `<intent-filter>` needs `android.intent.category.DEFAULT` and `com.google.android.clockwork.tiles.category.PROVIDER_CONFIG`. Without `PROVIDER_CONFIG`, the Wear OS Widget Editor crashes and `:app:lintDebug` reports an error.

## 3. R8 Full Mode keep rules for release builds

`GlanceWearWidgetManager` reads `@AssociateWithGlanceWearWidget` at runtime and
tracks widgets by their `GlanceWearWidget` class name. Under R8 Full Mode, R8
can strip that annotation and merge multiple `GlanceWearWidget` subclasses into
one class. That silently breaks `triggerUpdate*` in release builds.

Until the library ships consumer ProGuard rules, add these rules to
`app/proguard-rules.pro`:

- Keep runtime annotations: `-keepattributes RuntimeVisibleAnnotations`.
- Keep the annotation type and its `value()` member: `-keep @interface androidx.glance.wear.AssociateWithGlanceWearWidget { *; }`.
- Keep annotated services: `-keep @androidx.glance.wear.AssociateWithGlanceWearWidget class *`.
- Keep distinct widget subclasses and constructors: `-keep class * extends androidx.glance.wear.GlanceWearWidget` with `{ <init>(...); }`.

## 4. Migrating a legacy ProtoLayout TileService

Pick the migration path that fits the Wear OS versions you support:

- **Dual-service coexistence (default for Wear OS 6 and earlier, or
  non-partial-height Wear OS 7)** : Keep the legacy `TileService`, its manifest entry, and ProtoLayout dependencies so older watches keep working with no tile loss. Add a new `GlanceWearWidgetService` with `BIND_WIDGET_PROVIDER` only. On `<wearwidget-provider>`, set unprefixed `group="<FullyQualifiedLegacyTileService>"` (do not add `android:` or `app:`). Add `<meta-data android:name="androidx.wear.tiles.GROUP">` on the legacy `<service>` only if you use a custom group name. Wear OS 7+ partial-height hosts deduplicate both services and migrate the carousel slot automatically.
- **Single-service in-place replacement (one service while keeping Wear OS 4-6
  slots)** : Replace `TileService` in place with a `GlanceWearWidgetService` using the exact same fully qualified class name. Declare both `BIND_WIDGET_PROVIDER` and `BIND_TILE_PROVIDER`, and keep `androidx.wear.tiles.PREVIEW`. Set unprefixed `group` to that class name. Add `<meta-data>` entries with `android:name="tiles_schema_major_version"` (`1`) and `android:name="tiles_schema_minor_version"` (`600`). This stops renderer versions under `1.6` from binding the widget.
- **Widget-only replacement (only if asked, or targeting partial-height Wear OS
  7+ only)** : Remove `TileService` and its manifest entry. Remove unused `wear.tiles` and `protolayout` dependencies only after checking no other classes or tests still use them.

Keep existing `res/drawable*/` legacy tile preview assets when migrating. Add
new `448x168` and `464x288` `res/drawable-nodpi/` picker PNGs showing the real
widget UI rather than generic `"Small"` or `"Large"` text labels. Then run
`./gradlew :app:assembleDebug` and `./gradlew :app:lintDebug`.