import csv
import json

from collections import Counter
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]
RESULTS_DIR = BASE_DIR / "results"
SAMPLES_DIR = BASE_DIR / "data" / "samples"

SAMPLE_SIZE = 10

NEWS_FIELDS = [
    "title",
    "date",
    "url",
    "summary",
    "source",
    "collected_at",
]

PRODUCT_FIELDS = [
    "title",
    "price",
    "currency",
    "rating",
    "url",
    "description",
    "category",
    "store",
    "collected_at",
]


def load_json(path):

    with path.open("r", encoding="utf-8") as file:
        records = json.load(file)

    assert isinstance(records, list)
    assert len(records) >= SAMPLE_SIZE

    return records


def select_news(records):

    selected = records[:SAMPLE_SIZE]

    assert len(selected) == SAMPLE_SIZE

    return selected


def select_products(records):

    selected = []
    selected_urls = set()

    groups = sorted({
        (record["store"], record["category"])
        for record in records
    })

    # Select one product from each store-category group.
    for store, category in groups:

        for record in records:

            if (
                record["store"] == store
                and record["category"] == category
                and record["url"] not in selected_urls
            ):

                selected.append(record)
                selected_urls.add(record["url"])

                break

    assert len(selected) <= SAMPLE_SIZE

    # Fill the remaining sample positions.
    for record in records:

        if len(selected) >= SAMPLE_SIZE:
            break

        if record["url"] not in selected_urls:

            selected.append(record)
            selected_urls.add(record["url"])

    assert len(selected) == SAMPLE_SIZE

    return selected


def save_sample(name, records, fields):

    json_path = SAMPLES_DIR / f"{name}.json"
    csv_path = SAMPLES_DIR / f"{name}.csv"

    with json_path.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            records,
            file,
            ensure_ascii=False,
            indent=2,
        )

        file.write("\n")

    with csv_path.open(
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

    print(
        f"Saved: {json_path.name} "
        f"({json_path.stat().st_size} bytes)"
    )

    print(
        f"Saved: {csv_path.name} "
        f"({csv_path.stat().st_size} bytes)"
    )


def validate_sample(name, records, source, fields):

    json_path = SAMPLES_DIR / f"{name}.json"
    csv_path = SAMPLES_DIR / f"{name}.csv"

    with json_path.open(
        "r",
        encoding="utf-8",
    ) as file:

        json_records = json.load(file)

    with csv_path.open(
        "r",
        encoding="utf-8",
        newline="",
    ) as file:

        reader = csv.DictReader(file)
        csv_records = list(reader)

        assert reader.fieldnames == fields

    assert len(json_records) == SAMPLE_SIZE
    assert len(csv_records) == SAMPLE_SIZE

    assert json_records == records

    assert len({
        record["url"]
        for record in json_records
    }) == SAMPLE_SIZE

    source_by_url = {
        record["url"]: record
        for record in source
    }

    for json_record, csv_record in zip(
        json_records,
        csv_records,
    ):

        assert set(json_record) == set(fields)

        assert (
            source_by_url[json_record["url"]]
            == json_record
        )

        for field in fields:

            expected = json_record[field]

            expected = (
                "" if expected is None
                else str(expected)
            )

            assert csv_record[field] == expected

    print(f"Records: {len(json_records)}")
    print(f"Unique URLs: {SAMPLE_SIZE}")
    print(f"Columns: {len(fields)}")
    print("Source consistency: OK")
    print("JSON/CSV consistency: OK")
    print("SAMPLE VALIDATION PASSED")


def main():

    SAMPLES_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    news = load_json(
        RESULTS_DIR / "news.json"
    )

    products = load_json(
        RESULTS_DIR / "products.json"
    )

    news_sample = select_news(news)
    products_sample = select_products(products)

    print("=" * 60)
    print("NEWS SAMPLE")
    print("=" * 60)

    save_sample(
        "news_sample",
        news_sample,
        NEWS_FIELDS,
    )

    validate_sample(
        "news_sample",
        news_sample,
        news,
        NEWS_FIELDS,
    )

    print("\n" + "=" * 60)
    print("PRODUCTS SAMPLE")
    print("=" * 60)

    save_sample(
        "products_sample",
        products_sample,
        PRODUCT_FIELDS,
    )

    validate_sample(
        "products_sample",
        products_sample,
        products,
        PRODUCT_FIELDS,
    )

    stores = Counter(
        record["store"]
        for record in products_sample
    )

    categories = Counter(
        record["category"]
        for record in products_sample
    )

    assert set(stores) == {
        "webscraper",
        "demoblaze",
    }

    assert set(categories) == {
        "laptops",
        "phones",
        "tablets",
        "monitors",
    }

    print("\nStores:")

    for store, count in sorted(stores.items()):
        print(f"  {store}: {count}")

    print("\nCategories:")

    for category, count in sorted(categories.items()):
        print(f"  {category}: {count}")

    print("\n" + "=" * 60)
    print("FINAL SAMPLE SUMMARY")
    print("=" * 60)

    print("News sample records: 10")
    print("Product sample records: 10")
    print("Total sample records: 20")
    print("Supported stores represented: 2/2")
    print("Product categories represented: 4/4")
    print("Generated sample files: 4")

    print("\nALL SAMPLE CHECKS PASSED")


if __name__ == "__main__":
    main()