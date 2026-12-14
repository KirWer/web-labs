import csv
import hashlib
import json
import logging
import time

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from scripts.collect_news import (
    create_session,
    clean_text,
    text_hash,
)

from scripts.probe_sources import check_robots


BASE_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = BASE_DIR / "data" / "raw" / "products"

WEBSCRAPER_BASE = (
    "https://webscraper.io/test-sites/"
    "e-commerce/allinone"
)

DUMMYJSON_URL = "https://dummyjson.com/products"

TIMEOUT = 30
DELAY = 2

CATEGORIES = {
    "laptops": f"{WEBSCRAPER_BASE}/computers/laptops",
    "tablets": f"{WEBSCRAPER_BASE}/computers/tablets",
    "phones": f"{WEBSCRAPER_BASE}/phones/touch",
}

PRODUCT_FIELDS = [
    "id",
    "title",
    "description",
    "text",
    "category",
    "brand",
    "price",
    "currency",
    "rating",
    "url",
    "source",
    "language",
    "data_type",
    "collected_at",
]

REVIEW_FIELDS = [
    "id",
    "product_id",
    "comment",
    "rating",
    "source",
    "data_type",
    "collected_at",
]

logger = logging.getLogger(__name__)


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def normalize_category(category):
    mapping = {
        "phones": "smartphones",
        "mobile-phones": "smartphones",
    }

    category = clean_text(category).casefold()

    return mapping.get(category, category)


def parse_price(value):
    if value is None:
        return None

    value = str(value).strip()

    value = (
        value.replace("$", "")
        .replace(",", "")
        .strip()
    )

    try:
        price = float(value)
    except (ValueError, TypeError):
        return None

    return price if price >= 0 else None


def build_product(
    product_id,
    title,
    description,
    category,
    url,
    source,
    brand=None,
    price=None,
    currency=None,
    rating=None,
):
    title = clean_text(title)
    description = clean_text(description)

    return {
        "id": str(product_id),
        "title": title,
        "description": description,
        "text": f"{title}. {description}",
        "category": normalize_category(category),
        "brand": brand,
        "price": parse_price(price),
        "currency": currency,
        "rating": rating,
        "url": url,
        "source": source,
        "language": "en",
        "data_type": "demo_catalog",
        "collected_at": utc_now(),
    }


def collect_webscraper(session):
    products = []

    for category, url in CATEGORIES.items():
        logger.info(
            "WebScraper category: %s",
            category,
        )

        if not check_robots(session, url):
            raise RuntimeError(
                f"Robots policy prevents access: {url}"
            )

        time.sleep(DELAY)

        response = session.get(
            url,
            timeout=TIMEOUT,
        )

        response.raise_for_status()

        soup = BeautifulSoup(
            response.content,
            "lxml",
        )

        cards = soup.select(".thumbnail")

        if not cards:
            raise RuntimeError(
                f"No product cards found: {url}"
            )

        added = 0

        for card in cards:
            title_node = card.select_one("a.title")
            description_node = card.select_one(
                ".description"
            )

            price_node = card.select_one(".price")

            if not title_node or not description_node:
                continue

            title = (
                title_node.get("title")
                or title_node.get_text(" ", strip=True)
            )

            description = description_node.get_text(
                " ",
                strip=True,
            )

            href = title_node.get("href")

            if not all([title, description, href]):
                continue

            product_url = urljoin(
                response.url,
                href,
            )

            digest = hashlib.sha256(
                product_url.encode("utf-8")
            ).hexdigest()[:20]

            price = (
                price_node.get_text(" ", strip=True)
                if price_node else None
            )

            product = build_product(
                product_id=f"webscraper_{digest}",
                title=title,
                description=description,
                category=category,
                url=product_url,
                source="webscraper",
                price=price,
                currency="USD" if price else None,
            )

            products.append(product)
            added += 1

        logger.info(
            "Category=%s | cards=%d | valid=%d",
            category,
            len(cards),
            added,
        )

    return products


def collect_dummyjson(session):
    products = []
    reviews = []

    if not check_robots(session, DUMMYJSON_URL):
        raise RuntimeError(
            "DummyJSON robots policy prevents access"
        )

    time.sleep(DELAY)

    response = session.get(
        DUMMYJSON_URL,
        params={"limit": 0},
        headers={"Accept": "application/json"},
        timeout=TIMEOUT,
    )

    response.raise_for_status()

    payload = response.json()
    items = payload.get("products", [])

    if not items:
        raise RuntimeError(
            "DummyJSON returned an empty catalog"
        )

    if len(items) != payload.get("total"):
        raise RuntimeError(
            "DummyJSON catalog is incomplete"
        )

    for item in items:
        item_id = item.get("id")
        title = item.get("title", "").strip()
        description = item.get("description", "").strip()
        category = item.get("category", "").strip()

        if item_id is None:
            continue

        if not all([title, description, category]):
            continue

        product_id = f"dummyjson_{item_id}"

        product = build_product(
            product_id=product_id,
            title=title,
            description=description,
            category=category,
            url=f"{DUMMYJSON_URL}/{item_id}",
            source="dummyjson",
            brand=item.get("brand"),
            price=item.get("price"),
            currency="USD",
            rating=item.get("rating"),
        )

        products.append(product)

        for index, review in enumerate(
            item.get("reviews", []),
            start=1,
        ):
            comment = clean_text(
                review.get("comment", "")
            )

            if not comment:
                continue

            reviews.append({
                "id": f"{product_id}_review_{index}",
                "product_id": product_id,
                "comment": comment,
                "rating": review.get("rating"),
                "source": "dummyjson",
                "data_type": "demo_review",
                "collected_at": utc_now(),
            })

    logger.info(
        "DummyJSON products=%d | reviews=%d",
        len(products),
        len(reviews),
    )

    return products, reviews


def deduplicate_products(products):
    unique = []

    seen_ids = set()
    seen_urls = set()
    seen_texts = set()

    duplicate_count = 0

    for product in products:
        digest = text_hash(product["text"])

        if (
            product["id"] in seen_ids
            or product["url"] in seen_urls
            or digest in seen_texts
        ):
            duplicate_count += 1
            continue

        seen_ids.add(product["id"])
        seen_urls.add(product["url"])
        seen_texts.add(digest)

        unique.append(product)

    return unique, duplicate_count


def save_json(path, records):
    with path.open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            records,
            file,
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
        )


def save_csv(path, records, fields):
    with path.open(
        "w",
        encoding="utf-8",
        newline="",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=fields,
        )

        writer.writeheader()
        writer.writerows(records)


def save_results(products, reviews, metadata):
    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    products_json = OUTPUT_DIR / "products.json"
    products_csv = OUTPUT_DIR / "products.csv"

    reviews_json = OUTPUT_DIR / "reviews.json"
    reviews_csv = OUTPUT_DIR / "reviews.csv"

    metadata_path = OUTPUT_DIR / "metadata.json"

    save_json(products_json, products)

    save_csv(
        products_csv,
        products,
        PRODUCT_FIELDS,
    )

    save_json(reviews_json, reviews)

    save_csv(
        reviews_csv,
        reviews,
        REVIEW_FIELDS,
    )

    metadata["files"] = {}

    for path in [
        products_json,
        products_csv,
        reviews_json,
        reviews_csv,
    ]:
        metadata["files"][path.name] = {
            "bytes": path.stat().st_size,
            "sha256": hashlib.sha256(
                path.read_bytes()
            ).hexdigest(),
        }

    save_json(metadata_path, metadata)

    print("\nSaved files:")

    for path in [
        products_json,
        products_csv,
        reviews_json,
        reviews_csv,
        metadata_path,
    ]:
        print(
            path.relative_to(BASE_DIR),
            "|",
            path.stat().st_size,
            "bytes",
        )


def main():
    logging.basicConfig(
        level=logging.INFO,
        format=(
            "%(asctime)s | "
            "%(levelname)s | %(message)s"
        ),
    )

    started_at = utc_now()
    start_time = time.monotonic()

    with create_session() as session:
        webscraper_products = collect_webscraper(
            session
        )

        dummyjson_products, reviews = (
            collect_dummyjson(session)
        )

    raw_products = (
        webscraper_products
        + dummyjson_products
    )

    products, duplicates = deduplicate_products(
        raw_products
    )

    valid_product_ids = {
        product["id"]
        for product in products
    }

    raw_review_count = len(reviews)

    reviews = [
        review for review in reviews
        if review["product_id"] in valid_product_ids
    ]

    unique_review_texts = {
        text_hash(review["comment"])
        for review in reviews
    }

    source_counts = Counter(
        product["source"]
        for product in products
    )

    category_counts = Counter(
        product["category"]
        for product in products
    )

    metadata = {
        "collection_started_at": started_at,
        "collection_finished_at": utc_now(),
        "elapsed_seconds": round(
            time.monotonic() - start_time,
            3,
        ),
        "sources": {
            "webscraper": WEBSCRAPER_BASE,
            "dummyjson": DUMMYJSON_URL,
        },
        "source_data_type": "demonstration_catalogs",
        "raw_products": len(raw_products),
        "unique_products": len(products),
        "duplicate_products_removed": duplicates,
        "products_by_source": dict(source_counts),
        "products_by_category": dict(category_counts),
        "unique_categories": len(category_counts),
        "raw_reviews": raw_review_count,
        "reviews": len(reviews),
        "reviews_removed_with_products": (
            raw_review_count - len(reviews)
        ),
        "unique_review_texts": len(unique_review_texts),
        "repeated_review_texts": (
            len(reviews) - len(unique_review_texts)
        ),
        "reviews_in_main_corpus": False,
        "limitations": [
            "Both sources are demonstration catalogs.",
            "DummyJSON reviews are demonstration data.",
            "Reviews are stored separately.",
            "Repeated review texts are not counted "
            "as independent topic-modeling documents.",
        ],
    }

    print("\n" + "=" * 65)
    print("PRODUCT COLLECTION SUMMARY")
    print("=" * 65)

    print(
        json.dumps(
            metadata,
            ensure_ascii=False,
            indent=2,
        )
    )

    if len(products) < 200:
        print("[ERROR] Minimum corpus size not reached")
        return 1

    save_results(
        products,
        reviews,
        metadata,
    )

    print("\nPRODUCT COLLECTION COMPLETED")
    print("=" * 65)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())