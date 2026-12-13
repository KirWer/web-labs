import csv
import json
import hashlib

from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]
RESULTS_DIR = BASE_DIR / "results"


def calculate_sha256(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def normalize_csv_record(record, name):

    normalized = dict(record)

    if name == "products":

        normalized["price"] = float(
            normalized["price"]
        )

        rating = normalized["rating"]

        normalized["rating"] = (
            float(rating) if rating else None
        )

    return normalized


def validate_exports(name, expected_count):

    json_path = RESULTS_DIR / f"{name}.json"
    csv_path = RESULTS_DIR / f"{name}.csv"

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

        csv_fields = reader.fieldnames

        csv_records = [
            normalize_csv_record(record, name)
            for record in reader
        ]

    assert len(json_records) == expected_count
    assert len(csv_records) == expected_count

    assert len(csv_fields) == len(set(csv_fields))
    assert set(csv_fields) == set(json_records[0])

    json_urls = {
        record["url"] for record in json_records
    }

    csv_urls = {
        record["url"] for record in csv_records
    }

    assert len(json_urls) == expected_count
    assert len(csv_urls) == expected_count

    assert json_urls == csv_urls

    compared_fields = 0

    for index, (json_record, csv_record) in enumerate(
        zip(json_records, csv_records),
        start=1,
    ):

        assert set(json_record) == set(csv_record)

        for field in json_record:

            assert json_record[field] == csv_record[field], (
                f"Mismatch: {name}, "
                f"record {index}, field {field}"
            )

            compared_fields += 1

    assert json_records == csv_records

    print("\n" + "=" * 50)
    print(f"{name.upper()} EXPORT VALIDATION")
    print("=" * 50)

    print(f"JSON records: {len(json_records)}")
    print(f"CSV records: {len(csv_records)}")
    print(f"Unique URLs: {len(json_urls)}")
    print(f"Columns: {len(csv_fields)}")
    print(f"Compared field values: {compared_fields}")

    print("Record order: IDENTICAL")
    print("URL sets: IDENTICAL")
    print("Field values: IDENTICAL")
    print("Data loss: NONE")

    print(f"\n{json_path.name} SHA-256:")
    print(calculate_sha256(json_path))

    print(f"\n{csv_path.name} SHA-256:")
    print(calculate_sha256(csv_path))

    print(f"\n{name.upper()} CONSISTENCY TEST PASSED")

    return compared_fields


def main():

    news_fields = validate_exports(
        "news",
        expected_count=120,
    )

    product_fields = validate_exports(
        "products",
        expected_count=162,
    )

    print("\n" + "=" * 50)
    print("FINAL EXPORT CONSISTENCY SUMMARY")
    print("=" * 50)

    print("News records verified: 120")
    print("Product records verified: 162")
    print("Total records verified: 282")

    print(
        f"Total field values compared: "
        f"{news_fields + product_fields}"
    )

    print("Mismatches: 0")
    print("Data loss: NONE")

    print("\nALL EXPORT CONSISTENCY CHECKS PASSED")


if __name__ == "__main__":
    main()