import csv
import json
import time

from pathlib import Path

from topic_models.coherence import (
    build_coherence_context,
    calculate_coherence,
)


BASE_DIR = Path(__file__).resolve().parents[1]

RESULTS_DIR = BASE_DIR / "results" / "topics"

DATA_DIR = BASE_DIR / "data" / "processed"


def load_json(path):
    return json.loads(
        path.read_text(encoding="utf-8")
    )


def main():
    rows = []

    print("=" * 75)
    print("BASELINE TOPIC COHERENCE EVALUATION")
    print("=" * 75)

    for dataset in ["news", "products", "mixed"]:

        records = load_json(
            DATA_DIR / f"{dataset}.json"
        )

        tokenized_documents = [
            record["tokens"]
            for record in records
        ]

        lda_folder = (
            RESULTS_DIR / "lda" / dataset
        )

        vocabulary = load_json(
            lda_folder / "vocabulary.json"
        )

        texts, dictionary = build_coherence_context(
            tokenized_documents,
            feature_names=vocabulary,
        )

        models = {
            "lda": lda_folder,
            "nmf_frobenius": (
                RESULTS_DIR / "nmf"
                / "frobenius" / dataset
            ),
            "nmf_kl": (
                RESULTS_DIR / "nmf"
                / "kl" / dataset
            ),
        }

        for method, folder in models.items():

            topics = load_json(
                folder / "topics.json"
            )

            model_vocabulary = load_json(
                folder / "vocabulary.json"
            )

            assert model_vocabulary == vocabulary

            started = time.monotonic()

            result = calculate_coherence(
                topics,
                texts,
                dictionary,
            )

            elapsed = time.monotonic() - started

            row = {
                "dataset": dataset,
                "method": method,
                **result,
                "elapsed_seconds": round(
                    elapsed, 6
                ),
            }

            rows.append(row)

            print("-" * 75)
            print("Dataset:", dataset)
            print("Method:", method)
            print("Topics:", result["n_topics"])

            print(
                "Coherence c_v:",
                round(result["coherence"], 6),
            )

            print(
                "Minimum:",
                round(result["min_coherence"], 6),
            )

            print(
                "Maximum:",
                round(result["max_coherence"], 6),
            )

            print(
                "Per-topic:",
                [
                    round(value, 6)
                    for value in result["per_topic"]
                ],
            )

            print(
                "Elapsed seconds:",
                round(elapsed, 3),
            )

    assert len(rows) == 9

    json_path = (
        RESULTS_DIR / "baseline_coherence.json"
    )

    csv_path = (
        RESULTS_DIR / "baseline_coherence.csv"
    )

    json_path.write_text(
        json.dumps(
            rows,
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
        ),
        encoding="utf-8",
    )

    csv_rows = [
        {
            **row,
            "per_topic": json.dumps(
                row["per_topic"]
            ),
        }
        for row in rows
    ]

    with csv_path.open(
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

    print("\n" + "=" * 75)
    print("COHERENCE RANKING BY DATASET")
    print("=" * 75)

    for dataset in ["news", "products", "mixed"]:

        ranking = sorted(
            [
                row
                for row in rows
                if row["dataset"] == dataset
            ],
            key=lambda row: row["coherence"],
            reverse=True,
        )

        print("\nDataset:", dataset)

        for rank, row in enumerate(
            ranking,
            start=1,
        ):
            print(
                f"{rank}. {row['method']}: "
                f"{row['coherence']:.6f}"
            )

    print("\nSaved:", json_path)
    print("Saved:", csv_path)
    print("Evaluated models:", len(rows))

    print("=" * 75)
    print("ALL BASELINE COHERENCE CHECKS PASSED")
    print("=" * 75)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())