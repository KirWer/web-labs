import pytest

from webscraper.items import NewsItem, ProductItem
from webscraper.loaders import (
    clean_text,
    NewsLoader,
    ProductLoader,
)


pytestmark = pytest.mark.unit


class TestCleanText:

    @pytest.mark.parametrize(
        "value, expected",
        [
            ("Hello world", "Hello world"),
            ("  Hello world  ", "Hello world"),
            ("Hello    world", "Hello world"),
            ("Hello\nworld", "Hello world"),
            ("Hello\tworld", "Hello world"),
            ("<b>Hello</b>", "Hello"),
            ("<p>Hello world</p>", "Hello world"),
            ("Tom &amp; Jerry", "Tom & Jerry"),
            ("Hello&nbsp;world", "Hello world"),
            ("Привет мир", "Привет мир"),
            ("FranÃ§ais", "Français"),
            (123, "123"),
            (0, "0"),
            (None, None),
            ("", None),
            ("   ", None),
            ("<div></div>", None),
        ],
    )
    def test_clean_text(self, value, expected):
        assert clean_text(value) == expected

    def test_preserve_case(self):
        assert clean_text("HELLO World") == "HELLO World"

    def test_idempotence(self):
        value = "  <b>Hello</b>   world  "

        cleaned = clean_text(value)

        assert clean_text(cleaned) == cleaned


class TestNewsLoader:

    def test_item_type(self):
        loader = NewsLoader(item=NewsItem())

        assert isinstance(loader.load_item(), NewsItem)

    def test_title_cleaning(self):
        loader = NewsLoader(item=NewsItem())

        loader.add_value(
            "title",
            "  <b>Test News</b>  ",
        )

        item = loader.load_item()

        assert item["title"] == "Test News"

    def test_take_first_title(self):
        loader = NewsLoader(item=NewsItem())

        loader.add_value(
            "title",
            ["First title", "Second title"],
        )

        assert loader.load_item()["title"] == "First title"

    def test_summary_join(self):
        loader = NewsLoader(item=NewsItem())

        loader.add_value(
            "summary",
            ["<p>First part</p>", "  Second part  "],
        )

        assert (
            loader.load_item()["summary"]
            == "First part Second part"
        )

    def test_url_preservation(self):
        loader = NewsLoader(item=NewsItem())

        url = "https://example.com/news?id=1&lang=ru"

        loader.add_value("url", url)

        assert loader.load_item()["url"] == url

    def test_date_preservation(self):
        loader = NewsLoader(item=NewsItem())

        date = "2026-12-13T10:00:00+00:00"

        loader.add_value("date", date)

        assert loader.load_item()["date"] == date

    def test_collected_at_preservation(self):
        loader = NewsLoader(item=NewsItem())

        timestamp = "2026-12-13T12:00:00+00:00"

        loader.add_value("collected_at", timestamp)

        assert loader.load_item()["collected_at"] == timestamp

    def test_source_cleaning(self):
        loader = NewsLoader(item=NewsItem())

        loader.add_value("source", "  Habr  ")

        assert loader.load_item()["source"] == "Habr"

    def test_complete_item(self):
        loader = NewsLoader(item=NewsItem())

        values = {
            "title": "Test News",
            "date": "2026-12-13",
            "url": "https://example.com/news/1",
            "summary": "Test summary",
            "source": "Habr",
            "collected_at": "2026-12-13T12:00:00+00:00",
        }

        for field, value in values.items():
            loader.add_value(field, value)

        assert dict(loader.load_item()) == values


class TestProductLoader:

    def test_item_type(self):
        loader = ProductLoader(item=ProductItem())

        assert isinstance(loader.load_item(), ProductItem)

    def test_title_cleaning(self):
        loader = ProductLoader(item=ProductItem())

        loader.add_value(
            "title",
            "  <b>Test Laptop</b>  ",
        )

        assert loader.load_item()["title"] == "Test Laptop"

    @pytest.mark.parametrize(
        "price",
        [
            999.99,
            1000,
            "$999.99",
            "999,99",
        ],
    )
    def test_price_preservation(self, price):
        loader = ProductLoader(item=ProductItem())

        loader.add_value("price", price)

        assert loader.load_item()["price"] == price

    @pytest.mark.parametrize(
        "rating",
        [
            0,
            4.5,
            5,
            "4.5",
        ],
    )
    def test_rating_preservation(self, rating):
        loader = ProductLoader(item=ProductItem())

        loader.add_value("rating", rating)

        assert loader.load_item()["rating"] == rating

    def test_missing_rating(self):
        loader = ProductLoader(item=ProductItem())

        loader.add_value("title", "Test Laptop")

        item = loader.load_item()

        assert item.get("rating") is None

    def test_description_join(self):
        loader = ProductLoader(item=ProductItem())

        loader.add_value(
            "description",
            ["<b>Fast laptop</b>", "  16 GB RAM  "],
        )

        assert (
            loader.load_item()["description"]
            == "Fast laptop 16 GB RAM"
        )

    def test_url_preservation(self):
        loader = ProductLoader(item=ProductItem())

        url = "https://example.com/product?id=123"

        loader.add_value("url", url)

        assert loader.load_item()["url"] == url

    def test_currency_cleaning(self):
        loader = ProductLoader(item=ProductItem())

        loader.add_value("currency", "  USD  ")

        assert loader.load_item()["currency"] == "USD"

    def test_category_cleaning(self):
        loader = ProductLoader(item=ProductItem())

        loader.add_value("category", "  laptops  ")

        assert loader.load_item()["category"] == "laptops"

    def test_store_cleaning(self):
        loader = ProductLoader(item=ProductItem())

        loader.add_value("store", "  webscraper  ")

        assert loader.load_item()["store"] == "webscraper"

    def test_collected_at_preservation(self):
        loader = ProductLoader(item=ProductItem())

        timestamp = "2026-12-13T12:00:00+00:00"

        loader.add_value("collected_at", timestamp)

        assert loader.load_item()["collected_at"] == timestamp

    def test_complete_item(self):
        loader = ProductLoader(item=ProductItem())

        values = {
            "title": "Test Laptop",
            "price": 999.99,
            "currency": "USD",
            "rating": 4.5,
            "url": "https://example.com/product/1",
            "description": "Test description",
            "category": "laptops",
            "store": "webscraper",
            "collected_at": "2026-12-13T12:00:00+00:00",
        }

        for field, value in values.items():
            loader.add_value(field, value)

        assert dict(loader.load_item()) == values