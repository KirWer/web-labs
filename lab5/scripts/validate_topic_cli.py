import csv
import json
import math
import hashlib

from pathlib import Path

import numpy as np

from PIL import Image


BASE_DIR = Path(__file__).resolve().parents[1]

CLI_DIR = BASE_DIR / "results" / "smoke" / "cli"

TOPICS_DIR = BASE_DIR / "results" / "topics"


EXPECTED_MODELS = {
    "news_lda": (500, 3450, 10, 0.330034),
    "products_nmf_frobenius": (
        326, 1000, 10, 0.703752
    ),
    "products_nmf_kl": (
        326, 1000, 10, 0.562226
    ),
    "auto_lda": (326, 1000, 4, 0.569234),
    "auto_nmf_frobenius": (
        326, 1000, 3, 0.795607
    ),
    "auto_nmf_kl": (
        326, 1000, 4, 0.586400
    ),
}


def load_json(path):
    return json.loads(
        path.read_text(encoding="utf-8")
    )


def load_csv(path):
    with path.open(
        encoding="utf-8",
        newline="",
    ) as file:
        return list(csv.DictReader(file))


def sha256_file(path):
    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def validate_hashes(folder, metadata):
    for filename, info in metadata["files"].items():

        path = folder / filename

        assert path.is_file(), str(path)

        assert path.stat().st_size == info["bytes"]

        assert sha256_file(path) == info["sha256"]

    print("[OK] File hashes")


def validate_png(path):
    with Image.open(path) as image:

        assert image.format == "PNG"

        width, height = image.size

        assert width > 0
        assert height > 0

        dpi = image.info.get("dpi")

        assert dpi is not None

        assert all(
            abs(value - 300) < 1
            for value in dpi
        )

        image.verify()

    print(
        "[OK] PNG:",
        path.name,
        width,
        "x",
        height,
        "| 300 DPI",
    )


def validate_matrices(
    path,
    n_documents,
    n_features,
    n_topics,
):
    with np.load(
        path,
        allow_pickle=False,
    ) as matrices:

        document_topic = matrices[
            "document_topic"
        ]

        topic_word = matrices[
            "topic_word"
        ]

        feature_names = matrices[
            "feature_names"
        ]

        assert document_topic.shape == (
            n_documents,
            n_topics,
        )

        assert topic_word.shape == (
            n_topics,
            n_features,
        )

        assert feature_names.shape == (
            n_features,
        )

        assert feature_names.dtype.kind == "U"

        assert len(set(feature_names)) == n_features

        for matrix in [
            document_topic,
            topic_word,
        ]:
            assert np.all(
                np.isfinite(matrix)
            )

            assert np.all(matrix >= 0)

            assert np.allclose(
                matrix.sum(axis=1),
                1.0,
                atol=1e-8,
            )

        if "raw_w" in matrices.files:

            raw_w = matrices["raw_w"]
            raw_h = matrices["raw_h"]

            assert raw_w.shape == (
                n_documents,
                n_topics,
            )

            assert raw_h.shape == (
                n_topics,
                n_features,
            )

            assert np.all(np.isfinite(raw_w))
            assert np.all(np.isfinite(raw_h))

            assert np.all(raw_w >= 0)
            assert np.all(raw_h >= 0)

            h_sums = raw_h.sum(
                axis=1,
                keepdims=True,
            )

            assert np.all(h_sums > 0)

            expected_h = raw_h / h_sums

            scaled_w = (
                raw_w * h_sums.ravel()
            )

            w_sums = scaled_w.sum(
                axis=1,
                keepdims=True,
            )

            assert np.all(w_sums > 0)

            expected_w = scaled_w / w_sums

            assert np.allclose(
                expected_h,
                topic_word,
            )

            assert np.allclose(
                expected_w,
                document_topic,
            )

            print("[OK] Raw NMF factors")

    print("[OK] Matrix shapes and normalization")
    print("[OK] Safe NPZ and Unicode vocabulary")

    return document_topic, topic_word, feature_names


def validate_topics(
    topics,
    topic_word,
    feature_names,
):
    assert len(topics) == topic_word.shape[0]

    vocabulary = {
        word: index
        for index, word in enumerate(
            feature_names
        )
    }

    for index, topic in enumerate(topics):

        assert topic["topic_id"] == index

        words = topic["words"]

        assert len(words) == 10

        terms = [
            item["word"]
            for item in words
        ]

        assert len(set(terms)) == 10

        weights = [
            item["weight"]
            for item in words
        ]

        assert all(
            math.isfinite(value)
            and value >= 0
            for value in weights
        )

        assert all(
            first >= second
            for first, second in zip(
                weights,
                weights[1:],
            )
        )

        for item in words:

            column = vocabulary[item["word"]]

            assert math.isclose(
                item["weight"],
                float(topic_word[index, column]),
                rel_tol=1e-7,
                abs_tol=1e-10,
            )

    print("[OK] Topic words and matrix weights")


def validate_document_rows(
    rows,
    document_topic,
    records,
):
    assert len(rows) == len(records)

    assert len(rows) == document_topic.shape[0]

    n_topics = document_topic.shape[1]

    for index, (row, record) in enumerate(
        zip(rows, records)
    ):
        assert row["id"] == record["id"]

        weights = np.asarray([
            float(row[f"topic_{k}"])
            for k in range(n_topics)
        ])

        assert np.allclose(
            weights,
            document_topic[index],
        )

        assert int(
            row["dominant_topic"]
        ) == int(np.argmax(weights))

        weight_key = (
            "dominant_weight"
            if "dominant_weight" in row
            else "dominant_probability"
        )

        assert math.isclose(
            float(row[weight_key]),
            float(weights.max()),
            rel_tol=1e-9,
            abs_tol=1e-12,
        )

    print("[OK] Document CSV and matrix consistency")


def validate_cli_model(
    prefix,
    expected,
):
    n_documents, n_features, k, score = expected

    print("-" * 75)
    print("Model:", prefix)

    metadata = load_json(
        CLI_DIR / f"{prefix}_metrics.json"
    )

    assert metadata["n_topics"] == k
    assert metadata["n_documents"] == n_documents

    dataset = metadata["dataset"]

    input_path = (
        BASE_DIR / "data" / "processed"
        / f"{dataset}.json"
    )

    records = load_json(input_path)

    assert sha256_file(
        input_path
    ) == metadata["input_sha256"]

    coherence = metadata["coherence"]

    assert math.isclose(
        coherence["coherence"],
        score,
        abs_tol=1e-6,
    )

    assert len(coherence["per_topic"]) == k

    assert math.isclose(
        coherence["coherence"],
        sum(coherence["per_topic"]) / k,
        abs_tol=1e-10,
    )

    validate_hashes(
        CLI_DIR,
        metadata,
    )

    document_topic, topic_word, vocabulary = (
        validate_matrices(
            CLI_DIR / f"{prefix}_matrices.npz",
            n_documents,
            n_features,
            k,
        )
    )

    topics = load_json(
        CLI_DIR / f"{prefix}_topics.json"
    )

    validate_topics(
        topics,
        topic_word,
        vocabulary,
    )

    word_rows = load_csv(
        CLI_DIR / f"{prefix}_topic_words.csv"
    )

    assert len(word_rows) == k * 10

    rows = load_csv(
        CLI_DIR / f"{prefix}_document_topics.csv"
    )

    validate_document_rows(
        rows,
        document_topic,
        records,
    )

    validate_png(
        CLI_DIR / f"{prefix}_topics.png"
    )

    if prefix.startswith("auto_"):

        selection = load_json(
            CLI_DIR / f"{prefix}_selection.json"
        )

        assert len(selection) == 2

        assert {
            row["n_topics"]
            for row in selection
        } == {3, 4}

        eligible = [
            row
            for row in selection
            if row["converged"] is not False
            and row["empty_topics"] == 0
            and row["unassigned_documents"] == 0
        ]

        best = max(
            eligible,
            key=lambda row: (
                row["coherence"],
                -row["n_topics"],
            ),
        )

        assert best["n_topics"] == k

        assert math.isclose(
            best["coherence"],
            coherence["coherence"],
            abs_tol=1e-8,
        )

        print("[OK] Automatic topic selection")

    print("[OK] Coherence reproduced")


def validate_saved_nmf():
    datasets = {
        "news": (500, 3450),
        "products": (326, 1000),
        "mixed": (826, 4013),
    }

    checked = 0

    print("\n" + "=" * 75)
    print("SAVED NMF MATHEMATICAL VALIDATION")
    print("=" * 75)

    for variant in ["frobenius", "kl"]:
        for dataset, dimensions in datasets.items():

            n_documents, n_features = dimensions

            folder = (
                TOPICS_DIR / "nmf"
                / variant / dataset
            )

            print("-" * 75)
            print("Dataset:", dataset)
            print("Variant:", variant)

            metadata = load_json(
                folder / "metrics.json"
            )

            metrics = metadata["metrics"]

            assert metrics["init"] == "nndsvda"
            assert metrics["max_iter"] == 2000
            assert metrics["random_state"] == 42
            assert metrics["converged"] is True

            assert metrics["empty_topics"] == 0
            assert metrics["unassigned_documents"] == 0
            assert metrics["unused_dominant_topics"] == 0

            validate_hashes(folder, metadata)

            document_topic, topic_word, vocabulary = (
                validate_matrices(
                    folder / "matrices.npz",
                    n_documents,
                    n_features,
                    10,
                )
            )

            topics = load_json(
                folder / "topics.json"
            )

            validate_topics(
                topics,
                topic_word,
                vocabulary,
            )

            assert vocabulary.tolist() == load_json(
                folder / "vocabulary.json"
            )

            assert vocabulary.tolist() == load_json(
                TOPICS_DIR / "lda"
                / dataset / "vocabulary.json"
            )

            input_path = (
                BASE_DIR / "data" / "processed"
                / f"{dataset}.json"
            )

            assert sha256_file(
                input_path
            ) == metadata["input_sha256"]

            validate_document_rows(
                load_csv(
                    folder / "document_topics.csv"
                ),
                document_topic,
                load_json(input_path),
            )

            checked += 1

    assert checked == 6

    print("=" * 75)
    print("Validated NMF models:", checked)
    print("ALL SAVED NMF RESULTS CHECKS PASSED")
    print("=" * 75)


def main():
    print("=" * 75)
    print("TOPIC MODELING CLI VALIDATION")
    print("=" * 75)

    files = [
        path
        for path in CLI_DIR.iterdir()
        if path.is_file()
    ]

    assert len(files) == 42

    for prefix, expected in EXPECTED_MODELS.items():
        validate_cli_model(
            prefix,
            expected,
        )

    comparison = load_json(
        CLI_DIR / "auto_comparison.json"
    )

    comparison_csv = load_csv(
        CLI_DIR / "auto_comparison.csv"
    )

    assert len(comparison) == 3
    assert len(comparison_csv) == 3

    assert {
        row["method"]
        for row in comparison
    } == {
        "lda",
        "nmf_frobenius",
        "nmf_kl",
    }

    for row in comparison:

        expected = EXPECTED_MODELS[
            "auto_" + row["method"]
        ]

        assert row["n_topics"] == expected[2]

        assert math.isclose(
            row["coherence"],
            expected[3],
            abs_tol=1e-6,
        )

    validate_png(
        CLI_DIR / "auto_comparison.png"
    )

    assert len(
        list(CLI_DIR.glob("*.png"))
    ) == 7

    print("=" * 75)
    print("CLI models:", len(EXPECTED_MODELS))
    print("CLI files:", len(files))
    print("PNG images: 7")
    print("ALL TOPIC CLI CHECKS PASSED")
    print("=" * 75)

    validate_saved_nmf()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())