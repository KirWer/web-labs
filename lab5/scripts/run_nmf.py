import argparse
import csv
import json
import time

from dataclasses import asdict
from pathlib import Path

import numpy as np

from topic_models.config import (
    DEFAULT_TOPICS,
    DEFAULT_TOP_WORDS,
    NMF_MAX_ITER,
    RANDOM_STATE,
    get_vectorizer_config,
)

from topic_models.datasets import (
    load_records,
    get_documents,
)

from topic_models.vectorization import (
    build_vectorizers,
    matrix_statistics,
    validate_vectorization,
)

from topic_models.nmf_model import (
    fit_nmf,
    validate_nmf_result,
)

from scripts.run_lda import (
    save_json,
    sha256_file,
)


BASE_DIR = Path(__file__).resolve().parents[1]

OUTPUT_DIR = (
    BASE_DIR / "results" / "topics" / "nmf"
)


def save_results(
    dataset,
    variant,
    records,
    vectors,
    result,
    config,
    elapsed,
):
    output = OUTPUT_DIR / variant / dataset

    output.mkdir(
        parents=True,
        exist_ok=True,
    )

    topic_path = output / "topics.json"
    metrics_path = output / "metrics.json"
    words_path = output / "topic_words.csv"

    documents_path = (
        output / "document_topics.csv"
    )

    vocabulary_path = (
        output / "vocabulary.json"
    )

    matrices_path = output / "matrices.npz"

    save_json(
        topic_path,
        result.topics,
    )

    save_json(
        vocabulary_path,
        result.feature_names.tolist(),
    )

    with words_path.open(
        "w",
        encoding="utf-8",
        newline="",
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=[
                "topic_id",
                "rank",
                "word",
                "weight",
            ],
        )

        writer.writeheader()

        for topic in result.topics:
            for rank, word in enumerate(
                topic["words"],
                start=1,
            ):
                writer.writerow({
                    "topic_id": topic["topic_id"],
                    "rank": rank,
                    "word": word["word"],
                    "weight": word["weight"],
                })

    n_topics = result.metrics["n_topics"]

    topic_columns = [
        f"topic_{index}"
        for index in range(n_topics)
    ]

    fields = [
        "id",
        "dataset",
        "source",
        "category",
        "dominant_topic",
        "dominant_probability",
        *topic_columns,
    ]

    with documents_path.open(
        "w",
        encoding="utf-8",
        newline="",
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fields,
        )

        writer.writeheader()

        for record, weights in zip(
            records,
            result.document_topic,
        ):
            dominant = (
                int(np.argmax(weights))
                if weights.sum() > 0
                else -1
            )

            row = {
                "id": record["id"],
                "dataset": record["dataset"],
                "source": record["source"],
                "category": record.get("category"),
                "dominant_topic": dominant,
                "dominant_probability": float(
                    weights.max()
                ),
            }

            for index, weight in enumerate(
                weights
            ):
                row[f"topic_{index}"] = float(
                    weight
                )

            writer.writerow(row)

    np.savez_compressed(
        matrices_path,
        document_topic=result.document_topic,
        topic_word=result.topic_word,
        raw_w=result.raw_w,
        raw_h=result.raw_h,
        feature_names=np.asarray(
            result.feature_names,
            dtype=str,
        ),
    )

    input_path = (
        BASE_DIR / "data" / "processed"
        / f"{dataset}.json"
    )

    metadata = {
        "dataset": dataset,
        "method": "nmf",
        "variant": variant,
        "weight_type": "normalized_nmf_weights",
        "input_sha256": sha256_file(
            input_path
        ),
        "vectorizer_config": asdict(config),
        "matrix_statistics": matrix_statistics(
            vectors.tfidf_matrix
        ),
        "metrics": result.metrics,
        "elapsed_seconds": round(elapsed, 6),
        "files": {},
    }

    for path in [
        topic_path,
        words_path,
        documents_path,
        vocabulary_path,
        matrices_path,
    ]:
        metadata["files"][path.name] = {
            "bytes": path.stat().st_size,
            "sha256": sha256_file(path),
        }

    save_json(
        metrics_path,
        metadata,
    )

    return output


def run_dataset(
    dataset,
    variants,
    n_topics,
    n_top_words,
    max_iter,
):
    records = load_records(dataset)

    documents = get_documents(records)

    config = get_vectorizer_config(dataset)

    vectors = build_vectorizers(
        documents,
        max_features=config.max_features,
        min_df=config.min_df,
        max_df=config.max_df,
    )

    validate_vectorization(vectors)

    for variant in variants:

        started = time.monotonic()

        result = fit_nmf(
            vectors.tfidf_matrix,
            vectors.feature_names,
            variant=variant,
            n_topics=n_topics,
            n_top_words=n_top_words,
            max_iter=max_iter,
            random_state=RANDOM_STATE,
        )

        elapsed = time.monotonic() - started

        checks = validate_nmf_result(result)

        print("\n" + "=" * 65)
        print(
            "NMF DATASET:",
            dataset.upper(),
        )
        print(
            "VARIANT:",
            variant.upper(),
        )
        print("=" * 65)

        print("Documents:", len(records))

        print(
            "TF-IDF matrix:",
            vectors.tfidf_matrix.shape,
        )

        print(
            "Document-topic:",
            result.document_topic.shape,
        )

        print(
            "Topic-word:",
            result.topic_word.shape,
        )

        print(
            "Elapsed seconds:",
            round(elapsed, 3),
        )

        print("\nDiscovered topics:")

        counts = result.metrics[
            "dominant_topic_counts"
        ]

        mean_weights = result.metrics[
            "mean_topic_probabilities"
        ]

        for topic in result.topics:
            index = topic["topic_id"]

            words = ", ".join(
                word["word"]
                for word in topic["words"]
            )

            print("-" * 65)

            print(
                f"Topic {index + 1}: {words}"
            )

            print(
                "Dominant documents:",
                counts[index],
            )

            print(
                "Mean normalized weight:",
                round(mean_weights[index], 6),
            )

        print("\nMetrics:")

        print(json.dumps(
            result.metrics,
            ensure_ascii=False,
            indent=2,
        ))

        print("\nValidation:")

        for name, status in checks.items():
            print(f"[OK] {name}: {status}")

        output = save_results(
            dataset,
            variant,
            records,
            vectors,
            result,
            config,
            elapsed,
        )

        print(
            "\nSaved to:",
            output.relative_to(BASE_DIR),
        )


def main():
    parser = argparse.ArgumentParser(
        description="Train NMF topic models"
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
        "--variant",
        choices=[
            "frobenius",
            "kl",
            "both",
        ],
        default="both",
    )

    parser.add_argument(
        "--topics",
        type=int,
        default=DEFAULT_TOPICS,
    )

    parser.add_argument(
        "--top-words",
        type=int,
        default=DEFAULT_TOP_WORDS,
    )

    parser.add_argument(
        "--max-iter",
        type=int,
        default=NMF_MAX_ITER,
    )

    args = parser.parse_args()

    if args.topics < 2:
        parser.error(
            "--topics must be at least 2"
        )

    if args.top_words < 1:
        parser.error(
            "--top-words must be positive"
        )

    if args.max_iter < 1:
        parser.error(
            "--max-iter must be positive"
        )

    datasets = (
        ["news", "products", "mixed"]
        if args.dataset == "all"
        else [args.dataset]
    )

    variants = (
        ["frobenius", "kl"]
        if args.variant == "both"
        else [args.variant]
    )

    for dataset in datasets:
        run_dataset(
            dataset,
            variants,
            args.topics,
            args.top_words,
            args.max_iter,
        )

    print("\n" + "=" * 65)
    print("ALL NMF EXPERIMENTS COMPLETED")
    print("=" * 65)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())