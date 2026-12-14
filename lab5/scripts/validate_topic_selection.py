import csv
import json
import math
import hashlib

from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]

OUTPUT_DIR = (
    BASE_DIR / "results" / "topics"
    / "topic_selection"
)

DATASETS = {
    "news": (500, 3450),
    "products": (326, 1000),
    "mixed": (826, 4013),
}

METHODS = (
    "lda",
    "nmf_frobenius",
    "nmf_kl",
)

TOPIC_RANGE = range(3, 21)


def load_json(path):
    return json.loads(
        path.read_text(encoding="utf-8")
    )


def sha256_file(path):
    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def configuration_key(row):
    return (
        row["dataset"],
        row["method"],
        row["n_topics"],
    )


def is_eligible(row):
    return (
        row["converged"] is not False
        and row["empty_topics"] == 0
        and row["unassigned_documents"] == 0
    )


def validate_csv(path, expected_rows):
    with path.open(
        encoding="utf-8",
        newline="",
    ) as file:
        csv_rows = list(csv.DictReader(file))

    assert len(csv_rows) == len(expected_rows)

    for csv_row, row in zip(
        csv_rows,
        expected_rows,
    ):
        expected = {
            key: value
            for key, value in row.items()
            if key != "topics"
        }

        expected["per_topic_coherence"] = (
            json.dumps(
                expected["per_topic_coherence"]
            )
        )

        expected = {
            key: "" if value is None else str(value)
            for key, value in expected.items()
        }

        assert csv_row == expected

    print("[OK] CSV/JSON:", path.name)


def main():
    rows = load_json(
        OUTPUT_DIR / "experiments.json"
    )

    best = load_json(
        OUTPUT_DIR / "best_configurations.json"
    )

    metadata = load_json(
        OUTPUT_DIR / "metadata.json"
    )

    baseline = load_json(
        OUTPUT_DIR.parent
        / "baseline_coherence.json"
    )

    baseline_scores = {
        (row["dataset"], row["method"]):
            row["coherence"]
        for row in baseline
    }

    print("=" * 75)
    print("FINAL TOPIC SELECTION VALIDATION")
    print("=" * 75)

    assert len(rows) == 162
    assert len(best) == 9
    assert len(baseline) == 9

    expected_keys = {
        (dataset, method, k)
        for dataset in DATASETS
        for method in METHODS
        for k in TOPIC_RANGE
    }

    actual_keys = {
        configuration_key(row)
        for row in rows
    }

    assert actual_keys == expected_keys
    assert len(actual_keys) == len(rows)

    print("[OK] All 162 unique configurations")

    vocabularies = {
        dataset: set(load_json(
            OUTPUT_DIR.parent / "lda"
            / dataset / "vocabulary.json"
        ))
        for dataset in DATASETS
    }

    for row in rows:
        dataset = row["dataset"]
        k = row["n_topics"]

        n_docs, n_features = DATASETS[dataset]

        assert row["n_documents"] == n_docs
        assert row["n_features"] == n_features
        assert row["dictionary_size"] == n_features

        assert row["random_state"] == 42
        assert row["window_size"] == 110
        assert row["n_top_words"] == 10

        assert math.isfinite(row["coherence"])

        scores = row["per_topic_coherence"]

        assert len(scores) == k

        assert all(
            math.isfinite(value)
            for value in scores
        )

        assert math.isclose(
            row["coherence"],
            sum(scores) / k,
            rel_tol=1e-10,
            abs_tol=1e-12,
        )

        assert math.isclose(
            row["min_coherence"],
            min(scores),
            abs_tol=1e-12,
        )

        assert math.isclose(
            row["max_coherence"],
            max(scores),
            abs_tol=1e-12,
        )

        assert len(row["topics"]) == k

        for topic in row["topics"]:
            words = topic["words"]

            assert len(words) == 10

            terms = [
                item["word"]
                for item in words
            ]

            assert len(set(terms)) == 10

            assert all(
                term in vocabularies[dataset]
                for term in terms
            )

            weights = [
                item["weight"]
                for item in words
            ]

            assert all(
                math.isfinite(weight)
                and weight >= 0
                for weight in weights
            )

            assert all(
                first >= second
                for first, second in zip(
                    weights,
                    weights[1:],
                )
            )

        assert row["training_seconds"] >= 0
        assert row["coherence_seconds"] >= 0

    print("[OK] Dataset and matrix dimensions")
    print("[OK] Coherence values")
    print("[OK] Per-topic coherence")
    print("[OK] Topic words and weights")
    print("[OK] Experimental parameters")

    # Verify that k=10 reproduces baseline results.
    for row in rows:
        if row["n_topics"] != 10:
            continue

        key = (
            row["dataset"],
            row["method"],
        )

        assert math.isclose(
            row["coherence"],
            baseline_scores[key],
            rel_tol=1e-6,
            abs_tol=1e-8,
        ), f"Baseline mismatch: {key}"

    print("[OK] All 9 baseline scores reproduced")

    expected_groups = {
        (dataset, method)
        for dataset in DATASETS
        for method in METHODS
    }

    actual_groups = {
        (row["dataset"], row["method"])
        for row in best
    }

    assert actual_groups == expected_groups

    print("\n" + "=" * 75)
    print("OPTIMAL CONFIGURATIONS")
    print("=" * 75)

    for winner in best:
        dataset = winner["dataset"]
        method = winner["method"]

        group = [
            row
            for row in rows
            if row["dataset"] == dataset
            and row["method"] == method
        ]

        assert len(group) == 18

        eligible = [
            row
            for row in group
            if is_eligible(row)
        ]

        assert eligible

        expected_winner = max(
            eligible,
            key=lambda row: (
                row["coherence"],
                -row["n_topics"],
            ),
        )

        assert winner == expected_winner

        baseline_score = baseline_scores[
            (dataset, method)
        ]

        difference = (
            winner["coherence"] - baseline_score
        )

        print("-" * 75)
        print("Dataset:", dataset)
        print("Method:", method)
        print("Best k:", winner["n_topics"])
        print("Coherence:", winner["coherence"])
        print("Baseline k=10:", baseline_score)
        print("Difference:", round(difference, 6))
        print("Eligible configurations:", len(eligible))
        print("Excluded configurations:", 18 - len(eligible))
        print("[OK] Optimal configuration")

    validate_csv(
        OUTPUT_DIR / "experiments.csv",
        rows,
    )

    validate_csv(
        OUTPUT_DIR / "best_configurations.csv",
        best,
    )

    assert metadata["experiments"] == 162
    assert metadata["best_configurations"] == 9
    assert metadata["min_topics"] == 3
    assert metadata["max_topics"] == 20
    assert metadata["metric"] == "c_v"

    for dataset, expected_hash in (
        metadata["input_sha256"].items()
    ):
        path = (
            BASE_DIR / "data" / "processed"
            / f"{dataset}.json"
        )

        assert sha256_file(path) == expected_hash

        print("[OK] Input SHA256:", dataset)

    for filename, info in metadata["files"].items():
        path = OUTPUT_DIR / filename

        assert path.stat().st_size == info["bytes"]

        assert sha256_file(path) == info["sha256"]

        print("[OK] Output SHA256:", filename)

    assert not (
        OUTPUT_DIR / "checkpoint.json"
    ).exists()

    excluded = [
        row
        for row in rows
        if not is_eligible(row)
    ]

    print("\n" + "=" * 75)
    print("FINAL SUMMARY")
    print("=" * 75)

    print("Experiments:", len(rows))
    print("Optimal configurations:", len(best))
    print("Eligible experiments:", len(rows) - len(excluded))
    print("Excluded experiments:", len(excluded))

    print(
        "Total elapsed seconds:",
        metadata["elapsed_seconds"],
    )

    for row in excluded:
        print(
            "Excluded:",
            row["dataset"],
            row["method"],
            "k =", row["n_topics"],
            "converged =", row["converged"],
            "empty topics =", row["empty_topics"],
            "unassigned =", row["unassigned_documents"],
        )

    print("=" * 75)
    print("ALL FINAL TOPIC SELECTION CHECKS PASSED")
    print("=" * 75)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())