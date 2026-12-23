package com.nidhiwealth.auth

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp

/** Displays owner sign-in state and emits form actions. */
@Composable
internal fun OwnerSignInScreen(state: OwnerAuthState, onPassword: (String) -> Unit, onSignIn: () -> Unit) {
    val focus = LocalFocusManager.current
    Surface(modifier = Modifier.fillMaxSize()) {
        Column(
            modifier = Modifier.safeDrawingPadding().imePadding().padding(24.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text("Owner sign-in", style = MaterialTheme.typography.headlineSmall)
            OutlinedTextField(
                value = state.password, onValueChange = onPassword, enabled = !state.busy,
                label = { Text("Owner password") }, singleLine = true,
                visualTransformation = PasswordVisualTransformation(),
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
                modifier = Modifier.fillMaxWidth(),
            )
            Button(onClick = {
                focus.clearFocus()
                onSignIn()
            }, enabled = !state.busy && state.password.isNotEmpty()) {
                Text(if (state.busy) "Signing in…" else "Sign in")
            }
            state.message?.let { Text(it) }
        }
    }
}
