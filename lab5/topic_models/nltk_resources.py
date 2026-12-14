import argparse
import logging

from pathlib import Path

import nltk


BASE_DIR = Path(__file__).resolve().parents[1]
NLTK_DATA_DIR = BASE_DIR / "nltk_data"

REQUIRED_RESOURCES = {
    "stopwords": "corpora/stopwords",
    "wordnet": "corpora/wordnet",
    "omw-1.4": "corpora/omw-1.4",
    "averaged_perceptron_tagger_eng": (
        "taggers/averaged_perceptron_tagger_eng"
    ),
}

logger = logging.getLogger(__name__)


def configure_nltk_path(data_dir=None):
    if data_dir is None:
        data_dir = NLTK_DATA_DIR

    data_dir = Path(data_dir).resolve()

    data_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    path = str(data_dir)

    if path in nltk.data.path:
        nltk.data.path.remove(path)

    nltk.data.path.insert(0, path)

    return data_dir


def resource_exists(resource_path, data_dir):
    candidates = [
        resource_path,
        f"{resource_path}.zip",
    ]

    for candidate in candidates:
        try:
            nltk.data.find(
                candidate,
                paths=[str(data_dir)],
            )

            return True

        except LookupError:
            continue

    return False


def ensure_nltk_resources(
    data_dir=None,
    download=True,
    quiet=True,
):
    data_dir = configure_nltk_path(data_dir)

    statuses = {}

    for name, resource_path in REQUIRED_RESOURCES.items():
        if resource_exists(
            resource_path,
            data_dir,
        ):
            statuses[name] = "available"

            logger.info(
                "NLTK resource available: %s",
                name,
            )

            continue

        if not download:
            raise RuntimeError(
                f"Missing NLTK resource: {name}. "
                "Run python -m topic_models.nltk_resources"
            )

        logger.info(
            "Downloading NLTK resource: %s",
            name,
        )

        try:
            success = nltk.download(
                name,
                download_dir=str(data_dir),
                quiet=quiet,
                raise_on_error=True,
            )

        except Exception as error:
            raise RuntimeError(
                f"Failed to download NLTK resource "
                f"'{name}': {error}"
            ) from error

        if not success:
            raise RuntimeError(
                f"NLTK download failed: {name}"
            )

        if not resource_exists(
            resource_path,
            data_dir,
        ):
            raise RuntimeError(
                f"NLTK resource not found after "
                f"download: {name}"
            )

        statuses[name] = "downloaded"

        logger.info(
            "NLTK resource downloaded: %s",
            name,
        )

    return statuses


def verify_resource_usage():
    from nltk.corpus import stopwords
    from nltk.corpus import wordnet
    from nltk.stem import WordNetLemmatizer

    russian_stopwords = set(
        stopwords.words("russian")
    )

    english_stopwords = set(
        stopwords.words("english")
    )

    assert russian_stopwords
    assert english_stopwords

    assert "и" in russian_stopwords
    assert "the" in english_stopwords

    lemmatizer = WordNetLemmatizer()

    assert lemmatizer.lemmatize(
        "cars", pos="n"
    ) == "car"

    assert lemmatizer.lemmatize(
        "running", pos="v"
    ) == "run"

    assert lemmatizer.lemmatize(
        "better", pos="a"
    ) == "good"

    assert wordnet.synsets("computer")

    languages = wordnet.langs()

    assert "eng" in languages

    multilingual_synsets = wordnet.synsets(
        "chien",
        lang="fra",
    )

    assert multilingual_synsets

    tagged_words = nltk.pos_tag(
        ["The", "cars", "are", "running"]
    )

    assert len(tagged_words) == 4

    assert all(
        word and tag
        for word, tag in tagged_words
    )

    return {
        "russian_stopwords": len(russian_stopwords),
        "english_stopwords": len(english_stopwords),
        "wordnet_languages": len(wordnet.langs()),
        "lemmatization": "OK",
        "multilingual_wordnet": "OK",
        "pos_tagging": "OK",
        "pos_tag_example": tagged_words,
    }


def main():
    parser = argparse.ArgumentParser(
        description="Prepare and validate NLTK resources"
    )

    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Check resources without downloading",
    )

    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Show NLTK download progress",
    )

    parser.add_argument(
        "--data-dir",
        type=Path,
        default=NLTK_DATA_DIR,
    )

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s | %(message)s",
    )

    print("=" * 65)
    print("NLTK RESOURCE SETUP")
    print("=" * 65)

    print("NLTK version:", nltk.__version__)
    print("Data directory:", args.data_dir.resolve())
    print("Check only:", args.check_only)

    statuses = ensure_nltk_resources(
        data_dir=args.data_dir,
        download=not args.check_only,
        quiet=not args.verbose,
    )

    print("\nResource statuses:")

    for name, status in statuses.items():
        print(f"[OK] {name}: {status}")

    results = verify_resource_usage()

    print("\nFunctional verification:")

    for name, value in results.items():
        print(f"[OK] {name}: {value}")

    print("\n" + "=" * 65)
    print("ALL NLTK RESOURCE CHECKS PASSED")
    print("=" * 65)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())