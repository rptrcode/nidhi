package com.nidhiwealth.categories

import com.nidhiwealth.core.network.ApiClient
import org.json.JSONObject

internal data class CategoryOption(
    val id: Long,
    val name: String,
    val colorHex: String,
    val icon: String = "tag",
    val isDefault: Boolean = false,
)

internal data class CategorySuggestion(
    val categoryId: Long?,
    val categoryName: String?,
    val categoryColor: String?,
)

/** Reads, creates, and queries server-owned categories and YAML suggestions. */
internal class CategoriesApi(private val client: ApiClient) {
    suspend fun list(): List<CategoryOption> {
        val entries = client.getJsonArray("/api/categories")
        return List(entries.length()) { index ->
            parseCategory(entries.getJSONObject(index))
        }
    }

    suspend fun create(name: String, colorHex: String = "#6366F1", icon: String = "tag"): CategoryOption {
        val created = client.postJson(
            "/api/categories",
            JSONObject()
                .put("name", name)
                .put("color_hex", colorHex)
                .put("icon", icon),
        )
        return parseCategory(created)
    }

    suspend fun suggest(description: String, transactionType: String = "expense"): CategorySuggestion {
        val result = client.postJson(
            "/api/categories/suggest",
            JSONObject()
                .put("description", description)
                .put("transaction_type", transactionType),
        )
        val id = if (result.isNull("category_id")) null else result.optLong("category_id")
        val name = if (result.isNull("category_name")) null else result.optString("category_name").takeIf { it.isNotBlank() }
        val color = if (result.isNull("category_color")) null else result.optString("category_color").takeIf { it.isNotBlank() }
        return CategorySuggestion(id, name, color)
    }

    private fun parseCategory(entry: JSONObject): CategoryOption = CategoryOption(
        id = entry.getLong("id"),
        name = entry.getString("name"),
        colorHex = entry.optString("color_hex", "#6366F1"),
        icon = entry.optString("icon", "tag"),
        isDefault = entry.optBoolean("is_default", false),
    )
}

internal fun parseTagsInput(raw: String): List<String> =
    raw.split(",")
        .map { it.trim().lowercase() }
        .filter { it.isNotEmpty() }
        .distinct()
        .take(10)
