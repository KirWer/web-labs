import numpy as np

from gensim.corpora import Dictionary
from gensim.models import CoherenceModel


def build_coherence_context(
    tokenized_documents,
    feature_names=None,
):
    texts = [
        list(document)
        for document in tokenized_documents
    ]

    if not texts:
        raise ValueError("Empty document collection")

    if not any(texts):
        raise ValueError("Empty token collection")

    if feature_names is not None:
        vocabulary = set(feature_names)

        texts = [
            [
                token
                for token in document
                if token in vocabulary
            ]
            for document in texts
        ]

    texts = [
        document
        for document in texts
        if document
    ]

    dictionary = Dictionary(texts)

    if len(dictionary) == 0:
        raise ValueError("Empty coherence dictionary")

    return texts, dictionary


def extract_topic_terms(topics):
    result = []

    for topic in topics:
        words = [
            item["word"]
            for item in topic["words"]
        ]

        if len(words) < 2:
            raise ValueError(
                "Each topic must contain at least two words"
            )

        if len(set(words)) != len(words):
            raise ValueError(
                "Duplicate words in topic"
            )

        result.append(words)

    if not result:
        raise ValueError("No topics supplied")

    return result


def calculate_coherence(
    topics,
    texts,
    dictionary,
    window_size=110,
    processes=1,
):
    topic_terms = extract_topic_terms(topics)

    missing_words = sorted({
        word
        for topic in topic_terms
        for word in topic
        if word not in dictionary.token2id
    })

    if missing_words:
        raise ValueError(
            f"Words missing from dictionary: {missing_words}"
        )

    model = CoherenceModel(
        topics=topic_terms,
        texts=texts,
        dictionary=dictionary,
        coherence="c_v",
        window_size=window_size,
        processes=processes,
        topn=max(map(len, topic_terms)),
    )

    per_topic = np.asarray(
        model.get_coherence_per_topic(),
        dtype=np.float64,
    )

    if not np.all(np.isfinite(per_topic)):
        raise ValueError(
            "Nonfinite coherence values"
        )

    score = float(per_topic.mean())

    return {
        "metric": "c_v",
        "coherence": score,
        "per_topic": per_topic.tolist(),
        "min_coherence": float(per_topic.min()),
        "max_coherence": float(per_topic.max()),
        "std_coherence": float(per_topic.std()),
        "n_topics": len(topic_terms),
        "n_documents": len(texts),
        "dictionary_size": len(dictionary),
        "window_size": window_size,
    }