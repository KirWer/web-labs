import time

from topic_models.config import (
    RANDOM_STATE,
    DEFAULT_TOP_WORDS,
    NMF_MAX_ITER,
    get_vectorizer_config,
)

from topic_models.datasets import (
    load_records,
    get_documents,
)

from topic_models.vectorization import (
    build_vectorizers,
    validate_vectorization,
)

from topic_models.lda_model import fit_lda
from topic_models.nmf_model import fit_nmf

from topic_models.coherence import (
    build_coherence_context,
    calculate_coherence,
)


METHODS = (
    "lda",
    "nmf_frobenius",
    "nmf_kl",
)


def prepare_dataset(dataset):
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

    texts, dictionary = build_coherence_context(
        [
            record["tokens"]
            for record in records
        ],
        feature_names=vectors.feature_names,
    )

    return vectors, texts, dictionary


def evaluate_configuration(
    dataset,
    method,
    n_topics,
    vectors,
    texts,
    dictionary,
    n_top_words=DEFAULT_TOP_WORDS,
):
    if method not in METHODS:
        raise ValueError(
            f"Unknown method: {method}"
        )

    started = time.monotonic()

    if method == "lda":

        result = fit_lda(
            vectors.count_matrix,
            vectors.feature_names,
            n_topics=n_topics,
            n_top_words=n_top_words,
            random_state=RANDOM_STATE,
        )

    else:

        variant = (
            "frobenius"
            if method == "nmf_frobenius"
            else "kl"
        )

        result = fit_nmf(
            vectors.tfidf_matrix,
            vectors.feature_names,
            variant=variant,
            n_topics=n_topics,
            n_top_words=n_top_words,
            max_iter=NMF_MAX_ITER,
            random_state=RANDOM_STATE,
        )

    training_seconds = (
        time.monotonic() - started
    )

    started = time.monotonic()

    coherence = calculate_coherence(
        result.topics,
        texts,
        dictionary,
    )

    coherence_seconds = (
        time.monotonic() - started
    )

    metrics = result.metrics

    return {
        "dataset": dataset,
        "method": method,
        "n_topics": n_topics,
        "n_documents": int(
            vectors.count_matrix.shape[0]
        ),
        "n_features": int(
            vectors.count_matrix.shape[1]
        ),
        "n_top_words": n_top_words,
        "random_state": RANDOM_STATE,
        "coherence": coherence["coherence"],
        "per_topic_coherence": (
            coherence["per_topic"]
        ),
        "min_coherence": (
            coherence["min_coherence"]
        ),
        "max_coherence": (
            coherence["max_coherence"]
        ),
        "std_coherence": (
            coherence["std_coherence"]
        ),
        "window_size": coherence["window_size"],
        "dictionary_size": (
            coherence["dictionary_size"]
        ),
        "training_seconds": round(
            training_seconds, 6
        ),
        "coherence_seconds": round(
            coherence_seconds, 6
        ),
        "perplexity": metrics.get(
            "perplexity"
        ),
        "log_likelihood": metrics.get(
            "log_likelihood"
        ),
        "reconstruction_error": metrics.get(
            "reconstruction_error"
        ),
        "relative_frobenius_error": metrics.get(
            "relative_frobenius_error"
        ),
        "converged": metrics.get(
            "converged"
        ),
        "n_iterations": metrics.get(
            "n_iterations"
        ),
        "unused_dominant_topics": metrics.get(
            "unused_dominant_topics"
        ),
        "unassigned_documents": metrics.get(
            "unassigned_documents", 0
        ),
        "empty_topics": metrics.get(
            "empty_topics", 0
        ),
        "topics": result.topics,
    }


def select_best_configuration(rows):
    if not rows:
        raise ValueError(
            "No configurations supplied"
        )

    groups = {
        (row["dataset"], row["method"])
        for row in rows
    }

    if len(groups) != 1:
        raise ValueError(
            "Configurations must belong "
            "to one dataset and method"
        )

    eligible = [
        row
        for row in rows
        if row["converged"] is not False
        and row["empty_topics"] == 0
        and row["unassigned_documents"] == 0
    ]

    if not eligible:
        raise ValueError(
            "No eligible configurations"
        )

    return max(
        eligible,
        key=lambda row: (
            row["coherence"],
            -row["n_topics"],
        ),
    )