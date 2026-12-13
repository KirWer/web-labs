import pytest
import scrapy

from webscraper.items import NewsItem, ProductItem


pytestmark = pytest.mark.unit


NEWS_FIELDS = {
    "title",
    "date",
    "url",
    "summary",
    "source",
    "collected_at",
}


PRODUCT_FIELDS = {
    "title",
    "price",
    "currency",
    "rating",
    "url",
    "description",
    "category",
    "store",
    "collected_at",
}


class TestNewsItem:

    def test_inheritance(self):
        assert issubclass(NewsItem, scrapy.Item)

    def test_fields(self):
        assert set(NewsItem.fields) == NEWS_FIELDS

    def test_field_count(self):
        assert len(NewsItem.fields) == 6

    def test_create_empty_item(self):
        item = NewsItem()

        assert len(item) == 0

    def test_create_complete_item(self):
        item = NewsItem(
            title="Test publication",
            date="2026-12-13",
            url="https://example.com/news/1",
            summary="Test summary",
            source="Habr",
            collected_at="2026-12-13T12:00:00+00:00",
        )

        assert set(item.keys()) == NEWS_FIELDS
        assert item["title"] == "Test publication"
        assert item["summary"] == "Test summary"

    @pytest.mark.parametrize(
        "field",
        sorted(NEWS_FIELDS),
    )
    def test_field_assignment(self, field):
        item = NewsItem()

        item[field] = "test"

        assert item[field] == "test"

    def test_unknown_field(self):
        item = NewsItem()

        with pytest.raises(KeyError):
            item["unknown"] = "value"


class TestProductItem:

    def test_inheritance(self):
        assert issubclass(ProductItem, scrapy.Item)

    def test_fields(self):
        assert set(ProductItem.fields) == PRODUCT_FIELDS

    def test_field_count(self):
        assert len(ProductItem.fields) == 9

    def test_create_empty_item(self):
        item = ProductItem()

        assert len(item) == 0

    def test_create_complete_item(self):
        item = ProductItem(
            title="Test laptop",
            price=999.99,
            currency="USD",
            rating=4.5,
            url="https://example.com/products/1",
            description="Test description",
            category="laptops",
            store="webscraper",
            collected_at="2026-12-13T12:00:00+00:00",
        )

        assert set(item.keys()) == PRODUCT_FIELDS
        assert item["price"] == 999.99
        assert item["rating"] == 4.5

    @pytest.mark.parametrize(
        "field",
        sorted(PRODUCT_FIELDS),
    )
    def test_field_assignment(self, field):
        item = ProductItem()

        item[field] = "test"

        assert item[field] == "test"

    def test_missing_rating(self):
        item = ProductItem(
            title="Test laptop",
            rating=None,
        )

        assert item["rating"] is None

    def test_unknown_field(self):
        item = ProductItem()

        with pytest.raises(KeyError):
            item["unknown"] = "value"