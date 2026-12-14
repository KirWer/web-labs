import json

from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data" / "processed"

SUPPORTED_DATASETS = (
    "news",
    "products",
    "mixed",
)


def load_records(dataset):
    if dataset not in SUPPORTED_DATASETS:
        raise ValueError(
            f"Unknown dataset: {dataset}"
        )

    path = DATA_DIR / f"{dataset}.json"

    if not path.is_file():
        raise FileNotFoundError(
            f"Processed dataset not found: {path}. "
            "Run scripts.preprocess_datasets first."
        )

    records = json.loads(
        path.read_text(encoding="utf-8")
    )

    if not isinstance(records, list):
        raise ValueError(
            "Dataset must contain a list"
        )

    if not records:
        raise ValueError(
            "Dataset contains no documents"
        )

    ids = set()

    for record in records:
        required_fields = {
            "id",
            "dataset",
            "source",
            "processed_text",
            "tokens",
            "token_count",
        }

        if not required_fields.issubset(record):
            raise ValueError(
                "Missing required document fields"
            )

        if record["id"] in ids:
            raise ValueError(
                f"Duplicate ID: {record['id']}"
            )

        ids.add(record["id"])

        tokens = record["tokens"]

        if not isinstance(tokens, list) or not tokens:
            raise ValueError(
                f"Invalid tokens: {record['id']}"
            )

        if record["token_count"] != len(tokens):
            raise ValueError(
                f"Token count mismatch: {record['id']}"
            )

        if record["processed_text"] != " ".join(tokens):
            raise ValueError(
                f"Text mismatch: {record['id']}"
            )

    return records


def get_documents(records):
    return [
        record["processed_text"]
        for record in records
    ]


def get_tokenized_documents(records):
    return [
        record["tokens"]
        for record in records
    ]