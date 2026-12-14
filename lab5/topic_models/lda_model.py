from dataclasses import dataclass

import numpy as np

from scipy.sparse import issparse

from sklearn.decomposition import (
    LatentDirichletAllocation,
)

from topic_models.config import (
    RANDOM_STATE,
    DEFAULT_TOPICS,
    DEFAULT_TOP_WORDS,
    LDA_MAX_ITER,
)


@dataclass
class LDAResult:
    model: LatentDirichletAllocation
    document_topic: np.ndarray
    topic_word: np.ndarray
    feature_names: np.ndarray
    topics: list
    metrics: dict


def validate_lda_input(
    matrix,
    feature_names,
    n_topics,
):
    if not issparse(matrix):
        raise TypeError(
            "LDA expects a sparse count matrix"
        )

    if matrix.shape[0] == 0:
        raise ValueError("No documents")

    if matrix.shape[1] == 0:
        raise ValueError("No features")

    if matrix.shape[1] != len(feature_names):
        raise ValueError(
            "Vocabulary size mismatch"
        )

    if len(set(feature_names)) != len(feature_names):
        raise ValueError(
            "Duplicate vocabulary terms"
        )

    if n_topics < 2:
        raise ValueError(
            "At least two topics are required"
        )

    if n_topics > min(matrix.shape):
        raise ValueError(
            "Too many topics for matrix dimensions"
        )

    if not np.all(np.isfinite(matrix.data)):
        raise ValueError(
            "Matrix contains nonfinite values"
        )

    if np.any(matrix.data < 0):
        raise ValueError(
            "Negative values in count matrix"
        )

    if not np.all(
        matrix.data == np.floor(matrix.data)
    ):
        raise ValueError(
            "LDA requires integer term counts"
        )

    row_sums = np.asarray(
        matrix.sum(axis=1)
    ).ravel()

    if np.any(row_sums <= 0):
        raise ValueError(
            "LDA input contains empty documents"
        )


def extract_top_words(
    topic_word,
    feature_names,
    n_top_words=DEFAULT_TOP_WORDS,
):
    if n_top_words < 1:
        raise ValueError(
            "n_top_words must be positive"
        )

    topics = []

    for topic_id, weights in enumerate(topic_word):
        indices = np.argsort(
            -weights,
            kind="stable",
        )[:n_top_words]

        topics.append({
            "topic_id": topic_id,
            "words": [
                {
                    "word": str(feature_names[index]),
                    "weight": float(weights[index]),
                }
                for index in indices
            ],
        })

    return topics


def fit_lda(
    matrix,
    feature_names,
    n_topics=DEFAULT_TOPICS,
    n_top_words=DEFAULT_TOP_WORDS,
    max_iter=LDA_MAX_ITER,
    random_state=RANDOM_STATE,
):
    feature_names = np.asarray(
        feature_names,
        dtype=str,
    )

    validate_lda_input(
        matrix,
        feature_names,
        n_topics,
    )

    model = LatentDirichletAllocation(
        n_components=n_topics,
        max_iter=max_iter,
        learning_method="batch",
        random_state=random_state,
        n_jobs=1,
        evaluate_every=-1,
    )

    document_topic = model.fit_transform(
        matrix
    )

    components = model.components_

    topic_word = (
        components
        / components.sum(
            axis=1,
            keepdims=True,
        )
    )

    topics = extract_top_words(
        topic_word,
        feature_names,
        n_top_words,
    )

    dominant_topics = np.argmax(
        document_topic,
        axis=1,
    )

    topic_counts = np.bincount(
        dominant_topics,
        minlength=n_topics,
    )

    metrics = {
        "n_documents": int(matrix.shape[0]),
        "n_features": int(matrix.shape[1]),
        "n_topics": int(n_topics),
        "n_iterations": int(model.n_iter_),
        "max_iter": int(max_iter),
        "random_state": int(random_state),
        "learning_method": "batch",
        "log_likelihood": float(
            model.score(matrix)
        ),
        "perplexity": float(
            model.perplexity(matrix)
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
    }

    result = LDAResult(
        model=model,
        document_topic=document_topic,
        topic_word=topic_word,
        feature_names=feature_names,
        topics=topics,
        metrics=metrics,
    )

    validate_lda_result(result)

    return result


def validate_lda_result(result):
    theta = result.document_topic
    phi = result.topic_word

    n_documents = result.metrics["n_documents"]
    n_topics = result.metrics["n_topics"]
    n_features = result.metrics["n_features"]

    assert theta.shape == (
        n_documents,
        n_topics,
    )

    assert phi.shape == (
        n_topics,
        n_features,
    )

    assert np.all(np.isfinite(theta))
    assert np.all(np.isfinite(phi))

    assert np.all(theta >= 0)
    assert np.all(phi >= 0)

    assert np.allclose(
        theta.sum(axis=1),
        1.0,
    )

    assert np.allclose(
        phi.sum(axis=1),
        1.0,
    )

    assert len(result.topics) == n_topics

    vocabulary = set(result.feature_names)

    for topic in result.topics:
        words = topic["words"]

        assert words

        assert all(
            word["word"] in vocabulary
            for word in words
        )

        assert len({
            word["word"]
            for word in words
        }) == len(words)

        weights = [
            word["weight"]
            for word in words
        ]

        assert all(
            first >= second
            for first, second in zip(
                weights,
                weights[1:],
            )
        )

    assert sum(
        result.metrics["dominant_topic_counts"]
    ) == n_documents

    assert np.isclose(
        sum(
            result.metrics[
                "mean_topic_probabilities"
            ]
        ),
        1.0,
    )

    assert np.isfinite(
        result.metrics["log_likelihood"]
    )

    assert np.isfinite(
        result.metrics["perplexity"]
    )

    assert result.metrics["perplexity"] > 0

    return {
        "document_topic_shape": "OK",
        "topic_word_shape": "OK",
        "finite_values": "OK",
        "nonnegative_probabilities": "OK",
        "document_topic_normalization": "OK",
        "topic_word_normalization": "OK",
        "top_words": "OK",
        "dominant_topic_counts": "OK",
        "metrics": "OK",
    }