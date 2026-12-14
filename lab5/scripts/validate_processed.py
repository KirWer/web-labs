import csv
import hashlib
import json

from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data" / "processed"


def read_json(path):
    return json.loads(
        path.read_text(encoding="utf-8")
    )


def sha256_file(path):
    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def validate_processed(name, expected_count):
    records = read_json(
        DATA_DIR / f"{name}.json"
    )

    rejected = read_json(
        DATA_DIR / f"{name}_rejected.json"
    )

    metadata = read_json(
        DATA_DIR / f"{name}_metadata.json"
    )

    with (DATA_DIR / f"{name}.csv").open(
        encoding="utf-8",
        newline="",
    ) as file:
        rows = list(csv.DictReader(file))

    assert len(records) >= 200
    assert len(records) == len(rows)

    assert len(records) + len(rejected) == (
        expected_count
    )

    assert len({
        r["id"] for r in records
    }) == len(records)

    assert len({
        r["processed_text"] for r in records
    }) == len(records)

    accepted_ids = {
        r["id"] for r in records
    }

    rejected_ids = {
        r["id"] for r in rejected
    }

    assert len(rejected_ids) == len(rejected)
    assert accepted_ids.isdisjoint(rejected_ids)

    vocabulary = set()

    min_tokens = metadata["min_tokens"]
    min_length = metadata["min_token_length"]

    for record, row in zip(records, rows):
        tokens = record["tokens"]

        assert isinstance(tokens, list)
        assert len(tokens) >= min_tokens

        assert record["token_count"] == len(tokens)

        assert record["processed_text"] == (
            " ".join(tokens)
        )

        assert all(
            token.isalpha()
            and token == token.casefold()
            and len(token) >= min_length
            for token in tokens
        )

        expected_row = {
            key: (
                "" if value is None
                else str(value)
            )
            for key, value in record.items()
        }

        expected_row["tokens"] = json.dumps(
            tokens,
            ensure_ascii=False,
        )

        assert row == expected_row

        vocabulary.update(tokens)

    stats = metadata["text_statistics"]

    assert stats["documents"] == len(records)

    assert stats["vocabulary_size"] == len(
        vocabulary
    )

    assert stats["total_processed_tokens"] == sum(
        r["token_count"] for r in records
    )

    assert metadata["reviews_included"] is False

    expected_files = {
        f"{name}.json",
        f"{name}.csv",
        f"{name}_rejected.json",
    }

    assert set(metadata["files"]) == expected_files

    for filename, info in metadata["files"].items():
        path = DATA_DIR / filename

        assert path.stat().st_size == info["bytes"]

        assert sha256_file(path) == info["sha256"]

    if name == "mixed":
        for dataset, digest in (
            metadata["input_sha256"].items()
        ):
            raw_path = (
                BASE_DIR / "data" / "raw"
                / dataset / f"{dataset}.json"
            )

            assert sha256_file(raw_path) == digest

    else:
        raw_path = (
            BASE_DIR / "data" / "raw"
            / name / f"{name}.json"
        )

        assert sha256_file(raw_path) == (
            metadata["input_sha256"]
        )

    print("-" * 65)
    print("Dataset:", name)
    print("Documents:", len(records))
    print("Rejected:", len(rejected))
    print("Vocabulary:", len(vocabulary))
    print("Total tokens:", stats["total_processed_tokens"])
    print("Mean tokens:", stats["mean_tokens"])
    print("[OK] JSON/CSV consistency")
    print("[OK] Unique IDs and texts")
    print("[OK] Token structure")
    print("[OK] Metadata consistency")
    print("[OK] Input and output SHA256")

    return records


def main():
    print("=" * 65)
    print("PROCESSED DATASET VALIDATION")
    print("=" * 65)

    news = validate_processed("news", 500)

    products = validate_processed(
        "products", 340
    )

    mixed = validate_processed("mixed", 840)

    combined = {
        r["id"]: r
        for r in news + products
    }

    for record in mixed:
        assert record["id"] in combined
        assert record == combined[record["id"]]

    print("\n[OK] Mixed corpus consistency")

    print("=" * 65)
    print("ALL PROCESSED DATASET CHECKS PASSED")
    print("=" * 65)


if __name__ == "__main__":
    main()