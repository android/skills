<br />


Applicable XR devices This guidance helps you build experiences for these types of XR devices. [Learn about XR device types →](https://developer.android.com/develop/xr/devices) ![](https://developer.android.com/static/images/develop/xr/ai-glasses-icon.svg) Intelligent  
Eyewear [](https://developer.android.com/develop/xr/devices#audio-display) [Learn about XR device types →](https://developer.android.com/develop/xr/devices)

<br />

Augmented experiences for intelligent eyewear are built on the existing Android
[`Activity` framework API](https://developer.android.com/guide/components/activities/intro-activities) and [include additional concepts](https://developer.android.com/develop/xr/jetpack-xr-sdk/glasses/support-different-types#activity-lifecycle) to support
the unique aspects of these glasses. Unlike experiences on immersive XR devices
that run a full APK on the device, intelligent eyewear uses a dedicated activity
that runs within your phone's existing app. This activity runs on the host
device and drives the glasses experience.

All intelligent eyewear devices support audio, so users can harness your app's
features while staying present in the moment wherever they are. A [great audio
experience](https://developer.android.com/design/ui/ai-glasses/guides/sound/overview) uses voice prompts, subtle audio cues, and natural conversations
together to help users, without becoming noisy, distracting, or cumbersome. To
create your app's experience for intelligent eyewear, you extend your existing
phone app by creating a new projected [`Activity`](https://developer.android.com/reference/kotlin/android/app/Activity). This activity serves as
the main launch entry point for your app on the glasses. This approach
simplifies development because you can share and reuse business logic between
your phone and glasses experiences.

## Version compatibility

Check the [Android SDK compatibility requirements](https://developer.android.com/develop/xr/jetpack-xr-sdk/set-up-sdk#compatibility) for the Jetpack XR SDK.

### Dependencies

Add the following [library dependencies for intelligent eyewear](https://developer.android.com/develop/xr/jetpack-xr-sdk/set-up-sdk#augmented):

### Groovy

```groovy
dependencies {
    implementation "androidx.xr.runtime:runtime:1.1.0-alpha03"
    implementation "androidx.xr.projected:projected:1.0.0-alpha14"
    implementation "androidx.xr.arcore:arcore:1.0.0"
}
```

### Kotlin

```kotlin
dependencies {
    implementation("androidx.xr.runtime:runtime:1.1.0-alpha03")
    implementation("androidx.xr.projected:projected:1.0.0-alpha14")
    implementation("androidx.xr.arcore:arcore:1.0.0")
}
```

## Declare your activity in your app's manifest

Just like other types of activities, you need to declare your activity in your
app's manifest file for the system to see and run it.

```xml
<application>
  <activity
      android:name="com.example.xr.projected.ProjectedMainActivity"
      android:exported="true"
      android:requiredDisplayCategory="android.hardware.display.category.XR_PROJECTED"
      android:label="Example activity for intelligent eyewear">
      <intent-filter>
          <action android:name="android.intent.action.MAIN" />
          <category android:name="android.intent.category.XR_PROJECTED_LAUNCHER"/>
      </intent-filter>
  </activity>
</application>
```

### Key points about the code

- Specifies `android.hardware.display.category.XR_PROJECTED` for the `android:requiredDisplayCategory` attribute to tell the system that this is a projected activity that runs on the host device to drive an intelligent eyewear experience. This declaration is also required to access the glasses' camera.
- `android.intent.action.MAIN` sets this activity as the default launch activity.
- `android.intent.category.XR_PROJECTED_LAUNCHER` is a specialized category
  that makes your projected activity discoverable by Gemini voice commands.

  When a user issues a voice command to the Gemini app using the app's name,
  Gemini uses this label to locate and start the designated activity on the
  glasses. For example, the user might say "Open the AI catalog sample,"
  "Launch the AI catalog sample," or "Start the AI catalog sample." The app's
  name is defined in the `android:label` attribute under the `<application>`
  element.

> [!NOTE]
> **Note:** If multiple projected activities are defined with this category, Gemini selects the first one found in the manifest file.

## Create your activity

Next, create a small activity that plays an audio greeting using Android's
built-in [`TextToSpeech`](https://developer.android.com/reference/kotlin/android/speech/tts/TextToSpeech) engine:

```kotlin
@OptIn(ExperimentalProjectedApi::class)
@RequiresApi(Build.VERSION_CODES.UPSIDE_DOWN_CAKE)
class ProjectedMainActivity : ComponentActivity() {
    private var tts: TextToSpeech? = null
    private var projectedActivity: ProjectedActivityCompat? = null

    // Lets the system relaunch the activity and route touchpad input to it.
    private val inputReceiverIntent: PendingIntent by lazy {
        val intent = Intent(this, ProjectedMainActivity::class.java)
            .addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP)
        PendingIntent.
        getActivity(
            this,
            0,
            intent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // This activity's context is a projected context, so speech plays on the glasses.
        tts = TextToSpeech(this) { status ->
            if (status == TextToSpeech.SUCCESS) {
                tts?.speak(
                    getString(R.string.welcome_message),
                    TextToSpeech.QUEUE_FLUSH,
                    null,
                    "welcome",
                )
            }
        }
        lifecycleScope.launch {
            val compat = ProjectedActivityCompat.create(this@ProjectedMainActivity)
            // The activity can be destroyed before create() returns.
            if (lifecycle.currentState == Lifecycle.State.DESTROYED) {
                compat.close()
                return@launch
            }
            compat.setActivityAsInputReceiver(inputReceiverIntent)
            projectedActivity = compat
        }
    }

    override fun onDestroy() {
        tts?.shutdown()
        tts = null
        projectedActivity?.clearActivityAsInputReceiver()
        projectedActivity?.close()
        projectedActivity = null
        super.onDestroy()
    }
}
```

### Key points about the code

- Opts in to using [opt-in APIs](https://developer.android.com/reference/kotlin/androidx/annotation/RequiresOptIn) from the [Jetpack Projected](https://developer.android.com/jetpack/androidx/releases/xr-projected) library.
- `ProjectedMainActivity` extends [`ComponentActivity`](https://developer.android.com/reference/kotlin/androidx/activity/ComponentActivity), just as you would expect in mobile development.
- Creates [`TextToSpeech`](https://developer.android.com/reference/kotlin/android/speech/tts/TextToSpeech) with the activity's [projected context](https://developer.android.com/develop/xr/jetpack-xr-sdk/glasses/support-different-types#projected-context), so the greeting plays on the glasses. It speaks when the engine is ready. This runs from `onCreate` so the greeting doesn't repeat when the system stops and restarts the activity between readouts.
- Registers the activity as the input receiver with [`ProjectedActivityCompat`](https://developer.android.com/reference/kotlin/androidx/xr/projected/ProjectedActivityCompat). The `PendingIntent` lets the system bring the activity back and route touchpad input to it. [`FLAG_ACTIVITY_SINGLE_TOP`](https://developer.android.com/reference/kotlin/android/content/Intent#flag_activity_single_top) sends that relaunch to the running activity instead of creating a second one.
- Releases `TextToSpeech` resources in [`onDestroy`](https://developer.android.com/reference/kotlin/android/app/Activity#onDestroy()) using the [`shutdown`](https://developer.android.com/reference/kotlin/android/speech/tts/TextToSpeech#shutdown) method.

## Handle audio focus

Your activity can now play a greeting, but the greeting wouldn't be heard if
another audio source was already playing. To make sure your app's greeting is
heard, your app can request [audio focus](https://developer.android.com/media/optimize/audio-focus). Because this request is for audio
focus on the host device and comes from a projected activity's context, your app
should use the host device's context when making the request with
[`AudioManager`](https://developer.android.com/reference/kotlin/android/media/AudioManager):


```kotlin
// Use ProjectedContext.createHostDeviceContext(context) to get the
// AudioManager that participates in the phone's primary audio focus stack.
// context can be any context: (projected, host, service, app).
@OptIn(ExperimentalProjectedApi::class)
val hostAudioManager: AudioManager =
    ProjectedContext.createHostDeviceContext(context)
        .getSystemService(AudioManager::class.java)

val audioAttributes: AudioAttributes = AudioAttributes.Builder()
    .setUsage(AudioAttributes.USAGE_MEDIA)
    // Or CONTENT_TYPE_MUSIC
    .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
    .build()

var hasAudioFocus: Boolean = false
    private set

private val focusChangeListener =
    AudioManager.OnAudioFocusChangeListener { focusChange ->
        hasAudioFocus = when (focusChange) {
            AudioManager.AUDIOFOCUS_GAIN,
            AudioManager.AUDIOFOCUS_GAIN_TRANSIENT,
            AudioManager.AUDIOFOCUS_GAIN_TRANSIENT_MAY_DUCK -> true
            else -> false
        }
        onFocusChanged(focusChange)
    }

private val focusRequest: AudioFocusRequest =
    AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN)
        .setAudioAttributes(audioAttributes)
        .setAcceptsDelayedFocusGain(true)
        .setOnAudioFocusChangeListener(focusChangeListener)
        .build()

/**
 * Request host audio focus once the projected Activity reaches Lifecycle.State.RESUMED
 * (for example, inside DefaultLifecycleObserver.onResume).
 */
fun requestAudioFocus(): Boolean {
    if (hasAudioFocus) return true
    val granted = hostAudioManager.requestAudioFocus(focusRequest) ==
        AudioManager.AUDIOFOCUS_REQUEST_GRANTED
    hasAudioFocus = granted
    return granted
}
```

<br />

### Key points about the code

- Resolves the host device's [`AudioManager`](https://developer.android.com/reference/kotlin/android/media/AudioManager) using [`ProjectedContext.createHostDeviceContext`](https://developer.android.com/reference/kotlin/androidx/xr/projected/ProjectedContext#createHostDeviceContext(android.content.Context)).
- Requests [audio focus](https://developer.android.com/media/optimize/audio-focus) using [`AUDIOFOCUS_GAIN`](https://developer.android.com/reference/kotlin/android/media/AudioManager#audiofocus_gain) before speaking.

## Check whether the glasses are connected

To determine whether a user's glasses are connected to their phone before
launching your activity, use the
[`ProjectedContext.isProjectedDeviceConnected`](https://developer.android.com/reference/kotlin/androidx/xr/projected/ProjectedContext#isProjectedDeviceConnected(android.content.Context,kotlin.coroutines.CoroutineContext)) method. This method returns
a `Flow<Boolean>` that your app can observe to get real-time updates on the
connection status:

```kotlin
lifecycleScope.launch {
    repeatOnLifecycle(Lifecycle.State.STARTED) {
        ProjectedContext.isProjectedDeviceConnected(this@PhoneMainActivity, coroutineContext)
            .collect { isConnected ->
                // Update your app's UI on the phone (for example, enable a "Launch on glasses" button)
            }
    }
}
```

## Start your activity

Now that you've created a basic activity, you can launch it onto your glasses.
Your app must start your activity with specific options that tell the system to
use a [projected context](https://developer.android.com/develop/xr/jetpack-xr-sdk/glasses/support-different-types#projected-context), as shown in the following code:


```kotlin
val options = ProjectedContext.createProjectedActivityOptions(context)
val intent = Intent(context, ProjectedMainActivity::class.java)
context.startActivity(intent, options.toBundle())
```

<br />

The [`createProjectedActivityOptions`](https://developer.android.com/reference/kotlin/androidx/xr/projected/ProjectedContext#createProjectedActivityOptions(android.content.Context)) method in [`ProjectedContext`](https://developer.android.com/reference/kotlin/androidx/xr/projected/ProjectedContext)
generates the necessary options to start your activity in a projected context.
The `context` parameter can be a context from the phone or the glasses device.

After you've added these changes, try [running your activity on the Android XR
Emulator](https://developer.android.com/develop/xr/jetpack-xr-sdk/run/emulator/glasses) or your own device.
[![](https://developer.android.com/static/images/picto-icons/code.svg) Learn by example To see how all these pieces come together, including audio focus, earcons, touchpad gestures, the glasses' camera, and on-device AI, explore the XR Museum Audio Tour sample.](https://github.com/android/xr-samples/tree/main/augmented-experiences/xr-museum-audio-tour)

## Next steps

Now that you've created your first activity for intelligent eyewear, learn more
about system behaviors and explore other ways that you can extend your app's
functionality:

### Build your app's core audio experience

- [Handle audio output using Text to Speech](https://developer.android.com/develop/xr/jetpack-xr-sdk/tts)
- [Integrate with the Gemini Live API](https://developer.android.com/develop/xr/jetpack-xr-sdk/gemini-live)
- [Handle audio input using Automatic Speech Recognition](https://developer.android.com/develop/xr/jetpack-xr-sdk/asr)
- [Understand physical input routing](https://developer.android.com/develop/xr/jetpack-xr-sdk/glasses/input-routing-audio)
- [Handle physical input](https://developer.android.com/develop/xr/jetpack-xr-sdk/glasses/physical-input)

### Access the glasses' hardware

- [Request hardware permissions](https://developer.android.com/develop/xr/jetpack-xr-sdk/request-hardware-permissions)
- [Use a projected context to access hardware](https://developer.android.com/develop/xr/jetpack-xr-sdk/access-hardware-projected-context)
- [Record audio with the glasses' microphone](https://developer.android.com/develop/xr/jetpack-xr-sdk/glasses/record-audio)
- [Access the camera](https://developer.android.com/develop/xr/jetpack-xr-sdk/glasses/camera)
- [Crop the camera sensor](https://developer.android.com/develop/xr/jetpack-xr-sdk/glasses/camera-crop)

## Android skills

[View on GitHub](https://github.com/android/skills/tree/main/xr/projected-hardware)

#### Access hardware on intelligent eyewear

While developing your app for intelligent eyewear, try using an Android skill to access and manage the glasses' hardware using a projected context. To install the skill from the [Android CLI](https://developer.android.com/tools/agents/android-cli) , run:


        android skills add projected-hardware

### Understand system behavior and device management

- [Understand projected activities and contexts for intelligent
  eyewear](https://developer.android.com/develop/xr/jetpack-xr-sdk/glasses/support-different-types)
- [Check device availability at runtime](https://developer.android.com/develop/xr/jetpack-xr-sdk/glasses/check-availability)
- [Check device capabilities at runtime](https://developer.android.com/develop/xr/jetpack-xr-sdk/glasses/check-capabilities)
- [Understand notification behavior for intelligent eyewear](https://developer.android.com/develop/xr/jetpack-xr-sdk/glasses/notifications/behavior)

### Try out glanceable UI for display glasses (preview)

- [Try out glanceable UI on display glasses](https://developer.android.com/develop/xr/jetpack-xr-sdk/glasses/display)
- [Build UI with Jetpack Compose Glimmer](https://developer.android.com/develop/xr/jetpack-xr-sdk/glimmer)