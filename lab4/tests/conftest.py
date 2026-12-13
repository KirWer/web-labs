from types import SimpleNamespace

import pytest

from scrapy import Spider
from scrapy.crawler import Crawler
from scrapy.settings import Settings
from scrapy.statscollectors import MemoryStatsCollector

from webscraper.items import NewsItem, ProductItem


@pytest.fixture
def spider():
    """Create a test spider with real Scrapy statistics."""

    settings = Settings({
        "STATS_DUMP": False,
    })

    crawler = Crawler(Spider, settings)

    crawler.stats = MemoryStatsCollector(crawler)

    test_spider = Spider(name="test_spider")

    test_spider.crawler = crawler

    return test_spider


@pytest.fixture
def news_item():
    """Create a valid news item before cleaning."""

    return NewsItem(
        title="  <b>TEST NEWS</b>  ",
        date="2026-12-13T10:00:00+00:00",
        url="https://example.com/news/1",
        summary="  <p>TEST   SUMMARY</p>  ",
        source="Habr",
        collected_at="2026-12-13T12:00:00+00:00",
    )


@pytest.fixture
def product_item():
    """Create a valid product item before cleaning."""

    return ProductItem(
        title="  <b>TEST LAPTOP</b>  ",
        price="$999.99",
        currency="usd",
        rating="4.5",
        url="https://example.com/products/1",
        description="  FAST   LAPTOP  ",
        category="LAPTOPS",
        store="WebScraper",
        collected_at="2026-12-13T12:00:00+00:00",
    )


@pytest.fixture
def cleaned_news_item():
    """Create a normalized news item."""

    return NewsItem(
        title="test news",
        date="2026-12-13",
        url="https://example.com/news/1",
        summary="test summary",
        source="habr",
        collected_at="2026-12-13T12:00:00+00:00",
    )


@pytest.fixture
def cleaned_product_item():
    """Create a normalized product item."""

    return ProductItem(
        title="test laptop",
        price=999.99,
        currency="USD",
        rating=4.5,
        url="https://example.com/products/1",
        description="fast laptop",
        category="laptops",
        store="webscraper",
        collected_at="2026-12-13T12:00:00+00:00",
    )