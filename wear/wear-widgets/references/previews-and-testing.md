## 1. Composable preview suites (`androidx.glance.wear.tooling.preview`)

Import `WearWidgetPreview`, `SquircleAllWidgetPreviewParams`,
`RoundAllWidgetPreviewParams`, and `RectangularAllWidgetPreviewParams` from
`androidx.glance.wear.tooling.preview` (not `androidx.glance.wear.testing`).
Add `@Preview` functions that call `WearWidgetPreview(widget, params)`.

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.tooling.preview.PreviewParameter
import androidx.glance.wear.core.WearWidgetParams
import androidx.glance.wear.tooling.preview.RectangularAllWidgetPreviewParams
import androidx.glance.wear.tooling.preview.RoundAllWidgetPreviewParams
import androidx.glance.wear.tooling.preview.SquircleAllWidgetPreviewParams
import androidx.glance.wear.tooling.preview.WearWidgetPreview

@Preview(
    name = "Squircle",
    device = "spec:width=1000dp,height=1000dp,dpi=320",
)
@Composable
fun MyWidgetSquirclePreview(
    @PreviewParameter(SquircleAllWidgetPreviewParams::class)
    params: WearWidgetParams,
) {
    WearWidgetPreview(MyWidget(), params)
}

@Preview(
    name = "Round",
    device = "spec:width=1000dp,height=1000dp,dpi=320",
)
@Composable
fun MyWidgetRoundPreview(
    @PreviewParameter(RoundAllWidgetPreviewParams::class)
    params: WearWidgetParams,
) {
    WearWidgetPreview(MyWidget(), params)
}

@Preview(
    name = "Widget Preview Asset",
    device = "spec:width=1000dp,height=1000dp,dpi=320",
)
@Composable
fun MyWidgetCatalogPreview(
    @PreviewParameter(RectangularAllWidgetPreviewParams::class)
    params: WearWidgetParams,
) {
    WearWidgetPreview(MyWidget(), params)
}
```

## 2. Widget picker preview PNGs (`res/drawable-nodpi/`)

Render the `RectangularAllWidgetPreviewParams` `@Preview` at
`device = "spec:width=1000dp,height=1000dp,dpi=320"` using Android Studio Design
or CLI preview tools. Save unmasked PNGs in `app/src/main/res/drawable-nodpi/`
so Android does not scale them by density:

- `SMALL` (`CONTAINER_TYPE_SMALL`, `224x84` dp at 320 dpi): **`448x168` px** (aspect ratio `2.67`).
- `LARGE` (`CONTAINER_TYPE_LARGE`, `232x144` dp at 320 dpi): **`464x288` px** (aspect ratio `1.61`).
- Show the widget's real UI (titles, values, icons, buttons, and background). Avoid solid placeholders, blank boxes, and 1:1 (`400x400`) tile previews.

## 3. Robolectric unit testing (`provideWidgetData` and `captureRawContent`)

In JUnit 4 + Robolectric tests, call `widget.provideWidgetData(context, params)`
followed by `data.captureRawContent(context, params)` to verify Remote Compose
serialization and assert `rcDocument.size` stays under 300 KB. When a widget
depends on repositories, databases, or image loaders, test the
`GlanceWearWidget` subclass directly with fake or seeded dependencies rather
than an unseeded `GlanceWearWidgetService` so populated `SMALL`/`LARGE` layouts
and bitmap scaling---not just empty fallback states---are exercised. Add
`@SuppressLint("RestrictedApi")` to the test class while `WearWidgetParams` and
`captureRawContent` remain `@RestrictTo(LIBRARY_GROUP)` in alpha releases:

```kotlin
import android.annotation.SuppressLint
import android.content.Context
import androidx.glance.wear.core.ContainerInfo
import androidx.glance.wear.core.WearWidgetParams
import androidx.glance.wear.core.WidgetInstanceId
import androidx.test.core.app.ApplicationProvider
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

@SuppressLint("RestrictedApi")
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class MyWidgetTest {
    @Test
    fun provideWidgetData_serializesRemoteComposeDocument() = runBlocking {
        val context = ApplicationProvider.getApplicationContext<Context>()
        val widget = MyWidget()
        for (containerType in listOf(
            ContainerInfo.CONTAINER_TYPE_SMALL,
            ContainerInfo.CONTAINER_TYPE_LARGE,
        )) {
            val params = WearWidgetParams(
                instanceId = WidgetInstanceId(namespace = "test", id = 1),
                containerType = containerType,
                widthDp = 220f,
                heightDp = 120f,
                horizontalPaddingDp = 8f,
                verticalPaddingDp = 8f,
                cornerRadiusDp = 16f,
            )
            val data = widget.provideWidgetData(context, params)
            val rawContent = data.captureRawContent(context, params)
            assertNotNull(rawContent.rcDocument)
            assertTrue(rawContent.rcDocument.isNotEmpty())
        }
    }
}
```