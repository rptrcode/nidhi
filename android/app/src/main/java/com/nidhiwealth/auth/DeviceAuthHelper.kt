package com.nidhiwealth.auth

import android.content.Context
import android.os.Build
import androidx.biometric.BiometricManager
import androidx.biometric.BiometricPrompt
import androidx.fragment.app.FragmentActivity

private fun allowedAuthenticators(): Int =
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
        BiometricManager.Authenticators.BIOMETRIC_STRONG or
            BiometricManager.Authenticators.DEVICE_CREDENTIAL
    } else {
        BiometricManager.Authenticators.BIOMETRIC_STRONG
    }

/** Checks whether biometric or screen-lock authentication is available on this device. */
internal fun canAuthenticateWithDevice(context: Context): Boolean =
    BiometricManager.from(context).canAuthenticate(allowedAuthenticators()) ==
        BiometricManager.BIOMETRIC_SUCCESS

/** Prompts the owner to unlock the saved session with device authentication. */
internal fun showDeviceAuthentication(
    activity: FragmentActivity,
    onAuthenticated: () -> Unit,
    onError: (String) -> Unit,
) {
    val prompt = BiometricPrompt(
        activity,
        activity.mainExecutor,
        object : BiometricPrompt.AuthenticationCallback() {
            override fun onAuthenticationSucceeded(result: BiometricPrompt.AuthenticationResult) {
                onAuthenticated()
            }

            override fun onAuthenticationError(errorCode: Int, errString: CharSequence) {
                if (errorCode != BiometricPrompt.ERROR_USER_CANCELED &&
                    errorCode != BiometricPrompt.ERROR_CANCELED
                ) {
                    onError("Device unlock was unavailable. Use your owner password instead.")
                }
            }
        },
    )
    val promptInfo = BiometricPrompt.PromptInfo.Builder()
        .setTitle("Unlock Nidhi Wealth")
        .setSubtitle("Use fingerprint or your phone's screen lock")
        .setAllowedAuthenticators(allowedAuthenticators())
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.R) {
        promptInfo.setNegativeButtonText("Use owner password")
    }
    prompt.authenticate(promptInfo.build())
}
