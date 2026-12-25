package com.nidhiwealth

import android.os.Bundle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.remember
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat
import androidx.fragment.app.FragmentActivity
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import com.nidhiwealth.auth.OwnerAuthViewModel
import com.nidhiwealth.auth.OwnerSignInScreen
import com.nidhiwealth.auth.SecureSessionStore
import com.nidhiwealth.auth.canAuthenticateWithDevice
import com.nidhiwealth.auth.showDeviceAuthentication
import com.nidhiwealth.core.network.ApiClient
import com.nidhiwealth.navigation.OwnerAppShell
import com.nidhiwealth.ui.theme.NidhiTheme

/** Thin Activity entry point hosting owner authentication and the signed-in app shell. */
class MainActivity : FragmentActivity() {
    private val client = BuildConfig.API_BASE_URL.takeIf { it.isNotBlank() }?.let(::ApiClient)

    private val auth by viewModels<OwnerAuthViewModel> {
        viewModelFactory { initializer { OwnerAuthViewModel(client, SecureSessionStore(applicationContext)) } }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setImmersiveFullscreen()
        setContent {
            val session by auth.session.collectAsStateWithLifecycle()
            val authState by auth.state.collectAsStateWithLifecycle()
            val deviceAuthenticationAvailable = remember { canAuthenticateWithDevice(this) }
            NidhiTheme {
                LaunchedEffect(authState.enrollmentPending) {
                    if (authState.enrollmentPending) {
                        showDeviceAuthentication(
                            activity = this@MainActivity,
                            onAuthenticated = auth::saveSessionAfterDeviceAuthentication,
                            onError = { auth.cancelEnrollment() },
                        )
                    }
                }
                val current = session
                if (current == null) {
                    OwnerSignInScreen(
                        state = authState,
                        canUseDeviceAuthentication = deviceAuthenticationAvailable,
                        onPassword = auth::updatePassword,
                        onRememberOnDevice = auth::setRememberOnDevice,
                        onDeviceUnlock = {
                            showDeviceAuthentication(
                                activity = this@MainActivity,
                                onAuthenticated = auth::restoreSessionAfterDeviceAuthentication,
                                onError = auth::reportDeviceUnlockFailure,
                            )
                        },
                        onSignIn = auth::signIn,
                    )
                } else {
                    key(current) { OwnerAppShell(auth, auth::signOut) }
                }
            }
        }
    }

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (hasFocus) setImmersiveFullscreen()
    }

    private fun setImmersiveFullscreen() {
        WindowCompat.setDecorFitsSystemWindows(window, false)
        WindowInsetsControllerCompat(window, window.decorView).apply {
            systemBarsBehavior = WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
            hide(WindowInsetsCompat.Type.systemBars())
        }
    }
}
