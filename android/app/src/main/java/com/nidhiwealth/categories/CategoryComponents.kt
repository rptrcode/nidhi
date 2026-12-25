package com.nidhiwealth.categories

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.nidhiwealth.ui.theme.LocalNidhiColors

private val SWATCH_COLORS = listOf(
    "#6366F1", "#10B981", "#EC4899", "#EF4444", "#F59E0B", "#0EA5E9", "#8B5CF6", "#14B8A6",
)

internal fun parseHexColor(hex: String?, fallback: Color): Color {
    if (hex.isNullOrBlank()) return fallback
    return try {
        Color(android.graphics.Color.parseColor(hex))
    } catch (_: IllegalArgumentException) {
        fallback
    }
}

/** Color-coded category pill with an "Uncategorized" neutral fallback. */
@Composable
internal fun CategoryPill(
    name: String?,
    colorHex: String?,
    modifier: Modifier = Modifier,
) {
    val fallback = MaterialTheme.colorScheme.onSurfaceVariant
    val tint = if (name != null) parseHexColor(colorHex, MaterialTheme.colorScheme.primary) else fallback
    val bg = if (name != null) tint.copy(alpha = 0.14f) else MaterialTheme.colorScheme.surfaceVariant
    Surface(
        modifier = modifier,
        shape = RoundedCornerShape(6.dp),
        color = bg,
    ) {
        Text(
            text = name ?: "Uncategorized",
            style = MaterialTheme.typography.labelSmall,
            color = tint,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
            modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp),
        )
    }
}

/** Horizontal category selector with optional server suggestion, custom category dialog, and tags input. */
@Composable
internal fun CategoryPickerSection(
    categories: List<CategoryOption>,
    selectedCategoryId: Long?,
    suggestedCategory: CategorySuggestion?,
    tagsInput: String,
    enabled: Boolean,
    onSelectCategory: (Long?) -> Unit,
    onCreateCategory: (name: String, colorHex: String) -> Unit,
    onTagsInputChange: (String) -> Unit,
) {
    val colors = LocalNidhiColors.current
    var showCreateDialog by remember { mutableStateOf(false) }

    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                text = "Category",
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            if (suggestedCategory?.categoryId != null &&
                suggestedCategory.categoryName != null &&
                suggestedCategory.categoryId != selectedCategoryId
            ) {
                Surface(
                    shape = RoundedCornerShape(8.dp),
                    color = colors.aquaSoft,
                    modifier = Modifier
                        .clip(RoundedCornerShape(8.dp))
                        .clickable(enabled = enabled) { onSelectCategory(suggestedCategory.categoryId) },
                ) {
                    Text(
                        text = "Suggested: ${suggestedCategory.categoryName}",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.secondary,
                        fontWeight = FontWeight.SemiBold,
                        modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
                    )
                }
            }
        }

        LazyRow(
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            contentPadding = PaddingValues(vertical = 2.dp),
        ) {
            item(key = "cat-none") {
                CategorySelectChip(
                    label = "Uncategorized",
                    colorHex = null,
                    selected = selectedCategoryId == null,
                    enabled = enabled,
                    onClick = { onSelectCategory(null) },
                )
            }
            items(categories, key = { it.id }) { category ->
                CategorySelectChip(
                    label = category.name,
                    colorHex = category.colorHex,
                    selected = selectedCategoryId == category.id,
                    enabled = enabled,
                    onClick = { onSelectCategory(category.id) },
                )
            }
            item(key = "cat-add") {
                Surface(
                    shape = RoundedCornerShape(10.dp),
                    color = MaterialTheme.colorScheme.primaryContainer,
                    modifier = Modifier
                        .clip(RoundedCornerShape(10.dp))
                        .clickable(enabled = enabled) { showCreateDialog = true },
                ) {
                    Text(
                        text = "+ New",
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.primary,
                        fontWeight = FontWeight.SemiBold,
                        modifier = Modifier.padding(horizontal = 12.dp, vertical = 7.dp),
                    )
                }
            }
        }

        OutlinedTextField(
            value = tagsInput,
            onValueChange = onTagsInputChange,
            label = { Text("Tags (optional, comma-separated)") },
            placeholder = { Text("e.g. bike, office, monthly") },
            enabled = enabled,
            singleLine = true,
            shape = RoundedCornerShape(14.dp),
            colors = OutlinedTextFieldDefaults.colors(
                focusedBorderColor = MaterialTheme.colorScheme.primary,
                unfocusedBorderColor = colors.subtleBorder,
            ),
            modifier = Modifier.fillMaxWidth(),
        )
    }

    if (showCreateDialog) {
        CreateCategoryDialog(
            onDismiss = { showCreateDialog = false },
            onConfirm = { name, colorHex ->
                showCreateDialog = false
                onCreateCategory(name, colorHex)
            },
        )
    }
}

@Composable
private fun CategorySelectChip(
    label: String,
    colorHex: String?,
    selected: Boolean,
    enabled: Boolean,
    onClick: () -> Unit,
) {
    val colors = LocalNidhiColors.current
    val accent = parseHexColor(colorHex, MaterialTheme.colorScheme.primary)
    val bg = if (selected) accent else colors.cardSurface
    val fg = if (selected) Color.White else MaterialTheme.colorScheme.onSurface
    Surface(
        shape = RoundedCornerShape(10.dp),
        color = bg,
        border = if (selected) null else BorderStroke(1.dp, colors.subtleBorder),
        modifier = Modifier
            .clip(RoundedCornerShape(10.dp))
            .clickable(enabled = enabled, onClick = onClick),
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 10.dp, vertical = 7.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            if (!selected && colorHex != null) {
                Box(
                    modifier = Modifier
                        .size(8.dp)
                        .clip(CircleShape)
                        .background(accent),
                )
            }
            Text(
                text = label,
                style = MaterialTheme.typography.labelMedium,
                color = fg,
                fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Normal,
                maxLines = 1,
            )
        }
    }
}

@Composable
private fun CreateCategoryDialog(
    onDismiss: () -> Unit,
    onConfirm: (name: String, colorHex: String) -> Unit,
) {
    var name by remember { mutableStateOf("") }
    var selectedColor by remember { mutableStateOf(SWATCH_COLORS.first()) }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("New category") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                OutlinedTextField(
                    value = name,
                    onValueChange = { if (it.length <= 40) name = it },
                    label = { Text("Category name") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    SWATCH_COLORS.forEach { hex ->
                        val swatch = parseHexColor(hex, MaterialTheme.colorScheme.primary)
                        Box(
                            modifier = Modifier
                                .size(28.dp)
                                .clip(CircleShape)
                                .background(swatch)
                                .clickable { selectedColor = hex },
                            contentAlignment = Alignment.Center,
                        ) {
                            if (selectedColor == hex) {
                                Box(
                                    modifier = Modifier
                                        .size(10.dp)
                                        .clip(CircleShape)
                                        .background(Color.White),
                                )
                            }
                        }
                    }
                }
            }
        },
        confirmButton = {
            Button(
                onClick = { onConfirm(name.trim(), selectedColor) },
                enabled = name.trim().isNotEmpty(),
            ) {
                Text("Add")
            }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) { Text("Cancel") }
        },
    )
}
