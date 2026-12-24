![Photo picker dialog showing media files on the device so a user can select an item to share with an app.](https://developer.android.com/static/images/training/data-storage/kotlin-picker.gif) **Figure 1.** The photo picker provides an intuitive UI for sharing photos with your app.

The photo picker provides a browsable interface that presents users with their
media library, sorted by date from newest to oldest. It offers a built-in way
for users to grant your app access to only selected images and videos, instead
of their entire media library.

Users who have eligible cloud media providers on their device can also select
photos and videos stored remotely. For more information, see [Cloud media
providers](https://developer.android.com/guide/topics/providers/cloud-media-provider).

The photo picker updates automatically through [Modular System Components](https://source.android.com/devices/architecture/modular-system)
and [Google System Updates](https://support.google.com/product-documentation/answer/11412553), offering expanded functionality to your app's
users without requiring code changes.

## Choose between the standard and embedded photo picker

Android provides two ways to integrate the photo picker: the [standard photo
picker](https://developer.android.com/training/data-storage/shared/photo-picker/standard) and the [embedded photo picker](https://developer.android.com/training/data-storage/shared/photo-picker/embedded). Both options enforce the same
security and privacy model, granting your app access only to the items a user
selects.

The following table compares the two integration options to help you choose the
right approach for your app:

| Consideration | Standard photo picker | Embedded photo picker |
|---|---|---|
| Presentation | System modal sheet (half-screen or full-screen) launched outside your activity | Rendered directly inside your app's UI on a `SurfaceView` using `setChildSurfacePackage` |
| Selection flow | One-shot modal flow; returns selected URIs to your app when the user confirms or dismisses the picker | Continuous real-time selection while your activity remains in a resumed state |
| UI integration | Jetpack Activity result contracts (`androidx.photopicker:photopicker-activity` or `androidx.activity`) for Kotlin, Java, and Jetpack Compose | Jetpack Compose (`androidx.photopicker:photopicker-embedded-compose`) or Views (`androidx.photopicker:photopicker-embedded`) |
| Minimum device support | Android 11 (API level 30) and higher with Google System Updates; backported using Google Play services to Android 4.4 (API level 19) through Android 10 (API level 29) and Android Go 11 or 12; automatic `ACTION_OPEN_DOCUMENT` fallback on API level 19 and higher | Android 14 (API level 34) with SDK Extensions version 15 and higher (devices without support can fall back to the standard or backported photo picker) |
| Best fit | Apps that want broad device coverage and a straightforward modal media selection flow | Apps that need seamless in-app layout integration and continuous selection without losing activity focus |

## What you can do with the photo picker

The photo picker lets you do the following within your app, with help from
Jetpack libraries:

- Support single and multiple item selection, ordered selection, preselected URIs, persistent media access, HDR video transcoding, and opt-in EXIF location metadata.
- Filter and constrain selectable media by item count, MIME type list, pixel resolution, individual file size in bytes, cumulative batch size, and video duration.
- Highlight contextual media from search queries or predefined system albums at the top of the media grid, before recent photos.
- Customize appearance and launch behavior, including accent color, 1:1 square or 9:16 portrait thumbnail aspect ratios, default launch tab, and embedded night mode and dimensions.

## Prerequisites

This section assumes that you're familiar with the following concepts:

- Android storage and URI permissions.
- Jetpack Activity result contracts and Android UI (Jetpack Compose or Android Views).

Use the Jetpack libraries (`androidx.photopicker` and `androidx.activity`)
rather than direct platform APIs whenever available. Individual photo picker
capabilities depend on specific API levels and [SDK Extension](https://developer.android.com/guide/sdk-extensions) backports,
which are listed in the **Version compatibility** section of each guide.