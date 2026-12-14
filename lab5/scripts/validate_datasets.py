import argparse
import json

from pathlib import Path

from scripts.validate_news import validate_news
from scripts.validate_products import validate_products


BASE_DIR = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(
        description="Validate all topic-modeling datasets"
    )

    parser.add_argument(
        "--news-count",
        type=int,
        default=500,
    )

    parser.add_argument(
        "--product-count",
        type=int,
        default=340,
    )

    parser.add_argument(
        "--review-count",
        type=int,
        default=582,
    )

    args = parser.parse_args()

    validate_news(
        expected_count=args.news_count
    )

    validate_products(
        expected_count=args.product_count,
        expected_reviews=args.review_count,
    )

    news_metadata = json.loads(
        (
            BASE_DIR
            / "data/raw/news/metadata.json"
        ).read_text(encoding="utf-8")
    )

    product_metadata = json.loads(
        (
            BASE_DIR
            / "data/raw/products/metadata.json"
        ).read_text(encoding="utf-8")
    )

    news_count = news_metadata["records_collected"]
    product_count = product_metadata["unique_products"]
    review_count = product_metadata["reviews"]

    total_documents = news_count + product_count

    assert news_count >= 200
    assert product_count >= 200

    assert total_documents == (
        args.news_count + args.product_count
    )

    assert product_metadata[
        "reviews_in_main_corpus"
    ] is False

    print("\n" + "=" * 65)
    print("COMBINED DATASET VALIDATION SUMMARY")
    print("=" * 65)

    print("News documents:", news_count)
    print("Product documents:", product_count)
    print("Main corpus documents:", total_documents)
    print("Supplementary reviews:", review_count)

    print(
        "Unique review texts:",
        product_metadata["unique_review_texts"],
    )

    print(
        "Product categories:",
        product_metadata["unique_categories"],
    )

    print(
        "Requested news period (days):",
        news_metadata["requested_days"],
    )

    print(
        "Actual news period (days):",
        news_metadata["actual_span_days"],
    )

    print("\n[OK] News dataset")
    print("[OK] Product dataset")
    print("[OK] Review dataset")
    print("[OK] Minimum corpus sizes")
    print("[OK] JSON/CSV consistency")
    print("[OK] Metadata consistency")
    print("[OK] File integrity")

    print("\nALL DATASET VALIDATION CHECKS PASSED")
    print("=" * 65)


if __name__ == "__main__":
    main()