import json
import hashlib
import re

from pathlib import Path

import pandas as pd


BASE_DIR = Path(__file__).resolve().parents[1]
RESULTS_DIR = BASE_DIR / "results"
LOGS_DIR = RESULTS_DIR / "logs"


def load_records(filename):

    path = RESULTS_DIR / filename

    with path.open("r", encoding="utf-8") as file:
        records = json.load(file)

    assert isinstance(records, list)
    assert len(records) >= 100

    return pd.DataFrame(records)


def save_table(dataframe, filename):

    path = RESULTS_DIR / filename

    dataframe.to_csv(
        path,
        index=False,
        encoding="utf-8",
    )

    print(f"Saved: {path.name}")

    return path


def numeric_statistics(series):

    return {
        "count": int(series.count()),
        "min": round(float(series.min()), 2),
        "max": round(float(series.max()), 2),
        "mean": round(float(series.mean()), 2),
        "median": round(float(series.median()), 2),
        "std": round(float(series.std(ddof=0)), 2),
        "q1": round(float(series.quantile(0.25)), 2),
        "q3": round(float(series.quantile(0.75)), 2),
    }


def analyze_news(news):

    print("\n" + "=" * 60)
    print("NEWS ANALYSIS")
    print("=" * 60)

    news = news.copy()

    news["title_length"] = news["title"].str.len()

    news["summary_length"] = news["summary"].str.len()

    news["summary_words"] = (
        news["summary"].str.split().str.len()
    )

    by_date = (
        news.groupby("date")
        .size()
        .reset_index(name="count")
        .sort_values("date")
    )

    save_table(
        by_date,
        "news_by_date.csv",
    )

    statistics = {
        "records": int(len(news)),
        "unique_urls": int(news["url"].nunique()),
        "duplicate_urls": int(
            news["url"].duplicated().sum()
        ),
        "earliest_date": str(news["date"].min()),
        "latest_date": str(news["date"].max()),
        "sources": {
            str(key): int(value)
            for key, value in
            news["source"].value_counts().items()
        },
        "missing_summaries": int(
            news["summary"].fillna("").eq("").sum()
        ),
        "title_length": numeric_statistics(
            news["title_length"]
        ),
        "summary_length": numeric_statistics(
            news["summary_length"]
        ),
        "summary_words": numeric_statistics(
            news["summary_words"]
        ),
        "by_date": {
            str(row.date): int(row.count)
            for row in by_date.itertuples(index=False)
        },
    }

    print(f"Records: {statistics['records']}")
    print(f"Unique URLs: {statistics['unique_urls']}")

    print("\nPublications by date:")
    print(by_date.to_string(index=False))

    print("\nTitle length statistics:")
    print(statistics["title_length"])

    print("\nSummary length statistics:")
    print(statistics["summary_length"])

    print("\nSummary word count statistics:")
    print(statistics["summary_words"])

    print("\nNEWS ANALYSIS COMPLETED")

    return statistics


def analyze_products(products):

    print("\n" + "=" * 60)
    print("PRODUCTS ANALYSIS")
    print("=" * 60)

    products = products.copy()

    products["price"] = pd.to_numeric(
        products["price"],
        errors="raise",
    )

    assert products["price"].gt(0).all()

    assert products["currency"].eq("USD").all()

    by_store = (
        products.groupby("store")
        .size()
        .reset_index(name="count")
        .sort_values("count", ascending=False)
    )

    by_store["percentage"] = (
        by_store["count"] / len(products) * 100
    ).round(2)

    by_category = (
        products.groupby("category")
        .size()
        .reset_index(name="count")
        .sort_values("count", ascending=False)
    )

    by_category["percentage"] = (
        by_category["count"] / len(products) * 100
    ).round(2)

    by_store_category = (
        products.groupby(["store", "category"])
        .size()
        .reset_index(name="count")
    )

    price_statistics = (
        products.groupby("category")["price"]
        .agg(
            count="count",
            min="min",
            max="max",
            mean="mean",
            median="median",
            std=lambda values: values.std(ddof=0),
            q1=lambda values: values.quantile(0.25),
            q3=lambda values: values.quantile(0.75),
        )
        .reset_index()
        .round(2)
    )

    save_table(
        by_store,
        "products_by_store.csv",
    )

    save_table(
        by_category,
        "products_by_category.csv",
    )

    save_table(
        by_store_category,
        "products_by_store_category.csv",
    )

    save_table(
        price_statistics,
        "price_statistics.csv",
    )

    statistics = {
        "records": int(len(products)),
        "unique_urls": int(products["url"].nunique()),
        "duplicate_urls": int(
            products["url"].duplicated().sum()
        ),
        "currency": "USD",
        "ratings_present": int(
            products["rating"].notna().sum()
        ),
        "ratings_missing": int(
            products["rating"].isna().sum()
        ),
        "price": numeric_statistics(
            products["price"]
        ),
        "by_store": {
            str(row.store): int(row.count)
            for row in by_store.itertuples(index=False)
        },
        "by_category": {
            str(row.category): int(row.count)
            for row in by_category.itertuples(index=False)
        },
        "by_store_category": (
            by_store_category.to_dict(orient="records")
        ),
        "price_by_category": (
            price_statistics.to_dict(orient="records")
        ),
    }

    print(f"Records: {statistics['records']}")
    print(f"Unique URLs: {statistics['unique_urls']}")

    print("\nProducts by store:")
    print(by_store.to_string(index=False))

    print("\nProducts by category:")
    print(by_category.to_string(index=False))

    print("\nProducts by store and category:")
    print(by_store_category.to_string(index=False))

    print("\nPrice statistics:")
    print(statistics["price"])

    print("\nPrice statistics by category:")
    print(price_statistics.to_string(index=False))

    print(
        f"\nRatings present: "
        f"{statistics['ratings_present']}"
    )

    print(
        f"Ratings missing: "
        f"{statistics['ratings_missing']}"
    )

    print("\nPRODUCTS ANALYSIS COMPLETED")

    return statistics


def load_scrapy_statistics(filename):

    path = LOGS_DIR / filename

    text = path.read_text(
        encoding="utf-8",
    )

    marker = "Dumping Scrapy stats:"

    assert marker in text, (
        f"Scrapy statistics not found: {filename}"
    )

    stats_text = text.rsplit(marker, 1)[1]

    pattern = (
        r"^\s*\{?\s*'([^']+)':\s*(.*?)"
        r",?\s*\}?\s*$"
    )

    statistics = {}

    for line in stats_text.splitlines():

        match = re.match(pattern, line)

        if not match:
            continue

        key, value = match.groups()

        value = value.strip().rstrip(",")

        if re.fullmatch(r"-?\d+", value):

            statistics[key] = int(value)

        elif re.fullmatch(
            r"-?\d+\.\d+(?:[eE][+-]?\d+)?",
            value,
        ):

            statistics[key] = float(value)

        elif (
            value.startswith("'")
            and value.endswith("'")
        ):

            statistics[key] = value[1:-1]

    assert "item_scraped_count" in statistics

    assert "elapsed_time_seconds" in statistics

    assert "finish_reason" in statistics

    return statistics


def analyze_performance(news, products):

    print("\n" + "=" * 60)
    print("SPIDER PERFORMANCE ANALYSIS")
    print("=" * 60)

    news_stats = load_scrapy_statistics(
        "news.log"
    )

    product_stats = load_scrapy_statistics(
        "products.log"
    )

    assert news_stats["item_scraped_count"] == len(news)

    assert (
        product_stats["item_scraped_count"]
        == len(products)
    )

    rows = []

    for spider, stats in [
        ("news", news_stats),
        ("ecommerce", product_stats),
    ]:

        items = stats["item_scraped_count"]

        elapsed = stats["elapsed_time_seconds"]

        assert elapsed > 0

        if spider == "news":

            pages = stats["news/pages_parsed"]

        else:

            pages = (
                stats.get("ecommerce/webscraper/pages", 0)
                + stats.get("ecommerce/demoblaze/pages", 0)
            )

        row = {
            "spider": spider,
            "records": items,
            "pages": pages,
            "elapsed_seconds": round(elapsed, 6),
            "records_per_second": round(
                items / elapsed,
                4,
            ),
            "records_per_minute": round(
                items / elapsed * 60,
                2,
            ),
            "scrapy_requests": stats.get(
                "downloader/request_count", 0
            ),
            "http_200": stats.get(
                "downloader/response_status_count/200", 0
            ),
            "http_404": stats.get(
                "downloader/response_status_count/404", 0
            ),
            "retries": stats.get("retry/count", 0),
            "errors": stats.get("log_count/ERROR", 0),
            "warnings": stats.get("log_count/WARNING", 0),
            "cleaned": stats.get(
                "pipeline/cleaning/processed", 0
            ),
            "validated": stats.get(
                "pipeline/validation/accepted", 0
            ),
            "unique": stats.get(
                "pipeline/duplicates/unique", 0
            ),
            "dropped": stats.get(
                "item_dropped_count", 0
            ),
            "playwright_requests": stats.get(
                "playwright/request_count", 0
            ),
            "browser_count": stats.get(
                "playwright/browser_count", 0
            ),
            "browser_pages": stats.get(
                "playwright/page_count", 0
            ),
            "finish_reason": stats["finish_reason"],
        }

        assert row["cleaned"] == items
        assert row["validated"] == items
        assert row["unique"] == items

        assert row["errors"] == 0
        assert row["dropped"] == 0

        rows.append(row)

    performance = pd.DataFrame(rows)

    save_table(
        performance,
        "spider_performance.csv",
    )

    resource_prefix = (
        "playwright/request_count/resource_type/"
    )

    resource_rows = []

    for key, value in product_stats.items():

        if key.startswith(resource_prefix):

            resource_rows.append({
                "resource_type": key.removeprefix(
                    resource_prefix
                ),
                "count": int(value),
            })

    resources = pd.DataFrame(resource_rows)

    resources = resources.sort_values(
        "count",
        ascending=False,
    )

    total_requests = int(resources["count"].sum())

    assert total_requests == product_stats[
        "playwright/request_count"
    ]

    resources["percentage"] = (
        resources["count"] / total_requests * 100
    ).round(2)

    save_table(
        resources,
        "playwright_requests.csv",
    )

    print("\nSpider performance:")
    print(performance.to_string(index=False))

    print("\nPlaywright requests:")
    print(resources.to_string(index=False))

    print(f"\nTotal browser requests: {total_requests}")

    statistics = {
        "spiders": rows,
        "playwright": {
            "total_requests": total_requests,
            "get_requests": product_stats.get(
                "playwright/request_count/method/GET", 0
            ),
            "post_requests": product_stats.get(
                "playwright/request_count/method/POST", 0
            ),
            "resources": resources.to_dict(
                orient="records"
            ),
        },
    }

    print("\nPERFORMANCE ANALYSIS COMPLETED")

    return statistics


def collect_file_information():

    information = {}

    for filename in [
        "news.json",
        "news.csv",
        "products.json",
        "products.csv",
    ]:

        path = RESULTS_DIR / filename

        content = path.read_bytes()

        information[filename] = {
            "size_bytes": len(content),
            "sha256": hashlib.sha256(
                content
            ).hexdigest(),
        }

    return information


def main():

    news = load_records("news.json")

    products = load_records("products.json")

    analysis = {
        "news": analyze_news(news),
        "products": analyze_products(products),
        "performance": analyze_performance(
            news,
            products,
        ),
        "files": collect_file_information(),
        "total_records": int(
            len(news) + len(products)
        ),
    }

    output_path = RESULTS_DIR / "analysis.json"

    with output_path.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            analysis,
            file,
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
        )

    print("\n" + "=" * 60)
    print("FINAL ANALYSIS SUMMARY")
    print("=" * 60)

    print(f"News records: {len(news)}")
    print(f"Product records: {len(products)}")

    print(
        f"Total records: "
        f"{analysis['total_records']}"
    )

    print(f"Saved: {output_path.name}")

    print("\nALL ANALYSIS CHECKS PASSED")


if __name__ == "__main__":
    main()