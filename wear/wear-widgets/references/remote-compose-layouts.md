Remote Compose uses `@RemoteComposable` containers and modifiers from
`androidx.compose.remote.creation.compose.*` and Material 3 components from
`androidx.wear.compose.remote.material3.*`.

## 1. Adaptive container sizing (`SMALL` versus `LARGE`)

Check `params.containerType` in `provideWidgetData` to tell
`ContainerInfo.CONTAINER_TYPE_SMALL` (`1x1` cards) from
`ContainerInfo.CONTAINER_TYPE_LARGE` (`2x1` cards). Adjust density, padding,
row count, and text sizes for each size:

```kotlin
import androidx.compose.remote.creation.compose.layout.RemoteAlignment
import androidx.compose.remote.creation.compose.layout.RemoteArrangement
import androidx.compose.remote.creation.compose.layout.RemoteColumn
import androidx.compose.remote.creation.compose.layout.RemoteComposable
import androidx.compose.remote.creation.compose.modifier.RemoteModifier
import androidx.compose.remote.creation.compose.modifier.fillMaxSize
import androidx.compose.remote.creation.compose.modifier.padding
import androidx.compose.remote.creation.compose.state.rc
import androidx.compose.remote.creation.compose.state.rdp
import androidx.compose.remote.creation.compose.state.rs
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.wear.compose.remote.material3.RemoteText

@RemoteComposable
@Composable
fun AdaptiveCardContent(
    isLarge: Boolean,
    title: String,
    subtitle: String,
) {
    RemoteColumn(
        modifier = RemoteModifier.fillMaxSize()
            .padding(if (isLarge) 12.rdp else 6.rdp),
        verticalArrangement = RemoteArrangement.Center,
        horizontalAlignment = RemoteAlignment.CenterHorizontally,
    ) {
        RemoteText(
            text = title.rs,
            color = Color(0xFFE6E1E5).rc,
        )
        if (isLarge) {
            RemoteText(
                text = subtitle.rs,
                color = Color(0xFFD0BCFF).rc,
                modifier = RemoteModifier.padding(top = 4.rdp),
            )
        }
    }
}
```

## 2. Unmasked full-bleed background images

1. Decode the drawable in `provideWidgetData` and downscale large bitmaps first while preserving the aspect ratio (for example, with `BitmapFactory.Options.inSampleSize` or proportional `Bitmap.createScaledBitmap` using `maxOf(width, height)` rather than forcing equal width and height). Glance warns over 300 KB and throws `WearWidgetContentTooLargeException` over 400 KB.
2. Pass the background to `WearWidgetDocument`'s `background` slot instead of inside the padded `content` lambda. Convert the bitmap with `RemoteImageBitmap` (`bitmap.asImageBitmap`) and draw it with `RemoteImage`, `RemoteModifier.fillMaxSize`, and `contentScale = RemoteContentScale.Crop`.
3. Leave background artwork unclipped. Do not add `CircleShape`, `RoundedCornerShape`, or manual corner radii; `WearWidgetDocument` clips the edges to match the watch shape.

```kotlin
import android.graphics.Bitmap
import androidx.compose.remote.creation.compose.layout.RemoteAlignment
import androidx.compose.remote.creation.compose.layout.RemoteArrangement
import androidx.compose.remote.creation.compose.layout.RemoteBox
import androidx.compose.remote.creation.compose.layout.RemoteColumn
import androidx.compose.remote.creation.compose.layout.RemoteComposable
import androidx.compose.remote.creation.compose.layout.RemoteContentScale
import androidx.compose.remote.creation.compose.layout.RemoteImage
import androidx.compose.remote.creation.compose.modifier.RemoteModifier
import androidx.compose.remote.creation.compose.modifier.background
import androidx.compose.remote.creation.compose.modifier.fillMaxSize
import androidx.compose.remote.creation.compose.state.RemoteImageBitmap
import androidx.compose.remote.creation.compose.state.rc
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.glance.wear.WearWidgetData
import androidx.glance.wear.WearWidgetDocument

fun fullBleedBackgroundDocument(
    backgroundBitmap: Bitmap?,
    content: @RemoteComposable @Composable () -> Unit,
): WearWidgetData =
    WearWidgetDocument(
        background = {
            if (backgroundBitmap != null) {
                RemoteImage(
                    bitmap =
                    RemoteImageBitmap(backgroundBitmap.asImageBitmap()),
                    contentDescription = null,
                    modifier = RemoteModifier.fillMaxSize(),
                    contentScale = RemoteContentScale.Crop,
                )
            } else {
                RemoteBox(
                    modifier =
                    RemoteModifier.fillMaxSize()
                        .background(Color(0xFF1C1B1F).rc)
                )
            }
        }
    ) {
        RemoteColumn(
            modifier = RemoteModifier.fillMaxSize(),
            verticalArrangement = RemoteArrangement.Center,
            horizontalAlignment = RemoteAlignment.CenterHorizontally,
        ) {
            content()
        }
    }
```

## 3. Responsive multi-item grids and rows

Use `RemoteColumn` and `RemoteRow` with `RemoteArrangement.spacedBy` to show
fewer items in `SMALL` containers and the full grid in `LARGE` containers. Put
`.clickable(onItemClick)` on the item container so both `RemoteImage` and
fallback `RemoteText` branches stay clickable:

```kotlin
import android.graphics.Bitmap
import androidx.compose.remote.creation.compose.action.RemoteAction
import androidx.compose.remote.creation.compose.layout.RemoteAlignment
import androidx.compose.remote.creation.compose.layout.RemoteArrangement
import androidx.compose.remote.creation.compose.layout.RemoteBox
import androidx.compose.remote.creation.compose.layout.RemoteColumn
import androidx.compose.remote.creation.compose.layout.RemoteComposable
import androidx.compose.remote.creation.compose.layout.RemoteImage
import androidx.compose.remote.creation.compose.layout.RemoteRow
import androidx.compose.remote.creation.compose.modifier.RemoteModifier
import androidx.compose.remote.creation.compose.modifier.background
import androidx.compose.remote.creation.compose.modifier.clickable
import androidx.compose.remote.creation.compose.modifier.fillMaxSize
import androidx.compose.remote.creation.compose.modifier.padding
import androidx.compose.remote.creation.compose.modifier.size
import androidx.compose.remote.creation.compose.state.RemoteImageBitmap
import androidx.compose.remote.creation.compose.state.rc
import androidx.compose.remote.creation.compose.state.rdp
import androidx.compose.remote.creation.compose.state.rs
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.wear.compose.remote.material3.RemoteButton
import androidx.wear.compose.remote.material3.RemoteText

@RemoteComposable
@Composable
fun GridWithBottomActionLayout(
    items: List<Pair<String, Bitmap?>>,
    isLarge: Boolean,
    onItemClick: RemoteAction,
    onMoreClick: RemoteAction,
) {
    val visibleItems = if (isLarge) items.take(6) else items.take(3)
    val rows = visibleItems.chunked(3)

    RemoteColumn(
        modifier = RemoteModifier.fillMaxSize().padding(8.rdp),
        verticalArrangement = RemoteArrangement.Center,
        horizontalAlignment = RemoteAlignment.CenterHorizontally,
    ) {
        for (rowItems in rows) {
            RemoteRow(
                horizontalArrangement = RemoteArrangement.spacedBy(8.rdp),
                verticalAlignment = RemoteAlignment.CenterVertically,
            ) {
                for ((label, avatar) in rowItems) {
                    RemoteBox(
                        modifier = RemoteModifier.size(36.rdp)
                            .background(Color(0xFF4F378B).rc)
                            .clickable(onItemClick),
                        contentAlignment = RemoteAlignment.Center,
                    ) {
                        if (avatar != null) {
                            RemoteImage(
                                bitmap =
                                    RemoteImageBitmap(avatar.asImageBitmap()),
                                contentDescription = label.rs,
                                modifier = RemoteModifier.fillMaxSize(),
                            )
                        } else {
                            RemoteText(text = label.rs, color = Color.White.rc)
                        }
                    }
                }
            }
        }
        RemoteButton(
            onClick = onMoreClick,
            modifier = RemoteModifier.padding(top = 6.rdp),
        ) {
            RemoteText(text = "More".rs)
        }
    }
}
```