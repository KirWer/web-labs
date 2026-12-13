CATEGORY_ALIASES = {
    "all": "all",
    "все": "all",
    "все товары": "all",

    "laptop": "laptops",
    "laptops": "laptops",
    "ноутбук": "laptops",
    "ноутбуки": "laptops",

    "phone": "phones",
    "phones": "phones",
    "smartphone": "phones",
    "smartphones": "phones",
    "телефон": "phones",
    "телефоны": "phones",
    "смартфон": "phones",
    "смартфоны": "phones",

    "tablet": "tablets",
    "tablets": "tablets",
    "планшет": "tablets",
    "планшеты": "tablets",

    "monitor": "monitors",
    "monitors": "monitors",
    "монитор": "monitors",
    "мониторы": "monitors",

    "electronics": "electronics",
    "электроника": "electronics",
}


CATEGORY_LABELS = {
    "all": "Все товары",
    "laptops": "Ноутбуки",
    "phones": "Смартфоны",
    "tablets": "Планшеты",
    "monitors": "Мониторы",
    "electronics": "Электроника",
}


def normalize_category(value: str) -> str:
    """Convert Russian and English aliases to a category ID."""

    if not isinstance(value, str):
        raise ValueError(
            "Category must be a string"
        )

    normalized = " ".join(
        value.strip().casefold().split()
    )

    if normalized not in CATEGORY_ALIASES:
        available = ", ".join(
            CATEGORY_LABELS.values()
        )

        raise ValueError(
            f"Unsupported category: {value!r}. "
            f"Available categories: {available}"
        )

    return CATEGORY_ALIASES[normalized]


def get_category_label(value: str) -> str:
    """Return a Russian label for a category."""

    category = normalize_category(value)

    return CATEGORY_LABELS[category]