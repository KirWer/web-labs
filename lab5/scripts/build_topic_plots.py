import json
import hashlib

from pathlib import Path

import numpy as np

from topic_modeling import plot_top_words

from topic_models.visualization import (
    METHOD_LABELS,
    METHOD_COLORS,
    plot_dominant_topics,
    plot_document_heatmap,
    plot_coherence_curves,
    plot_baseline_vs_best,
    plot_grouped_bars,
    plot_corpus_topic_weights,
)


BASE_DIR = Path(__file__).resolve().parents[1]

TOPICS_DIR = BASE_DIR / "results" / "topics"

OUTPUT_DIR = (
    BASE_DIR / "results" / "plots" / "topics"
)

DATASETS = [
    "news",
    "products",
    "mixed",
]

METHODS = [
    "lda",
    "nmf_frobenius",
    "nmf_kl",
]


def load_json(path):
    return json.loads(
        path.read_text(encoding="utf-8")
    )


def sha256_file(path):
    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def model_folder(dataset, method):

    if method == "lda":
        return TOPICS_DIR / "lda" / dataset

    variant = method.removeprefix("nmf_")

    return (
        TOPICS_DIR / "nmf"
        / variant / dataset
    )


def main():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    baseline = load_json(
        TOPICS_DIR / "baseline_coherence.json"
    )

    experiments = load_json(
        TOPICS_DIR / "topic_selection"
        / "experiments.json"
    )

    best_rows = load_json(
        TOPICS_DIR / "topic_selection"
        / "best_configurations.json"
    )

    nmf_comparison = load_json(
        TOPICS_DIR / "nmf_comparison.json"
    )

    baseline_map = {
        (row["dataset"], row["method"]): row
        for row in baseline
    }

    assert len(baseline) == 9
    assert len(experiments) == 162
    assert len(best_rows) == 9

    generated = []
    distribution_rows = []
    training_rows = []

    print("=" * 75)
    print("TOPIC MODELING VISUALIZATIONS")
    print("=" * 75)

    for dataset in DATASETS:

        records = load_json(
            BASE_DIR / "data" / "processed"
            / f"{dataset}.json"
        )

        for method in METHODS:

            folder = model_folder(
                dataset,
                method,
            )

            topics = load_json(
                folder / "topics.json"
            )

            metadata = load_json(
                folder / "metrics.json"
            )

            with np.load(
                folder / "matrices.npz",
                allow_pickle=False,
            ) as matrices:

                document_topic = matrices[
                    "document_topic"
                ]

            assert document_topic.shape == (
                len(records),
                10,
            )

            assert np.all(
                np.isfinite(document_topic)
            )

            assert np.allclose(
                document_topic.sum(axis=1),
                1.0,
            )

            prefix = f"{dataset}_{method}"

            label = (
                f"{dataset.upper()} — "
                f"{METHOD_LABELS[method]}"
            )

            coherence = baseline_map[
                (dataset, method)
            ]

            # 1. Top words.
            path = OUTPUT_DIR / (
                prefix + "_top_words.png"
            )

            plot_top_words(
                topics,
                coherence["per_topic"],
                path,
                label + " | k=10",
            )

            generated.append(path)
            print("Saved:", path.name)

            # 2. Dominant topic distribution.
            path = OUTPUT_DIR / (
                prefix + "_dominant_topics.png"
            )

            counts = plot_dominant_topics(
                document_topic,
                path,
                label + ": распределение документов",
                color=METHOD_COLORS[method],
            )

            assert sum(counts) == len(records)

            generated.append(path)

            distribution_rows.append({
                "dataset": dataset,
                "method": method,
                "documents": len(records),
                "dominant_topic_counts": counts,
                "mean_topic_weights": (
                    document_topic.mean(
                        axis=0
                    ).tolist()
                ),
            })

            # 3. Document-topic heatmap.
            path = OUTPUT_DIR / (
                prefix + "_document_heatmap.png"
            )

            plot_document_heatmap(
                document_topic,
                path,
                label + ": тематические веса",
            )

            generated.append(path)

            # 4. Source corpus analysis.
            if dataset == "mixed":

                path = OUTPUT_DIR / (
                    prefix + "_corpus_weights.png"
                )

                plot_corpus_topic_weights(
                    document_topic,
                    records,
                    path,
                    label + ": веса по корпусам",
                )

                generated.append(path)

            training_rows.append({
                "dataset": dataset,
                "method": method,
                "elapsed_seconds": (
                    metadata["elapsed_seconds"]
                ),
            })

        # 5. Coherence curves.
        path = OUTPUT_DIR / (
            dataset + "_coherence_curves.png"
        )

        plot_coherence_curves(
            experiments,
            best_rows,
            dataset,
            path,
        )

        generated.append(path)

        # 6. Baseline versus optimal coherence.
        path = OUTPUT_DIR / (
            dataset + "_baseline_vs_best.png"
        )

        plot_baseline_vs_best(
            baseline,
            best_rows,
            dataset,
            path,
        )

        generated.append(path)

    # 7. NMF reconstruction errors.
    error_rows = [
        {
            **row,
            "method": "nmf_" + row["variant"],
        }
        for row in nmf_comparison
    ]

    path = OUTPUT_DIR / (
        "nmf_reconstruction_errors.png"
    )

    plot_grouped_bars(
        error_rows,
        DATASETS,
        ["nmf_frobenius", "nmf_kl"],
        "relative_frobenius_error",
        path,
        "Сравнение ошибок восстановления NMF",
        "Относительная ошибка Фробениуса",
    )

    generated.append(path)

    # 8. Training time.
    path = OUTPUT_DIR / (
        "model_training_time.png"
    )

    plot_grouped_bars(
        training_rows,
        DATASETS,
        METHODS,
        "elapsed_seconds",
        path,
        "Время обучения базовых моделей",
        "Время, с (логарифмическая шкала)",
        number_format="%.3f",
        log_scale=True,
    )

    generated.append(path)

    # 9. Optimal topic counts.
    path = OUTPUT_DIR / (
        "optimal_topic_counts.png"
    )

    plot_grouped_bars(
        best_rows,
        DATASETS,
        METHODS,
        "n_topics",
        path,
        "Оптимальное количество тем",
        "Количество тем",
        number_format="%d",
    )

    generated.append(path)

    assert len(generated) == 39
    assert len(set(generated)) == 39

    summary_path = (
        OUTPUT_DIR / "topic_distributions.json"
    )

    summary_path.write_text(
        json.dumps(
            distribution_rows,
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
        ),
        encoding="utf-8",
    )

    metadata = {
        "datasets": DATASETS,
        "methods": METHODS,
        "baseline_topics": 10,
        "dpi": 300,
        "images": len(generated),
        "files": {},
    }

    for path in [
        *generated,
        summary_path,
    ]:

        metadata["files"][path.name] = {
            "bytes": path.stat().st_size,
            "sha256": sha256_file(path),
        }

    metadata_path = (
        OUTPUT_DIR / "metadata.json"
    )

    metadata_path.write_text(
        json.dumps(
            metadata,
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
        ),
        encoding="utf-8",
    )

    print("=" * 75)
    print("FINAL SUMMARY")
    print("=" * 75)

    print("Datasets:", len(DATASETS))
    print("Models:", len(DATASETS) * len(METHODS))
    print("PNG images:", len(generated))
    print("Distribution records:", len(distribution_rows))
    print("Output:", OUTPUT_DIR)

    print("ALL TOPIC VISUALIZATIONS COMPLETED")
    print("=" * 75)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())