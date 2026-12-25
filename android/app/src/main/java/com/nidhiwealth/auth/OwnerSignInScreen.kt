package com.nidhiwealth.auth

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CheckboxDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import com.nidhiwealth.ui.components.NidhiCard
import com.nidhiwealth.ui.components.NidhiPrimaryButton
import com.nidhiwealth.ui.theme.LocalNidhiColors

/** Displays owner sign-in state and emits form actions. */
@Composable
internal fun OwnerSignInScreen(
    state: OwnerAuthState,
    canUseDeviceAuthentication: Boolean,
    onPassword: (String) -> Unit,
    onRememberOnDevice: (Boolean) -> Unit,
    onDeviceUnlock: () -> Unit,
    onSignIn: () -> Unit,
) {
    val focus = LocalFocusManager.current
    val colors = LocalNidhiColors.current
    Surface(
        modifier = Modifier.fillMaxSize(),
        color = MaterialTheme.colorScheme.background,
    ) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .imePadding(),
        ) {
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(bottomStart = 32.dp, bottomEnd = 32.dp))
                    .background(Brush.linearGradient(listOf(colors.cardGradientStart, colors.cardGradientEnd)))
                    .safeDrawingPadding()
                    .padding(horizontal = 24.dp, vertical = 32.dp),
            ) {
                Column(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    Box(
                        modifier = Modifier
                            .size(84.dp)
                            .background(
                                brush = Brush.linearGradient(listOf(Color.White.copy(alpha = 0.28f), colors.aqua.copy(alpha = 0.45f))),
                                shape = CircleShape,
                            ),
                        contentAlignment = Alignment.Center,
                    ) {
                        Column(
                            horizontalAlignment = Alignment.CenterHorizontally,
                            verticalArrangement = Arrangement.spacedBy((-4).dp),
                        ) {
                            Text("₹", color = Color.White, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
                            Text("ನಿಧಿ", color = Color.White, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                        }
                    }
                    Text(
                        text = "Nidhi Wealth",
                        style = MaterialTheme.typography.headlineMedium,
                        color = Color.White,
                    )
                    Text(
                        text = "Personal finance & ledger",
                        style = MaterialTheme.typography.bodyMedium,
                        color = Color.White.copy(alpha = 0.82f),
                    )
                }
            }

            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 20.dp, vertical = 20.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp),
            ) {
                if (state.hasSavedSession && canUseDeviceAuthentication) {
                    NidhiCard(contentPadding = PaddingValues(18.dp)) {
                        Text("Welcome back", style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.onSurface)
                        Text(
                            "Your saved server session is encrypted on this phone.",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                        Spacer(Modifier.height(4.dp))
                        NidhiPrimaryButton(
                            text = "Unlock with fingerprint or phone PIN",
                            onClick = onDeviceUnlock,
                            enabled = !state.busy,
                            containerColor = colors.positive,
                        )
                    }
                }

                NidhiCard(contentPadding = PaddingValues(18.dp)) {
                    Text("Owner sign-in", style = MaterialTheme.typography.titleLarge, color = MaterialTheme.colorScheme.onSurface)
                    OutlinedTextField(
                        value = state.password,
                        onValueChange = onPassword,
                        enabled = !state.busy,
                        label = { Text("Owner password") },
                        singleLine = true,
                        visualTransformation = PasswordVisualTransformation(),
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
                        shape = RoundedCornerShape(14.dp),
                        colors = OutlinedTextFieldDefaults.colors(
                            focusedBorderColor = MaterialTheme.colorScheme.primary,
                            unfocusedBorderColor = colors.subtleBorder,
                        ),
                        modifier = Modifier.fillMaxWidth(),
                    )
                    if (canUseDeviceAuthentication) {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(4.dp),
                        ) {
                            Checkbox(
                                checked = state.rememberOnDevice,
                                onCheckedChange = onRememberOnDevice,
                                enabled = !state.busy,
                                colors = CheckboxDefaults.colors(checkedColor = MaterialTheme.colorScheme.primary),
                            )
                            Column {
                                Text("Remember this device", style = MaterialTheme.typography.titleSmall)
                                Text(
                                    "Unlock with fingerprint or phone PIN",
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                            }
                        }
                    }
                    Spacer(Modifier.height(4.dp))
                    NidhiPrimaryButton(
                        text = if (state.busy) "Signing in…" else "Sign in",
                        onClick = {
                            focus.clearFocus()
                            onSignIn()
                        },
                        enabled = !state.busy && state.password.isNotEmpty(),
                    )
                    state.message?.let { message ->
                        Surface(
                            shape = RoundedCornerShape(12.dp),
                            color = colors.debitSoft,
                            modifier = Modifier.fillMaxWidth(),
                        ) {
                            Text(
                                text = message,
                                style = MaterialTheme.typography.bodySmall,
                                color = colors.debit,
                                modifier = Modifier.padding(12.dp),
                            )
                        }
                    }
                }
            }
        }
    }
}
