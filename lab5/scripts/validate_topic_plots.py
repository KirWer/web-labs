import json
import hashlib

from pathlib import Path

import numpy as np

from PIL import Image


BASE_DIR = Path(__file__).resolve().parents[1]

PLOTS_DIR = BASE_DIR / "results" / "plots" / "topics"

TOPICS_DIR = BASE_DIR / "results" / "topics"

DATASETS = {
    "news": 500,
    "products": 326,
    "mixed": 826,
}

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

    return (
        TOPICS_DIR
        / "nmf"
        / method.removeprefix("nmf_")
        / dataset
    )


def expected_images():
    names = set()

    for dataset in DATASETS:
        for method in METHODS:

            prefix = f"{dataset}_{method}"

            for suffix in [
                "top_words",
                "dominant_topics",
                "document_heatmap",
            ]:
                names.add(
                    f"{prefix}_{suffix}.png"
                )

            if dataset == "mixed":
                names.add(
                    f"{prefix}_corpus_weights.png"
                )

        names.add(
            f"{dataset}_coherence_curves.png"
        )

        names.add(
            f"{dataset}_baseline_vs_best.png"
        )

    names.update({
        "nmf_reconstruction_errors.png",
        "model_training_time.png",
        "optimal_topic_counts.png",
    })

    return names


def validate_files(metadata):
    expected = expected_images()

    actual = {
        path.name
        for path in PLOTS_DIR.glob("*.png")
    }

    assert len(expected) == 39
    assert actual == expected

    expected_files = expected | {
        "metadata.json",
        "topic_distributions.json",
    }

    actual_files = {
        path.name
        for path in PLOTS_DIR.iterdir()
        if path.is_file()
    }

    assert actual_files == expected_files

    assert metadata["images"] == 39
    assert metadata["dpi"] == 300
    assert metadata["baseline_topics"] == 10

    assert set(metadata["files"]) == (
        expected | {"topic_distributions.json"}
    )

    for filename, info in metadata["files"].items():

        path = PLOTS_DIR / filename

        assert path.stat().st_size == info["bytes"]

        assert sha256_file(path) == info["sha256"]

    print("[OK] All 39 expected PNG files")
    print("[OK] All 41 output files")
    print("[OK] All 40 recorded file hashes")


def validate_images():
    checked = 0

    print("-" * 75)
    print("PNG IMAGE VALIDATION")
    print("-" * 75)

    for path in sorted(PLOTS_DIR.glob("*.png")):

        with Image.open(path) as image:

            assert image.format == "PNG"

            width, height = image.size

            assert width >= 1000
            assert height >= 1000

            dpi = image.info.get("dpi")

            assert dpi is not None

            assert all(
                abs(value - 300) < 1
                for value in dpi
            )

            image.verify()

        with Image.open(path) as image:

            image.load()

            preview = image.convert("RGB")
            preview.thumbnail((256, 256))

            pixels = np.asarray(preview)

            assert pixels.std() > 0, (
                f"Blank image: {path.name}"
            )

        checked += 1

        print(
            f"[OK] {path.name} | "
            f"{width} x {height} | 300 DPI"
        )

    assert checked == 39

    return checked


def validate_distributions():
    rows = load_json(
        PLOTS_DIR / "topic_distributions.json"
    )

    assert len(rows) == 9

    expected_pairs = {
        (dataset, method)
        for dataset in DATASETS
        for method in METHODS
    }

    actual_pairs = {
        (row["dataset"], row["method"])
        for row in rows
    }

    assert actual_pairs == expected_pairs

    print("-" * 75)
    print("TOPIC DISTRIBUTION VALIDATION")
    print("-" * 75)

    for row in rows:

        dataset = row["dataset"]
        method = row["method"]

        folder = model_folder(dataset, method)

        with np.load(
            folder / "matrices.npz",
            allow_pickle=False,
        ) as matrices:

            weights = matrices["document_topic"]

        assert weights.shape == (
            DATASETS[dataset],
            10,
        )

        assert np.all(np.isfinite(weights))
        assert np.all(weights >= 0)

        assert np.allclose(
            weights.sum(axis=1),
            1.0,
        )

        counts = np.bincount(
            np.argmax(weights, axis=1),
            minlength=10,
        )

        means = weights.mean(axis=0)

        assert row["documents"] == DATASETS[dataset]

        assert counts.tolist() == (
            row["dominant_topic_counts"]
        )

        assert np.allclose(
            means,
            row["mean_topic_weights"],
        )

        assert counts.sum() == DATASETS[dataset]

        assert np.isclose(means.sum(), 1.0)

        print(
            f"[OK] {dataset:8s} | "
            f"{method:15s} | "
            f"documents={counts.sum()}"
        )

        print("Dominant counts:", counts.tolist())

        print(
            "Mean weights:",
            np.round(means, 6).tolist(),
        )

    return len(rows)


def analyze_mixed_corpus():
    records = load_json(
        BASE_DIR / "data" / "processed"
        / "mixed.json"
    )

    assert len(records) == 826

    labels = np.asarray([
        record["dataset"]
        for record in records
    ])

    assert set(labels) == {
        "news",
        "products",
    }

    assert np.sum(labels == "news") == 500
    assert np.sum(labels == "products") == 326

    print("=" * 75)
    print("MIXED CORPUS INTERPRETATION")
    print("=" * 75)

    for method in METHODS:

        folder = model_folder("mixed", method)

        with np.load(
            folder / "matrices.npz",
            allow_pickle=False,
        ) as matrices:

            weights = matrices["document_topic"]

        assert weights.shape == (826, 10)

        topics = load_json(
            folder / "topics.json"
        )

        dominant = np.argmax(
            weights,
            axis=1,
        )

        print("-" * 75)
        print("Method:", method)

        for group in ["news", "products"]:

            mask = labels == group

            group_weights = weights[mask]

            means = group_weights.mean(axis=0)

            counts = np.bincount(
                dominant[mask],
                minlength=10,
            )

            assert counts.sum() == mask.sum()
            assert np.isclose(means.sum(), 1.0)

            strongest = int(np.argmax(means))

            words = [
                item["word"]
                for item in topics[strongest]["words"][:5]
            ]

            print("Corpus:", group)
            print("Documents:", int(mask.sum()))

            print(
                "Mean topic weights:",
                np.round(means, 6).tolist(),
            )

            print(
                "Dominant topic counts:",
                counts.tolist(),
            )

            print(
                "Strongest mean topic:",
                strongest + 1,
            )

            print(
                "Strongest mean weight:",
                round(float(means[strongest]), 6),
            )

            print(
                "Top words:",
                ", ".join(words),
            )

        print("[OK] Mixed corpus consistency")


def main():
    print("=" * 75)
    print("FINAL TOPIC VISUALIZATION VALIDATION")
    print("=" * 75)

    metadata = load_json(
        PLOTS_DIR / "metadata.json"
    )

    validate_files(metadata)

    image_count = validate_images()

    distribution_count = validate_distributions()

    analyze_mixed_corpus()

    total_bytes = sum(
        path.stat().st_size
        for path in PLOTS_DIR.iterdir()
        if path.is_file()
    )

    print("=" * 75)
    print("FINAL SUMMARY")
    print("=" * 75)

    print("Validated PNG images:", image_count)

    print(
        "Validated distributions:",
        distribution_count,
    )

    print("Verified file hashes:", 40)

    print("Total bytes:", total_bytes)

    print(
        "Total MiB:",
        round(total_bytes / 1024 ** 2, 3),
    )

    print("ALL TOPIC PLOT CHECKS PASSED")
    print("=" * 75)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())