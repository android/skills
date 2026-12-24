## 1. Host-evaluated local state (`MutableRemoteInt` and `valueChangeAction`)

Because the watch host process renders the app's widget, normal Compose state
(`mutableStateOf`, `mutableIntStateOf`) cannot recompose on tap. Instead, create
remote state with `remember { MutableRemoteInt(initialValue) }` and update it
inside the host with `valueChangeAction(remoteInt, remoteInt + delta)`.

- Call zero-argument `remoteInt.toRemoteString()` as a member method. Only import the top-level `RemoteInt.toRemoteString(DecimalFormat)` extension from `androidx.compose.remote.creation.compose.state` for custom number formats.
- Avoid `RemoteTimeVariables.continuousSeconds` or `animationTime` for ambient motion. They force continuous 60 fps redraws even while idle or in ambient mode. Use tap-driven `MutableRemoteInt` + `valueChangeAction` or bounded interactive animations instead.

```kotlin
import androidx.compose.remote.creation.compose.action.valueChangeAction
import androidx.compose.remote.creation.compose.layout.RemoteAlignment
import androidx.compose.remote.creation.compose.layout.RemoteArrangement
import androidx.compose.remote.creation.compose.layout.RemoteColumn
import androidx.compose.remote.creation.compose.layout.RemoteComposable
import androidx.compose.remote.creation.compose.layout.RemoteRow
import androidx.compose.remote.creation.compose.modifier.RemoteModifier
import androidx.compose.remote.creation.compose.modifier.fillMaxSize
import androidx.compose.remote.creation.compose.state.MutableRemoteInt
import androidx.compose.remote.creation.compose.state.rdp
import androidx.compose.remote.creation.compose.state.rs
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.wear.compose.remote.material3.RemoteButton
import androidx.wear.compose.remote.material3.RemoteText

@RemoteComposable
@Composable
fun StatefulAdjusterSection() {
    val value = remember { MutableRemoteInt(0) }

    RemoteColumn(
        modifier = RemoteModifier.fillMaxSize(),
        verticalArrangement = RemoteArrangement.Center,
        horizontalAlignment = RemoteAlignment.CenterHorizontally,
    ) {
        // Call value.toRemoteString() as a member method (no extension import)
        RemoteText(text = "Value: ".rs + value.toRemoteString())
        RemoteRow(horizontalArrangement = RemoteArrangement.spacedBy(8.rdp)) {
            RemoteButton(onClick = valueChangeAction(value, value - 1)) {
                RemoteText("-".rs)
            }
            RemoteButton(onClick = valueChangeAction(value, value + 1)) {
                RemoteText("+".rs)
            }
        }
    }
}
```

## 2. Click actions (`rememberPendingIntentAction`)

Use `rememberPendingIntentAction { ctx -> PendingIntent.getActivity(...) }` or
`PendingIntent.getBroadcast(...)`. Always pass a `(Context) -> PendingIntent`
lambda. Attach the returned `RemoteAction` to `RemoteButton(onClick = ...)` or
`RemoteModifier.clickable(...)`.

```kotlin
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.util.Log
import androidx.compose.remote.creation.compose.action.rememberPendingIntentAction
import androidx.compose.remote.creation.compose.layout.RemoteColumn
import androidx.compose.remote.creation.compose.layout.RemoteComposable
import androidx.compose.remote.creation.compose.modifier.RemoteModifier
import androidx.compose.remote.creation.compose.modifier.clickable
import androidx.compose.remote.creation.compose.modifier.fillMaxSize
import androidx.compose.remote.creation.compose.state.rs
import androidx.compose.runtime.Composable
import androidx.wear.compose.remote.material3.RemoteButton
import androidx.wear.compose.remote.material3.RemoteText
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.TimeoutCancellationException
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

@RemoteComposable
@Composable
fun InteractiveHeaderAndRefreshSection(
    activityClass: Class<*>,
    receiverClass: Class<out BroadcastReceiver>,
) {
    val launchActivityAction = rememberPendingIntentAction { ctx ->
        val intent = Intent(ctx, activityClass).apply {
            flags =
                Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP
        }
        PendingIntent.getActivity(
            ctx,
            100,
            intent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )
    }

    val backgroundRefreshAction = rememberPendingIntentAction { ctx ->
        val intent = Intent(ctx, receiverClass).apply {
            action = ACTION_REFRESH_WIDGET
        }
        PendingIntent.getBroadcast(
            ctx,
            101,
            intent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )
    }

    RemoteColumn(modifier = RemoteModifier.fillMaxSize()) {
        RemoteText(
            text = "Open App".rs,
            modifier = RemoteModifier.clickable(launchActivityAction),
        )
        RemoteButton(onClick = backgroundRefreshAction) {
            RemoteText(text = "Refresh".rs)
        }
    }
}

const val ACTION_REFRESH_WIDGET = "com.example.wear.ACTION_REFRESH_WIDGET"

object WidgetRefreshCoordinator {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)
    private val updateMutex = Mutex()
    private val widget = MyWidget()

    suspend fun refresh(context: Context) {
        val appContext = context.applicationContext
        updateMutex.withLock {
            try {
                widget.triggerUpdateAll(appContext)
            } catch (e: TimeoutCancellationException) {
                currentCoroutineContext().ensureActive()
                Log.w("WidgetRefresh", "Widget update timed out", e)
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                Log.e("WidgetRefresh", "Failed to update widget", e)
            }
        }
    }

    fun refreshFromReceiver(
        context: Context,
        pendingResult: BroadcastReceiver.PendingResult,
    ) {
        val appContext = context.applicationContext
        scope.launch {
            try {
                refresh(appContext)
            } finally {
                pendingResult.finish()
            }
        }
    }
}

class WidgetUpdateReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val pendingResult = goAsync()
        WidgetRefreshCoordinator.refreshFromReceiver(context, pendingResult)
    }
}
```

## 3. Production-safe `triggerUpdate*` refreshes

Unlike legacy `TileService.requestUpdate()`, `GlanceWearWidget.triggerUpdate()`
and `triggerUpdateAll()` push serialized documents over Binder with a 10 s
timeout and last-writer-wins rules. Dev-mode pull on API \<= 37 emulators and
physical devices with developer options enabled hides these push races and
timeouts, so design for production push behavior:

- **Reuse one widget instance on a durable scope** : Keep a singleton or `object` `GlanceWearWidget` instead of creating `MyWidget().triggerUpdateAll(...)` on each call. Pass `context.applicationContext` and run pushes on an app-level `SupervisorJob` scope or `WorkManager`. Avoid `lifecycleScope` or `viewModelScope`, which cancel when the user swipes the screen away.
- **Serialize overlapping pushes** : Wrap rapid tap or sync refreshes in a `Mutex` or a conflated single-writer queue so an older push cannot overwrite newer state.
- **Handle timeouts without swallowing cancellation** : Glance's 10 s timeout throws `TimeoutCancellationException`, which is a `CancellationException` subclass. Catch `TimeoutCancellationException` and IPC/payload errors (such as `WearWidgetContentTooLargeException`) before rethrowing `CancellationException`, or catch `Exception` and call `currentCoroutineContext().ensureActive()`. That keeps one failed push from aborting sibling updates or WorkManager retries.
- **Guard `BroadcastReceiver` refreshes** : Delegate durable work to `WorkManager`, or use `goAsync()` with `pendingResult.finish()` inside a `try`/`finally` block on every path. Keep receiver work well under Android's 10 s broadcast ANR limit.