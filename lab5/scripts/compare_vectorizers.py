import csv
import json
import time

from pathlib import Path

from topic_models.vectorization import (
    build_vectorizers,
    matrix_statistics,
    validate_vectorization,
)


BASE_DIR = Path(__file__).resolve().parents[1]

DATA_DIR = BASE_DIR / "data" / "processed"
OUTPUT_DIR = BASE_DIR / "results" / "topics"

CONFIGURATIONS = [
    ("A", 1000, 2),
    ("B", 1500, 2),
    ("C", 2000, 2),
    ("D", 3000, 2),
    ("E", None, 2),
    ("F", 1000, 1),
    ("G", 2000, 1),
    ("H", 3000, 1),
    ("I", None, 1),
]


def load_records(dataset):
    path = DATA_DIR / f"{dataset}.json"

    return json.loads(
        path.read_text(encoding="utf-8")
    )


def evaluate_configuration(
    dataset,
    records,
    config_name,
    max_features,
    min_df,
):
    documents = [
        record["processed_text"]
        for record in records
    ]

    original_tokens = sum(
        record["token_count"]
        for record in records
    )

    started = time.monotonic()

    result = build_vectorizers(
        documents,
        max_features=max_features,
        min_df=min_df,
        max_df=0.95,
    )

    validate_vectorization(result)

    stats = matrix_statistics(
        result.count_matrix
    )

    retained_tokens = int(
        result.count_matrix.sum()
    )

    retained_percent = (
        retained_tokens / original_tokens
    ) * 100

    empty_mask = (
        result.count_matrix.getnnz(axis=1) == 0
    )

    empty_ids = [
        record["id"]
        for record, empty in zip(
            records,
            empty_mask,
        )
        if empty
    ]

    assert len(empty_ids) == stats["empty_rows"]

    assert 0 < retained_tokens <= original_tokens

    return {
        "dataset": dataset,
        "configuration": config_name,
        "max_features": max_features,
        "min_df": min_df,
        "max_df": 0.95,
        "documents": len(records),
        "features": stats["features"],
        "nonzero_elements": (
            stats["nonzero_elements"]
        ),
        "empty_rows": stats["empty_rows"],
        "empty_percent": round(
            100 * stats["empty_rows"]
            / len(records),
            6,
        ),
        "original_tokens": original_tokens,
        "retained_tokens": retained_tokens,
        "retained_percent": round(
            retained_percent,
            6,
        ),
        "sparsity_percent": round(
            stats["sparsity"] * 100,
            6,
        ),
        "sparse_memory_bytes": (
            stats["sparse_memory_bytes"]
        ),
        "dense_memory_bytes": (
            stats["dense_memory_bytes"]
        ),
        "empty_document_ids": empty_ids,
        "elapsed_seconds": round(
            time.monotonic() - started,
            6,
        ),
    }


def print_results(results):
    print(
        f"{'Config':<8}"
        f"{'Max features':<15}"
        f"{'Min DF':<9}"
        f"{'Features':<11}"
        f"{'Empty':<9}"
        f"{'Retained %':<14}"
        f"{'CSR KiB':<12}"
    )

    print("-" * 85)

    for row in results:
        max_features = (
            str(row["max_features"])
            if row["max_features"] is not None
            else "unlimited"
        )

        print(
            f"{row['configuration']:<8}"
            f"{max_features:<15}"
            f"{row['min_df']:<9}"
            f"{row['features']:<11}"
            f"{row['empty_rows']:<9}"
            f"{row['retained_percent']:<14.2f}"
            f"{row['sparse_memory_bytes'] / 1024:<12.2f}"
        )


def save_results(results):
    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    json_path = (
        OUTPUT_DIR
        / "vectorization_comparison.json"
    )

    csv_path = (
        OUTPUT_DIR
        / "vectorization_comparison.csv"
    )

    with json_path.open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            results,
            file,
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
        )

    with csv_path.open(
        "w",
        encoding="utf-8",
        newline="",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=list(results[0]),
        )

        writer.writeheader()

        for result in results:
            row = result.copy()

            row["empty_document_ids"] = (
                json.dumps(
                    row["empty_document_ids"],
                    ensure_ascii=False,
                )
            )

            writer.writerow(row)

    print("\nSaved files:")

    for path in [json_path, csv_path]:
        print(
            f"{path.relative_to(BASE_DIR)}"
            f" | {path.stat().st_size} bytes"
        )


def main():
    all_results = []

    print("=" * 85)
    print("VECTORIZATION PARAMETER COMPARISON")
    print("=" * 85)

    for dataset in [
        "news",
        "products",
        "mixed",
    ]:
        records = load_records(dataset)

        results = []

        for config_name, max_features, min_df in (
            CONFIGURATIONS
        ):
            result = evaluate_configuration(
                dataset,
                records,
                config_name,
                max_features,
                min_df,
            )

            results.append(result)

        all_results.extend(results)

        print("\n" + "=" * 85)
        print("Dataset:", dataset)
        print("Documents:", len(records))
        print("=" * 85)

        print_results(results)

        print("\nConfigurations without empty rows:")

        valid = [
            row["configuration"]
            for row in results
            if row["empty_rows"] == 0
        ]

        print(
            ", ".join(valid)
            if valid
            else "None"
        )

        print("\nBaseline empty document IDs:")

        for document_id in (
            results[0]["empty_document_ids"]
        ):
            print(document_id)

    assert len(all_results) == 27

    assert len({
        (
            row["dataset"],
            row["configuration"],
        )
        for row in all_results
    }) == 27

    save_results(all_results)

    print("\n" + "=" * 85)
    print("Experiments completed:", len(all_results))
    print("ALL VECTORIZATION COMPARISONS COMPLETED")
    print("=" * 85)


if __name__ == "__main__":
    main()