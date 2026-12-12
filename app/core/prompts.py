from app.core.config import settings


# Built per call so category edits in Settings apply without a restart.
def receipt_analysis_prompt() -> str:
    categories_str = ", ".join(settings.EXPENSE_CATEGORIES)
    return f"""
Analyze this receipt image. Extract the following fields in JSON format:
'date' (purchase date as DD.MM.YYYY, copied exactly from the receipt with its 4-digit year; on card-payment
lines the date can sit between slashes, e.g. ".../24.03.2024/08:41:52/07" means 24.03.2024, not 2007),
'total_amount' (float),
'currency' (ISO code),
    - 'category' (guess based on items: {categories_str}),
and 'description' (shop name).
If the currency is not EUR, return 'UNKNOWN' for the currency field.
Return ONLY the raw JSON object, no markdown formatting.
"""


def bank_category_mapping_prompt() -> str:
    categories_str = ", ".join(settings.EXPENSE_CATEGORIES)
    income_categories_str = ", ".join(settings.INCOME_CATEGORIES)
    return f"""
You assign categories for bank transactions.
Allowed expense categories: {categories_str}
Allowed income categories: {income_categories_str}

Input is a JSON array of objects with fields:
- id (integer)
- description (string)

Return ONLY a compact JSON object (no whitespace, no markdown) of the form
{{"mappings":[{{"id":1,"category":"..."}}]}} with exactly one entry per input id.
Each category must be one of the allowed categories.

Use transaction description as the primary signal.
Merchant examples to map consistently:
- "GMS - OSTERR. KONTROLL" -> prefer "OeKB" (or "Rechnungen/Fixkosten" if OeKB is not available)
- "HOFER" -> "Lebensmittel"
- "THERME LAA SILENT SPA" -> best fit from travel/leisure/health categories (prefer "Reisen" when available)

For recurring merchants, keep category choices consistent across rows.

If you are unsure, use "Sonstiges" if available, otherwise use the first allowed category.
"""
