import argparse
import csv
import hashlib
import json

from collections import Counter
from datetime import datetime
from pathlib import Path
from statistics import mean, median

from scripts.collect_news import (
    FIELDS,
    parse_datetime,
    text_hash,
)


BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data" / "raw" / "news"


def validate_news(expected_count=500):
    json_path = DATA_DIR / "news.json"
    csv_path = DATA_DIR / "news.csv"
    metadata_path = DATA_DIR / "metadata.json"

    for path in [
        json_path,
        csv_path,
        metadata_path,
    ]:
        assert path.is_file(), f"Missing file: {path}"

    records = json.loads(
        json_path.read_text(encoding="utf-8")
    )

    metadata = json.loads(
        metadata_path.read_text(encoding="utf-8")
    )

    with csv_path.open(
        encoding="utf-8",
        newline="",
    ) as file:
        reader = csv.DictReader(file)

        assert reader.fieldnames == FIELDS

        rows = list(reader)

    print("=" * 65)
    print("FINAL NEWS DATASET VALIDATION")
    print("=" * 65)

    # 1. Dataset size
    assert isinstance(records, list)
    assert len(records) == expected_count
    assert len(records) >= 200
    assert len(rows) == len(records)

    print("[OK] Dataset size:", len(records))

    # 2. JSON and CSV consistency
    assert records == rows

    print("[OK] JSON/CSV consistency")

    # 3. Required fields
    for record in records:
        assert set(record) == set(FIELDS)

        assert all(
            isinstance(value, str) and value.strip()
            for value in record.values()
        )

        assert record["id"].isdigit()
        assert record["source"] == "habr"
        assert record["language"] == "ru"

        assert record["url"].startswith(
            "https://habr.com/"
        )

        assert record["text"] == (
            f'{record["title"]}. {record["summary"]}'
        )

    print("[OK] Required fields and schema")

    # 4. Duplicate detection
    ids = {record["id"] for record in records}
    urls = {record["url"] for record in records}

    hashes = {
        text_hash(record["text"])
        for record in records
    }

    assert len(ids) == len(records)
    assert len(urls) == len(records)
    assert len(hashes) == len(records)

    print("[OK] Unique IDs:", len(ids))
    print("[OK] Unique URLs:", len(urls))
    print("[OK] Unique document texts:", len(hashes))

    # 5. Publication dates
    dates = [
        parse_datetime(record["published_at"])
        for record in records
    ]

    collected_dates = [
        parse_datetime(record["collected_at"])
        for record in records
    ]

    cutoff = parse_datetime(
        metadata["requested_cutoff_utc"]
    )

    started_at = parse_datetime(
        metadata["collection_started_at"]
    )

    finished_at = parse_datetime(
        metadata["collection_finished_at"]
    )

    assert started_at <= finished_at

    for published, collected in zip(
        dates,
        collected_dates,
    ):
        assert cutoff <= published <= started_at
        assert started_at <= collected <= finished_at
        assert published <= collected

    earliest = min(dates)
    latest = max(dates)

    span_seconds = (
        latest - earliest
    ).total_seconds()

    span_hours = span_seconds / 3600
    span_days = span_seconds / 86400

    print("[OK] Publication dates")
    print("[OK] Collection timestamps")

    # 6. Metadata consistency
    assert metadata["records_collected"] == len(records)

    assert parse_datetime(
        metadata["actual_earliest_publication"]
    ) == earliest

    assert parse_datetime(
        metadata["actual_latest_publication"]
    ) == latest

    assert abs(
        metadata["actual_span_hours"] - span_hours
    ) < 0.000001

    assert abs(
        metadata["actual_span_days"] - span_days
    ) < 0.000001

    assert metadata["requested_limit"] == expected_count

    assert metadata["stop_reason"] == "limit_reached"

    assert metadata["statistics"]["request_errors"] == 0

    print("[OK] Metadata consistency")

    # 7. File integrity
    assert set(metadata["files"]) == {
        "news.json",
        "news.csv",
    }

    for filename, info in metadata["files"].items():
        path = DATA_DIR / filename

        assert path.stat().st_size == info["bytes"]

        digest = hashlib.sha256(
            path.read_bytes()
        ).hexdigest()

        assert digest == info["sha256"]

        print(f"[OK] SHA256: {filename}")

    # 8. Text statistics
    title_lengths = [
        len(record["title"])
        for record in records
    ]

    summary_lengths = [
        len(record["summary"])
        for record in records
    ]

    text_lengths = [
        len(record["text"])
        for record in records
    ]

    word_counts = [
        len(record["text"].split())
        for record in records
    ]

    daily_counts = Counter(
        date.date().isoformat()
        for date in dates
    )

    print("\n" + "=" * 65)
    print("DATASET STATISTICS")
    print("=" * 65)

    print("Documents:", len(records))
    print("Fields:", len(FIELDS))
    print("Source:", metadata["source"])
    print("Document type:", metadata["document_type"])

    print("\nPublication period:")
    print("Requested days:", metadata["requested_days"])
    print("Earliest publication:", earliest)
    print("Latest publication:", latest)
    print("Actual span hours:", round(span_hours, 6))
    print("Actual span days:", round(span_days, 6))

    print("\nPublications by date (UTC):")

    for date, count in sorted(daily_counts.items()):
        print(f"{date}: {count}")

    print("\nText statistics:")

    for name, values in [
        ("Title characters", title_lengths),
        ("Summary characters", summary_lengths),
        ("Document characters", text_lengths),
        ("Document words", word_counts),
    ]:
        print(f"\n{name}:")
        print("  Min:", min(values))
        print("  Max:", max(values))
        print("  Mean:", round(mean(values), 2))
        print("  Median:", median(values))

    print(
        "\nDocuments under 10 words:",
        sum(count < 10 for count in word_counts),
    )

    print(
        "Documents under 20 words:",
        sum(count < 20 for count in word_counts),
    )

    print("\nCollection statistics:")

    for name, value in metadata["statistics"].items():
        print(f"{name}: {value}")

    print("\nFile sizes and hashes:")

    for filename, info in metadata["files"].items():
        print(filename)
        print("  Bytes:", info["bytes"])
        print("  SHA256:", info["sha256"])

    print("\n" + "=" * 65)
    print("ALL FINAL NEWS VALIDATION CHECKS PASSED")
    print("=" * 65)


def main():
    parser = argparse.ArgumentParser(
        description="Validate collected news dataset"
    )

    parser.add_argument(
        "--expected-count",
        type=int,
        default=500,
    )

    args = parser.parse_args()

    validate_news(
        expected_count=args.expected_count
    )


if __name__ == "__main__":
    main()
