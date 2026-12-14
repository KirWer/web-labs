from collections import Counter
from statistics import mean

import requests

from scripts.probe_sources import check_robots


API_URL = "https://dummyjson.com/products"

USER_AGENT = "EducationalWebResearch/1.0"
TIMEOUT = 30


def main():
    print("=" * 60)
    print("DUMMYJSON PRODUCT SOURCE PROBE")
    print("=" * 60)

    with requests.Session() as session:
        session.headers.update({
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
        })

        if not check_robots(session, API_URL):
            print("[SKIPPED] Robots policy")
            return 1

        response = session.get(
            API_URL,
            params={"limit": 0},
            timeout=TIMEOUT,
        )

        print("HTTP status:", response.status_code)
        print("Final URL:", response.url)
        print("Response bytes:", len(response.content))
        print("Content type:", response.headers.get("Content-Type"))

        response.raise_for_status()

        payload = response.json()

    products = payload.get("products", [])

    print("API reported total:", payload.get("total"))
    print("Received products:", len(products))

    if not products:
        print("[ERROR] Empty product dataset")
        return 1

    valid_products = []
    reviews = []
    categories = Counter()
    brands = Counter()

    for product in products:
        product_id = product.get("id")
        title = product.get("title", "").strip()
        description = product.get("description", "").strip()
        category = product.get("category", "").strip()

        if (
            product_id is None
            or not title
            or not description
            or not category
        ):
            continue

        valid_products.append(product)
        categories[category] += 1

        brand = product.get("brand")

        if brand:
            brands[brand] += 1

        for review in product.get("reviews", []):
            comment = review.get("comment", "").strip()

            if comment:
                reviews.append({
                    "product_id": product_id,
                    "comment": comment,
                    "rating": review.get("rating"),
                })

    unique_ids = {
        product["id"]
        for product in valid_products
    }

    unique_descriptions = {
        product["description"].strip().casefold()
        for product in valid_products
    }

    unique_documents = {
        (
            product["title"].strip()
            + " "
            + product["description"].strip()
        ).casefold()
        for product in valid_products
    }

    unique_reviews = {
        review["comment"].casefold()
        for review in reviews
    }

    description_lengths = [
        len(product["description"].strip())
        for product in valid_products
    ]

    review_lengths = [
        len(review["comment"])
        for review in reviews
    ]

    print("\n" + "=" * 60)
    print("PRODUCT EXAMPLES")
    print("=" * 60)

    for product in valid_products[:5]:
        print("-" * 50)
        print("ID:", product["id"])
        print("Title:", product["title"])
        print("Category:", product["category"])
        print("Description:", product["description"])
        print("Price:", product.get("price"))
        print("Rating:", product.get("rating"))
        print("Reviews:", len(product.get("reviews", [])))

    print("\n" + "=" * 60)
    print("PRODUCT STATISTICS")
    print("=" * 60)

    print("Valid products:", len(valid_products))
    print("Unique product IDs:", len(unique_ids))

    print(
        "Duplicate product IDs:",
        len(valid_products) - len(unique_ids),
    )

    print("Unique descriptions:", len(unique_descriptions))
    print("Unique title + description:", len(unique_documents))
    print("Unique categories:", len(categories))
    print("Unique brands:", len(brands))

    if description_lengths:
        print("Min description length:", min(description_lengths))
        print("Max description length:", max(description_lengths))

        print(
            "Mean description length:",
            round(mean(description_lengths), 2),
        )

        print(
            "Descriptions under 20 characters:",
            sum(n < 20 for n in description_lengths),
        )

        print(
            "Descriptions under 50 characters:",
            sum(n < 50 for n in description_lengths),
        )

    print("\nProducts by category:")

    for category, count in sorted(categories.items()):
        print(f"{category:<30} {count}")

    print("\n" + "=" * 60)
    print("REVIEW STATISTICS")
    print("=" * 60)

    print("Total non-empty reviews:", len(reviews))
    print("Unique review texts:", len(unique_reviews))

    print(
        "Repeated review texts:",
        len(reviews) - len(unique_reviews),
    )

    if review_lengths:
        print("Min review length:", min(review_lengths))
        print("Max review length:", max(review_lengths))

        print(
            "Mean review length:",
            round(mean(review_lengths), 2),
        )

    print("\nReview examples:")

    for comment in sorted(unique_reviews)[:10]:
        print("-", comment)

    print("\n" + "=" * 60)
    print("COMBINED CORPUS ESTIMATE")
    print("=" * 60)

    webscraper_documents = 146

    estimated_total = (
        webscraper_documents
        + len(unique_documents)
    )

    print("WebScraper unique documents:", webscraper_documents)
    print("DummyJSON unique documents:", len(unique_documents))
    print("Estimated combined documents:", estimated_total)

    print(
        "Note: cross-source deduplication "
        "has not been performed yet."
    )

    if estimated_total >= 200:
        print("[OK] Estimated minimum corpus size reached")
    else:
        print("[INFO] More product sources required")

    assert len(valid_products) > 0
    assert len(unique_ids) == len(valid_products)
    assert len(categories) > 0

    print("\nALL DUMMYJSON PROBE CHECKS PASSED")
    print("=" * 60)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())