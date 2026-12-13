import math
import re

from datetime import datetime, timezone
from urllib.parse import urlsplit

from itemadapter import ItemAdapter
from scrapy.exceptions import DropItem
from w3lib.url import canonicalize_url

from webscraper.items import NewsItem, ProductItem
from webscraper.loaders import clean_text


def normalize_number(value):
    """Convert an extracted numeric value to float."""

    if value is None or isinstance(value, bool):
        return None

    if isinstance(value, (int, float)):
        number = float(value)
        return number if math.isfinite(number) else None

    text = str(value).strip()

    text = (
        text.replace("\xa0", "")
        .replace("\u202f", "")
        .replace(" ", "")
    )

    text = re.sub(
        r"^(?:USD|EUR|RUB|[$€₽])",
        "",
        text,
        flags=re.IGNORECASE,
    )

    text = re.sub(
        r"(?:USD|EUR|RUB|руб\.?|[$€₽])$",
        "",
        text,
        flags=re.IGNORECASE,
    )

    if "," in text and "." in text:
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "")
            text = text.replace(",", ".")
        else:
            text = text.replace(",", "")

    elif "," in text:
        if re.fullmatch(r"[+-]?\d{1,3}(,\d{3})+", text):
            text = text.replace(",", "")
        else:
            text = text.replace(",", ".")

    if not re.fullmatch(r"[+-]?\d+(?:\.\d+)?", text):
        return None

    try:
        number = float(text)
    except (ValueError, OverflowError):
        return None

    return number if math.isfinite(number) else None


def valid_url(value):
    """Check that a URL uses HTTP or HTTPS."""

    if not isinstance(value, str):
        return False

    try:
        parts = urlsplit(value)

        return (
            parts.scheme in {"http", "https"}
            and bool(parts.hostname)
            and not any(char.isspace() for char in value)
        )

    except ValueError:
        return False


def normalize_date(value):
    """Normalize an ISO publication date."""

    if value is None:
        return None

    try:
        parsed = datetime.fromisoformat(
            str(value).strip().replace("Z", "+00:00")
        )
    except (ValueError, TypeError):
        return None

    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc)

    return parsed.date().isoformat()


def increment_stat(spider, name):
    """Increment a Scrapy statistic when available."""

    crawler = getattr(spider, "crawler", None)

    if crawler is not None and crawler.stats is not None:
        crawler.stats.inc_value(name)


class CleaningPipeline:
    """Clean and normalize scraped records."""

    def process_item(self, item, spider):
        adapter = ItemAdapter(item)

        text_fields = (
            "title",
            "summary",
            "description",
            "source",
            "category",
            "store",
        )

        for field in text_fields:
            if field in adapter.field_names():
                value = clean_text(adapter.get(field))

                adapter[field] = (
                    value.lower() if value else ""
                )

        url = adapter.get("url")

        if isinstance(url, str):
            url = url.strip()

            if valid_url(url):
                adapter["url"] = canonicalize_url(
                    url,
                    keep_fragments=False,
                )
            else:
                adapter["url"] = url

        if isinstance(item, NewsItem):
            adapter["date"] = normalize_date(
                adapter.get("date")
            )

        elif isinstance(item, ProductItem):
            adapter["price"] = normalize_number(
                adapter.get("price")
            )

            raw_rating = adapter.get("rating")

            rating_missing = (
                raw_rating is None
                or str(raw_rating).strip() == ""
            )

            adapter["rating"] = normalize_number(
                raw_rating
            )

            if (
                not rating_missing
                and adapter["rating"] is None
            ):
                increment_stat(
                    spider,
                    "pipeline/validation/dropped",
                )

                raise DropItem(
                    f"Invalid rating: {raw_rating!r}"
                )

            currency = clean_text(
                adapter.get("currency")
            )

            adapter["currency"] = (
                currency.upper() if currency else ""
            )

        if not adapter.get("collected_at"):
            adapter["collected_at"] = (
                datetime.now(timezone.utc).isoformat()
            )

        increment_stat(
            spider,
            "pipeline/cleaning/processed",
        )

        return item


class DuplicationPipeline:
    """Remove duplicate records by canonical URL."""

    def __init__(self):
        self.seen = set()

    def open_spider(self, spider):
        self.seen.clear()

    def process_item(self, item, spider):
        adapter = ItemAdapter(item)

        key = (
            type(item).__name__,
            adapter.get("url"),
        )

        if key in self.seen:
            increment_stat(
                spider,
                "pipeline/duplicates/dropped",
            )

            raise DropItem(
                f"Duplicate record: {adapter.get('url')}"
            )

        self.seen.add(key)

        increment_stat(
            spider,
            "pipeline/duplicates/unique",
        )

        return item


class ValidationPipeline:
    """Validate mandatory fields and numeric ranges."""

    def reject(self, spider, reason):
        increment_stat(
            spider,
            "pipeline/validation/dropped",
        )

        raise DropItem(reason)

    def process_item(self, item, spider):
        adapter = ItemAdapter(item)

        if isinstance(item, NewsItem):
            required_fields = (
                "title",
                "date",
                "url",
                "summary",
                "source",
                "collected_at",
            )

        elif isinstance(item, ProductItem):
            required_fields = (
                "title",
                "price",
                "currency",
                "url",
                "category",
                "store",
                "collected_at",
            )

        else:
            self.reject(
                spider,
                f"Unsupported item: {type(item).__name__}",
            )

        for field in required_fields:
            value = adapter.get(field)

            if value is None or (
                isinstance(value, str)
                and not value.strip()
            ):
                self.reject(
                    spider,
                    f"Missing required field: {field}",
                )

        if not valid_url(adapter.get("url")):
            self.reject(spider, "Invalid URL")

        try:
            collected_at = datetime.fromisoformat(
                adapter["collected_at"]
            )

            if collected_at.tzinfo is None:
                raise ValueError("Timezone is missing")

        except (ValueError, TypeError):
            self.reject(
                spider,
                "Invalid collection timestamp",
            )

        if isinstance(item, NewsItem):
            if normalize_date(adapter["date"]) is None:
                self.reject(
                    spider,
                    "Invalid publication date",
                )

        elif isinstance(item, ProductItem):
            price = adapter.get("price")
            rating = adapter.get("rating")

            if (
                isinstance(price, bool)
                or not isinstance(price, (int, float))
                or not math.isfinite(price)
                or price <= 0
            ):
                self.reject(spider, "Invalid price")

            if not re.fullmatch(
                r"[A-Z]{3}",
                adapter["currency"],
            ):
                self.reject(spider, "Invalid currency")

            if rating is not None:
                if (
                    isinstance(rating, bool)
                    or not isinstance(rating, (int, float))
                    or not math.isfinite(rating)
                    or not 0 <= rating <= 5
                ):
                    self.reject(
                        spider,
                        "Rating must be between 0 and 5",
                    )

        increment_stat(
            spider,
            "pipeline/validation/accepted",
        )

        return item