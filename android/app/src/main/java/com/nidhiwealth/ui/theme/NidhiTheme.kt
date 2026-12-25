package com.nidhiwealth.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

@Immutable
internal data class NidhiExtendedColors(
    val positive: Color,
    val positiveSoft: Color,
    val debit: Color,
    val debitSoft: Color,
    val aqua: Color,
    val aquaSoft: Color,
    val cardGradientStart: Color,
    val cardGradientEnd: Color,
    val navBarContainer: Color,
    val navPillSelected: Color,
    val navPillSelectedContent: Color,
    val cardSurface: Color,
    val subtleBorder: Color,
)

private val LightColorScheme = lightColorScheme(
    primary = Color(0xFF4B5EC0),
    onPrimary = Color.White,
    primaryContainer = Color(0xFFE3E8FF),
    onPrimaryContainer = Color(0xFF1B2660),
    secondary = Color(0xFF1A96A8),
    onSecondary = Color.White,
    secondaryContainer = Color(0xFFE4F7F9),
    onSecondaryContainer = Color(0xFF0E4752),
    tertiary = Color(0xFF16A34A),
    onTertiary = Color.White,
    background = Color(0xFFF4F6FB),
    onBackground = Color(0xFF1B2141),
    surface = Color(0xFFFFFFFF),
    onSurface = Color(0xFF1B2141),
    surfaceVariant = Color(0xFFEBF0FA),
    onSurfaceVariant = Color(0xFF64748B),
    outline = Color(0xFFCBD5E1),
    outlineVariant = Color(0xFFE2E8F0),
    error = Color(0xFFDC2626),
    onError = Color.White,
)

private val DarkColorScheme = darkColorScheme(
    primary = Color(0xFF7B8EF5),
    onPrimary = Color(0xFF10183D),
    primaryContainer = Color(0xFF283575),
    onPrimaryContainer = Color(0xFFE3E8FF),
    secondary = Color(0xFF67D4E3),
    onSecondary = Color(0xFF08313A),
    secondaryContainer = Color(0xFF14353F),
    onSecondaryContainer = Color(0xFFC9F2F7),
    tertiary = Color(0xFF4ADE80),
    onTertiary = Color(0xFF0A2E17),
    background = Color(0xFF0F1424),
    onBackground = Color(0xFFF1F5F9),
    surface = Color(0xFF181F36),
    onSurface = Color(0xFFF1F5F9),
    surfaceVariant = Color(0xFF232C4A),
    onSurfaceVariant = Color(0xFF94A3B8),
    outline = Color(0xFF475569),
    outlineVariant = Color(0xFF2A3555),
    error = Color(0xFFF87171),
    onError = Color(0xFF450A0A),
)

private val LightExtendedColors = NidhiExtendedColors(
    positive = Color(0xFF16A34A),
    positiveSoft = Color(0xFFE6F9EE),
    debit = Color(0xFFDC2626),
    debitSoft = Color(0xFFFEECEC),
    aqua = Color(0xFF7AD7E2),
    aquaSoft = Color(0xFFE4F7F9),
    cardGradientStart = Color(0xFF5366CC),
    cardGradientEnd = Color(0xFF33449E),
    navBarContainer = Color(0xFF4B5EC0),
    navPillSelected = Color(0xFFFFFFFF),
    navPillSelectedContent = Color(0xFF4B5EC0),
    cardSurface = Color(0xFFFFFFFF),
    subtleBorder = Color(0xFFE6ECF5),
)

private val DarkExtendedColors = NidhiExtendedColors(
    positive = Color(0xFF4ADE80),
    positiveSoft = Color(0xFF123321),
    debit = Color(0xFFF87171),
    debitSoft = Color(0xFF3B1A1A),
    aqua = Color(0xFF56C9D8),
    aquaSoft = Color(0xFF153440),
    cardGradientStart = Color(0xFF4254B3),
    cardGradientEnd = Color(0xFF232E70),
    navBarContainer = Color(0xFF314091),
    navPillSelected = Color(0xFFEEF2FF),
    navPillSelectedContent = Color(0xFF2F3F96),
    cardSurface = Color(0xFF181F36),
    subtleBorder = Color(0xFF293454),
)

internal val LocalNidhiColors = staticCompositionLocalOf { LightExtendedColors }

private val NidhiTypography = Typography(
    headlineLarge = TextStyle(fontSize = 28.sp, lineHeight = 34.sp, fontWeight = FontWeight.Bold, letterSpacing = (-0.4).sp),
    headlineMedium = TextStyle(fontSize = 24.sp, lineHeight = 30.sp, fontWeight = FontWeight.Bold, letterSpacing = (-0.3).sp),
    headlineSmall = TextStyle(fontSize = 20.sp, lineHeight = 26.sp, fontWeight = FontWeight.Bold),
    titleLarge = TextStyle(fontSize = 18.sp, lineHeight = 24.sp, fontWeight = FontWeight.SemiBold),
    titleMedium = TextStyle(fontSize = 16.sp, lineHeight = 22.sp, fontWeight = FontWeight.SemiBold),
    titleSmall = TextStyle(fontSize = 14.sp, lineHeight = 20.sp, fontWeight = FontWeight.SemiBold),
    bodyLarge = TextStyle(fontSize = 15.sp, lineHeight = 22.sp, fontWeight = FontWeight.Normal),
    bodyMedium = TextStyle(fontSize = 14.sp, lineHeight = 20.sp, fontWeight = FontWeight.Normal),
    bodySmall = TextStyle(fontSize = 12.sp, lineHeight = 16.sp, fontWeight = FontWeight.Normal),
    labelLarge = TextStyle(fontSize = 14.sp, lineHeight = 18.sp, fontWeight = FontWeight.SemiBold),
    labelMedium = TextStyle(fontSize = 12.sp, lineHeight = 16.sp, fontWeight = FontWeight.SemiBold),
    labelSmall = TextStyle(fontSize = 11.sp, lineHeight = 14.sp, fontWeight = FontWeight.Medium),
)

private val NidhiShapes = Shapes(
    small = RoundedCornerShape(10.dp),
    medium = RoundedCornerShape(16.dp),
    large = RoundedCornerShape(22.dp),
)

/** Tabular numerals modifier for aligned INR amounts. */
internal fun TextStyle.tabular(): TextStyle = copy(fontFeatureSettings = "tnum")

/** Application theme combining calm indigo/aqua cards with high-clarity INR hierarchy. */
@Composable
internal fun NidhiTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    content: @Composable () -> Unit,
) {
    val extended = if (darkTheme) DarkExtendedColors else LightExtendedColors
    CompositionLocalProvider(LocalNidhiColors provides extended) {
        MaterialTheme(
            colorScheme = if (darkTheme) DarkColorScheme else LightColorScheme,
            typography = NidhiTypography,
            shapes = NidhiShapes,
            content = content,
        )
    }
}
