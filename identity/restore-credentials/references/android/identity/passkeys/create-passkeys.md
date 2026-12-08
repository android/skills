Before your users can authenticate with passkeys, your app must first register
or create the passkey for their account.

To create the passkey, obtain details required to create the passkey from your
app server, and then call the Credential Manager API, which returns a public and
private key pair. The returned private key is stored in a credential provider,
such as Google Password Manager, as a passkey. The public key is stored on your
app server.

> [!TIP]
> **Tip:** While designing authentication flows with passkeys, make sure that you follow the [UX guidelines for passkeys](https://developer.android.com/design/ui/mobile/guides/patterns/passkeys).

![Passkeys are stored in a credential provider and public keys are stored on the app server](https://developer.android.com/static/identity/passkeys/images/create-passkeys.png) **Figure 1:**Creation of passkeys

## Prerequisites

Make sure that you have set up [Digital Asset Links](https://developer.android.com/identity/credential-manager/prerequisites) and that you target
devices running Android 9 (API level 28) or higher.

## Overview

This guide focuses on the changes required in your [relying party client app](https://developer.android.com/identity/credential-manager#authentication-terminology)
to create a passkey, and gives a brief overview of the [relying party app
server](https://developer.android.com/identity/credential-manager#authentication-terminology) implementation. To learn more about the server-side integration, see
[Server-side passkey registration](https://developers.google.com/identity/passkeys/developer-guides/server-registration).

1. [**Add dependencies to your app**](https://developer.android.com/identity/passkeys/create-passkeys#add-dependencies): Add the required Credential Manager libraries.
2. [**Instantiate Credential Manager**](https://developer.android.com/identity/passkeys/create-passkeys#instantiate): Create a Credential Manager instance.
3. [**Get credential creation options from the app server**](https://developer.android.com/identity/passkeys/create-passkeys#get-options): From your app server, send the client app the details required to create the passkey, such as information about the app, the user, as well as a `challenge` and other fields.
4. [**Request a passkey**](https://developer.android.com/identity/passkeys/create-passkeys#request-passkey): In your app, use the details received from the app server to create a [`CreatePublicKeyCredentialRequest`](https://developer.android.com/reference/androidx/credentials/CreatePublicKeyCredentialRequest) object and use this object to invoke the `credentialManager.createCredential()` method to create a passkey.
5. [**Handle the passkey creation response**](https://developer.android.com/identity/passkeys/create-passkeys#handle-response): When you receive the credentials on your client app, you must encode, serialize and then send the public key to the app server. You must also handle each of the exceptions that can occur in case of passkey creation.
6. [**Verify and save the public key on the server**](https://developer.android.com/identity/passkeys/create-passkeys#verify): Complete the server-side steps to verify the origin of the credential and then save the public key.
7. [**Notify the user**](https://developer.android.com/identity/passkeys/create-passkeys#notify): Notify the user that their passkey has been created.

> [!TIP]
> **Tip:** To enhance the user experience during sign-up, add support for [Restore Credentials](https://developer.android.com/identity/sign-in/restore-credentials) on new Android devices and [suppress autofill save
> dialogs on credential fields](https://developer.android.com/identity/passkeys/create-passkeys#suppress-autofill).

## Add dependencies to your app

Add the following dependencies to your app module's `build.gradle` file:

### Kotlin

```kotlin
dependencies {
    implementation("androidx.credentials:credentials:1.7.0-alpha03")
    implementation("androidx.credentials:credentials-play-services-auth:1.7.0-alpha03")
}
```

### Groovy

```groovy
dependencies {
    implementation "androidx.credentials:credentials:1.7.0-alpha03"
    implementation "androidx.credentials:credentials-play-services-auth:1.7.0-alpha03"
}
```

> [!NOTE]
> **Note:** Use the latest available versions of the dependencies. Versions of [`androidx.credentials`](https://developer.android.com/identity/passkeys/create-passkeys#automatic-upgrade) earlier than version 1.2 throw an `UnsupportedOperationException("Post-U not supported yet")` exception on Android 14.

## Instantiate Credential Manager

Use your app or activity context to create a `CredentialManager` object.

```kotlin
// Use your app or activity context to instantiate a client instance of
// CredentialManager.
private val credentialManager = CredentialManager.create(context)
```

## Get credential creation options from your app server

When the user clicks a "Create Passkey" button or when a new user signs up, make
a request from your app to your app server to obtain the information required to
start the passkey registration process.

Use a FIDO-compliant library in your app server to send your client app the
information required to create a passkey, such as information about the user,
the app, and additional configuration properties. To learn more, see [Server
side passkey registration](https://developers.google.com/identity/passkeys/developer-guides/server-registration).

In the client app, decode the public key creation options sent by the app
server. These are usually represented in JSON format. To learn more about how
this decoding is done for web clients, see [Encoding and
Decoding](https://developers.google.com/identity/passkeys/developer-guides/server-registration#encoding_and_decoding). For Android client apps, you must handle the decoding
separately.

> [!NOTE]
> **Note:** On your app server, securely store the `challenge` so that you can later verify the origin of the credential.

The following snippet shows the structure the public key creation options sent
by the app server:

```json
{
  "challenge": "<base64url-encoded challenge>",
  "rp": {
    "name": "<relying party name>",
    "id": "<relying party host name>"
  },
  "user": {
    "id": "<base64url-encoded user ID>",
    "name": "<user name>",
    "displayName": "<user display name>"
  },
  "pubKeyCredParams": [
    {
      "type": "public-key",
      "alg": -7
    }
  ],
  "attestation": "none",
  "excludeCredentials": [
    {
        "id": "<base64url-encoded credential ID to exclude>", 
        "type": "public-key"
    }
  ],
  "authenticatorSelection": {
    "requireResidentKey": true,
    "residentKey": "required",
    "userVerification": "required"
  }
}
```

Key fields in the public key creation options include:

- `challenge`: A server-generated random string that is used to prevent replay attacks.
- `rp`: Details about the app.
  - `rp.name`: The app's name.
  - `rp.id`: The app's domain or subdomain.
- `user`: Details about the user.
  - `id`: The user's unique ID. This value must not include personally identifying information, for example, email addresses or usernames. You can use a random, 16-byte value.
  - `name`: A unique identifier for the account that the user will recognise, such as their email address or username. This will be displayed in the account selector. If using a username, use the same value as in password authentication.
  - `displayName`: An optional, user-friendly name for the account intended for display in the account selector.
- `authenticatorSelection`: Details about the device that will be used for authentication.
  - `authenticatorAttachment`: Indicates the preferred [authenticator](https://www.w3.org/TR/webauthn/#authenticator). The possible values are as follows:
    - `platform`: This value is used for an authenticator built into the user's device, such as a fingerprint sensor.
    - `cross-platform`: This value is used for roaming devices such as security keys. It is not typically used in the passkey context.
    - Unspecified (recommended): Leaving this value unspecified provides users with the flexibility to create passkeys on their preferred devices. In most cases, leaving the parameter unspecified is the best option.
  - `requireResidentKey`: To create a passkey, set the value of this `Boolean` field to `true`.
  - `residentKey`: To create a passkey, set the value to `required`.
  - `userVerification`: Used to specify the requirements for user verification during a passkey registration. The possible values are as follows:
    - `preferred`: Use this value if you prioritize user experience over protection, such as in environments where user verification causes more friction than protection.
    - `required`: Use this value if invoking a user verification method available on the device is required.
    - `discouraged`: Use this value if using a user verification method is discouraged.   
      To learn more about `userVerification`, see [userVerification deep dive](https://web.dev/articles/webauthn-user-verification).
- `excludeCredentials`: List credential IDs in an [array](https://w3c.github.io/webauthn/#dom-publickeycredentialcreationoptions-excludecredentials) to prevent the creation of a duplicate passkey if one already exists with the same credential provider.

## Create a passkey

After you have parsed the server-side public key creation options, create a
passkey by wrapping these options in a `CreatePublicKeyCredentialRequest` object
and calling `createCredential()`.

The `createPublicKeyCredentialRequest` includes the following:

- `requestJson`: The credential creation options sent by the app server.
- `preferImmediatelyAvailableCredentials`: This is an optional Boolean field that defines whether to only use locally-available or credential provider-synced credentials to fulfill the request, instead of credentials from security keys or [hybrid](https://w3c.github.io/webauthn/#dom-authenticatortransport-hybrid) key flows. The possible usages are as follows:
  - `false` (default): Use this value if the call to Credential Manager was triggered by an explicit user action.
  - `true`: Use this value if Credential Manager is opportunistically called, such as when first opening the app.   
    If you set the value to `true` and there are no immediately available credentials, Credential Manager won't show any UI and the request will fail immediately, returning NoCredentialException for get requests and [`CreateCredentialNoCreateOptionException`](https://developer.android.com/reference/kotlin/androidx/credentials/exceptions/CreateCredentialNoCreateOptionException) for create requests.
- `origin`: This field is automatically set for Android apps. For browsers and similarly privileged apps that need to set `origin`, see [Make Credential
  Manager calls on behalf of other parties for privileged apps](https://developer.android.com/identity/sign-in/privileged-apps).
- `isConditional`: This is an optional field that defaults to `false`. For more information, see [Automatically create a passkey](https://developer.android.com/identity/passkeys/create-passkeys#automatic-upgrade).

Calling the `createCredential()` function launches Credential Manager's built-in
bottom sheet UI that prompts the user to use a passkey and to select a
credential provider and account for storage. However, if `isConditional` is set
to `true`, the bottom sheet UI does not display, and the passkey is
automatically created.

### Automatically create a passkey

You can automatically create a passkey for a user after a successful password
login by setting the `isConditional` parameter to `true` in your
`CreatePublicKeyCredentialRequest` while creating a passkey. If the user doesn't
already have a passkey, your app will automatically attempt to create one in the
background and store it in the user's credential provider, such as Google
Password Manager. For an example of how this is implemented, see the [public
sample](https://github.com/android/identity-samples/blob/main/Shrine/app/src/main/java/com/authentication/shrine/ui/AuthenticationScreen.kt#L98).
![An example of the notification Google Password Manager shows after passkey creation](https://developer.android.com/static/identity/passkeys/images/conditional-create-gpm.svg) **Figure 2:**Google Password Manager notification

> [!NOTE]
> **Note:** If a passkey is created automatically, credential providers are responsible for notifying users about a newly created passkey. Google Password Manager notifies users when a passkey is automatically created. However, other credential providers might have their own conditions and notifications for this feature.

## Handle the response

After the user is verified using the device's screen lock, a passkey is created
and stored in the user's selected credential provider.

The response after you successfully call `createCredential()` is a
[PublicKeyCredential](https://developer.android.com/jetpack/androidx/releases/credentials) object.

The `PublicKeyCredential` looks as follows:

```json
{
  "id": "<identifier>",
  "type": "public-key",
  "rawId": "<identifier>",
  "response": {
    "clientDataJSON": "<ArrayBuffer encoded object with the origin and signed challenge>",
    "attestationObject": "<ArrayBuffer encoded object with the public key and other information.>"
  },
  "authenticatorAttachment": "platform"
}
```

In the client app, serialize the object and send it to the app server.

Add code to handle failures as shown in the following snippet:

```kotlin
fun handleFailure(e: CreateCredentialException) {
    when (e) {
        is CreatePublicKeyCredentialDomException -> {
            // Handle the passkey DOM errors thrown according to the
            // WebAuthn spec.
        }
        is CreateCredentialCancellationException -> {
            // The user intentionally canceled the operation and chose not
            // to register the credential.
        }
        is CreateCredentialInterruptedException -> {
            // Retry-able error. Consider retrying the call.
        }
        is CreateCredentialProviderConfigurationException -> {
            // Your app is missing the provider configuration dependency.
            // Most likely, you're missing the
            // "credentials-play-services-auth" module.
        }
        is CreateCredentialCustomException -> {
            // You have encountered an error from a 3rd-party SDK. If you
            // make the API call with a request object that's a subclass of
            // CreateCustomCredentialRequest using a 3rd-party SDK, then you
            // should check for any custom exception type constants within
            // that SDK to match with e.type. Otherwise, drop or log the
            // exception.
        }
        else -> Log.w(TAG, "Unexpected exception type ${e::class.java.name}")
    }
}
```

## Verify and save the public key on the app server

On the app server, you must verify the public key credential and then [save the
public key](https://web.dev/articles/passkey-registration#save-credential).

To verify the public key credential's origin, compare it against an allow list
of approved apps. If a key has an unrecognized origin, reject it.

> [!NOTE]
> **Note:** An app's origin is based on its unique identity, which is the SHA-256 fingerprint of its signing certificate.

To obtain the app's SHA 256 fingerprint:

1. Print your release app's signing certificate by running the following
   command in a terminal:

       keytool -list -keystore <path-to-apk-signing-keystore>

   In the response, identify the signing certificate's SHA 256 fingerprint,
   mentioned as `Certificate fingerprints block` : `SHA256`.
2. Encode the SHA256 fingerprint with base64url encoding. This Python example
   demonstrates how to properly encode the fingerprint:

   ```python
   import binascii
   import base64
   fingerprint = '<SHA256 finerprint>' # your app's SHA256 fingerprint
   print(base64.urlsafe_b64encode(binascii.a2b_hex(fingerprint.replace(':', ''))).decode('utf8').replace('=', ''))
   ```
3. Append `android:apk-key-hash`: to the start of the output from the previous
   step so that you get something that is similar to the following:

       android:apk-key-hash:<encoded SHA 256 fingerprint>

   The result should match with an allowed origin on your app server. If you
   have multiple signing certificates, such as certificates for debugging and
   release, or multiple apps, then repeat the process and accept all the
   origins as valid on the app server.

> [!NOTE]
> **Note:** When you save the passkey on the app server, make sure that you save the Authenticator Attestation Globally Unique Identifier ([AAGUID](https://web.dev/articles/webauthn-aaguid)) from the client data. The AAGUID is a unique number that identifies the model of the authenticator. For more information, see [Manage passkeys](https://developer.android.com/identity/passkeys/manage-passkeys).

## Notify the user

After the passkey is successfully created, notify your users about the passkey
and inform them that they can manage their passkeys from their credential
provider app or from [within the app settings](https://developer.android.com/identity/passkeys/manage-passkeys). Notify users by using a
custom dialog, notification, or snackbar. Since an unexpected passkey creation
by a malicious entity requires an immediate security alert, consider
supplementing these in-app methods with external communication, such as an
email.

## Enhance the user experience

To enhance the user experience while implementing sign-up with Credential
Manager, consider adding support for Restore Credentials and suppressing
autofill save dialogs.

### Add functionality to restore credentials on a new device

User-created passkeys require interactive user verification (`uv = true`) when
signing in on a new device, so supporting passkeys alone doesn't silently sign
users back in after a device transfer. To automatically restore active sessions
when users upgrade to a new device, pair passkeys with
[Restore Credentials](https://developer.android.com/identity/sign-in/restore-credentials). Because Restore Credentials uses the same WebAuthn
public-key format with silent verification (`uv = false`), your passkey relying
party server can validate restore keys alongside user-created passkeys.

We recommend pairing Restore Credentials with [`BackupAgent`](https://developer.android.com/reference/android/app/backup/BackupAgent) when
`android:allowBackup="true"` so your app restores sign-in silently in the
background during device setup, before users open your app. Using `BackupAgent`
isn't required. If your app sets `android:allowBackup="false"`, it can still
restore sessions on first launch.

### Suppress autofill save dialogs (optional)

If your sign-up flow also saves passwords with Credential Manager using a
[`CreatePasswordRequest`](https://developer.android.com/reference/androidx/credentials/CreatePasswordRequest) object and the `createCredential` method, Autofill
with Google can prompt to save the password when the user navigates away,
causing duplicate save dialogs.

To suppress the Autofill with Google credential save dialog on Android 8.0
(API level 26) and higher, combine the case-sensitive
`saveSuppressionCredential` autofill hint with your existing credential autofill
hints. For details and Compose and Views examples, see
[Configure autofill on credential fields](https://developer.android.com/identity/passwords#autofill).

> [!NOTE]
> **Note:** The [`android:isCredential`](https://developer.android.com/reference/android/view/View#attr_android:isCredential) attribute is deprecated and no longer needed. Use the `saveSuppressionCredential` autofill hint instead.

## Next steps

- [Sign in with passkeys](https://developer.android.com/identity/passkeys/sign-in-with-passkeys)
- [Manage passkeys](https://developer.android.com/identity/passkeys/manage-passkeys)
- [Understand passkey user experience flows](https://developer.android.com/design/ui/mobile/guides/patterns/passkeys)