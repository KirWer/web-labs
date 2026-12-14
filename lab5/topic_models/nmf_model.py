import warnings

from dataclasses import dataclass

import numpy as np

from scipy.sparse import issparse

from sklearn.decomposition import NMF
from sklearn.exceptions import ConvergenceWarning

from topic_models.config import (
    RANDOM_STATE,
    DEFAULT_TOPICS,
    DEFAULT_TOP_WORDS,
    NMF_MAX_ITER,
)

from topic_models.lda_model import (
    extract_top_words,
)


NMF_VARIANTS = {
    "frobenius": {
        "solver": "cd",
        "beta_loss": "frobenius",
    },
    "kl": {
        "solver": "mu",
        "beta_loss": "kullback-leibler",
    },
}


@dataclass
class NMFResult:
    model: NMF
    document_topic: np.ndarray
    topic_word: np.ndarray
    feature_names: np.ndarray
    topics: list
    metrics: dict
    raw_w: np.ndarray
    raw_h: np.ndarray


def validate_nmf_input(
    matrix,
    feature_names,
    n_topics,
):
    if not issparse(matrix):
        raise TypeError(
            "NMF expects a sparse TF-IDF matrix"
        )

    if min(matrix.shape) < 1:
        raise ValueError("Empty input matrix")

    if matrix.shape[1] != len(feature_names):
        raise ValueError(
            "Vocabulary size mismatch"
        )

    if len(set(feature_names)) != len(feature_names):
        raise ValueError(
            "Duplicate vocabulary terms"
        )

    if not 2 <= n_topics <= min(matrix.shape):
        raise ValueError(
            "Invalid number of topics"
        )

    if not np.all(np.isfinite(matrix.data)):
        raise ValueError(
            "Nonfinite input values"
        )

    if np.any(matrix.data < 0):
        raise ValueError(
            "NMF requires nonnegative values"
        )

    row_sums = np.asarray(
        matrix.sum(axis=1)
    ).ravel()

    if np.any(row_sums <= 0):
        raise ValueError(
            "NMF input contains empty documents"
        )


def normalize_rows(matrix):
    matrix = np.asarray(
        matrix,
        dtype=np.float64,
    )

    row_sums = matrix.sum(
        axis=1,
        keepdims=True,
    )

    return np.divide(
        matrix,
        row_sums,
        out=np.zeros_like(matrix),
        where=row_sums > 0,
    )


def fit_nmf(
    matrix,
    feature_names,
    variant="frobenius",
    n_topics=DEFAULT_TOPICS,
    n_top_words=DEFAULT_TOP_WORDS,
    max_iter=NMF_MAX_ITER,
    random_state=RANDOM_STATE,
):
    if variant not in NMF_VARIANTS:
        raise ValueError(
            f"Unknown NMF variant: {variant}"
        )

    if max_iter < 1:
        raise ValueError(
            "max_iter must be positive"
        )

    feature_names = np.asarray(
        feature_names,
        dtype=str,
    )

    validate_nmf_input(
        matrix,
        feature_names,
        n_topics,
    )

    parameters = NMF_VARIANTS[variant]

    model = NMF(
        n_components=n_topics,
        init="nndsvda",
        max_iter=max_iter,
        random_state=random_state,
        solver=parameters["solver"],
        beta_loss=parameters["beta_loss"],
        tol=1e-4,
        alpha_W=0.0,
        alpha_H=0.0,
        l1_ratio=0.0,
    )

    with warnings.catch_warnings(
        record=True
    ) as captured:

        warnings.simplefilter(
            "always",
            ConvergenceWarning,
        )

        raw_w = model.fit_transform(matrix)

    convergence_warnings = [
        str(item.message)
        for item in captured
        if issubclass(
            item.category,
            ConvergenceWarning,
        )
    ]

    for item in captured:
        if not issubclass(
            item.category,
            ConvergenceWarning,
        ):
            warnings.warn(
                item.message,
                item.category,
            )

    raw_h = model.components_.copy()

    # Remove the arbitrary scaling between W and H.
    topic_scales = raw_h.sum(axis=1)

    scaled_w = (
        raw_w * topic_scales[np.newaxis, :]
    )

    document_topic = normalize_rows(
        scaled_w
    )

    topic_word = normalize_rows(raw_h)

    topics = extract_top_words(
        topic_word,
        feature_names,
        n_top_words,
    )

    assigned_mask = (
        document_topic.sum(axis=1) > 0
    )

    dominant_topics = np.full(
        matrix.shape[0],
        -1,
        dtype=int,
    )

    dominant_topics[assigned_mask] = (
        np.argmax(
            document_topic[assigned_mask],
            axis=1,
        )
    )

    topic_counts = np.bincount(
        dominant_topics[assigned_mask],
        minlength=n_topics,
    )

    reconstruction = raw_w @ raw_h

    dense_input = matrix.toarray()

    residual = (
        dense_input - reconstruction
    )

    frobenius_error = float(
        np.linalg.norm(residual)
    )

    input_norm = float(
        np.linalg.norm(dense_input)
    )

    metrics = {
        "variant": variant,
        "n_documents": int(matrix.shape[0]),
        "n_features": int(matrix.shape[1]),
        "n_topics": int(n_topics),
        "n_iterations": int(model.n_iter_),
        "max_iter": int(max_iter),
        "random_state": int(random_state),
        "init": "nndsvda",
        "solver": parameters["solver"],
        "beta_loss": parameters["beta_loss"],
        "converged": (
            not convergence_warnings
            and model.n_iter_ < max_iter
        ),
        "convergence_warnings": (
            convergence_warnings
        ),
        "reconstruction_error": float(
            model.reconstruction_err_
        ),
        "frobenius_error": frobenius_error,
        "relative_frobenius_error": (
            frobenius_error / input_norm
        ),
        "mean_dominant_probability": float(
            document_topic.max(axis=1).mean()
        ),
        "dominant_topic_counts": (
            topic_counts.tolist()
        ),
        "mean_topic_probabilities": (
            document_topic.mean(axis=0).tolist()
        ),
        "unused_dominant_topics": int(
            np.sum(topic_counts == 0)
        ),
        "unassigned_documents": int(
            np.sum(~assigned_mask)
        ),
        "empty_topics": int(
            np.sum(topic_scales <= 0)
        ),
    }

    result = NMFResult(
        model=model,
        document_topic=document_topic,
        topic_word=topic_word,
        feature_names=feature_names,
        topics=topics,
        metrics=metrics,
        raw_w=raw_w,
        raw_h=raw_h,
    )

    validate_nmf_result(result)

    return result


def validate_nmf_result(result):
    metrics = result.metrics

    n_documents = metrics["n_documents"]
    n_features = metrics["n_features"]
    n_topics = metrics["n_topics"]

    theta = result.document_topic
    phi = result.topic_word

    assert theta.shape == (
        n_documents,
        n_topics,
    )

    assert phi.shape == (
        n_topics,
        n_features,
    )

    assert result.raw_w.shape == theta.shape
    assert result.raw_h.shape == phi.shape

    for matrix in [
        theta,
        phi,
        result.raw_w,
        result.raw_h,
    ]:
        assert np.all(np.isfinite(matrix))
        assert np.all(matrix >= 0)

    theta_sums = theta.sum(axis=1)
    phi_sums = phi.sum(axis=1)

    assert np.all(
        np.isclose(theta_sums, 1.0)
        | np.isclose(theta_sums, 0.0)
    )

    assert np.all(
        np.isclose(phi_sums, 1.0)
        | np.isclose(phi_sums, 0.0)
    )

    assert metrics["unassigned_documents"] == int(
        np.sum(theta_sums == 0)
    )

    assert metrics["empty_topics"] == int(
        np.sum(phi_sums == 0)
    )

    assert len(result.topics) == n_topics

    assert result.feature_names.dtype.kind == "U"

    vocabulary = set(result.feature_names)

    for topic in result.topics:
        words = topic["words"]

        assert words

        assert all(
            item["word"] in vocabulary
            for item in words
        )

        assert len({
            item["word"]
            for item in words
        }) == len(words)

        weights = [
            item["weight"]
            for item in words
        ]

        assert all(
            first >= second
            for first, second in zip(
                weights,
                weights[1:],
            )
        )

    assert (
        sum(metrics["dominant_topic_counts"])
        + metrics["unassigned_documents"]
        == n_documents
    )

    for name in [
        "reconstruction_error",
        "frobenius_error",
        "relative_frobenius_error",
    ]:
        assert np.isfinite(metrics[name])
        assert metrics[name] >= 0

    return {
        "matrix_shapes": "OK",
        "finite_values": "OK",
        "nonnegative_values": "OK",
        "document_topic_normalization": "OK",
        "topic_word_normalization": "OK",
        "top_words": "OK",
        "dominant_topic_counts": "OK",
        "unicode_vocabulary": "OK",
        "metrics": "OK",
    }