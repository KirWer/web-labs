import json
import math

from collections import Counter
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlparse


BASE_DIR = Path(__file__).resolve().parents[1]
RESULTS_DIR = BASE_DIR / "results"


NEWS_FIELDS = {
    "title",
    "date",
    "url",
    "summary",
    "source",
    "collected_at",
}


PRODUCT_FIELDS = {
    "title",
    "price",
    "currency",
    "rating",
    "url",
    "description",
    "category",
    "store",
    "collected_at",
}


def load_json(filename):

    path = RESULTS_DIR / filename

    assert path.is_file(), f"File not found: {path}"

    with path.open("r", encoding="utf-8") as file:
        records = json.load(file)

    assert isinstance(records, list)
    assert len(records) >= 100

    print(f"\nFile: {filename}")
    print(f"Size: {path.stat().st_size} bytes")
    print(f"Records: {len(records)}")

    return records


def validate_common(records, expected_fields):

    urls = []

    for index, record in enumerate(records, start=1):

        assert set(record) == expected_fields, (
            f"Invalid fields in record {index}"
        )

        title = record["title"]

        assert isinstance(title, str)
        assert title.strip()
        assert title == title.strip()
        assert title == title.lower()

        url = record["url"]
        parsed_url = urlparse(url)

        assert parsed_url.scheme in {"http", "https"}
        assert parsed_url.hostname
        assert not any(char.isspace() for char in url)

        urls.append(url)

        collected_at = datetime.fromisoformat(
            record["collected_at"]
        )

        assert collected_at.utcoffset() is not None

    assert len(urls) == len(set(urls)), (
        "Duplicate URLs detected"
    )

    print(f"Unique URLs: {len(set(urls))}")
    print("Duplicate URLs: 0")
    print("Required fields: OK")
    print("Title normalization: OK")
    print("URLs and timestamps: OK")


def validate_news(records):

    print("\n" + "=" * 50)
    print("NEWS VALIDATION")
    print("=" * 50)

    validate_common(records, NEWS_FIELDS)

    dates = []

    for record in records:

        summary = record["summary"]

        assert isinstance(summary, str)
        assert summary.strip()
        assert summary == summary.strip()
        assert summary == summary.lower()

        assert record["source"] == "habr"

        hostname = urlparse(record["url"]).hostname

        assert hostname in {"habr.com", "www.habr.com"}

        publication_date = date.fromisoformat(
            record["date"]
        )

        collection_date = datetime.fromisoformat(
            record["collected_at"]
        ).date()

        age = (collection_date - publication_date).days

        assert 0 <= age <= 7

        dates.append(publication_date)

    print("Summary field: OK")
    print("Summary normalization: OK")
    print("Source validation: OK")
    print("Publication dates: OK")

    print(f"Earliest publication: {min(dates)}")
    print(f"Latest publication: {max(dates)}")

    print("\nPublications by date:")

    for publication_date, count in sorted(
        Counter(dates).items()
    ):
        print(f"  {publication_date}: {count}")

    print("\nNEWS VALIDATION PASSED")


def validate_products(records):

    print("\n" + "=" * 50)
    print("PRODUCTS VALIDATION")
    print("=" * 50)

    validate_common(records, PRODUCT_FIELDS)

    prices = []
    ratings_present = 0
    ratings_missing = 0

    allowed_catalogs = {
        ("webscraper", "laptops"),
        ("webscraper", "phones"),
        ("webscraper", "tablets"),
        ("demoblaze", "laptops"),
        ("demoblaze", "phones"),
        ("demoblaze", "monitors"),
    }

    actual_catalogs = set()

    for record in records:

        price = record["price"]

        assert type(price) in (int, float)
        assert math.isfinite(price)
        assert price > 0

        prices.append(price)

        assert record["currency"] == "USD"

        rating = record["rating"]

        if rating is None:

            ratings_missing += 1

        else:

            assert type(rating) in (int, float)
            assert math.isfinite(rating)
            assert 0 <= rating <= 5

            ratings_present += 1

        store = record["store"]
        category = record["category"]

        assert (store, category) in allowed_catalogs

        actual_catalogs.add((store, category))

        hostname = urlparse(record["url"]).hostname

        if store == "webscraper":
            assert hostname in {
                "webscraper.io",
                "www.webscraper.io",
            }

        elif store == "demoblaze":
            assert hostname in {
                "demoblaze.com",
                "www.demoblaze.com",
            }

        description = record["description"]

        assert isinstance(description, str)
        assert description == description.strip()
        assert description == description.lower()

    assert actual_catalogs == allowed_catalogs

    print("Prices: OK")
    print("Currency: OK")
    print("Ratings: OK")
    print("Descriptions: OK")
    print("Stores and categories: OK")

    print(f"Minimum price: {min(prices):.2f} USD")
    print(f"Maximum price: {max(prices):.2f} USD")
    print(f"Average price: {sum(prices) / len(prices):.2f} USD")

    print(f"Ratings present: {ratings_present}")
    print(f"Ratings missing: {ratings_missing}")

    print("\nProducts by store:")

    for store, count in sorted(
        Counter(
            record["store"] for record in records
        ).items()
    ):
        print(f"  {store}: {count}")

    print("\nProducts by category:")

    for category, count in sorted(
        Counter(
            record["category"] for record in records
        ).items()
    ):
        print(f"  {category}: {count}")

    print("\nProducts by store and category:")

    catalog_counts = Counter(
        (record["store"], record["category"])
        for record in records
    )

    for (store, category), count in sorted(
        catalog_counts.items()
    ):
        print(f"  {store} / {category}: {count}")

    print("\nPRODUCTS VALIDATION PASSED")


def main():

    news = load_json("news.json")
    products = load_json("products.json")

    validate_news(news)
    validate_products(products)

    print("\n" + "=" * 50)
    print("FINAL VALIDATION SUMMARY")
    print("=" * 50)

    print(f"News records: {len(news)}")
    print(f"Product records: {len(products)}")
    print(f"Total records: {len(news) + len(products)}")

    print("\nALL JSON VALIDATION CHECKS PASSED")


if __name__ == "__main__":
    main()