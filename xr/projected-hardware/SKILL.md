---
name: projected-hardware
description: Provides instructions and workflows for accessing and managing hardware
  on Android XR projected devices, such as audio glasses and display glasses. Use
  this skill when building experiences for intelligent eyewear in an Android app and
  you need to access device hardware like the camera and microphone, handle glasses-specific
  runtime permissions, or manage connection lifecycles using projected context.
license: Complete terms in LICENSE.txt
metadata:
  author: Google LLC
  last-updated: '2026-12-18'
  keywords:
  - Android XR
  - intelligent eyewear
  - audio glasses
  - display glasses
  - glasses hardware
  - ProjectedContext
  - projected context
  - runtime permissions
  - CameraX
  - audio recording
---

## Prerequisites

- You must use a `compileSdk` of 36 or higher.

## Connection and lifecycle management

Intelligent eyewear hardware is only accessible while the glasses are connected
to the host phone. Monitor connection state and manage resource lifecycles using
`ProjectedContext`. You must read
[Understand projected activities and projected contexts](references/android/develop/xr/jetpack-xr-sdk/glasses/support-different-types.md) to understand
how to get a projected context and [how to manage its lifecycle](references/android/develop/xr/jetpack-xr-sdk/glasses/check-availability.md).

## Request glasses hardware permissions

- **Hardware permissions and opt-in** : You must read [Request hardware permissions](references/android/develop/xr/jetpack-xr-sdk/request-hardware-permissions.md) to understand how to declare camera and microphone runtime permissions in the Android Manifest file, request runtime permissions in different scenarios, and handle permission results.
- **From a projected activity** : Call `ProjectedActivityCompat.requestPermissions(...)` off the main thread (for example, inside `lifecycleScope.launch(Dispatchers.IO)`), because it is `@WorkerThread` and blocks the UI thread if called on `Dispatchers.Main`. Catch `IllegalStateException` in case the projected service is unavailable or the glasses disconnect.
- **From a phone activity** : Call the 3-argument `Activity.requestPermissions(permissions, requestCode, deviceId)` using the connected glasses `deviceId` from `ProjectedContext.createProjectedDeviceContext(context)`. Do not use `ProjectedActivityCompat.requestPermissions` from a phone activity.
- **Handle permission results** : Override the 4-argument `onRequestPermissionsResult(requestCode, permissions, grantResults,
  deviceId)` (`API 35+`) to verify grants for the target device.

## Glasses hardware access and capabilities

- **Camera capture and CameraX** : You must read [Capture an image with the glasses' camera](references/android/develop/xr/jetpack-xr-sdk/access-hardware-projected-context.md) to understand the implementation patterns for capturing a photo or streaming frames with the glasses' camera using a `ProjectedContext`:
  - Monitor connectivity with `ProjectedContext.isProjectedDeviceConnected` and obtain the glasses context with `ProjectedContext.createProjectedDeviceContext(context)` (do not use `applicationContext` or the host phone activity context).
  - Create a per-device provider with `LifecycleCameraProvider.createInstance(projectedContext, cameraConfig)` (or `createInstanceAsync`).
  - For single-stream `ImageCapture` without a preview stream, disable CameraX's internal repeating stream by calling `setRepeatingStreamForced(false)` on `CameraXConfig.Builder`.
  - Observe camera availability asynchronously using `CameraManager.AvailabilityCallback` (or `CameraPresenceListener` on CameraX 1.6.0+) and select the camera dynamically from `availableCameraInfos`.
  - For `ImageAnalysis` streaming, query supported resolutions and per-resolution maximum FPS at runtime using `StreamConfigurationMap.getOutputMinFrameDuration(format, size)` rather than hardcoding sizes or relying solely on `CONTROL_AE_AVAILABLE_TARGET_FPS_RANGES`. Configure `CaptureRequest.CONTROL_AE_TARGET_FPS_RANGE` using `Camera2Interop.Extender` with a catch-up window where the upper bound is strictly greater than the lower bound (lower bound capped at the queried maximum FPS), bind a single `ImageAnalysis` use case, and call `image.close()` on every `ImageProxy`.
- **Bluetooth HFP audio and host device context** : Read [Use a projected
  context to access hardware](references/android/develop/xr/jetpack-xr-sdk/access-hardware-projected-context.md) to route `AudioRecord` to the glasses microphone over Bluetooth HFP (`audioManager.availableCommunicationDevices`, `TYPE_BLUETOOTH_SCO`, `VOICE_COMMUNICATION`, and `audioManager.setCommunicationDevice`) and to obtain the host phone context from a projected activity using `ProjectedContext.createHostDeviceContext(activity)` (annotated with `@OptIn(ExperimentalProjectedApi::class)` from `androidx.xr.projected.experimental.ExperimentalProjectedApi`).
