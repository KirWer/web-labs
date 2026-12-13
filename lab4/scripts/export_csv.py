import csv
import json

from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]
RESULTS_DIR = BASE_DIR / "results"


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


def export_csv(name, fields):

    json_path = RESULTS_DIR / f"{name}.json"
    csv_path = RESULTS_DIR / f"{name}.csv"

    with json_path.open(
        "r",
        encoding="utf-8",
    ) as file:

        records = json.load(file)

    assert isinstance(records, list)
    assert len(records) >= 100

    for record in records:

        assert set(record) == set(fields)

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

    with csv_path.open(
        "r",
        encoding="utf-8",
        newline="",
    ) as file:

        reader = csv.DictReader(file)

        assert reader.fieldnames == fields

        csv_records = list(reader)

    assert len(csv_records) == len(records)

    print(f"\nSource: {json_path.name}")
    print(f"Output: {csv_path.name}")
    print(f"JSON records: {len(records)}")
    print(f"CSV records: {len(csv_records)}")
    print(f"Columns: {len(fields)}")
    print(f"CSV size: {csv_path.stat().st_size} bytes")
    print("Encoding: UTF-8")
    print("EXPORT PASSED")

    return len(records)


def main():

    news_count = export_csv(
        "news",
        NEWS_FIELDS,
    )

    products_count = export_csv(
        "products",
        PRODUCT_FIELDS,
    )

    print("\n" + "=" * 50)
    print("CSV EXPORT SUMMARY")
    print("=" * 50)

    print(f"News records: {news_count}")
    print(f"Product records: {products_count}")
    print(f"Total records: {news_count + products_count}")

    print("\nALL CSV EXPORTS PASSED")


if __name__ == "__main__":
    main()