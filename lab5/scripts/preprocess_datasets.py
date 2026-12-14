import argparse
import csv
import hashlib
import json
import logging
import time

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median

from tqdm import tqdm

from topic_models.preprocessing import (
    TextPreprocessor,
)


BASE_DIR = Path(__file__).resolve().parents[1]

RAW_DIR = BASE_DIR / "data" / "raw"
OUTPUT_DIR = BASE_DIR / "data" / "processed"

DATASETS = {
    "news": RAW_DIR / "news" / "news.json",
    "products": (
        RAW_DIR / "products" / "products.json"
    ),
}

CSV_FIELDS = [
    "id",
    "original_id",
    "dataset",
    "source",
    "language",
    "category",
    "url",
    "original_text",
    "processed_text",
    "tokens",
    "original_word_count",
    "token_count",
]

logger = logging.getLogger(__name__)


def load_dataset(name):
    if name not in DATASETS:
        raise ValueError(
            f"Unknown dataset: {name}"
        )

    path = DATASETS[name]

    with path.open(
        encoding="utf-8"
    ) as file:
        records = json.load(file)

    if not isinstance(records, list):
        raise ValueError(
            f"Invalid dataset format: {name}"
        )

    return records


def sha256_file(path):
    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def preprocess_dataset(
    name,
    preprocessor,
    min_tokens=3,
):
    if min_tokens < 1:
        raise ValueError(
            "Minimum document length must be positive"
        )

    records = load_dataset(name)

    processed = []
    rejected = []

    seen_texts = set()

    stats = {
        "input_documents": len(records),
        "accepted_documents": 0,
        "empty_documents": 0,
        "short_documents": 0,
        "duplicate_documents": 0,
    }

    for record in tqdm(
        records,
        desc=f"Processing {name}",
        unit="doc",
    ):
        original_text = record["text"]

        tokens = preprocessor.preprocess(
            original_text
        )

        processed_text = " ".join(tokens)

        reason = None

        if not tokens:
            reason = "empty_documents"

        elif len(tokens) < min_tokens:
            reason = "short_documents"

        elif processed_text in seen_texts:
            reason = "duplicate_documents"

        if reason is not None:
            stats[reason] += 1

            rejected.append({
                "id": f'{name}_{record["id"]}',
                "original_id": record["id"],
                "reason": reason,
                "original_text": original_text,
                "processed_text": processed_text,
                "token_count": len(tokens),
            })

            continue

        seen_texts.add(processed_text)

        processed.append({
            "id": f'{name}_{record["id"]}',
            "original_id": record["id"],
            "dataset": name,
            "source": record["source"],
            "language": record["language"],
            "category": record.get("category"),
            "url": record["url"],
            "original_text": original_text,
            "processed_text": processed_text,
            "tokens": tokens,
            "original_word_count": len(
                original_text.split()
            ),
            "token_count": len(tokens),
        })

    stats["accepted_documents"] = len(
        processed
    )

    assert len(records) == (
        len(processed) + len(rejected)
    )

    return processed, rejected, stats


def calculate_statistics(records):
    if not records:
        raise ValueError(
            "No processed documents"
        )

    token_counts = [
        record["token_count"]
        for record in records
    ]

    original_counts = [
        record["original_word_count"]
        for record in records
    ]

    vocabulary = Counter(
        token
        for record in records
        for token in record["tokens"]
    )

    total_original = sum(original_counts)
    total_processed = sum(token_counts)

    return {
        "documents": len(records),
        "total_original_words": total_original,
        "total_processed_tokens": total_processed,
        "vocabulary_size": len(vocabulary),
        "min_tokens": min(token_counts),
        "max_tokens": max(token_counts),
        "mean_tokens": round(
            mean(token_counts), 6
        ),
        "median_tokens": median(token_counts),
        "mean_original_words": round(
            mean(original_counts), 6
        ),
        "token_reduction_percent": round(
            (
                1 - total_processed / total_original
            ) * 100,
            6,
        ),
        "top_tokens": [
            {
                "token": token,
                "count": count,
            }
            for token, count in sorted(
                vocabulary.items(),
                key=lambda item: (
                    -item[1],
                    item[0],
                ),
            )[:30]
        ],
        "documents_by_source": dict(
            Counter(
                record["source"]
                for record in records
            )
        ),
    }


def save_json(path, data):
    with path.open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            data,
            file,
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
        )


def save_csv(path, records):
    with path.open(
        "w",
        encoding="utf-8",
        newline="",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=CSV_FIELDS,
        )

        writer.writeheader()

        for record in records:
            row = record.copy()

            row["tokens"] = json.dumps(
                record["tokens"],
                ensure_ascii=False,
            )

            writer.writerow(row)


def save_dataset(
    name,
    records,
    rejected,
    metadata,
):
    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    json_path = OUTPUT_DIR / f"{name}.json"
    csv_path = OUTPUT_DIR / f"{name}.csv"

    rejected_path = (
        OUTPUT_DIR / f"{name}_rejected.json"
    )

    metadata_path = (
        OUTPUT_DIR / f"{name}_metadata.json"
    )

    save_json(json_path, records)
    save_csv(csv_path, records)

    save_json(
        rejected_path,
        rejected,
    )

    metadata["files"] = {}

    for path in [
        json_path,
        csv_path,
        rejected_path,
    ]:
        metadata["files"][path.name] = {
            "bytes": path.stat().st_size,
            "sha256": sha256_file(path),
        }

    save_json(
        metadata_path,
        metadata,
    )


def positive_int(value):
    number = int(value)

    if number < 1:
        raise argparse.ArgumentTypeError(
            "Value must be positive"
        )

    return number


def main():
    parser = argparse.ArgumentParser(
        description="Preprocess topic-modeling datasets"
    )

    parser.add_argument(
        "--dataset",
        choices=[
            "news",
            "products",
            "mixed",
            "all",
        ],
        default="all",
    )

    parser.add_argument(
        "--min-tokens",
        type=positive_int,
        default=3,
    )

    parser.add_argument(
        "--min-token-length",
        type=positive_int,
        default=2,
    )

    parser.add_argument(
        "--no-download",
        action="store_true",
    )

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s | %(message)s",
    )

    preprocessor = TextPreprocessor(
        min_token_length=args.min_token_length,
        download_resources=not args.no_download,
    )

    selected = (
        ["news", "products"]
        if args.dataset in {"all", "mixed"}
        else [args.dataset]
    )

    datasets = {}
    rejected_datasets = {}
    failed_minimum = False

    for name in selected:
        started = time.monotonic()

        records, rejected, stats = (
            preprocess_dataset(
                name,
                preprocessor,
                min_tokens=args.min_tokens,
            )
        )

        if not records:
            raise RuntimeError(
                f"Empty processed dataset: {name}"
            )

        metadata = {
            "dataset": name,
            "created_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "input_sha256": sha256_file(
                DATASETS[name]
            ),
            "min_tokens": args.min_tokens,
            "min_token_length": (
                args.min_token_length
            ),
            "reviews_included": False,
            "processing_statistics": stats,
            "text_statistics": (
                calculate_statistics(records)
            ),
            "elapsed_seconds": round(
                time.monotonic() - started,
                3,
            ),
        }

        save_dataset(
            name,
            records,
            rejected,
            metadata,
        )

        datasets[name] = records
        rejected_datasets[name] = rejected

        print("\n" + "=" * 65)
        print(f"PREPROCESSING SUMMARY: {name.upper()}")
        print("=" * 65)

        print(json.dumps(
            metadata,
            ensure_ascii=False,
            indent=2,
        ))

        if len(records) < 200:
            failed_minimum = True

            logger.error(
                "Dataset %s contains fewer than "
                "200 processed documents",
                name,
            )

    if args.dataset in {"all", "mixed"}:
        mixed = []
        rejected = []
        seen = set()

        for name in ["news", "products"]:
            rejected.extend(
                rejected_datasets[name]
            )

            for record in datasets[name]:
                text = record["processed_text"]

                if text in seen:
                    rejected.append({
                        "id": record["id"],
                        "original_id": record["original_id"],
                        "reason": "cross_dataset_duplicate",
                        "original_text": record["original_text"],
                        "processed_text": text,
                        "token_count": record["token_count"],
                    })

                    continue

                seen.add(text)
                mixed.append(record)

        metadata = {
            "dataset": "mixed",
            "created_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "input_sha256": {
                name: sha256_file(DATASETS[name])
                for name in selected
            },
            "min_tokens": args.min_tokens,
            "min_token_length": (
                args.min_token_length
            ),
            "reviews_included": False,
            "documents_by_dataset": dict(
                Counter(
                    record["dataset"]
                    for record in mixed
                )
            ),
            "rejected_documents": len(rejected),
            "text_statistics": (
                calculate_statistics(mixed)
            ),
        }

        save_dataset(
            "mixed",
            mixed,
            rejected,
            metadata,
        )

        print("\n" + "=" * 65)
        print("PREPROCESSING SUMMARY: MIXED")
        print("=" * 65)

        print(json.dumps(
            metadata,
            ensure_ascii=False,
            indent=2,
        ))

    print("\n" + "=" * 65)
    print("FINAL PREPROCESSING SUMMARY")
    print("=" * 65)

    for name, records in datasets.items():
        print(
            f"{name}: {len(records)} documents"
        )

    if args.dataset in {"all", "mixed"}:
        print(
            f"mixed: {len(mixed)} documents"
        )

    if failed_minimum:
        print("[ERROR] Minimum corpus size not reached")
        return 1

    print("ALL DATASETS PREPROCESSED")
    print("=" * 65)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())