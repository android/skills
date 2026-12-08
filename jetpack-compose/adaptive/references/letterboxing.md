Use this reference when diagnosing or fixing letterboxing issues---such as black
bars or borders around the app window on large screens, foldables, or desktop
windowing environments---or when migrating an app out of size compatibility mode.

## 1. Update `AndroidManifest.xml`

Inspect the `<application>` tag and every `<activity>` tag in
`AndroidManifest.xml` for attributes that restrict resizing or lock aspect
ratios:

- **`android:resizeableActivity`** : Remove `android:resizeableActivity="false"` or set it to `"true"`. (`"true"` is the default on API level 24 and higher, enabling multi-window and adaptive resizing.)
- **`android:maxAspectRatio` and `android:minAspectRatio`**: Remove both attributes.
- **`android:screenOrientation`** : Remove fixed orientation values (`portrait`, `landscape`, `reversePortrait`, `reverseLandscape`, `sensorPortrait`, `sensorLandscape`, `userPortrait`, `userLandscape`).

## 2. Remove Runtime Orientation Locks (Kotlin \& Java)

Search all `.kt` and `.java` files for `requestedOrientation`,
`setRequestedOrientation`, and `SCREEN_ORIENTATION_` constants.

Remove calls that assign fixed portrait or landscape constants:

- `ActivityInfo.SCREEN_ORIENTATION_PORTRAIT`
- `ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE`
- `ActivityInfo.SCREEN_ORIENTATION_REVERSE_PORTRAIT`
- `ActivityInfo.SCREEN_ORIENTATION_REVERSE_LANDSCAPE`
- `ActivityInfo.SCREEN_ORIENTATION_SENSOR_PORTRAIT`
- `ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE`
- `ActivityInfo.SCREEN_ORIENTATION_USER_PORTRAIT`
- `ActivityInfo.SCREEN_ORIENTATION_USER_LANDSCAPE`