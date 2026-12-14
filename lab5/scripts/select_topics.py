import argparse
import csv
import json
import time
import math

from pathlib import Path

from topic_models.topic_selection import (
    METHODS,
    prepare_dataset,
    evaluate_configuration,
    select_best_configuration,
)

from scripts.run_lda import sha256_file


BASE_DIR = Path(__file__).resolve().parents[1]

OUTPUT_DIR = (
    BASE_DIR / "results" / "topics"
    / "topic_selection"
)


def save_json(path, data):
    path.write_text(
        json.dumps(
            data,
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
        ),
        encoding="utf-8",
    )


def save_csv(path, rows):
    csv_rows = []

    for row in rows:

        item = {
            key: value
            for key, value in row.items()
            if key != "topics"
        }

        item["per_topic_coherence"] = json.dumps(
            item["per_topic_coherence"]
        )

        csv_rows.append(item)

    with path.open(
        "w",
        encoding="utf-8",
        newline="",
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=list(csv_rows[0]),
        )

        writer.writeheader()
        writer.writerows(csv_rows)


def main():
    parser = argparse.ArgumentParser(
        description="Automatic topic count selection"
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
        "--method",
        choices=[*METHODS, "all"],
        default="all",
    )

    parser.add_argument(
        "--min-topics",
        type=int,
        default=3,
    )

    parser.add_argument(
        "--max-topics",
        type=int,
        default=20,
    )

    parser.add_argument(
        "--top-words",
        type=int,
        default=10,
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=OUTPUT_DIR,
    )

    args = parser.parse_args()

    if args.min_topics < 2:
        parser.error(
            "--min-topics must be at least 2"
        )

    if args.max_topics < args.min_topics:
        parser.error(
            "Invalid topic range"
        )

    if args.top_words < 2:
        parser.error(
            "--top-words must be at least 2"
        )

    datasets = (
        ["news", "products", "mixed"]
        if args.dataset == "all"
        else [args.dataset]
    )

    methods = (
        list(METHODS)
        if args.method == "all"
        else [args.method]
    )

    topic_range = range(
        args.min_topics,
        args.max_topics + 1,
    )

    total = (
        len(datasets)
        * len(methods)
        * len(topic_range)
    )

    output = args.output.resolve()

    output.mkdir(
        parents=True,
        exist_ok=True,
    )

    rows = []
    best_rows = []
    input_hashes = {}

    started = time.monotonic()

    print("=" * 90)
    print("AUTOMATIC TOPIC COUNT SELECTION")
    print("=" * 90)

    print("Datasets:", datasets)
    print("Methods:", methods)
    print("Topic range:", list(topic_range))
    print("Planned experiments:", total)

    for dataset in datasets:

        input_path = (
            BASE_DIR / "data" / "processed"
            / f"{dataset}.json"
        )

        input_hashes[dataset] = sha256_file(
            input_path
        )

        vectors, texts, dictionary = (
            prepare_dataset(dataset)
        )

        print("\n" + "=" * 90)
        print("Dataset:", dataset)
        print(
            "Matrix shape:",
            vectors.count_matrix.shape,
        )
        print("=" * 90)

        for method in methods:

            group = []

            for n_topics in topic_range:

                row = evaluate_configuration(
                    dataset,
                    method,
                    n_topics,
                    vectors,
                    texts,
                    dictionary,
                    n_top_words=args.top_words,
                )

                assert math.isfinite(
                    row["coherence"]
                )

                assert len(
                    row["per_topic_coherence"]
                ) == n_topics

                rows.append(row)
                group.append(row)

                print(
                    f"[{len(rows):03d}/{total:03d}] "
                    f"{dataset:9s} "
                    f"{method:15s} "
                    f"k={n_topics:02d} "
                    f"c_v={row['coherence']:.6f} "
                    f"train={row['training_seconds']:.3f}s "
                    f"coherence={row['coherence_seconds']:.3f}s",
                    flush=True,
                )

                # Preserve intermediate results.
                save_json(
                    output / "checkpoint.json",
                    rows,
                )

            best = select_best_configuration(
                group
            )

            best_rows.append(best)

            print("-" * 90)
            print(
                f"BEST: {dataset} | {method} | "
                f"k={best['n_topics']} | "
                f"c_v={best['coherence']:.6f}"
            )
            print("-" * 90)

    assert len(rows) == total

    assert len(best_rows) == (
        len(datasets) * len(methods)
    )

    experiments_json = (
        output / "experiments.json"
    )

    experiments_csv = (
        output / "experiments.csv"
    )

    best_json = (
        output / "best_configurations.json"
    )

    best_csv = (
        output / "best_configurations.csv"
    )

    save_json(experiments_json, rows)
    save_csv(experiments_csv, rows)

    save_json(best_json, best_rows)
    save_csv(best_csv, best_rows)

    elapsed = time.monotonic() - started

    metadata = {
        "datasets": datasets,
        "methods": methods,
        "min_topics": args.min_topics,
        "max_topics": args.max_topics,
        "n_top_words": args.top_words,
        "metric": "c_v",
        "selection_rule": (
            "maximum coherence among eligible "
            "configurations; smaller k breaks ties"
        ),
        "experiments": len(rows),
        "best_configurations": len(best_rows),
        "elapsed_seconds": round(elapsed, 6),
        "input_sha256": input_hashes,
        "files": {},
    }

    for path in [
        experiments_json,
        experiments_csv,
        best_json,
        best_csv,
    ]:
        metadata["files"][path.name] = {
            "bytes": path.stat().st_size,
            "sha256": sha256_file(path),
        }

    save_json(
        output / "metadata.json",
        metadata,
    )

    (output / "checkpoint.json").unlink(
        missing_ok=True
    )

    print("\n" + "=" * 90)
    print("BEST CONFIGURATIONS")
    print("=" * 90)

    for row in best_rows:
        print(
            f"{row['dataset']:9s} "
            f"{row['method']:15s} "
            f"k={row['n_topics']:02d} "
            f"c_v={row['coherence']:.6f}"
        )

    print("=" * 90)
    print("Experiments:", len(rows))
    print("Best configurations:", len(best_rows))
    print("Elapsed seconds:", round(elapsed, 3))
    print("Output:", output)
    print("ALL TOPIC SELECTION EXPERIMENTS COMPLETED")
    print("=" * 90)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())