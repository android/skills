> [!WARNING]
> **Experimental:** Automated backup and restore testing continues to evolve during the alpha phase, and its APIs and DSL syntax might change between releases. Report feedback and issues through the [issue tracker](https://issuetracker.google.com/issues/new?component=2258505&template=2395410).

When users set up a new device or reinstall your app, Android can restore your
app's data from a cloud backup or a device-to-device transfer. If your
[backup rules](https://developer.android.com/identity/data/autobackup) leave out important data, or your app can't use
the data that it restores, users lose their settings and progress without
seeing an error.

Automated backup and restore tests help you catch these problems before you
release your app. They're JUnit 5 tests that run on your development machine
and control connected devices through Android Debug Bridge (adb). Each test
seeds app data on a device, backs up and restores the app through the Android
backup framework, and then checks that the data is intact. You configure the
tests as an Android Gradle plugin (AGP) [test suite](https://developer.android.com/reference/tools/gradle-api/9.5/com/android/build/api/dsl/AgpTestSuite) in your
module's build file.

## How it works

A backup and restore test suite has two parts that work together:

- **Host tests** are JUnit 5 tests that run on your development machine. They use a [`BackupRestoreController`](https://developer.android.com/reference/kotlin/androidx/test/backup/host/BackupRestoreController) for each device to seed data, back up and restore your app, and check the results.
- **Device actions** are classes that implement [`BackupDeviceAction`](https://developer.android.com/reference/kotlin/androidx/test/backup/BackupDeviceAction). They run in your app's process on the device, so they can read and write data through your app's own code. Host tests call device actions by class name.

When you run the suite, AGP builds your app and a test APK that contains your
device actions. The test framework installs both APKs on each device that the
tests use and clears your app's data before each test.

### Built-in storage types

The following table lists the [`StorageDomain`](https://developer.android.com/reference/kotlin/androidx/test/backup/host/StorageDomain) subclasses that
let you seed and verify data without writing device actions:

| Storage domain | Data |
|---|---|
| [`StorageDomain.Preference`](https://developer.android.com/reference/kotlin/androidx/test/backup/host/StorageDomain.Preference) | A key in a `SharedPreferences` file. |
| [`StorageDomain.DataStorePreference`](https://developer.android.com/reference/kotlin/androidx/test/backup/host/StorageDomain.DataStorePreference) | A key in a [Preferences DataStore](https://developer.android.com/topic/libraries/architecture/datastore) file. |
| [`StorageDomain.Database`](https://developer.android.com/reference/kotlin/androidx/test/backup/host/StorageDomain.Database) | A row in a SQLite database table. |
| [`StorageDomain.TextFile`](https://developer.android.com/reference/kotlin/androidx/test/backup/host/StorageDomain.TextFile) | A text file in your app's internal storage. |
| [`StorageDomain.BinaryFile`](https://developer.android.com/reference/kotlin/androidx/test/backup/host/StorageDomain.BinaryFile) | A binary file in your app's internal storage. |
| [`StorageDomain.ExcludedData`](https://developer.android.com/reference/kotlin/androidx/test/backup/host/StorageDomain.ExcludedData) | Another built-in storage domain whose data shouldn't be restored, such as data excluded by your backup rules. |

To test other data, such as Proto DataStore files or Room databases,
[write device actions](https://developer.android.com/studio/preview/backup-restore-testing#custom-actions).

### Transport modes

Each backup uses a [`BackupTransportMode`](https://developer.android.com/reference/kotlin/androidx/test/backup/host/BackupTransportMode) value. The following
table lists the supported transport modes:

| Mode | Scenario |
|---|---|
| `LOCAL` | A backup to the local backup transport of the device. The backup data stays on the device. |
| `CLOUD_ENCRYPTED` | A cloud backup, such as one saved to the user's Google Account from a device with client-side encryption. |
| `CLOUD_UNENCRYPTED` | A cloud backup from a device that doesn't have client-side encryption. |
| `DEVICE_TO_DEVICE` | A device-to-device transfer, for example over a cable or Wi-Fi. |

`LOCAL` works on any supported device. The cloud and device-to-device modes
create the same backups as the **Backup App Data** action in Android Studio:
the backup is saved to your development machine instead of being uploaded or
sent to another device. The cloud and device-to-device modes require Google Play
services on the device and a debuggable build of your app. If your backup rules
depend on client-side encryption, test both cloud modes.

## Requirements

To use automated backup and restore testing, make sure that your environment
meets the following requirements:

- Gradle version 9.6.0 or higher.
- JDK version 17 or higher.
- A device or emulator running Android 12 (API level 31) or higher that's connected through adb:
  - Devices or emulators on API level 36.1 or higher require Google Play services version 26.33.30 or higher.
  - To test transfers between two devices, connect two devices.

## Compatibility

The following table lists the minimum and recommended versions for automated
backup and restore testing:

| Component | Minimum version | Recommended version |
|---|---|---|
| Android Studio | Rabbit 2 Canary 1 | Rabbit 2 or later |
| Android Gradle plugin (AGP) | 9.5.0-alpha06 | 9.5.0 or later |
| `androidx.test.backup` libraries | 1.0.0-alpha01 | 1.0.0-alpha07 or higher |

If you use a preview version of AGP, use the matching preview version of
Android Studio. For more information, see [AGP previews](https://developer.android.com/studio/preview/features#agp-previews).

## Set up your project

To add a backup and restore test suite to your app module, complete the
following steps:

### Enable experimental flags

In your project's `gradle.properties` file, enable test suites and backup
tests:

```properties
android.experimental.testSuiteSupport=true
android.experimental.enableBackupTest=true
```

### Declare the test suite

In your app module's `build.gradle.kts` file, declare a backup test suite in
the `testOptions` block:

```kotlin
android {
    testOptions {
        backupTests {
            create("backupTest") {
                backupTestLibraryVersion = "1.0.0-alpha07"
            }
        }
    }
}
```

The suite name, `backupTest` in this example, determines the source set
directories and the Gradle task names. You can customize the suite with the
following optional properties:

- Use the `backupTestLibraryVersion` property to set the version of the `androidx.test.backup` libraries that AGP adds to the suite, such as `"1.0.0-alpha07"`. This property is optional. If you omit it, AGP falls back to a default library version based on the AGP version. The examples on this page require version 1.0.0-alpha06 or higher.
- Use `targetVariants` to specify the build variants that the suite tests, such as `targetVariants.add("demoDebug")`. This property is optional. If you omit it, the suite tests the variants of your module's `testBuildType`, which is `debug` by default. We recommend testing a debuggable variant because the cloud and device-to-device transport modes require a debuggable app.

AGP adds the host library, `androidx.test.backup:backup-host`, and JUnit 5 to
the host tests. It adds the device library, `androidx.test.backup:backup`, to
the test APK and sets the test APK's instrumentation runner.

To add other dependencies, use the `hostJar` and `testApk` blocks of the suite.
For example, to use [Truth](https://truth.dev/) in your host tests, add it to the `hostJar`
block:

```kotlin
create("backupTest") {
    hostJar {
        dependencies {
            implementation("com.google.truth:truth:1.4.2")
        }
    }
}
```

### Create the source sets

Create source set directories that match the suite name:

- Put host tests in `src/{suiteName}/test/kotlin/`.
- Put device actions in `src/{suiteName}/androidTest/kotlin/`.

For example, a suite named `backupTest` uses the following directory structure:

    app/src/backupTest/
    ├── androidTest/
    │   └── kotlin/com/example/myapp/ThemeActions.kt
    └── test/
        └── kotlin/com/example/myapp/SettingsBackupTest.kt

### Check your backup configuration

Tests back up and restore the data that your app's backup configuration
includes. Make sure that backup is enabled for your app and that your
[backup rules](https://developer.android.com/identity/data/autobackup) include the data that you test.

## Write backup and restore tests

Write host tests in the suite's `test` source set. Annotate each test class with
`@ExtendWith(BackupRestoreExtension::class)`, which provides connected devices
to the tests. The tests run against the app variant that the suite targets, so
you don't need to set its application ID.

Each test method declares a `BackupRestoreController` parameter for each device
that it uses.

> [!IMPORTANT]
> **Important:** JUnit 5 ignores test methods that return a value. They don't run, and the test report doesn't list them. A test written as `= runBlocking { ... }` returns the value of the block's last expression, so declare the `Unit` return type explicitly, as in `fun myTest(...): Unit = runBlocking { ... }`.

### Test built-in storage types

To test built-in storage types, call [`runBackupRestoreFlow`](https://developer.android.com/reference/kotlin/androidx/test/backup/host/BackupRestoreController#runBackupRestoreFlow(kotlin.collections.List,java.nio.file.Path,androidx.test.backup.host.BackupTransportMode,androidx.test.backup.host.BackupRestoreController,androidx.test.backup.host.AppResetMode)) with
the data to seed, a directory for the backup file, and a transport mode. The
method runs the following steps on the device:

1. Seeds each storage domain.
2. Backs up the app.
3. Resets the app by clearing its data, or by reinstalling it when you pass the [`AppResetMode.REINSTALL`](https://developer.android.com/reference/kotlin/androidx/test/backup/host/AppResetMode#REINSTALL) value to the `resetMode` parameter.
4. Restores the backup.
5. Verifies that each storage domain has the seeded value or is absent when wrapped in `StorageDomain.ExcludedData`.

If a step fails, the method throws an exception, which fails the test. The
following example tests `SharedPreferences`, Preferences DataStore, SQLite, an
internal file, and an excluded file using the local backup transport:

```kotlin
package com.example.myapp

import androidx.test.backup.host.BackupRestoreController
import androidx.test.backup.host.BackupRestoreExtension
import androidx.test.backup.host.BackupTransportMode
import androidx.test.backup.host.StorageDomain
import java.nio.file.Path
import kotlinx.coroutines.runBlocking
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.extension.ExtendWith
import org.junit.jupiter.api.io.TempDir

@ExtendWith(BackupRestoreExtension::class)
class SettingsBackupTest {

    @Test
    fun settingsSurviveBackupAndRestore(
        device: BackupRestoreController,
        @TempDir outputDir: Path,
    ): Unit = runBlocking {
        device.runBackupRestoreFlow(
            storages = listOf(
                StorageDomain.Preference(
                    prefName = "settings",
                    key = "channels",
                    value = setOf("news", "alerts"),
                ),
                StorageDomain.DataStorePreference(
                    dataStoreName = "user_prefs",
                    key = "font_scale",
                    value = 1.25f,
                ),
                StorageDomain.Database(
                    dbName = "notes.db",
                    table = "notes",
                    primaryKeyCol = "id",
                    primaryKeyVal = 1,
                    columnValues = mapOf("title" to "Groceries"),
                ),
                StorageDomain.TextFile(
                    path = "drafts/note.txt",
                    content = "Buy milk",
                ),
                // Check that a file excluded by backup rules isn't restored.
                StorageDomain.ExcludedData(
                    StorageDomain.TextFile(
                        path = "auth/session.txt",
                        content = "temp-token",
                    )
                ),
            ),
            outputDir = outputDir,
            mode = BackupTransportMode.LOCAL,
        )
    }
}
```

Keep the following in mind when you define storage domains:

- `Preference` takes the name of the `SharedPreferences` file without the `.xml` extension.
- `DataStorePreference` takes the name passed to `preferencesDataStore`. Use the same Kotlin type for `value` as your app's preference key, such as `1.25f` for `floatPreferencesKey`, so your app can read the restored entry.
- `TextFile` and `BinaryFile` resolve relative paths against your app's [`filesDir`](https://developer.android.com/reference/android/content/Context#getFilesDir()).
- `Database` writes the row with SQL and creates the table with `TEXT` columns if the table doesn't exist. If your app uses Room, test database content with [device actions](https://developer.android.com/studio/preview/backup-restore-testing#custom-actions) that use your DAOs so the database matches Room's schema.
- `ExcludedData` requires at least one non-excluded storage domain in the same `runBackupRestoreFlow` call.
- `Preference`, `DataStorePreference`, `Database`, `TextFile`, and `BinaryFile` target device-protected storage instead of your app's default storage when you set `isDeviceProtectedStorage = true`.

### Write device actions

To seed or verify data that the built-in storage types don't cover, write
device actions in the suite's `androidTest` source set. Implement
`BackupDeviceAction` and override `execute` to run the action with your app's
`Context` and the arguments from the host test. Return a
[`BackupDeviceActionResult`](https://developer.android.com/reference/kotlin/androidx/test/backup/BackupDeviceActionResult) created with
`BackupDeviceActionResult.success` or `BackupDeviceActionResult.failure`,
passing an error message to `failure`.

The `execute` method runs in your app's process on a background thread, so it
can block until reads and writes finish. To access the test runner's
instrumentation, such as [`UiAutomation`](https://developer.android.com/reference/android/app/UiAutomation), call
[`InstrumentationRegistry.getInstrumentation`](https://developer.android.com/reference/kotlin/androidx/test/platform/app/InstrumentationRegistry#getInstrumentation()). The test
runner also registers an
[`ActivityLifecycleMonitor`](https://developer.android.com/reference/kotlin/androidx/test/runner/lifecycle/ActivityLifecycleMonitor) instance, so device
actions can use the [`ActivityScenario`](https://developer.android.com/reference/kotlin/androidx/test/core/app/ActivityScenario) class and Espresso.
To use the `ActivityScenario` class and Espresso, add their dependencies to the
suite's `testApk` block.

Device actions require exclusive access to the `UiAutomation` class and fail
immediately if another `UiAutomation` session is active on the device. The
runner reserves the `actionClass`, `argsFile`, `debug`, `redirect_dir`, and
`runToken` argument keys.

The following example seeds and verifies a theme setting in a
[Proto DataStore](https://developer.android.com/topic/libraries/architecture/datastore), where `settingsDataStore` is a
`DataStore<Settings>` property defined in your app:

```kotlin
// In app/src/backupTest/androidTest/kotlin/com/example/myapp/ThemeActions.kt
package com.example.myapp

import android.content.Context
import androidx.test.backup.BackupDeviceAction
import androidx.test.backup.BackupDeviceActionArgs
import androidx.test.backup.BackupDeviceActionResult
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking

class SeedThemeAction : BackupDeviceAction {
    override fun execute(
        context: Context,
        args: BackupDeviceActionArgs,
    ): BackupDeviceActionResult {
        val theme = args["theme"]
            ?: return BackupDeviceActionResult.failure("Missing theme argument")
        runBlocking {
            context.settingsDataStore.updateData {
                it.toBuilder().setTheme(theme).build()
            }
        }
        return BackupDeviceActionResult.success()
    }
}

class VerifyThemeAction : BackupDeviceAction {
    override fun execute(
        context: Context,
        args: BackupDeviceActionArgs,
    ): BackupDeviceActionResult {
        val expected = args["theme"]
        val actual = runBlocking {
            context.settingsDataStore.data.first().theme
        }
        return if (actual == expected) {
            BackupDeviceActionResult.success()
        } else {
            BackupDeviceActionResult.failure("Expected $expected, found $actual")
        }
    }
}
```

To run populate and verify actions in `runBackupRestoreFlow`, pass their class
names to [`StorageDomain.CustomData`](https://developer.android.com/reference/kotlin/androidx/test/backup/host/StorageDomain.CustomData):

```kotlin
package com.example.myapp

import androidx.test.backup.host.BackupRestoreController
import androidx.test.backup.host.BackupRestoreExtension
import androidx.test.backup.host.BackupTransportMode
import androidx.test.backup.host.StorageDomain
import java.nio.file.Path
import kotlinx.coroutines.runBlocking
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.extension.ExtendWith
import org.junit.jupiter.api.io.TempDir

const val SEED_THEME = "com.example.myapp.SeedThemeAction"
const val VERIFY_THEME = "com.example.myapp.VerifyThemeAction"

@ExtendWith(BackupRestoreExtension::class)
class ThemeBackupTest {

    @Test
    fun themeSurvivesCloudBackup(
        device: BackupRestoreController,
        @TempDir outputDir: Path,
    ): Unit = runBlocking {
        device.runBackupRestoreFlow(
            storage = StorageDomain.CustomData(
                populateAction = SEED_THEME,
                verifyAction = VERIFY_THEME,
                populateArgs = mapOf("theme" to "dark"),
                verifyArgs = mapOf("theme" to "dark"),
            ),
            outputDir = outputDir,
            mode = BackupTransportMode.CLOUD_ENCRYPTED,
        )
    }
}
```

To pass values generated during seeding to the verify action, pass a map to
`BackupDeviceActionResult.success`. `CustomData` merges those entries into the
verify action's arguments.

### Run each step of the flow

To customize the flow---for example, calling [`uninstallApp`](https://developer.android.com/reference/kotlin/androidx/test/backup/host/BackupRestoreController#uninstallApp()) and
[`installApk`](https://developer.android.com/reference/kotlin/androidx/test/backup/host/BackupRestoreController#installApk(java.nio.file.Path,kotlin.collections.List)) to test an upgrade, or calling
[`launchApp`](https://developer.android.com/reference/kotlin/androidx/test/backup/host/BackupRestoreController#launchApp(kotlin.String,kotlin.collections.Map,kotlin.String))---run each step yourself:

```kotlin
package com.example.myapp

import androidx.test.backup.host.BackupRestoreController
import androidx.test.backup.host.BackupRestoreExtension
import androidx.test.backup.host.BackupTransportMode
import java.nio.file.Path
import kotlinx.coroutines.runBlocking
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.extension.ExtendWith
import org.junit.jupiter.api.io.TempDir

@ExtendWith(BackupRestoreExtension::class)
class CustomFlowBackupTest {

    @Test
    fun themeSurvivesLaunchAfterRestore(
        device: BackupRestoreController,
        @TempDir outputDir: Path,
    ): Unit = runBlocking {
        val args = mapOf("theme" to "dark")
        device.runOnDevice(SEED_THEME, args).getOrThrow()

        device.stopApp()
        val backupFile = device.performBackup(
            BackupTransportMode.CLOUD_ENCRYPTED,
            outputDir,
        )
        device.clearAppData()
        device.performRestore(backupFile)
        device.launchApp()

        device.runOnDevice(VERIFY_THEME, args).getOrThrow()
    }
}
```

When a device action fails, [`runOnDevice`](https://developer.android.com/reference/kotlin/androidx/test/backup/host/BackupRestoreController#runOnDevice(kotlin.String,kotlin.collections.Map,java.time.Duration,kotlin.Boolean)) returns a
[`BackupActionResult.Failure`](https://developer.android.com/reference/kotlin/androidx/test/backup/host/BackupActionResult.Failure) instead of throwing an exception.
Call [`getOrThrow`](https://developer.android.com/reference/kotlin/androidx/test/backup/host/BackupActionResult#getOrThrow()) to get the returned [`data`](https://developer.android.com/reference/kotlin/androidx/test/backup/host/BackupActionResult#data()) map
on success or throw an `IOException` on failure.

> [!NOTE]
> **Note:** Calling `runOnDevice` restarts your app's process when starting instrumentation, which stops any activity previously launched by `launchApp` before asynchronous startup work completes. To test foreground startup work, such as a launcher activity's `onCreate` sign-in restore, launch and await your activity inside a [`BackupDeviceAction`](https://developer.android.com/reference/kotlin/androidx/test/backup/BackupDeviceAction) using [`ActivityScenario`](https://developer.android.com/reference/kotlin/androidx/test/core/app/ActivityScenario). Using `ActivityScenario` in a device action requires `androidx.test.backup` `1.0.0-alpha07` or later.

### Test transfers between devices

To test a transfer between two devices, declare a `BackupRestoreController`
parameter for each device and pass the target device to `restoreOn` in
`runBackupRestoreFlow`:

```kotlin
package com.example.myapp

import androidx.test.backup.host.BackupRestoreController
import androidx.test.backup.host.BackupRestoreExtension
import androidx.test.backup.host.BackupTransportMode
import androidx.test.backup.host.Device
import androidx.test.backup.host.StorageDomain
import java.nio.file.Path
import kotlinx.coroutines.runBlocking
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.extension.ExtendWith
import org.junit.jupiter.api.io.TempDir

@ExtendWith(BackupRestoreExtension::class)
class ThemeTransferTest {

    @Test
    fun themeTransfersToNewDevice(
        @Device(role = "source") source: BackupRestoreController,
        @Device(role = "target") target: BackupRestoreController,
        @TempDir outputDir: Path,
    ): Unit = runBlocking {
        source.runBackupRestoreFlow(
            storage = StorageDomain.DataStorePreference(
                dataStoreName = "settings",
                key = "theme",
                value = "dark",
            ),
            outputDir = outputDir,
            mode = BackupTransportMode.DEVICE_TO_DEVICE,
            restoreOn = target,
        )
    }
}
```

On `source`, the flow seeds and backs up the app. On `target`, it clears app
data, restores the backup, and verifies the data. Restoring on another device
requires `DEVICE_TO_DEVICE` or a cloud transport mode, because `LOCAL` backup
data stays on the source device.

The `role` values of [`@Device`](https://developer.android.com/reference/kotlin/androidx/test/backup/host/Device) let you
[choose a device for each parameter](https://developer.android.com/studio/preview/backup-restore-testing#choose-devices) when you run the tests. If
only one matching device is connected, both parameters share that device and
simulate the transfer on a single device.

### Choose devices

Device selection follows these rules:

- **AGP device list** : AGP passes online connected devices in the order returned by adb. By default, that list includes all online connected devices. If you set the `ANDROID_SERIAL` environment variable, the list includes only the matching online devices.
- **Parameters without an explicit serial**: These parameters use only AGP's device list, in that order. When AGP doesn't provide a list, the framework sorts online devices by serial number.
- **Distinct devices** : Each `BackupRestoreController` parameter gets its own matching device when enough matching devices are available. Remaining parameters share the first matching device.
- **Explicit overrides** : Serial properties and the `serial` parameter of the `@Device` annotation override AGP's device list. If you set the `ANDROID_SERIAL` variable, every listed device must be connected, with at least one online, or Gradle fails before tests start.

To choose devices without putting serial numbers in your tests, give each device
parameter a role with `@Device(role = "...")`. Then, when you run the tests,
bind each role to a device with the
`androidx.test.backup.device.serial.{role}` system property. For example, the
following command runs the suite with `emulator-5554` as the source device and
`emulator-5556` as the target device:

```bash
./gradlew :app:testDebugBackupTestDefaultTestSuite -Dandroidx.test.backup.device.serial.source=emulator-5554 -Dandroidx.test.backup.device.serial.target=emulator-5556
```

A binding applies only to parameters with that role. Other parameters get the
remaining matching devices.

You can also filter devices with `serial`, `api`, `minApi`, and `maxApi` on
`@Device`, such as `@Device(role = "target", minApi = 35)`. If a `serial` value
has no property binding and the matching device isn't online, the test fails
instead of falling back to another device. To set serial numbers or exact API
levels from the command line, pass the following system properties with the `-D`
option:

| System property | Description |
|---|---|
| `androidx.test.backup.device.serial.{role}` | The serial number for parameters annotated with `@Device(role = "{role}")`, or for a logical `@Device(serial = "{name}")` value using the `serial.{name}` property. If a parameter sets both, the `serial.{role}` property takes precedence over the `serial.{name}` property. Both take precedence over literal `serial` values and the `serials` and `serial` properties. |
| `androidx.test.backup.device.serials` | A comma-separated list of serial numbers indexed by 0-based `BackupRestoreController` parameter position in the method or constructor, including bound parameters. Applies to parameters without a role binding or a `serial` parameter on the `@Device` annotation, overriding the `serial` property. |
| `androidx.test.backup.device.serial` | The serial number for device parameters that role bindings, the `serial` parameter of the `@Device` annotation, and the `serials` property don't cover. |
| `androidx.test.backup.device.apis` | A comma-separated list of API levels indexed by 0-based `BackupRestoreController` parameter position in the method or constructor. Use `0` to match any API level. Replaces the `api` parameter on the `@Device` annotation. Fails if a non-zero value falls outside the `minApi` and `maxApi` bounds. |
| `androidx.test.backup.device.api` | The API level for device parameters that the `apis` property doesn't cover. Use `0` to match any API level. Replaces the `api` parameter on the `@Device` annotation. Fails if a non-zero value falls outside the `minApi` and `maxApi` bounds. |

The `serial`, `serials`, `api`, and `apis` properties apply to every test that
runs, so use the `--tests` option to run only the tests that need them.

### Test Restore Credentials

If your app uses [Restore Credentials](https://developer.android.com/identity/sign-in/restore-credentials), test that its
restore key survives a backup and restore. The `CLOUD_ENCRYPTED` and
`DEVICE_TO_DEVICE` modes include the restore key, but `CLOUD_UNENCRYPTED` and
`LOCAL` don't. For step-by-step setup, manual fallback options, and pre-release
checks, see [Test Restore Credentials](https://developer.android.com/identity/sign-in/test-restore-credentials).

Write device actions that create the key and get it with Credential Manager. The
create action returns the key's credential ID, so that the verify action can
check that the restore brings back the same key. In this example,
`createRequestJson` and `getRequestJson` are the request JSON strings that your
app passes to Credential Manager:

```kotlin
// In app/src/backupTest/androidTest/kotlin/com/example/myapp/RestoreKeyActions.kt
package com.example.myapp

import android.content.Context
import androidx.credentials.CreateRestoreCredentialRequest
import androidx.credentials.CreateRestoreCredentialResponse
import androidx.credentials.CredentialManager
import androidx.credentials.GetCredentialRequest
import androidx.credentials.GetRestoreCredentialOption
import androidx.credentials.RestoreCredential
import androidx.test.backup.BackupDeviceAction
import androidx.test.backup.BackupDeviceActionArgs
import androidx.test.backup.BackupDeviceActionResult
import kotlinx.coroutines.runBlocking
import org.json.JSONObject

class CreateRestoreKeyAction : BackupDeviceAction {
    override fun execute(
        context: Context,
        args: BackupDeviceActionArgs,
    ): BackupDeviceActionResult {
        val request = CreateRestoreCredentialRequest(createRequestJson)
        val response = runBlocking {
            CredentialManager.create(context).createCredential(context, request)
        } as CreateRestoreCredentialResponse
        val credentialId = JSONObject(response.responseJson).getString("id")
        return BackupDeviceActionResult.success(mapOf("credential_id" to credentialId))
    }
}

class VerifyRestoreKeyAction : BackupDeviceAction {
    override fun execute(
        context: Context,
        args: BackupDeviceActionArgs,
    ): BackupDeviceActionResult {
        val option = GetRestoreCredentialOption(getRequestJson)
        val response = runBlocking {
            CredentialManager.create(context)
                .getCredential(context, GetCredentialRequest(listOf(option)))
        }
        val credential = response.credential as RestoreCredential
        val credentialId = JSONObject(credential.authenticationResponseJson).getString("id")
        val expected = args["credential_id"]
        return if (credentialId == expected) {
            BackupDeviceActionResult.success()
        } else {
            BackupDeviceActionResult.failure("Expected key $expected, found $credentialId")
        }
    }
}
```

The following host test creates the key on the source device, restores it on the
target device, and verifies that the credential ID matches:

```kotlin
package com.example.myapp

import androidx.test.backup.host.AppResetMode
import androidx.test.backup.host.BackupRestoreController
import androidx.test.backup.host.BackupRestoreExtension
import androidx.test.backup.host.BackupTransportMode
import androidx.test.backup.host.Device
import androidx.test.backup.host.StorageDomain
import java.nio.file.Path
import kotlinx.coroutines.runBlocking
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.extension.ExtendWith
import org.junit.jupiter.api.io.TempDir

const val CREATE_RESTORE_KEY = "com.example.myapp.CreateRestoreKeyAction"
const val VERIFY_RESTORE_KEY = "com.example.myapp.VerifyRestoreKeyAction"

@ExtendWith(BackupRestoreExtension::class)
class RestoreKeyTest {

    @Test
    fun restoreKeyTransfersToNewDevice(
        @Device(role = "source") source: BackupRestoreController,
        @Device(role = "target") target: BackupRestoreController,
        @TempDir outputDir: Path,
    ): Unit = runBlocking {
        // Reinstalls the app on target so any existing restore key is cleared.
        source.runBackupRestoreFlow(
            storage = StorageDomain.CustomData(
                populateAction = CREATE_RESTORE_KEY,
                verifyAction = VERIFY_RESTORE_KEY,
            ),
            outputDir = outputDir,
            mode = BackupTransportMode.DEVICE_TO_DEVICE,
            restoreOn = target,
            resetMode = AppResetMode.REINSTALL,
        )
    }
}
```

On API level 34 and lower, clearing app data can retain a recently restored key.
Use the `AppResetMode.REINSTALL` value or the [`reinstallApp`](https://developer.android.com/reference/kotlin/androidx/test/backup/host/BackupRestoreController#reinstallApp())
method to clear it.
If your app sets `android:allowBackup="false"`, you can still test restore keys
in the `DEVICE_TO_DEVICE` mode using `StorageDomain.CustomData`.

To create a key with `isCloudBackupEnabled` set to `true`, the default, the
source device needs a Google Account with backup turned on and a screen lock.
Otherwise, Credential Manager throws
[`E2eeUnavailableException`](https://developer.android.com/reference/kotlin/androidx/credentials/exceptions/restorecredential/E2eeUnavailableException).

Unlike a cloud restore on a new device, the `CLOUD_ENCRYPTED` mode doesn't
require the same Google Account or the source device's screen lock. It also
restores keys created with `isCloudBackupEnabled` set to `false`.

> [!CAUTION]
> **Caution:** Backup files from the `CLOUD_ENCRYPTED` and `DEVICE_TO_DEVICE` modes contain the restore key without encryption. Treat them as secrets.

### Keep app data between tests

Before each test, the test framework clears your app's data on each device that
the test uses and preserves non-one-time granted runtime permissions when
possible. On API levels 31 to 34, automatic isolation also waits up to 10
seconds after a cloud or device-to-device restore in the same test run. This
wait keeps restore credentials from leaking between tests. To turn off automatic
clearing for a test class or method, apply the
`@Isolation(IsolationPolicy.MANUAL)` annotation.

### Write tests in Java

`BackupRestoreController` methods are Kotlin suspend functions. If you write
host tests in Java, use the `Async` variant of each method, such as
`runBackupRestoreFlowAsync`, which returns a `ListenableFuture`.

## Run backup and restore tests

AGP creates a Gradle task for each variant that the suite tests, named
`test{Variant}{SuiteName}DefaultTestSuite`. To run the `backupTest` suite
against the `debug` variant, connect your devices and run the task:

```bash
./gradlew :app:testDebugBackupTestDefaultTestSuite
```

The `check`, `test`, and `connectedCheck` tasks don't run backup and restore
test suites, so run the suite's task explicitly.

To run a single test class or method, use the
[`--tests` option](https://docs.gradle.org/current/userguide/java_testing.html#test_filtering):

```bash
./gradlew :app:testDebugBackupTestDefaultTestSuite --tests "com.example.myapp.ThemeBackupTest"
```

## Inspect test reports

After a test run completes, AGP generates an HTML test report at
`{module}/build/reports/tests/{taskName}/index.html`, such as
`app/build/reports/tests/testDebugBackupTestDefaultTestSuite/index.html`.

When a test fails, the test framework identifies the failed step and saves
logcat from each device used. It lists the saved file paths in the failure
output. With AGP 9.6.0-alpha04 or higher, the framework also diagnoses backup
rule issues, reports restore credential status, and publishes host and device
logs as JUnit file attachments. Host logs include a preflight summary once per
device.

To customize log and artifact capture, pass the following system properties with
the `-D` option:

- `androidx.test.backup.device.logs.enabled=false`: Turns off saving device logs when tests fail.
- `androidx.test.backup.report.captureLogcatOnPass=true`: Saves device logcat for passing tests as well. Requires AGP 9.6.0-alpha04 or higher.
- `androidx.test.backup.report.includeRawArchives=true`: Attaches raw backup archives to test report artifacts. Requires AGP 9.6.0-alpha04 or higher. Raw archives from the `CLOUD_ENCRYPTED` and `DEVICE_TO_DEVICE` modes include unencrypted Restore Credentials keys, so avoid attaching them to shared reports unless cleared.

## Troubleshoot failed restores

A restore fails with an error message in the following cases:

- **Android skips your app in any transport mode** , for example because of a version downgrade without `android:restoreAnyVersion="true"`, a signing certificate mismatch, or missing package metadata. In the `BackupTransportMode.LOCAL` mode, restores also fail when the `bmgr` tool reports no restored package update.
- **Google Play services skips your app** during a cloud or device-to-device restore. Common causes include an application ID starting with `com.google.` or `com.android.`, an empty backup, or setting `android:allowBackup="false"`. To test an app with such an application ID, use the `LOCAL` mode. For other apps, restores that contain only a restore credential succeed with the `performRestore` method or a `StorageDomain.CustomData` flow.
- **The Google Play services version is lower than 26.33.30** for a cloud or device-to-device restore on a device or emulator that runs API level 36.1 or higher. Update Google Play services through the Play Store on the device, or use a system image that comes with version 26.33.30 or higher.

## Known issues and limitations

Automated backup and restore testing has the following known issues and
limitations:

- Android Studio support for test suites isn't available yet. The code editor might show unresolved reference errors in test suite source files even when your project is configured correctly. Build and run backup and restore tests from the command line using Gradle instead.
- Tests run only on devices and emulators that are connected to your development machine through adb. Firebase Test Lab isn't supported.
- Tests clear your app's data and change backup settings on the devices that they use. We recommend using dedicated test devices.

For changes in each release, see the
[backup and restore testing release notes](https://developer.android.com/studio/preview/backup-restore-testing-release-notes).