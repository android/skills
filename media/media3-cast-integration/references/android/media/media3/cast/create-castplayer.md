The [`CastPlayer`](https://developer.android.com/reference/androidx/media3/cast/CastPlayer) is a Jetpack Media3 [Player](https://developer.android.com/reference/kotlin/androidx/media3/common/Player) implementation that supports
both local playback and casting to a remote Cast-enabled device. [`CastPlayer`](https://developer.android.com/reference/androidx/media3/cast/CastPlayer)
simplifies adding cast functionality to your app and provides rich features to
seamlessly switch between local and remote playback. This guide shows you how to
integrate [`CastPlayer`](https://developer.android.com/reference/androidx/media3/cast/CastPlayer) into your media app.

To integrate Cast with other platforms, see the [Cast SDK](https://developers.google.com/cast/docs/developers).


## Android skills

[View on GitHub](https://github.com/android/skills/tree/main/media/media3-cast-integration)

### Integrate Media3 Cast

Use the Media3 Cast [Android skill](https://developer.android.com/tools/agents/android-skills) to implement Google Cast support in your app. To install the skill from the [Android CLI](https://developer.android.com/tools/agents/android-cli), run:

    android skills add media3-cast-integration

<br />

## Get a Cast-enabled device

To test `CastPlayer`, you need a [Cast-enabled device](https://store.google.com/gb/category/connected_home?hl=en-GB). Choices include Android
TV, Chromecast, smart speakers, and smart displays. Verify that your device is
set up and connected to the same Wi-Fi network as your development mobile for
discovery.

## Add build dependencies

To start using `CastPlayer`, add the AndroidX Media3 and `CastPlayer`
dependencies to the `build.gradle` file of your app module.

### Kotlin

```kotlin
implementation("androidx.media3:media3-exoplayer:1.11.1")
// Include either the Views or Jetpack Compose UI module
implementation("androidx.media3:media3-ui:1.11.1")
implementation("androidx.media3:media3-ui-compose-material3:1.11.1")
implementation("androidx.media3:media3-session:1.11.1")
implementation("androidx.media3:media3-cast:1.11.1")
```

### Groovy

```groovy
implementation "androidx.media3:media3-exoplayer:1.11.1"
// Include either the Views or Jetpack Compose UI module
implementation "androidx.media3:media3-ui:1.11.1"
implementation "androidx.media3:media3-ui-compose-material3:1.11.1"
implementation "androidx.media3:media3-session:1.11.1"
implementation "androidx.media3:media3-cast:1.11.1"
```

## Configure your CastPlayer

Initialize [`Cast`](https://developer.android.com/reference/kotlin/androidx/media3/cast/Cast) before creating a [`CastPlayer`](https://developer.android.com/reference/androidx/media3/cast/CastPlayer) or displaying any Cast UI
widgets (such as [`MediaRouteButtonFactory`](https://developer.android.com/reference/kotlin/androidx/media3/cast/MediaRouteButtonFactory) or the [`MediaRouteButton`
composable](https://developer.android.com/reference/kotlin/androidx/media3/cast/MediaRouteButton.composable)).

### Initialize `Cast`

Call `Cast.getSingletonInstance(this).initialize()` in your `Application`
class's `onCreate()` method on the main process and main thread. Calling
`initialize()` with no arguments uses [`CastParams.DEFAULT`](https://developer.android.com/reference/kotlin/androidx/media3/cast/CastParams#DEFAULT()), including the
default receiver application:


### Kotlin

```kotlin
class MainApplication : Application() {
  override fun onCreate() {
    super.onCreate()
    Cast.getSingletonInstance(this).initialize()
  }
}
```

### Java

```java
public final class MainApplication extends Application {
  @Override
  public void onCreate() {
    super.onCreate();
    Cast.getSingletonInstance(this).initialize();
  }
}
```

<br />

Register your `Application` subclass in `AndroidManifest.xml`:

```xml
<application
    android:name=".MainApplication">
  ...
</application>
```

To customize your configuration, such as setting a custom receiver application
ID or controlling system output switcher behavior, pass a [`CastParams`](https://developer.android.com/reference/kotlin/androidx/media3/cast/CastParams) object
to `initialize(castParams)`. See the [Configure Cast options](https://developer.android.com/media/media3/cast/customize-castoptions) guide
to learn how.

> [!NOTE]
> **Note:** Declaring a manifest `OPTIONS_PROVIDER_CLASS_NAME` (such as [`DefaultCastOptionsProvider`](https://developer.android.com/reference/androidx/media3/cast/DefaultCastOptionsProvider)) is still supported for backwards compatibility, but isn't recommended because Cast SDK manifest options can include settings incompatible with Media3's built-in media session management.

### Add a receiver for media transfers

To allow the System UI to discover Cast-enabled devices on the network and
reroute media without opening your app activity (for example, from the
[media notification](https://developer.android.com/media/implement/surfaces/mobile)):

- **Android API level 37 and higher** : When using `Cast.initialize()`, system output switcher integration is controlled by `CastParams.Builder.setSystemOutputSwitcherEnabled()` (enabled by default when your app targets API level 37 or higher), without declaring `MediaTransferReceiver` in `AndroidManifest.xml`.
- **Android API level 36 and earlier** (or when using manifest-provided Cast options): Add `MediaTransferReceiver` to your `AndroidManifest.xml`:

```xml
<application>
  ...
  <receiver android:name="androidx.mediarouter.media.MediaTransferReceiver" />
  ...
</application>
```

## Build a CastPlayer

For remote playback with Cast, your app should be able to manage playback even
when the user isn't interacting with an Activity from your app, such as through
the system media notification. For this reason, you should create your
`ExoPlayer` (for local playback) and `CastPlayer` (for remote playback)
instances in a service, such as [MediaSessionService](https://developer.android.com/media/media3/session/background-playback#service-lifecycle) or [MediaLibraryService](https://developer.android.com/guide/topics/media/session/medialibraryservice).
First, create your `ExoPlayer` instance and then when building your
[`CastPlayer`](https://developer.android.com/reference/androidx/media3/cast/CastPlayer) instance, set `ExoPlayer` as the local player instance. You can
then switch media playback between your mobile and the Cast-enabled device from
the media notification or the lock screen notification. Media3 uses the **Output
Switcher** feature to handle player transfers when the output route changes from
local to remote or from remote to local.
![Screenshot showing the Output Switcher UI in notifications.](https://developer.android.com/static/media/media3/cast/images/output_switcher.jpeg) Figure 1: (a) Device chip on Media notification (b) Cast-enabled devices shown on tapping the device chip (c) Device chip on Lock screen notification


### Kotlin

```kotlin
override fun onCreate() {
  super.onCreate()

  val exoPlayer = ExoPlayer.Builder(context).build()
  val castPlayer = CastPlayer.Builder(context).setLocalPlayer(exoPlayer).build()

  mediaSession = MediaSession.Builder(context, castPlayer).build()
}
```

### Java

```java
@Override
public void onCreate() {
  super.onCreate();

  ExoPlayer exoPlayer = new ExoPlayer.Builder(context).build();
  CastPlayer castPlayer = new CastPlayer.Builder(context).setLocalPlayer(exoPlayer).build();

  mediaSession =
      new MediaSession.Builder(/* context= */ context, /* player= */ castPlayer).build();
}
```

<br />

> [!IMPORTANT]
> **Important:** The preceding code snippet shows the `onCreate` method of a `MediaSessionService`. In an `Activity`, players should be created in `onStart` or `onResume`.

## Add UI elements

Add a [`MediaRouteButton`](https://developer.android.com/reference/androidx/mediarouter/app/MediaRouteButton) to your app's UI. Tapping the [`MediaRouteButton`](https://developer.android.com/reference/androidx/mediarouter/app/MediaRouteButton)
opens a dialog displaying a list of available Cast-enabled devices on the
network. When the user selects a device, the media playback is transferred from
the mobile to the selected receiver device. This section shows you how to add
the button and listen for events to update your UI when playback switches
between local and remote devices.

### Set the MediaRouteButton

There are four ways to add the [`MediaRouteButton`](https://developer.android.com/reference/androidx/mediarouter/app/MediaRouteButton) to your activity's UI. The
best choice depends on your app's design and requirements.

- **Compose UI**: Add a button composable.
- **Views UI** :
  - Add the button to the app bar menu.
  - Add the button inside `PlayerView`.
  - Add the button as a standard `View`.

![Screenshot showing the MediaRouteButton in the UI.](https://developer.android.com/static/media/media3/cast/images/cast.jpeg) Figure 2: (a) MediaRouteButton in menu bar, (b) as a View, (c) in PlayerView, and (d) Dialog of Cast-enabled devices.

> [!IMPORTANT]
> **Important:** To use the [`MediaRouteButton`](https://developer.android.com/reference/androidx/mediarouter/app/MediaRouteButton) in Views UI, the containing activity must be a subclass of `FragmentActivity`.

> [!TIP]
> **Tip:** These screenshots are from the [demo-session](https://github.com/androidx/media/tree/release/demos/session) apps in Media3. You can checkout the app to see an example of `CastPlayer` implementation.

#### Add a Composable `MediaRouteButton` to the Player

Add the [`MediaRouteButton` composable](https://developer.android.com/reference/kotlin/androidx/media3/cast/MediaRouteButton.composable) to your
Compose player UI after initializing [`Cast`](https://developer.android.com/reference/kotlin/androidx/media3/cast/Cast). To keep playback controls visible
while the in-app device picker dialog is open, hoist a [`MediaRouteButtonState`](https://developer.android.com/reference/kotlin/androidx/media3/cast/MediaRouteButtonState)
with [`rememberMediaRouteButtonState`](https://developer.android.com/reference/kotlin/androidx/media3/cast/rememberMediaRouteButtonState.composable) and observe `isPickerVisible`. You can
customize the button's icon tint with `LocalContentColor`. For more information
on Compose player layouts, see the [Compose](https://developer.android.com/media/media3/ui/compose) guide.


```kotlin
@Composable
fun PlayerComposeView(player: Player, modifier: Modifier = Modifier) {
  var showControls by remember { mutableStateOf(true) }
  val mediaRouteButtonState = rememberMediaRouteButtonState()

  Player(
    player = player,
    modifier = modifier.clickable { showControls = !showControls },
    showControls = showControls || mediaRouteButtonState.isPickerVisible,
    topControls = {
      PlayerDefaults.TopControls(player, Modifier.fillMaxWidth()) {
        MediaRouteButton(
          modifier = Modifier.align(Alignment.CenterEnd),
          state = mediaRouteButtonState,
        )
      }
    },
  )
}
```

<br />

#### Add the `MediaRouteButton` to the PlayerView

You can add the [`MediaRouteButton`](https://developer.android.com/reference/androidx/mediarouter/app/MediaRouteButton) directly within the [PlayerView](https://developer.android.com/media/media3/ui/playerview)'s UI
controls. After setting the [MediaController](https://developer.android.com/guide/topics/media/session/mediacontroller) as the player for your
`PlayerView`, provide a `MediaRouteButtonViewProvider` to display the Cast
button on the Player.


### Kotlin

```kotlin
override fun onStart() {
  super.onStart()

  playerView.player = mediaController
  playerView.setMediaRouteButtonViewProvider(MediaRouteButtonViewProvider())
}
```

### Java

```java
@Override
public void onStart() {
  super.onStart();

  playerView.setPlayer(mediaController);
  playerView.setMediaRouteButtonViewProvider(new MediaRouteButtonViewProvider());
}
```

<br />

#### Add the `MediaRouteButton` to the app bar menu

To set up a [`MediaRouteButton`](https://developer.android.com/reference/androidx/mediarouter/app/MediaRouteButton) in the app bar menu, create an XML menu and
override `onCreateOptionsMenu` in your `Activity`.

```xml
<menu xmlns:android="http://schemas.android.com/apk/res/android"
         xmlns:app="http://schemas.android.com/apk/res-auto">
  <item android:id="@+id/media_route_menu_item"
    android:title="@string/media_route_menu_title"
    app:showAsAction="always"
    app:actionProviderClass="androidx.mediarouter.app.MediaRouteActionProvider"/>
</menu>
```


### Kotlin

```kotlin
override fun onCreateOptionsMenu(menu: Menu): Boolean {
  // ...
  menuInflater.inflate(R.menu.sample_media_route_button_menu, menu)
  val menuItemFuture: ListenableFuture<MenuItem> =
    MediaRouteButtonFactory.setUpMediaRouteButton(context, menu, R.id.media_route_menu_item)
  Futures.addCallback(
    menuItemFuture,
    object : FutureCallback<MenuItem> {
      override fun onSuccess(menuItem: MenuItem) {
        // Do something with the menu item.
      }

      override fun onFailure(t: Throwable) {
        // Handle the failure.
      }
    },
    executor,
  )
  // ...
  return true
}
```

### Java

```java
@Override
public boolean onCreateOptionsMenu(Menu menu) {
  // ...
  getMenuInflater().inflate(R.menu.sample_media_route_button_menu, menu);
  ListenableFuture<MenuItem> menuItemFuture =
      MediaRouteButtonFactory.setUpMediaRouteButton(context, menu, R.id.media_route_menu_item);
  Futures.addCallback(
      menuItemFuture,
      new FutureCallback<MenuItem>() {
        @Override
        public void onSuccess(MenuItem menuItem) {
          // Do something with the menu item.
        }

        @Override
        public void onFailure(Throwable t) {
          // Handle the failure.
        }
      },
      executor);
  // ...
  return true;
}
```

<br />

#### Add the `MediaRouteButton` as a View

You can set up a [`MediaRouteButton`](https://developer.android.com/reference/androidx/mediarouter/app/MediaRouteButton) in your activity layout.xml.

```xml
  <androidx.mediarouter.app.MediaRouteButton
      android:id="@+id/media_route_button"
      android:layout_width="wrap_content"
      android:layout_height="wrap_content"
      app:mediaRouteButtonTint="@android:color/white" />
```

To complete the setup for the [`MediaRouteButton`](https://developer.android.com/reference/androidx/mediarouter/app/MediaRouteButton), use the Media3 Cast
`MediaRouteButtonFactory` in your `Activity` code.


### Kotlin

```kotlin
override fun onCreate(savedInstanceState: Bundle?) {
  super.onCreate(savedInstanceState)

  findViewById<MediaRouteButton>(R.id.media_route_button)?.also {
    val unused = MediaRouteButtonFactory.setUpMediaRouteButton(context, it)
  }
}
```

### Java

```java
@Override
public void onCreate(Bundle savedInstanceState) {
  super.onCreate(savedInstanceState);
  // ...
  MediaRouteButton button = findViewById(R.id.media_route_button);
  ListenableFuture<Void> setUpFuture =
      MediaRouteButtonFactory.setUpMediaRouteButton(context, button);
}
```

<br />

### Activity Listener

Create a `Player.Listener` in your `Activity` to listen for changes to media
playback location. When the `playbackType` changes between `PLAYBACK_TYPE_LOCAL`
and `PLAYBACK_TYPE_REMOTE`, you can adjust your UI as needed. To prevent memory
leaks and to confine listener activity to only when your app is visible,
register the listener in `onStart` and unregister it in `onStop`:


### Kotlin

```kotlin
private val playerListener: Player.Listener =
  object : Player.Listener {
    override fun onDeviceInfoChanged(deviceInfo: DeviceInfo) {
      if (deviceInfo.playbackType == DeviceInfo.PLAYBACK_TYPE_LOCAL) {
        // Add UI changes for local playback.
      } else if (deviceInfo.playbackType == DeviceInfo.PLAYBACK_TYPE_REMOTE) {
        // Add UI changes for remote playback.
      }
    }
  }

override fun onStart() {
  super.onStart()
  mediaController.addListener(playerListener)
}

override fun onStop() {
  super.onStop()
  mediaController.removeListener(playerListener)
}
```

### Java

```java
private final Player.Listener playerListener =
    new Player.Listener() {
      @Override
      public void onDeviceInfoChanged(DeviceInfo deviceInfo) {
        if (deviceInfo.playbackType == DeviceInfo.PLAYBACK_TYPE_LOCAL) {
          // Add UI changes for local playback.
        } else if (deviceInfo.playbackType == DeviceInfo.PLAYBACK_TYPE_REMOTE) {
          // Add UI changes for remote playback.
        }
      }
    };

@Override
protected void onStart() {
  super.onStart();
  mediaController.addListener(playerListener);
}

@Override
protected void onStop() {
  super.onStop();
  mediaController.removeListener(playerListener);
}
```

<br />

For more information about listening and responding to playback events, see the
[player events](https://developer.android.com/media/media3/exoplayer/listening-to-player-events) guide.