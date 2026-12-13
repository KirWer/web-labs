import json
import hashlib

from pathlib import Path

import pandas as pd

from PIL import Image


BASE_DIR = Path(__file__).resolve().parents[1]
RESULTS_DIR = BASE_DIR / "results"
PLOTS_DIR = RESULTS_DIR / "plots"


EXPECTED_PLOTS = [
    "01_news_by_date.png",
    "02_title_length_distribution.png",
    "03_summary_length_distribution.png",
    "04_products_by_store.png",
    "05_products_by_category.png",
    "06_products_by_store_category.png",
    "07_price_distribution.png",
    "08_mean_price_by_category.png",
    "09_price_boxplot_by_category.png",
    "10_spider_execution_time.png",
    "11_spider_throughput.png",
    "12_playwright_requests.png",
]


EXPECTED_HASHES = {
    "news.json":
        "5f3e0089a961a219bd2240bcf28dd96acc558ddcfdab508dd1a0f26aba3a944f",

    "news.csv":
        "cf6f512df3934d4eaeed71e037df452d9c60961de25c85c22c1b3a1a2e17cd80",

    "products.json":
        "fe0a6a03c22caa528e075b3a10b14fddd7132ff1ed6a97132a708e7c97cbb5e5",

    "products.csv":
        "4c7226a8c315420303d2a022493941eabe47b43c72175bbb03d59a920252da88",
}


def load_table(filename):

    return pd.read_csv(
        RESULTS_DIR / filename,
        encoding="utf-8",
    )


def validate_source_files():

    print("\n" + "=" * 60)
    print("SOURCE DATA INTEGRITY")
    print("=" * 60)

    for filename, expected_hash in EXPECTED_HASHES.items():

        path = RESULTS_DIR / filename

        actual_hash = hashlib.sha256(
            path.read_bytes()
        ).hexdigest()

        assert actual_hash == expected_hash, (
            f"Source file changed: {filename}"
        )

        print(f"{filename}: SHA-256 MATCH")

    print("\nSOURCE DATA INTEGRITY PASSED")


def validate_analysis():

    print("\n" + "=" * 60)
    print("ANALYSIS CONSISTENCY")
    print("=" * 60)

    with (RESULTS_DIR / "analysis.json").open(
        "r",
        encoding="utf-8",
    ) as file:

        analysis = json.load(file)

    assert analysis["news"]["records"] == 120
    assert analysis["products"]["records"] == 162
    assert analysis["total_records"] == 282

    assert analysis["news"]["unique_urls"] == 120
    assert analysis["products"]["unique_urls"] == 162

    assert analysis["news"]["duplicate_urls"] == 0
    assert analysis["products"]["duplicate_urls"] == 0

    assert analysis["news"]["missing_summaries"] == 0

    assert analysis["products"]["ratings_present"] == 0
    assert analysis["products"]["ratings_missing"] == 162

    expected_tables = {
        "news_by_date.csv": 120,
        "products_by_store.csv": 162,
        "products_by_category.csv": 162,
        "products_by_store_category.csv": 162,
        "price_statistics.csv": 162,
        "playwright_requests.csv": 172,
    }

    for filename, expected_count in expected_tables.items():

        table = load_table(filename)

        assert not table.empty

        actual_count = int(table["count"].sum())

        assert actual_count == expected_count

        print(
            f"{filename}: "
            f"{actual_count}/{expected_count} OK"
        )

    performance = load_table(
        "spider_performance.csv"
    )

    assert len(performance) == 2

    assert performance["records"].sum() == 282

    assert performance["errors"].sum() == 0

    assert performance["dropped"].sum() == 0

    assert performance["elapsed_seconds"].gt(0).all()

    for column in [
        "cleaned",
        "validated",
        "unique",
    ]:

        assert performance[column].equals(
            performance["records"]
        )

    print("spider_performance.csv: OK")

    for filename, expected_hash in EXPECTED_HASHES.items():

        assert (
            analysis["files"][filename]["sha256"]
            == expected_hash
        )

    print("Analysis file hashes: OK")

    print("\nANALYSIS CONSISTENCY PASSED")


def validate_plots():

    print("\n" + "=" * 60)
    print("PLOT VALIDATION")
    print("=" * 60)

    actual_files = {
        path.name
        for path in PLOTS_DIR.glob("*.png")
    }

    assert actual_files == set(EXPECTED_PLOTS)

    total_size = 0

    for filename in EXPECTED_PLOTS:

        path = PLOTS_DIR / filename

        assert path.is_file()
        assert path.stat().st_size > 0

        with Image.open(path) as image:

            assert image.format == "PNG"

            width, height = image.size

            assert width >= 1000
            assert height >= 1000

            dpi = image.info.get("dpi")

            assert dpi is not None

            assert abs(dpi[0] - 300) < 1
            assert abs(dpi[1] - 300) < 1

            image.verify()

        with Image.open(path) as image:

            image.load()

            extrema = image.convert("RGB").getextrema()

            assert any(
                minimum != maximum
                for minimum, maximum in extrema
            ), f"Blank image: {filename}"

        total_size += path.stat().st_size

        print(
            f"{filename}: "
            f"{width}x{height}, "
            f"{dpi[0]:.1f} DPI, OK"
        )

    print(f"\nValid PNG images: {len(EXPECTED_PLOTS)}")

    print(
        f"Total image size: "
        f"{total_size / 1024 / 1024:.2f} MiB"
    )

    print("\nPLOT VALIDATION PASSED")


def main():

    validate_source_files()

    validate_analysis()

    validate_plots()

    print("\n" + "=" * 60)
    print("FINAL ANALYSIS VALIDATION SUMMARY")
    print("=" * 60)

    print("Source files unchanged: 4/4")
    print("Analysis JSON validated: 1/1")
    print("Analysis CSV tables validated: 7/7")
    print("PNG images validated: 12/12")
    print("Total records verified: 282")

    print("\nALL ANALYSIS VALIDATION CHECKS PASSED")


if __name__ == "__main__":
    main()