import argparse
import csv
import json
import math
import time

from pathlib import Path

import numpy as np

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

from topic_models.config import (
    RANDOM_STATE,
    NMF_MAX_ITER,
)

from topic_models.datasets import load_records

from topic_models.lda_model import fit_lda
from topic_models.nmf_model import fit_nmf

from topic_models.coherence import calculate_coherence

from topic_models.topic_selection import (
    prepare_dataset,
    evaluate_configuration,
    select_best_configuration,
)

from scripts.run_lda import sha256_file


BASE_DIR = Path(__file__).resolve().parent


def parse_topics(value):
    if value.lower() == "auto":
        return "auto"

    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(
            "Topics must be an integer or 'auto'"
        )

    if number < 2:
        raise argparse.ArgumentTypeError(
            "At least two topics are required"
        )

    return number


def build_parser():
    parser = argparse.ArgumentParser(
        description="Web data topic modeling"
    )

    parser.add_argument(
        "--dataset",
        choices=["news", "products", "mixed"],
        required=True,
    )

    parser.add_argument(
        "--method",
        choices=["lda", "nmf", "both"],
        default="both",
    )

    parser.add_argument(
        "--topics",
        type=parse_topics,
        default=10,
    )

    parser.add_argument(
        "--nmf-variant",
        choices=["frobenius", "kl", "both"],
        default="both",
    )

    parser.add_argument(
        "--compare",
        action="store_true",
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=None,
    )

    parser.add_argument(
        "--top-words",
        type=int,
        default=10,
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

    return parser


def resolve_methods(method, nmf_variant):
    methods = []

    if method in ("lda", "both"):
        methods.append("lda")

    if method in ("nmf", "both"):

        if nmf_variant in ("frobenius", "both"):
            methods.append("nmf_frobenius")

        if nmf_variant in ("kl", "both"):
            methods.append("nmf_kl")

    return methods


def save_json(path, data):
    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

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
    if not rows:
        raise ValueError("Empty CSV data")

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with path.open(
        "w",
        encoding="utf-8",
        newline="",
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=list(rows[0]),
        )

        writer.writeheader()
        writer.writerows(rows)


def output_path(prefix, suffix):
    return prefix.parent / (
        prefix.name + suffix
    )


def choose_topic_count(
    args,
    method,
    vectors,
    texts,
    dictionary,
):
    if args.topics != "auto":
        return args.topics, []

    rows = []

    for k in range(
        args.min_topics,
        args.max_topics + 1,
    ):
        row = evaluate_configuration(
            args.dataset,
            method,
            k,
            vectors,
            texts,
            dictionary,
            n_top_words=args.top_words,
        )

        rows.append(row)

        print(
            f"AUTO | {method} | "
            f"k={k:02d} | "
            f"c_v={row['coherence']:.6f}",
            flush=True,
        )

    best = select_best_configuration(rows)

    print(
        f"SELECTED | {method} | "
        f"k={best['n_topics']} | "
        f"c_v={best['coherence']:.6f}"
    )

    return best["n_topics"], rows


def train_model(
    method,
    vectors,
    n_topics,
    n_top_words,
):
    if method == "lda":
        return fit_lda(
            vectors.count_matrix,
            vectors.feature_names,
            n_topics=n_topics,
            n_top_words=n_top_words,
            random_state=RANDOM_STATE,
        )

    variant = (
        "frobenius"
        if method == "nmf_frobenius"
        else "kl"
    )

    return fit_nmf(
        vectors.tfidf_matrix,
        vectors.feature_names,
        variant=variant,
        n_topics=n_topics,
        n_top_words=n_top_words,
        max_iter=NMF_MAX_ITER,
        random_state=RANDOM_STATE,
    )


def plot_top_words(
    topics,
    coherence_scores,
    path,
    title,
):
    n_topics = len(topics)

    columns = min(3, n_topics)
    rows = math.ceil(n_topics / columns)

    figure, axes = plt.subplots(
        rows,
        columns,
        figsize=(5 * columns, 4 * rows),
        squeeze=False,
    )

    axes = axes.ravel()

    for index, topic in enumerate(topics):

        words = topic["words"]

        labels = [
            item["word"]
            for item in reversed(words)
        ]

        weights = [
            item["weight"]
            for item in reversed(words)
        ]

        axes[index].barh(
            labels,
            weights,
            color="#2878B5",
        )

        axes[index].set_title(
            f"Topic {topic['topic_id'] + 1} | "
            f"c_v={coherence_scores[index]:.3f}"
        )

        axes[index].set_xlabel("Word weight")

        axes[index].grid(
            axis="x",
            alpha=0.2,
        )

    for axis in axes[n_topics:]:
        axis.set_visible(False)

    figure.suptitle(
        title,
        fontsize=16,
    )

    figure.tight_layout(
        rect=[0, 0, 1, 0.96]
    )

    figure.savefig(
        path,
        dpi=300,
        bbox_inches="tight",
    )

    plt.close(figure)


def save_model_results(
    prefix,
    dataset,
    method,
    records,
    result,
    coherence,
    selection_rows,
    elapsed,
):
    n_topics = len(result.topics)

    model_prefix = output_path(
        prefix,
        f"_{method}",
    )

    topics_path = output_path(
        model_prefix,
        "_topics.json",
    )

    words_path = output_path(
        model_prefix,
        "_topic_words.csv",
    )

    documents_path = output_path(
        model_prefix,
        "_document_topics.csv",
    )

    plot_path = output_path(
        model_prefix,
        "_topics.png",
    )

    matrices_path = output_path(
        model_prefix,
        "_matrices.npz",
    )

    metadata_path = output_path(
        model_prefix,
        "_metrics.json",
    )

    save_json(
        topics_path,
        result.topics,
    )

    word_rows = []

    for topic in result.topics:
        for rank, item in enumerate(
            topic["words"],
            start=1,
        ):
            word_rows.append({
                "topic_id": topic["topic_id"],
                "rank": rank,
                "word": item["word"],
                "weight": item["weight"],
            })

    save_csv(
        words_path,
        word_rows,
    )

    document_rows = []

    for record, weights in zip(
        records,
        result.document_topic,
        strict=True,
    ):
        total = float(weights.sum())

        dominant = (
            int(np.argmax(weights))
            if total > 0
            else -1
        )

        row = {
            "id": record["id"],
            "dataset": record["dataset"],
            "source": record["source"],
            "category": record.get("category"),
            "dominant_topic": dominant,
            "dominant_weight": (
                float(weights.max())
                if total > 0
                else 0.0
            ),
        }

        for index, weight in enumerate(weights):
            row[f"topic_{index}"] = float(weight)

        document_rows.append(row)

    save_csv(
        documents_path,
        document_rows,
    )

    np.savez_compressed(
        matrices_path,
        document_topic=result.document_topic,
        topic_word=result.topic_word,
        feature_names=np.asarray(
            result.feature_names,
            dtype=str,
        ),
    )

    plot_top_words(
        result.topics,
        coherence["per_topic"],
        plot_path,
        f"{dataset.upper()} | "
        f"{method} | k={n_topics}",
    )

    paths = [
        topics_path,
        words_path,
        documents_path,
        matrices_path,
        plot_path,
    ]

    if selection_rows:

        selection_path = output_path(
            model_prefix,
            "_selection.json",
        )

        save_json(
            selection_path,
            selection_rows,
        )

        paths.append(selection_path)

    metadata = {
        "dataset": dataset,
        "method": method,
        "n_topics": n_topics,
        "n_documents": len(records),
        "weight_type": (
            "lda_topic_probabilities"
            if method == "lda"
            else "normalized_nmf_weights"
        ),
        "random_state": RANDOM_STATE,
        "metrics": result.metrics,
        "coherence": coherence,
        "elapsed_seconds": round(elapsed, 6),
        "input_sha256": sha256_file(
            BASE_DIR / "data" / "processed"
            / f"{dataset}.json"
        ),
        "files": {
            path.name: {
                "bytes": path.stat().st_size,
                "sha256": sha256_file(path),
            }
            for path in paths
        },
    }

    save_json(
        metadata_path,
        metadata,
    )

    for path in [*paths, metadata_path]:
        print("Saved:", path)

    return {
        "dataset": dataset,
        "method": method,
        "n_topics": n_topics,
        "n_documents": len(records),
        "coherence": coherence["coherence"],
        "min_coherence": coherence["min_coherence"],
        "max_coherence": coherence["max_coherence"],
        "perplexity": result.metrics.get(
            "perplexity"
        ),
        "relative_frobenius_error": (
            result.metrics.get(
                "relative_frobenius_error"
            )
        ),
        "converged": result.metrics.get(
            "converged"
        ),
        "elapsed_seconds": round(elapsed, 6),
    }


def save_comparison(prefix, rows):
    json_path = output_path(
        prefix,
        "_comparison.json",
    )

    csv_path = output_path(
        prefix,
        "_comparison.csv",
    )

    png_path = output_path(
        prefix,
        "_comparison.png",
    )

    save_json(json_path, rows)
    save_csv(csv_path, rows)

    labels = [
        f"{row['method']}\nk={row['n_topics']}"
        for row in rows
    ]

    scores = [
        row["coherence"]
        for row in rows
    ]

    figure, axis = plt.subplots(
        figsize=(9, 6)
    )

    bars = axis.bar(
        labels,
        scores,
        color="#2878B5",
    )

    axis.bar_label(
        bars,
        fmt="%.4f",
        padding=4,
    )

    axis.set_ylim(
        min(0, min(scores) - 0.05),
        max(1.05, max(scores) + 0.1),
    )

    axis.set_ylabel("Coherence c_v")

    axis.set_title(
        "Topic modeling comparison"
    )

    axis.grid(
        axis="y",
        alpha=0.2,
    )

    figure.tight_layout()

    figure.savefig(
        png_path,
        dpi=300,
        bbox_inches="tight",
    )

    plt.close(figure)

    for path in [
        json_path,
        csv_path,
        png_path,
    ]:
        print("Saved:", path)


def main():
    parser = build_parser()
    args = parser.parse_args()

    if args.top_words < 2:
        parser.error(
            "--top-words must be at least 2"
        )

    if args.min_topics < 2:
        parser.error(
            "--min-topics must be at least 2"
        )

    if args.max_topics < args.min_topics:
        parser.error("Invalid topic range")

    methods = resolve_methods(
        args.method,
        args.nmf_variant,
    )

    if args.compare and len(methods) < 2:
        parser.error(
            "--compare requires at least two models"
        )

    prefix = (
        args.output
        if args.output is not None
        else BASE_DIR / "results" / "topics"
        / "cli" / args.dataset
    ).resolve()

    records = load_records(args.dataset)

    vectors, texts, dictionary = (
        prepare_dataset(args.dataset)
    )

    max_allowed_topics = min(
        vectors.count_matrix.shape
    )

    requested_max = (
        args.max_topics
        if args.topics == "auto"
        else args.topics
    )

    if requested_max > max_allowed_topics:
        parser.error(
            f"Maximum allowed topics: "
            f"{max_allowed_topics}"
        )

    if args.top_words > len(
        vectors.feature_names
    ):
        parser.error(
            "--top-words exceeds vocabulary size"
        )

    prefix.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    print("=" * 75)
    print("WEB DATA TOPIC MODELING")
    print("=" * 75)

    print("Dataset:", args.dataset)
    print("Documents:", len(records))
    print("Methods:", methods)
    print("Topics:", args.topics)
    print("Matrix shape:", vectors.count_matrix.shape)
    print("Output prefix:", prefix)

    comparison = []

    for method in methods:

        print("-" * 75)
        print("Method:", method)

        started = time.monotonic()

        n_topics, selection_rows = (
            choose_topic_count(
                args,
                method,
                vectors,
                texts,
                dictionary,
            )
        )

        result = train_model(
            method,
            vectors,
            n_topics,
            args.top_words,
        )

        coherence = calculate_coherence(
            result.topics,
            texts,
            dictionary,
        )

        if selection_rows:

            best = select_best_configuration(
                selection_rows
            )

            if not math.isclose(
                coherence["coherence"],
                best["coherence"],
                rel_tol=1e-6,
                abs_tol=1e-8,
            ):
                raise RuntimeError(
                    "Selected model was not reproduced"
                )

        elapsed = time.monotonic() - started

        row = save_model_results(
            prefix,
            args.dataset,
            method,
            records,
            result,
            coherence,
            selection_rows,
            elapsed,
        )

        comparison.append(row)

        print("Topics:", n_topics)

        print(
            "Coherence:",
            round(coherence["coherence"], 6),
        )

        print(
            "Elapsed seconds:",
            round(elapsed, 3),
        )

    if args.compare:
        save_comparison(
            prefix,
            comparison,
        )

    print("=" * 75)
    print("FINAL SUMMARY")
    print("=" * 75)

    for row in comparison:
        print(
            f"{row['method']:15s} "
            f"k={row['n_topics']:02d} "
            f"c_v={row['coherence']:.6f}"
        )

    print("Models:", len(comparison))

    print(
        "ALL TOPIC MODELING OPERATIONS COMPLETED"
    )

    print("=" * 75)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())