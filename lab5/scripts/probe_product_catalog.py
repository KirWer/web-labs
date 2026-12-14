import time
from collections import Counter
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from scripts.probe_sources import check_robots


BASE_URL = (
    "https://webscraper.io/test-sites/"
    "e-commerce/allinone"
)

USER_AGENT = "EducationalWebResearch/1.0"
TIMEOUT = 30
DELAY = 2

CATEGORIES = {
    "laptops": f"{BASE_URL}/computers/laptops",
    "tablets": f"{BASE_URL}/computers/tablets",
    "phones": f"{BASE_URL}/phones/touch",
}


def main():
    products = []
    category_counts = {}
    failed_categories = []

    with requests.Session() as session:
        session.headers.update({
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml",
        })

        for category, url in CATEGORIES.items():
            print("\n" + "=" * 60)
            print("CATEGORY:", category)
            print("URL:", url)
            print("=" * 60)

            try:
                if not check_robots(session, url):
                    print("[SKIPPED] Robots policy")
                    failed_categories.append(category)
                    continue

                time.sleep(DELAY)

                response = session.get(
                    url,
                    timeout=TIMEOUT,
                )

                response.raise_for_status()

                soup = BeautifulSoup(
                    response.content,
                    "lxml",
                )

                cards = soup.select(".thumbnail")

                print("HTTP status:", response.status_code)
                print("Product cards:", len(cards))

                valid_count = 0

                for card in cards:
                    title = card.select_one("a.title")
                    description = card.select_one(
                        ".description"
                    )

                    if not title or not description:
                        continue

                    name = (
                        title.get("title")
                        or title.get_text(" ", strip=True)
                    ).strip()

                    text = description.get_text(
                        " ",
                        strip=True,
                    )

                    href = title.get("href")

                    if not name or not text or not href:
                        continue

                    products.append({
                        "title": name,
                        "description": text,
                        "category": category,
                        "url": urljoin(response.url, href),
                    })

                    valid_count += 1

                category_counts[category] = valid_count

                print("Valid products:", valid_count)

                pagination = soup.select(
                    ".pagination a, button.page"
                )

                print("Pagination elements:", len(pagination))

                for product in [
                    p for p in products
                    if p["category"] == category
                ][:3]:
                    print("-" * 50)
                    print("Title:", product["title"])
                    print(
                        "Description:",
                        product["description"],
                    )
                    print(
                        "Description length:",
                        len(product["description"]),
                    )

            except requests.RequestException as error:
                failed_categories.append(category)
                print("[ERROR]", str(error))

    unique_products = {
        product["url"]: product
        for product in products
    }

    unique = list(unique_products.values())

    descriptions = {
        product["description"].casefold()
        for product in unique
    }

    documents = {
        (
            product["title"]
            + " "
            + product["description"]
        ).casefold()
        for product in unique
    }

    lengths = [
        len(product["description"])
        for product in unique
    ]

    print("\n" + "=" * 60)
    print("PRODUCT CATALOG SUMMARY")
    print("=" * 60)

    for category, count in category_counts.items():
        print(f"{category:<20} {count}")

    print("Total extracted:", len(products))
    print("Unique product URLs:", len(unique))
    print("Duplicate URLs:", len(products) - len(unique))
    print("Unique descriptions:", len(descriptions))
    print("Unique title + description:", len(documents))

    print(
        "Duplicate descriptions:",
        len(unique) - len(descriptions),
    )

    if lengths:
        print("Min description length:", min(lengths))
        print("Max description length:", max(lengths))

        print(
            "Mean description length:",
            round(sum(lengths) / len(lengths), 2),
        )

        print(
            "Descriptions under 20 characters:",
            sum(length < 20 for length in lengths),
        )

        print(
            "Descriptions under 50 characters:",
            sum(length < 50 for length in lengths),
        )

    print("\nUnique products by category:")

    for category, count in sorted(
        Counter(p["category"] for p in unique).items()
    ):
        print(f"{category:<20} {count}")

    print("\nFailed categories:", failed_categories)

    if len(documents) >= 200:
        print("[OK] Minimum corpus size reached")
    else:
        print("[INFO] Additional product source required")

    print("=" * 60)


if __name__ == "__main__":
    main()