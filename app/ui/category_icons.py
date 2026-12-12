"""Per-category symbol (Material Icons, bundled with NiceGUI) and color, user-configurable in Settings."""

import zlib

from app.core.config import settings

# iOS system palette, used for category badges and chart series
PALETTE = ['#007aff', '#34c759', '#ff9500', '#af52de', '#ff2d55', '#5ac8fa', '#5856d6', '#ffcc00', '#ff3b30', '#00c7be', '#a2845e', '#8e8e93']

DEFAULT_STYLES: dict[str, tuple[str, str]] = {
    'lebensmittel': ('shopping_cart', '#34c759'),
    'restaurant': ('restaurant', '#ff9500'),
    'oekb essen': ('lunch_dining', '#ff9500'),
    'transport': ('directions_bus', '#007aff'),
    'fortgehen': ('nightlife', '#af52de'),
    'rechnungen/fixkosten': ('receipt_long', '#5856d6'),
    'miete': ('home', '#a2845e'),
    'unterhaltung': ('movie', '#ff2d55'),
    'gesundheit': ('medical_services', '#ff3b30'),
    'reisen': ('flight', '#5ac8fa'),
    'shopping': ('shopping_bag', '#ff2d55'),
    'geschenke': ('redeem', '#ff9500'),
    'geschenk': ('card_giftcard', '#34c759'),
    'frisör': ('content_cut', '#00c7be'),
    'gehalt': ('payments', '#34c759'),
    'transfer': ('swap_horiz', '#8e8e93'),
    'konto-transfer': ('sync_alt', '#8e8e93'),
    'sonstiges': ('category', '#8e8e93'),
}

# Curated, finance-relevant subset of Material Icons for the picker; any other icon name can be typed in.
ICON_CHOICES = [
    'shopping_cart', 'local_grocery_store', 'storefront', 'bakery_dining', 'restaurant', 'lunch_dining', 'fastfood',
    'local_pizza', 'local_cafe', 'local_bar', 'liquor', 'nightlife', 'cake', 'celebration',
    'directions_bus', 'train', 'directions_car', 'local_taxi', 'local_gas_station', 'two_wheeler', 'directions_bike',
    'electric_scooter', 'flight', 'luggage', 'hotel', 'beach_access',
    'home', 'apartment', 'bolt', 'water_drop', 'wifi', 'phone_iphone', 'receipt_long', 'request_quote', 'build',
    'handyman', 'local_laundry_service',
    'movie', 'theaters', 'live_tv', 'subscriptions', 'music_note', 'sports_esports', 'menu_book', 'school',
    'fitness_center', 'sports_soccer', 'park',
    'medical_services', 'local_hospital', 'medication', 'healing', 'spa', 'content_cut', 'face',
    'shopping_bag', 'local_mall', 'checkroom', 'devices', 'computer', 'local_shipping', 'redeem', 'card_giftcard',
    'pets', 'child_care', 'family_restroom', 'volunteer_activism',
    'payments', 'savings', 'account_balance', 'credit_card', 'euro', 'attach_money', 'work', 'business_center',
    'swap_horiz', 'sync_alt', 'category', 'more_horiz', 'label',
]


def category_style(name: str) -> tuple[str, str]:
    """(icon, color) for a category: user setting, then built-in default, then a stable fallback."""
    custom = (settings.CATEGORY_STYLES or {}).get(name) or {}
    default_icon, default_color = DEFAULT_STYLES.get((name or '').strip().lower(),
                                                     ('label', PALETTE[zlib.crc32((name or '').encode()) % len(PALETTE)]))
    return custom.get('icon') or default_icon, custom.get('color') or default_color
