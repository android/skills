The [Restore Credentials](https://developer.android.com/identity/sign-in/restore-credentials) feature within Credential Manager ensures a
frictionless transition for users moving to a new device. While testing the
feature, you can use either of the following approaches:

- **Separate devices**: Use a source device to perform the backup and a separate target device to perform the restore, or use two separate Android Studio emulators.
- **Single device**: Use one physical device or an Android Studio emulator. After the app backs up its data, uninstall and reinstall the app, and then perform the restore.

This guide describes how to test Restore Credentials without two physical phones
or factory resets, using Android Studio's single-device Backup and Restore
tooling, `adb shell bmgr`, or automated JUnit 5 host tests.

## Choose a testing method

Select the testing approach that matches your workflow. None of these methods
require factory-resetting a physical device:

| Testing method | Devices required | Best for | Key caveats |
|---|---|---|---|
| **Android Studio Backup and Restore** | 1 emulator or debuggable device (or 2) | Interactive local testing of Cloud and Device-to-Device (D2D) restores | **Cloud** backup mode requires `android:allowBackup="true"`; use **Device to Device** if `android:allowBackup="false"`. |
| **`adb shell bmgr`** | 1 emulator or physical device | Scripted command-line checks on headless emulators or devices | Uses the active backup transport configured on the device. |
| **JUnit 5 `BackupRestoreController`** | 1 or 2 connected emulators or devices | Automated CI verification across `CLOUD_ENCRYPTED` and `DEVICE_TO_DEVICE` modes | Simulated cloud modes don't require the same Google Account or screen lock and still restore `isCloudBackupEnabled = false` keys. |

## Prerequisites

To use Android Studio's Backup and Restore feature to test Restore Credentials,
verify the following prerequisites:

- [Android Studio Otter \| 2025.2.1](https://developer.android.com/studio/releases#test-backup-restore) or higher.
- A [virtual device](https://developer.android.com/studio/run/managing-avds) or physical device running Android 9 (API level 28) or higher with a **Google Play** system image (not a bare AOSP or Google APIs-only image) and Google Play services version `242200000` (v24.22) or higher (`264310000` / v26.43 or higher if your app uses the WebAuthn `largeBlob` extension; verify with `adb shell dumpsys package
  com.google.android.gms | grep -E "versionCode|versionName"`).
- A Google Account signed in on the test device or emulator, with a PIN, pattern, or password screen lock configured under **Settings \> Security** so cloud end-to-end encryption (E2EE) is active and `E2eeUnavailableException` isn't thrown.
- An app built with `debuggable true` or running in [`debug`](https://developer.android.com/studio/debug) mode. Debugging is enabled by default for emulators.

## Use Android Studio's Backup and Restore feature

To test the Restore Credentials functionality using Android Studio, first back
up data from a device, and then restore app data on another device. After
restoring the app, the authentication state is automatically restored.

### Back up authentication data in Android Studio

To test the backup flow in Android Studio, complete the following steps:

1. Run your app on the emulator.
2. Sign in to the app using any authentication mechanism (for example, username and password, passkeys, or Sign in with Google) so your app calls `createCredential()` with `CreateRestoreCredentialRequest`.
3. Click **Backup App Data** on the device options at the top of the running device window. ![Backup App Data in Android Studio](https://developer.android.com/static/identity/sign-in/images/test-restore-step1.png) **Figure 1:**Backup App Data in Android Studio
4. For **Backup type** , select **Device to Device** or **Cloud**.

   > [!NOTE]
   > **Note:** Google Play services transfers the `RestoreCredential` key pair regardless of `android:allowBackup`. However, we recommend setting `android:allowBackup="true"` in `AndroidManifest.xml`, which is required for both background restoration in `BackupAgent.onRestoreFinished()` and Android Studio's **Cloud** backup test action. If your app keeps `android:allowBackup="false"`, test using the **Device to Device** backup type in Android Studio and verify foreground restoration on your launcher `Activity`'s first launch.

5. Click **OK**.

### Test restored authentication

After the backup is completed, either use the same device to test the restore
step or use a different device.

To test the restore flow in Android Studio, complete the following steps:

1. To test with the same device, uninstall and reinstall the app (`adb
   uninstall <package_name>` followed by `adb install <path_to_apk>`). This
   clears all local app data and the previous restore key on the device. To use
   it on a new device, install the app on the new device.

   > [!NOTE]
   > **Note:** In a production environment, users typically navigate the setup wizard while onboarding. However, Android Studio's restore flow simulates the setup wizard flow, enabling you to test the restoration process without manually performing the initial device setup.

2. To test **Tier-1 background restoration**
   (`BackupAgent.onRestoreFinished()`) without launching the `Activity` first,
   open **Run \> Edit Configurations** in Android Studio and set **Launch
   Options \> Launch** to **Nothing** before installing. If you launch the app
   before running **Restore App Data**, you are redirected to the
   authentication screen because the restore key hasn't been restored to the
   device yet.

3. Click **Restore App data** on the device options of the running device
   window and select the recently created backup.

   ![Restore App Data in Android Studio](https://developer.android.com/static/identity/sign-in/images/test-restore-step2.png) **Figure 2:**Restore App Data in Android Studio

   <br />

4. Inspect Logcat to confirm `BackupAgent.onRestoreFinished()` retrieved the
   `RestoreCredential` in the background, or open the app to verify that the
   user is signed in automatically:

   - **App data and backup exclusions (when `android:allowBackup="true"`)** : If you enabled `android:allowBackup="true"`, confirm that your expected user preferences and local app state restored cleanly, that raw authentication tokens weren't backed up in default storage, and that your local sync marker (such as `has_synced_restore_credential` in [`Context.getNoBackupFilesDir()`](https://developer.android.com/reference/android/content/Context#getNoBackupFilesDir())) wasn't copied to the restored install.
   - **`largeBlob` payload (optional)** : If your app uses the WebAuthn `largeBlob` extension on Google Play services `264310000` (v26.43) or higher, confirm that `clientExtensionResults.largeBlob.blob` returned your expected account metadata.

## Test with `adb` or automated JUnit 5 test suites

In addition to Android Studio's UI action, you can test backup and restore flows
from the command line or in continuous integration (CI):

- **Command-line testing with `bmgr`** : On a physical device or headless emulator, enable the backup manager (`adb shell bmgr enable true`), trigger a backup (`adb shell bmgr backupnow <package_name>`), reinstall the app, list available backup sets (`adb shell bmgr list sets`), and trigger a restore (`adb shell bmgr restore <token> <package_name>`). For full details, see [Test backup and restore](https://developer.android.com/identity/data/testingbackup).
- **Automated JUnit 5 host tests (`androidx.test.backup`)** : Write automated JUnit 5 tests using `BackupRestoreController` to exercise both `BackupTransportMode.CLOUD_ENCRYPTED` and `BackupTransportMode.DEVICE_TO_DEVICE` across one or two connected devices. For setup instructions and sample tests, see [Automated backup and restore
  testing](https://developer.android.com/studio/preview/backup-restore-testing).

## Verification checklist

Before releasing your integration to production, verify these core scenarios:

- **Cloud backup restore**: Confirm sign-in restores cleanly on a device with a signed-in Google Account, backup turned on, and a PIN, pattern, or password screen lock.
- **`E2eeUnavailableException` and D2D-only fallback** : Remove the test device's screen lock or turn off backup so that creating a key with `isCloudBackupEnabled = true` throws `E2eeUnavailableException`. Confirm your app catches the exception and retries with `isCloudBackupEnabled = false`, and verify **Device to Device** restore succeeds. For cloud-restricted apps that intentionally skip cloud backup, call `createCredential()` with `isCloudBackupEnabled = false` directly and verify **Device to Device** restore succeeds.
- **Tier 1 background restore and push notifications** : Set Android Studio's **Launch Options \> Launch** to **Nothing** , run **Restore App Data** , and confirm in Logcat that `BackupAgent.onRestoreFinished()` retrieves the restore key synchronously and uploads a fresh FCM token before opening the app.
- **Tier 2 foreground fallback** : Enable airplane mode during **Restore App
  Data** so Tier 1 fails, disable airplane mode, open the app, and confirm your launcher `Activity.onCreate()` retrieves the restore key and signs the user in.
- **Sign-out and remote revocation** : Sign out or trigger a server HTTP `401
  Unauthorized` response, and confirm your app [deletes the restore key](https://developer.android.com/identity/sign-in/restore-credentials-implementation#delete-restore) (`TYPE_CLEAR_RESTORE_CREDENTIAL`) and clears active credential state. Back up, reinstall, and restore the app, and confirm it launches signed out.
- **`android:allowBackup="false"` apps** : If your app disables Auto Backup, test with the **Device to Device** backup type and verify foreground restoration on first launch.