package com.nidhiwealth.auth

import android.content.Context
import android.os.Build
import android.util.Base64
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties

internal data class StoredOwnerSession(val token: String, val expiresAtMillis: Long)

/** Persists only an expiring bearer token, protected by a user-authenticated Android Keystore key. */
internal class SecureSessionStore(context: Context) {
    private val preferences = context.getSharedPreferences(PREFERENCES, Context.MODE_PRIVATE)
    private val keyStore = KeyStore.getInstance(ANDROID_KEY_STORE).apply { load(null) }

    fun hasValidSession(): Boolean {
        val expiresAt = preferences.getLong(KEY_EXPIRES_AT, 0L)
        val ciphertext = preferences.getString(KEY_CIPHERTEXT, null)
        val iv = preferences.getString(KEY_IV, null)
        if (expiresAt <= System.currentTimeMillis() || ciphertext.isNullOrBlank() || iv.isNullOrBlank()) {
            clear()
            return false
        }
        return true
    }

    /** Must be called immediately after successful device authentication. */
    fun save(token: String, expiresAtMillis: Long) {
        val cipher = Cipher.getInstance(TRANSFORMATION)
        cipher.init(Cipher.ENCRYPT_MODE, getOrCreateKey())
        val encrypted = cipher.doFinal(token.toByteArray(Charsets.UTF_8))
        check(
            preferences.edit()
                .putString(KEY_CIPHERTEXT, Base64.encodeToString(encrypted, Base64.NO_WRAP))
                .putString(KEY_IV, Base64.encodeToString(cipher.iv, Base64.NO_WRAP))
                .putLong(KEY_EXPIRES_AT, expiresAtMillis)
                .commit(),
        ) { "Could not persist the encrypted owner session." }
    }

    /** Must be called immediately after successful device authentication. */
    fun restore(): StoredOwnerSession? {
        if (!hasValidSession()) return null
        val encrypted = Base64.decode(requireNotNull(preferences.getString(KEY_CIPHERTEXT, null)), Base64.NO_WRAP)
        val iv = Base64.decode(requireNotNull(preferences.getString(KEY_IV, null)), Base64.NO_WRAP)
        val cipher = Cipher.getInstance(TRANSFORMATION)
        cipher.init(Cipher.DECRYPT_MODE, getOrCreateKey(), GCMParameterSpec(GCM_TAG_LENGTH_BITS, iv))
        val token = cipher.doFinal(encrypted).toString(Charsets.UTF_8)
        return StoredOwnerSession(token, preferences.getLong(KEY_EXPIRES_AT, 0L))
    }

    fun clear() {
        if (!preferences.edit().clear().commit()) {
            android.util.Log.e("NidhiAuth", "Could not clear the saved session metadata")
        }
        try {
            if (keyStore.containsAlias(KEY_ALIAS)) keyStore.deleteEntry(KEY_ALIAS)
        } catch (error: Exception) {
            android.util.Log.w("NidhiAuth", "Could not remove the saved-session Keystore key", error)
        }
    }

    private fun getOrCreateKey(): SecretKey {
        (keyStore.getKey(KEY_ALIAS, null) as? SecretKey)?.let { return it }
        val authenticationWindowSeconds = 15
        val builder = KeyGenParameterSpec.Builder(
            KEY_ALIAS,
            KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT,
        )
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
            .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
            .setUserAuthenticationRequired(true)
            .setInvalidatedByBiometricEnrollment(true)

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            builder.setUserAuthenticationParameters(
                authenticationWindowSeconds,
                KeyProperties.AUTH_BIOMETRIC_STRONG or KeyProperties.AUTH_DEVICE_CREDENTIAL,
            )
        } else {
            builder.setUserAuthenticationValidityDurationSeconds(authenticationWindowSeconds)
        }

        return KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, ANDROID_KEY_STORE).run {
            init(builder.build())
            generateKey()
        }
    }

    private companion object {
        const val ANDROID_KEY_STORE = "AndroidKeyStore"
        const val KEY_ALIAS = "nidhi_owner_session"
        const val PREFERENCES = "secure_owner_session"
        const val KEY_CIPHERTEXT = "token_ciphertext"
        const val KEY_IV = "token_iv"
        const val KEY_EXPIRES_AT = "expires_at"
        const val TRANSFORMATION = "AES/GCM/NoPadding"
        const val GCM_TAG_LENGTH_BITS = 128
    }
}
