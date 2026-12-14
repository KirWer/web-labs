import argparse
import csv
import hashlib
import json
import math

from collections import Counter
from pathlib import Path
from statistics import mean, median
from urllib.parse import urlparse

from scripts.collect_news import (
    parse_datetime,
    text_hash,
)

from scripts.collect_products import (
    PRODUCT_FIELDS,
    REVIEW_FIELDS,
)


BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data" / "raw" / "products"


def load_json(filename):
    path = DATA_DIR / filename

    assert path.is_file(), f"Missing file: {path}"

    return json.loads(
        path.read_text(encoding="utf-8")
    )


def load_csv(filename, fields):
    path = DATA_DIR / filename

    assert path.is_file(), f"Missing file: {path}"

    with path.open(
        encoding="utf-8",
        newline="",
    ) as file:
        reader = csv.DictReader(file)

        assert reader.fieldnames == fields

        return list(reader)


def csv_value(value):
    if value is None:
        return ""

    return str(value)


def validate_csv_consistency(records, rows, fields):
    assert len(records) == len(rows)

    for index, (record, row) in enumerate(
        zip(records, rows),
        start=1,
    ):
        assert set(record) == set(fields)

        expected = {
            field: csv_value(record[field])
            for field in fields
        }

        assert row == expected, (
            f"JSON/CSV mismatch at row {index}"
        )


def validate_numeric(value, minimum=0, maximum=None):
    if value is None:
        return

    assert isinstance(value, (int, float))
    assert not isinstance(value, bool)
    assert math.isfinite(value)
    assert value >= minimum

    if maximum is not None:
        assert value <= maximum


def validate_products(expected_count=340, expected_reviews=582):
    products = load_json("products.json")
    reviews = load_json("reviews.json")
    metadata = load_json("metadata.json")

    product_rows = load_csv(
        "products.csv",
        PRODUCT_FIELDS,
    )

    review_rows = load_csv(
        "reviews.csv",
        REVIEW_FIELDS,
    )

    print("=" * 65)
    print("FINAL PRODUCT DATASET VALIDATION")
    print("=" * 65)

    # 1. Dataset sizes
    assert isinstance(products, list)
    assert isinstance(reviews, list)

    assert len(products) == expected_count
    assert len(products) >= 200
    assert len(reviews) == expected_reviews

    print("[OK] Product count:", len(products))
    print("[OK] Review count:", len(reviews))

    # 2. JSON/CSV consistency
    validate_csv_consistency(
        products,
        product_rows,
        PRODUCT_FIELDS,
    )

    validate_csv_consistency(
        reviews,
        review_rows,
        REVIEW_FIELDS,
    )

    print("[OK] Product JSON/CSV consistency")
    print("[OK] Review JSON/CSV consistency")

    # 3. Product schema
    required_fields = [
        "id",
        "title",
        "description",
        "text",
        "category",
        "url",
        "source",
        "language",
        "data_type",
        "collected_at",
    ]

    allowed_hosts = {
        "webscraper": "webscraper.io",
        "dummyjson": "dummyjson.com",
    }

    started_at = parse_datetime(
        metadata["collection_started_at"]
    )

    finished_at = parse_datetime(
        metadata["collection_finished_at"]
    )

    assert started_at <= finished_at

    for product in products:
        assert set(product) == set(PRODUCT_FIELDS)

        for field in required_fields:
            value = product[field]

            assert isinstance(value, str)
            assert value.strip()

        assert product["source"] in allowed_hosts
        assert product["language"] == "en"
        assert product["data_type"] == "demo_catalog"

        assert product["text"] == (
            f'{product["title"]}. '
            f'{product["description"]}'
        )

        parsed_url = urlparse(product["url"])

        assert parsed_url.scheme == "https"

        assert parsed_url.hostname == allowed_hosts[
            product["source"]
        ]

        validate_numeric(product["price"])

        validate_numeric(
            product["rating"],
            minimum=0,
            maximum=5,
        )

        if product["price"] is not None:
            assert product["currency"] == "USD"

        if product["brand"] is not None:
            assert isinstance(product["brand"], str)
            assert product["brand"].strip()

        collected = parse_datetime(
            product["collected_at"]
        )

        assert started_at <= collected <= finished_at

    print("[OK] Product schema")
    print("[OK] Product numeric fields")
    print("[OK] Product URLs and sources")
    print("[OK] Product collection timestamps")

    # 4. Product uniqueness
    ids = {product["id"] for product in products}
    urls = {product["url"] for product in products}

    hashes = {
        text_hash(product["text"])
        for product in products
    }

    assert len(ids) == len(products)
    assert len(urls) == len(products)
    assert len(hashes) == len(products)

    print("[OK] Unique product IDs:", len(ids))
    print("[OK] Unique product URLs:", len(urls))
    print("[OK] Unique product texts:", len(hashes))

    # 5. Review validation
    product_index = {
        product["id"]: product
        for product in products
    }

    review_ids = set()

    for review in reviews:
        assert set(review) == set(REVIEW_FIELDS)

        for field in REVIEW_FIELDS:
            if field == "rating":
                continue

            assert isinstance(review[field], str)
            assert review[field].strip()

        assert review["id"] not in review_ids

        review_ids.add(review["id"])

        assert review["product_id"] in product_index

        product = product_index[
            review["product_id"]
        ]

        assert product["source"] == "dummyjson"
        assert review["source"] == "dummyjson"
        assert review["data_type"] == "demo_review"

        validate_numeric(
            review["rating"],
            minimum=1,
            maximum=5,
        )

        collected = parse_datetime(
            review["collected_at"]
        )

        assert started_at <= collected <= finished_at

    print("[OK] Review schema")
    print("[OK] Unique review IDs:", len(review_ids))
    print("[OK] Review-product relationships")
    print("[OK] Review ratings and timestamps")

    # 6. Review text uniqueness
    review_hashes = {
        text_hash(review["comment"])
        for review in reviews
    }

    repeated_reviews = (
        len(reviews) - len(review_hashes)
    )

    assert metadata["unique_review_texts"] == len(
        review_hashes
    )

    assert metadata["repeated_review_texts"] == (
        repeated_reviews
    )

    assert metadata["reviews_in_main_corpus"] is False

    print("[OK] Unique review texts:", len(review_hashes))
    print("[OK] Repeated review texts:", repeated_reviews)
    print("[OK] Reviews excluded from main corpus")

    # 7. Metadata consistency
    source_counts = Counter(
        product["source"]
        for product in products
    )

    category_counts = Counter(
        product["category"]
        for product in products
    )

    assert metadata["unique_products"] == len(products)

    assert metadata["raw_products"] == (
        len(products)
        + metadata["duplicate_products_removed"]
    )

    assert metadata["products_by_source"] == dict(
        source_counts
    )

    assert metadata["products_by_category"] == dict(
        category_counts
    )

    assert metadata["unique_categories"] == len(
        category_counts
    )

    assert metadata["reviews"] == len(reviews)

    assert metadata["raw_reviews"] == (
        len(reviews)
        + metadata["reviews_removed_with_products"]
    )

    assert metadata["source_data_type"] == (
        "demonstration_catalogs"
    )

    print("[OK] Metadata consistency")

    # 8. File integrity
    expected_files = {
        "products.json",
        "products.csv",
        "reviews.json",
        "reviews.csv",
    }

    assert set(metadata["files"]) == expected_files

    for filename, info in metadata["files"].items():
        path = DATA_DIR / filename

        assert path.stat().st_size == info["bytes"]

        digest = hashlib.sha256(
            path.read_bytes()
        ).hexdigest()

        assert digest == info["sha256"]

        print(f"[OK] SHA256: {filename}")

    # 9. Text statistics
    description_lengths = [
        len(product["description"])
        for product in products
    ]

    text_lengths = [
        len(product["text"])
        for product in products
    ]

    word_counts = [
        len(product["text"].split())
        for product in products
    ]

    review_lengths = [
        len(review["comment"])
        for review in reviews
    ]

    print("\n" + "=" * 65)
    print("PRODUCT DATASET STATISTICS")
    print("=" * 65)

    print("Products:", len(products))
    print("Product fields:", len(PRODUCT_FIELDS))
    print("Reviews:", len(reviews))
    print("Review fields:", len(REVIEW_FIELDS))
    print("Categories:", len(category_counts))

    print("\nProducts by source:")

    for source, count in sorted(source_counts.items()):
        print(f"{source}: {count}")

    print("\nProducts by category:")

    for category, count in category_counts.most_common():
        print(f"{category}: {count}")

    print("\nText statistics:")

    for name, values in [
        ("Description characters", description_lengths),
        ("Document characters", text_lengths),
        ("Document words", word_counts),
        ("Review characters", review_lengths),
    ]:
        if not values:
            continue

        print(f"\n{name}:")
        print("  Min:", min(values))
        print("  Max:", max(values))
        print("  Mean:", round(mean(values), 2))
        print("  Median:", median(values))

    print("\nDocuments under 5 words:", sum(
        count < 5 for count in word_counts
    ))

    print("Documents under 10 words:", sum(
        count < 10 for count in word_counts
    ))

    print("\nMissing optional values:")

    for field in [
        "brand",
        "price",
        "currency",
        "rating",
    ]:
        missing = sum(
            product[field] is None
            for product in products
        )

        print(f"{field}: {missing}")

    print("\nReview statistics:")
    print("Total reviews:", len(reviews))
    print("Unique review texts:", len(review_hashes))
    print("Repeated review texts:", repeated_reviews)

    if reviews:
        print(
            "Repeated review percentage:",
            round(
                repeated_reviews / len(reviews) * 100,
                2,
            ),
        )

    print("\nMost frequent review texts:")

    review_counts = Counter(
        review["comment"].casefold()
        for review in reviews
    )

    for comment, count in review_counts.most_common(10):
        print(f"{comment}: {count}")

    print("\n" + "=" * 65)
    print("ALL PRODUCT VALIDATION CHECKS PASSED")
    print("=" * 65)


def main():
    parser = argparse.ArgumentParser(
        description="Validate product and review datasets"
    )

    parser.add_argument(
        "--expected-count",
        type=int,
        default=340,
    )

    parser.add_argument(
        "--expected-reviews",
        type=int,
        default=582,
    )

    args = parser.parse_args()

    validate_products(
        expected_count=args.expected_count,
        expected_reviews=args.expected_reviews,
    )


if __name__ == "__main__":
    main()