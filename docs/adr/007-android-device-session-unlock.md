# 007 Android device-authenticated session unlock

## Context

Android currently keeps the owner's bearer session in memory, so process exit
requires another owner-password sign-in. A local unlock option should not save
the owner password or change server authentication.

## Decision

Let the owner opt in to saving the current, expiring bearer token on the device.
Encrypt it with an Android Keystore AES-GCM key that requires recent device
authentication. Use Android's system prompt for a strong biometric and, where
supported, the device's screen-lock credential. Restore the token only after
successful local authentication. Keep normal owner-password sign-in available.

Clear the saved token on sign-out, server session rejection, expiry, malformed
storage, or Keystore failure. Do not persist the owner password. Device unlock
does not extend the server-issued token lifetime.

## Trade-offs

This adds AndroidX Biometric and local encrypted storage. Devices without an
enrolled supported authenticator continue to use password sign-in. Biometric
enrollment changes or Keystore invalidation may require password sign-in again.
The existing server session lifetime and revocation remain authoritative.
