STORE_ALIASES = {
    "webscraper": "webscraper",
    "web scraper": "webscraper",
    "webscraper.io": "webscraper",

    "demoblaze": "demoblaze",
    "demo blaze": "demoblaze",
    "demoblaze.com": "demoblaze",
}


STORE_LABELS = {
    "webscraper": "Web Scraper",
    "demoblaze": "Demoblaze",
}


SUPPORTED_STORES = tuple(STORE_LABELS)


def normalize_stores(value: str) -> list[str]:
    """Normalize a comma-separated list of stores."""

    if not isinstance(value, str):
        raise ValueError(
            "Stores must be a string"
        )

    normalized = " ".join(
        value.strip().casefold().split()
    )

    if normalized in ("all", "все"):
        return list(SUPPORTED_STORES)

    if not normalized:
        raise ValueError(
            "Store list cannot be empty"
        )

    result = []

    for part in normalized.split(","):
        alias = " ".join(
            part.strip().split()
        )

        if alias not in STORE_ALIASES:
            available = ", ".join(
                SUPPORTED_STORES
            )

            raise ValueError(
                f"Unsupported store: {alias!r}. "
                f"Available stores: {available}"
            )

        store = STORE_ALIASES[alias]

        if store not in result:
            result.append(store)

    return result