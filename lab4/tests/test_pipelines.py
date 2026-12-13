import inspect
from datetime import datetime

import pytest

from scrapy.exceptions import DropItem

from webscraper.pipelines import (
    CleaningPipeline,
    ValidationPipeline,
    DuplicationPipeline,
    normalize_number,
    normalize_date,
    valid_url,
)


pytestmark = pytest.mark.unit


class TestPipelineSignatures:

    @pytest.mark.parametrize(
        "pipeline_class",
        [
            CleaningPipeline,
            ValidationPipeline,
            DuplicationPipeline,
        ],
    )
    def test_process_item_signature(self, pipeline_class):
        signature = inspect.signature(
            pipeline_class.process_item
        )

        assert list(signature.parameters) == [
            "self",
            "item",
            "spider",
        ]


class TestNormalizeNumber:

    @pytest.mark.parametrize(
        "value, expected",
        [
            (100, 100.0),
            (999.99, 999.99),
            (0, 0.0),
            ("100", 100.0),
            ("999.99", 999.99),
            ("999,99", 999.99),
            ("$999.99", 999.99),
            ("1 299,99", 1299.99),
            ("1\u00a0299,99", 1299.99),
            ("4.5", 4.5),
            ("-100", -100.0),
        ],
    )
    def test_valid_numbers(self, value, expected):
        assert normalize_number(value) == pytest.approx(
            expected
        )

    @pytest.mark.parametrize(
        "value",
        [
            None,
            "",
            "abc",
            "unknown",
            True,
            False,
            float("nan"),
            float("inf"),
            float("-inf"),
        ],
    )
    def test_invalid_numbers(self, value):
        assert normalize_number(value) is None


class TestNormalizeDate:

    @pytest.mark.parametrize(
        "value, expected",
        [
            ("2026-12-13", "2026-12-13"),
            (
                "2026-12-13T10:00:00+00:00",
                "2026-12-13",
            ),
            (
                "2026-12-13T10:00:00Z",
                "2026-12-13",
            ),
            (
                "2026-12-13T01:00:00+03:00",
                "2026-12-12",
            ),
        ],
    )
    def test_valid_dates(self, value, expected):
        assert normalize_date(value) == expected


class TestValidURL:

    @pytest.mark.parametrize(
        "url",
        [
            "https://example.com",
            "http://example.com",
            "https://example.com/news/1",
            "https://example.com?id=1",
        ],
    )
    def test_valid_urls(self, url):
        assert valid_url(url)

    @pytest.mark.parametrize(
        "url",
        [
            "",
            None,
            "example.com",
            "ftp://example.com",
            "javascript:alert(1)",
            "https://",
            "https://example.com/a b",
        ],
    )
    def test_invalid_urls(self, url):
        assert not valid_url(url)


class TestCleaningPipeline:

    def test_clean_news(
        self,
        spider,
        news_item,
        cleaned_news_item,
    ):
        pipeline = CleaningPipeline()

        result = pipeline.process_item(
            news_item,
            spider,
        )

        assert dict(result) == dict(cleaned_news_item)

    def test_clean_product(
        self,
        spider,
        product_item,
        cleaned_product_item,
    ):
        pipeline = CleaningPipeline()

        result = pipeline.process_item(
            product_item,
            spider,
        )

        assert dict(result) == dict(cleaned_product_item)

    def test_missing_rating(self, spider, product_item):
        product_item.pop("rating")

        result = CleaningPipeline().process_item(
            product_item,
            spider,
        )

        assert result["rating"] is None

    def test_invalid_rating(self, spider, product_item):
        product_item["rating"] = "invalid"

        with pytest.raises(DropItem):
            CleaningPipeline().process_item(
                product_item,
                spider,
            )

    def test_remove_url_fragment(self, spider, news_item):
        news_item["url"] = (
            "https://example.com/news/1#comments"
        )

        result = CleaningPipeline().process_item(
            news_item,
            spider,
        )

        assert result["url"] == (
            "https://example.com/news/1"
        )

    def test_generate_collected_at(self, spider, news_item):
        news_item.pop("collected_at")

        result = CleaningPipeline().process_item(
            news_item,
            spider,
        )

        timestamp = datetime.fromisoformat(
            result["collected_at"]
        )

        assert timestamp.tzinfo is not None

    def test_cleaning_statistics(self, spider, news_item):
        CleaningPipeline().process_item(
            news_item,
            spider,
        )

        assert spider.crawler.stats.get_value(
            "pipeline/cleaning/processed"
        ) == 1


class TestValidationPipeline:

    def test_valid_news(self, spider, cleaned_news_item):
        result = ValidationPipeline().process_item(
            cleaned_news_item,
            spider,
        )

        assert result is cleaned_news_item

    def test_valid_product(
        self,
        spider,
        cleaned_product_item,
    ):
        result = ValidationPipeline().process_item(
            cleaned_product_item,
            spider,
        )

        assert result is cleaned_product_item

    @pytest.mark.parametrize(
        "field",
        [
            "title",
            "date",
            "url",
            "summary",
            "source",
            "collected_at",
        ],
    )
    def test_missing_news_fields(
        self,
        spider,
        cleaned_news_item,
        field,
    ):
        cleaned_news_item.pop(field)

        with pytest.raises(DropItem):
            ValidationPipeline().process_item(
                cleaned_news_item,
                spider,
            )

    @pytest.mark.parametrize(
        "field",
        [
            "title",
            "price",
            "currency",
            "url",
            "category",
            "store",
            "collected_at",
        ],
    )
    def test_missing_product_fields(
        self,
        spider,
        cleaned_product_item,
        field,
    ):
        cleaned_product_item.pop(field)

        with pytest.raises(DropItem):
            ValidationPipeline().process_item(
                cleaned_product_item,
                spider,
            )

    @pytest.mark.parametrize(
        "price",
        [
            0,
            -100,
            None,
            float("nan"),
            float("inf"),
        ],
    )
    def test_invalid_price(
        self,
        spider,
        cleaned_product_item,
        price,
    ):
        cleaned_product_item["price"] = price

        with pytest.raises(DropItem):
            ValidationPipeline().process_item(
                cleaned_product_item,
                spider,
            )

    @pytest.mark.parametrize(
        "rating",
        [
            -1,
            5.1,
            10,
            float("nan"),
            float("inf"),
        ],
    )
    def test_invalid_rating(
        self,
        spider,
        cleaned_product_item,
        rating,
    ):
        cleaned_product_item["rating"] = rating

        with pytest.raises(DropItem):
            ValidationPipeline().process_item(
                cleaned_product_item,
                spider,
            )

    @pytest.mark.parametrize(
        "rating",
        [None, 0, 4.5, 5],
    )
    def test_valid_rating(
        self,
        spider,
        cleaned_product_item,
        rating,
    ):
        cleaned_product_item["rating"] = rating

        result = ValidationPipeline().process_item(
            cleaned_product_item,
            spider,
        )

        assert result["rating"] == rating

    def test_invalid_news_date(
        self,
        spider,
        cleaned_news_item,
    ):
        cleaned_news_item["date"] = "invalid-date"

        with pytest.raises(DropItem):
            ValidationPipeline().process_item(
                cleaned_news_item,
                spider,
            )

    def test_invalid_url(
        self,
        spider,
        cleaned_news_item,
    ):
        cleaned_news_item["url"] = "invalid-url"

        with pytest.raises(DropItem):
            ValidationPipeline().process_item(
                cleaned_news_item,
                spider,
            )

    def test_invalid_currency(
        self,
        spider,
        cleaned_product_item,
    ):
        cleaned_product_item["currency"] = "US"

        with pytest.raises(DropItem):
            ValidationPipeline().process_item(
                cleaned_product_item,
                spider,
            )

    def test_naive_timestamp(
        self,
        spider,
        cleaned_news_item,
    ):
        cleaned_news_item["collected_at"] = (
            "2026-12-13T12:00:00"
        )

        with pytest.raises(DropItem):
            ValidationPipeline().process_item(
                cleaned_news_item,
                spider,
            )

    def test_accepted_statistics(
        self,
        spider,
        cleaned_news_item,
    ):
        ValidationPipeline().process_item(
            cleaned_news_item,
            spider,
        )

        assert spider.crawler.stats.get_value(
            "pipeline/validation/accepted"
        ) == 1

    def test_dropped_statistics(
        self,
        spider,
        cleaned_news_item,
    ):
        cleaned_news_item["summary"] = ""

        with pytest.raises(DropItem):
            ValidationPipeline().process_item(
                cleaned_news_item,
                spider,
            )

        assert spider.crawler.stats.get_value(
            "pipeline/validation/dropped"
        ) == 1


class TestDuplicationPipeline:

    def test_first_item(
        self,
        spider,
        cleaned_news_item,
    ):
        pipeline = DuplicationPipeline()
        pipeline.open_spider(spider)

        result = pipeline.process_item(
            cleaned_news_item,
            spider,
        )

        assert result is cleaned_news_item

    def test_duplicate_news(
        self,
        spider,
        cleaned_news_item,
    ):
        pipeline = DuplicationPipeline()
        pipeline.open_spider(spider)

        pipeline.process_item(
            cleaned_news_item,
            spider,
        )

        with pytest.raises(DropItem):
            pipeline.process_item(
                cleaned_news_item.copy(),
                spider,
            )

    def test_duplicate_product(
        self,
        spider,
        cleaned_product_item,
    ):
        pipeline = DuplicationPipeline()
        pipeline.open_spider(spider)

        pipeline.process_item(
            cleaned_product_item,
            spider,
        )

        with pytest.raises(DropItem):
            pipeline.process_item(
                cleaned_product_item.copy(),
                spider,
            )

    def test_different_urls(
        self,
        spider,
        cleaned_news_item,
    ):
        pipeline = DuplicationPipeline()
        pipeline.open_spider(spider)

        second = cleaned_news_item.copy()
        second["url"] = "https://example.com/news/2"

        pipeline.process_item(
            cleaned_news_item,
            spider,
        )

        result = pipeline.process_item(
            second,
            spider,
        )

        assert result is second

    def test_different_item_types(
        self,
        spider,
        cleaned_news_item,
        cleaned_product_item,
    ):
        pipeline = DuplicationPipeline()
        pipeline.open_spider(spider)

        cleaned_product_item["url"] = (
            cleaned_news_item["url"]
        )

        pipeline.process_item(
            cleaned_news_item,
            spider,
        )

        result = pipeline.process_item(
            cleaned_product_item,
            spider,
        )

        assert result is cleaned_product_item

    def test_reset_seen_items(
        self,
        spider,
        cleaned_news_item,
    ):
        pipeline = DuplicationPipeline()
        pipeline.open_spider(spider)

        pipeline.process_item(
            cleaned_news_item,
            spider,
        )

        pipeline.open_spider(spider)

        result = pipeline.process_item(
            cleaned_news_item,
            spider,
        )

        assert result is cleaned_news_item

    def test_duplicate_statistics(
        self,
        spider,
        cleaned_news_item,
    ):
        pipeline = DuplicationPipeline()
        pipeline.open_spider(spider)

        pipeline.process_item(
            cleaned_news_item,
            spider,
        )

        with pytest.raises(DropItem):
            pipeline.process_item(
                cleaned_news_item.copy(),
                spider,
            )

        assert spider.crawler.stats.get_value(
            "pipeline/duplicates/unique"
        ) == 1

        assert spider.crawler.stats.get_value(
            "pipeline/duplicates/dropped"
        ) == 1


class TestPipelineChain:

    def test_news_chain(
        self,
        spider,
        news_item,
        cleaned_news_item,
    ):
        duplication = DuplicationPipeline()
        duplication.open_spider(spider)

        result = CleaningPipeline().process_item(
            news_item,
            spider,
        )

        result = ValidationPipeline().process_item(
            result,
            spider,
        )

        result = duplication.process_item(
            result,
            spider,
        )

        assert dict(result) == dict(cleaned_news_item)

    def test_product_chain(
        self,
        spider,
        product_item,
        cleaned_product_item,
    ):
        duplication = DuplicationPipeline()
        duplication.open_spider(spider)

        result = CleaningPipeline().process_item(
            product_item,
            spider,
        )

        result = ValidationPipeline().process_item(
            result,
            spider,
        )

        result = duplication.process_item(
            result,
            spider,
        )

        assert dict(result) == dict(cleaned_product_item)