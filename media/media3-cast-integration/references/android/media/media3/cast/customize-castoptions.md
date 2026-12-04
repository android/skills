The recommended way to configure Cast sessions in Media3 is to call
[`Cast.initialize()`](https://developer.android.com/reference/kotlin/androidx/media3/cast/Cast#initialize(androidx.media3.cast.CastParams)) with a [`CastParams`](https://developer.android.com/reference/kotlin/androidx/media3/cast/CastParams) object in your `Application`
class's `onCreate()` method. This configures your receiver application ID,
remote-to-local playback transfer, and system output switcher integration
without exposing Cast SDK manifest options that conflict with Media3's built-in
media session management.

## Configure Cast with `CastParams`

For a basic setup that uses the default Cast receiver application, call
`Cast.getSingletonInstance(this).initialize()` with no arguments (equivalent to
passing [`CastParams.DEFAULT`](https://developer.android.com/reference/kotlin/androidx/media3/cast/CastParams#DEFAULT())).

To customize your configuration, build a [`CastParams`](https://developer.android.com/reference/kotlin/androidx/media3/cast/CastParams) instance with
[`CastParams.Builder`](https://developer.android.com/reference/kotlin/androidx/media3/cast/CastParams.Builder) and pass it to `initialize(castParams)`:


### Kotlin

```kotlin
class MainApplication : Application() {
  override fun onCreate() {
    super.onCreate()
    val castParams = CastParams.Builder().setReceiverApplicationId(APP_ID).build()
    Cast.getSingletonInstance(this).initialize(castParams)
  }

  companion object {
    // Add your receiver app ID in <APP_ID>.
    private const val APP_ID = "<APP_ID>"
  }
}
```

### Java

```java
public final class MainApplication extends Application {
  // Add your receiver app ID in <APP_ID>.
  private static final String APP_ID = "<APP_ID>";

  @Override
  public void onCreate() {
    super.onCreate();
    CastParams castParams = new CastParams.Builder().setReceiverApplicationId(APP_ID).build();
    Cast.getSingletonInstance(this).initialize(castParams);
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

Available options on [`CastParams.Builder`](https://developer.android.com/reference/kotlin/androidx/media3/cast/CastParams.Builder) include:

- `setReceiverApplicationId(String)`: Sets your custom Cast receiver application ID.
- `setRemoteToLocalEnabled(boolean)`: Controls whether playback can transfer from a remote Cast device back to the local device.
- `setSystemOutputSwitcherEnabled(boolean)`: On Android API level 37 and higher, exposes Cast routes to the system output switcher without requiring `MediaTransferReceiver` in `AndroidManifest.xml` (enabled by default when targeting API level 37 or higher).
- `setShowSystemOutputSwitcherOnCastButtonClick(boolean)`: On Android API level 37 and higher, opens the system output switcher instead of the in-app device picker when the user taps the Cast button (enabled by default when targeting API level 37 or higher and system output switcher integration is enabled).

You can also call `initialize(castParams)` again later to update Cast
configuration dynamically after initialization has started or completed.

## Legacy manifest-based configuration (`OptionsProvider`)

> [!NOTE]
> **Note:** Manifest-provided Cast options are kept for backwards compatibility with earlier Media3 releases, but aren't recommended because [`CastOptions`](https://developers.google.com/android/reference/com/google/android/gms/cast/framework/CastOptions) exposes options incompatible with Media3 (such as automatic media session management). Options explicitly set in [`CastParams`](https://developer.android.com/reference/kotlin/androidx/media3/cast/CastParams) take precedence over manifest-provided options.

### Use the default options provider

For a basic manifest setup using the default Cast receiver application, add
`DefaultCastOptionsProvider` to your app's `AndroidManifest.xml` file:

```xml
<application>
  ...
  <meta-data
    android:name="com.google.android.gms.cast.framework.OPTIONS_PROVIDER_CLASS_NAME"
    android:value="androidx.media3.cast.DefaultCastOptionsProvider" />
  ...
</application>
```

### Create a custom options provider

If you need to customize [`CastOptions`](https://developers.google.com/android/reference/com/google/android/gms/cast/framework/CastOptions) in the manifest, declare your own
[`OptionsProvider`](https://developers.google.com/android/reference/com/google/android/gms/cast/framework/OptionsProvider) in `AndroidManifest.xml`:

```xml
<application>
  ...
  <meta-data
    android:name="com.google.android.gms.cast.framework.OPTIONS_PROVIDER_CLASS_NAME"
    android:value="path.to.your.class.MyCustomCastOptionsProvider" />
  ...
</application>
```

Then implement `OptionsProvider` and override `getCastOptions()` to return a
`CastOptions` instance. For more information, see [CastOptions.Builder](https://developers.google.com/android/reference/com/google/android/gms/cast/framework/CastOptions.Builder).


### Kotlin

```kotlin
class MyCustomCastOptionsProvider : OptionsProvider {

  override fun getCastOptions(context: Context): CastOptions {
    return CastOptions.Builder()
      .setReceiverApplicationId(APP_ID)
      .setRemoteToLocalEnabled(true)
      .build()
  }

  override fun getAdditionalSessionProviders(context: Context): List<SessionProvider>? {
    return null
  }

  companion object {
    // Add your receiver app ID in <APP_ID>.
    private const val APP_ID = "<APP_ID>"
  }
}
```

### Java

```java
public static final class MyCustomCastOptionsProvider implements OptionsProvider {

  // Add your receiver app ID in <APP_ID>.
  public static final String APP_ID = "<APP_ID>";

  @Override
  public CastOptions getCastOptions(Context context) {
    return new CastOptions.Builder()
        .setReceiverApplicationId(APP_ID)
        .setRemoteToLocalEnabled(true)
        .build();
  }

  @Override
  public @Nullable List<SessionProvider> getAdditionalSessionProviders(Context context) {
    return null;
  }
}
```

<br />