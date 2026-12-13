import scrapy

from scrapy import signals
from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings

from webscraper.items import NewsItem, ProductItem


accepted_items = []


class PipelineSmokeSpider(scrapy.Spider):
    name = "pipeline_smoke_test"

    def start_requests(self):
        yield scrapy.Request(
            "data:text/html,<html><body>Test</body></html>",
            callback=self.parse,
        )

    def parse(self, response):
        news = NewsItem(
            title="  TEST News  ",
            date="2026-12-13",
            url="https://example.com/news/1",
            summary="<p>Test SUMMARY</p>",
            source="Example News",
        )

        product = ProductItem(
            title="  TEST Laptop  ",
            price="$999.99",
            currency="USD",
            rating="4.5",
            url="https://example.com/product/1",
            description="Test DESCRIPTION",
            category="Laptops",
            store="Example",
        )

        duplicate = news.copy()

        invalid_news = news.copy()
        invalid_news["url"] = "https://example.com/news/2"
        invalid_news["summary"] = ""

        invalid_product = product.copy()
        invalid_product["url"] = (
            "https://example.com/product/2"
        )
        invalid_product["price"] = "-100"

        yield news
        yield product
        yield duplicate
        yield invalid_news
        yield invalid_product


def on_item_scraped(item, response, spider):
    accepted_items.append(dict(item))


def main():
    settings = get_project_settings()

    # Local test only: no external websites.
    settings.set("ROBOTSTXT_OBEY", False)
    settings.set("AUTOTHROTTLE_ENABLED", False)
    settings.set("DOWNLOAD_DELAY", 0)

    process = CrawlerProcess(settings)

    crawler = process.create_crawler(
        PipelineSmokeSpider
    )

    crawler.signals.connect(
        on_item_scraped,
        signal=signals.item_scraped,
    )

    process.crawl(crawler)
    process.start()

    stats = crawler.stats.get_stats()

    print("\n--- INTEGRATION TEST RESULTS ---")

    print("Accepted items:", len(accepted_items))

    print(
        "Dropped items:",
        stats.get("item_dropped_count", 0),
    )

    print(
        "Duplicates:",
        stats.get("pipeline/duplicates/dropped", 0),
    )

    print(
        "Validation rejected:",
        stats.get("pipeline/validation/dropped", 0),
    )

    print(
        "Cleaning processed:",
        stats.get("pipeline/cleaning/processed", 0),
    )

    assert len(accepted_items) == 2

    assert stats.get("item_scraped_count") == 2

    assert stats.get("item_dropped_count") == 3

    assert stats.get(
        "pipeline/duplicates/dropped"
    ) == 1

    assert stats.get(
        "pipeline/validation/dropped"
    ) == 2

    assert stats.get(
        "pipeline/cleaning/processed"
    ) == 5

    assert stats.get("log_count/ERROR", 0) == 0

    assert stats.get("finish_reason") == "finished"

    by_title = {
        item["title"]: item
        for item in accepted_items
    }

    assert by_title["test news"]["summary"] == (
        "test summary"
    )

    assert by_title["test laptop"]["price"] == 999.99

    assert by_title["test laptop"]["rating"] == 4.5

    print("REAL SCRAPY PIPELINE TEST PASSED")


if __name__ == "__main__":
    main()