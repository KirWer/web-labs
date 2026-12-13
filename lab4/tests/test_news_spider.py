from pathlib import Path
from datetime import datetime, timezone

import pytest
import scrapy

from scrapy.http import HtmlResponse

from webscraper.items import NewsItem
from webscraper.spiders.news import NewsSpider


pytestmark = pytest.mark.unit


FIXTURE_PATH = (
    Path(__file__).parent
    / "fixtures"
    / "news_page.html"
)


@pytest.fixture
def news_response():
    return HtmlResponse(
        url="https://habr.com/ru/articles/",
        body=FIXTURE_PATH.read_bytes(),
        encoding="utf-8",
    )


@pytest.fixture
def news_spider_factory(spider):

    def create(**kwargs):
        instance = NewsSpider(**kwargs)

        instance.crawler = spider.crawler

        instance.cutoff = datetime(
            2026, 12, 6,
            tzinfo=timezone.utc,
        )

        return instance

    return create


@pytest.fixture
def news_spider(news_spider_factory):
    return news_spider_factory()


def extract_items(results):
    return [
        result
        for result in results
        if isinstance(result, NewsItem)
    ]


def extract_requests(results):
    return [
        result
        for result in results
        if isinstance(result, scrapy.Request)
    ]


class TestNewsSpiderConfiguration:

    def test_spider_inheritance(self):
        assert issubclass(NewsSpider, scrapy.Spider)

    def test_spider_name(self):
        assert NewsSpider.name == "news"

    def test_allowed_domains(self):
        assert NewsSpider.allowed_domains == ["habr.com"]

    def test_start_urls(self):
        assert NewsSpider.start_urls == [
            "https://habr.com/ru/articles/"
        ]

    def test_default_arguments(self):
        spider = NewsSpider()

        assert spider.keywords == []
        assert spider.days == 7
        assert spider.max_pages == 30
        assert spider.limit == 120

    def test_custom_arguments(self):
        spider = NewsSpider(
            keywords="Python, AI",
            days="14",
            max_pages="5",
            limit="100",
        )

        assert spider.keywords == ["python", "ai"]
        assert spider.days == 14
        assert spider.max_pages == 5
        assert spider.limit == 100

    @pytest.mark.parametrize(
        "argument, value",
        [
            ("days", 0),
            ("days", -1),
            ("max_pages", 0),
            ("max_pages", -1),
            ("limit", 0),
            ("limit", -1),
        ],
    )
    def test_invalid_arguments(self, argument, value):
        with pytest.raises(ValueError):
            NewsSpider(**{argument: value})


class TestKeywordFiltering:

    @pytest.mark.parametrize(
        "keywords, title, summary, expected",
        [
            ("", "Any title", "Any summary", True),
            ("python", "Python tutorial", "", True),
            ("PYTHON", "python tutorial", "", True),
            ("python", "", "Learn Python", True),
            ("python,ai", "AI research", "", True),
            ("python,ai", "Other topic", "", False),
            ("ноутбуки", "Новые НОУТБУКИ", "", True),
            ("технологии", "", "Новые технологии", True),
            ("python", "Java tutorial", "", False),
            ("  python  ", "Python tutorial", "", True),
        ],
    )
    def test_keyword_matching(
        self,
        keywords,
        title,
        summary,
        expected,
    ):
        spider = NewsSpider(keywords=keywords)

        assert spider.matches_keywords(
            title,
            summary,
        ) is expected

    def test_empty_keywords_removed(self):
        spider = NewsSpider(
            keywords="python,, ai, "
        )

        assert spider.keywords == ["python", "ai"]


class TestNewsParsing:

    def test_valid_item_count(
        self,
        news_spider,
        news_response,
    ):
        results = list(
            news_spider.parse(news_response)
        )

        items = extract_items(results)

        assert len(items) == 2

    def test_item_types(
        self,
        news_spider,
        news_response,
    ):
        items = extract_items(
            list(news_spider.parse(news_response))
        )

        assert all(
            isinstance(item, NewsItem)
            for item in items
        )

    def test_required_fields(
        self,
        news_spider,
        news_response,
    ):
        items = extract_items(
            list(news_spider.parse(news_response))
        )

        required = {
            "title",
            "date",
            "url",
            "summary",
            "source",
            "collected_at",
        }

        for item in items:
            assert set(item.keys()) == required

            assert all(
                item[field]
                for field in required
            )

    def test_title_extraction(
        self,
        news_spider,
        news_response,
    ):
        items = extract_items(
            list(news_spider.parse(news_response))
        )

        assert items[0]["title"] == (
            "Разработка на Python"
        )

        assert items[1]["title"] == (
            "Искусственный интеллект"
        )

    def test_summary_extraction(
        self,
        news_spider,
        news_response,
    ):
        items = extract_items(
            list(news_spider.parse(news_response))
        )

        assert items[0]["summary"] == (
            "Современные технологии программирования."
        )

    def test_absolute_urls(
        self,
        news_spider,
        news_response,
    ):
        items = extract_items(
            list(news_spider.parse(news_response))
        )

        assert items[0]["url"] == (
            "https://habr.com/ru/articles/100001/"
        )

        assert items[1]["url"] == (
            "https://habr.com/ru/articles/100002/"
        )

    def test_date_extraction(
        self,
        news_spider,
        news_response,
    ):
        items = extract_items(
            list(news_spider.parse(news_response))
        )

        assert items[0]["date"] == (
            "2026-12-13T10:00:00Z"
        )

    def test_source_field(
        self,
        news_spider,
        news_response,
    ):
        items = extract_items(
            list(news_spider.parse(news_response))
        )

        assert all(
            item["source"] == "Habr"
            for item in items
        )

    def test_collected_at_timezone(
        self,
        news_spider,
        news_response,
    ):
        items = extract_items(
            list(news_spider.parse(news_response))
        )

        for item in items:
            timestamp = datetime.fromisoformat(
                item["collected_at"]
            )

            assert timestamp.tzinfo is not None

    def test_unique_urls(
        self,
        news_spider,
        news_response,
    ):
        items = extract_items(
            list(news_spider.parse(news_response))
        )

        urls = [item["url"] for item in items]

        assert len(urls) == len(set(urls))

    def test_skip_old_articles(
        self,
        news_spider,
        news_response,
    ):
        list(news_spider.parse(news_response))

        assert news_spider.crawler.stats.get_value(
            "news/skipped_old"
        ) == 1

    def test_skip_missing_fields(
        self,
        news_spider,
        news_response,
    ):
        list(news_spider.parse(news_response))

        assert news_spider.crawler.stats.get_value(
            "news/skipped_missing_fields"
        ) == 1

    def test_skip_invalid_date(
        self,
        news_spider,
        news_response,
    ):
        list(news_spider.parse(news_response))

        assert news_spider.crawler.stats.get_value(
            "news/skipped_invalid_date"
        ) == 1

    def test_skip_duplicates(
        self,
        news_spider,
        news_response,
    ):
        list(news_spider.parse(news_response))

        assert news_spider.crawler.stats.get_value(
            "news/skipped_duplicates"
        ) == 1

    def test_keyword_filter_during_parsing(
        self,
        news_spider_factory,
        news_response,
    ):
        spider = news_spider_factory(
            keywords="python"
        )

        items = extract_items(
            list(spider.parse(news_response))
        )

        assert len(items) == 1
        assert "Python" in items[0]["title"]

    def test_no_matching_keywords(
        self,
        news_spider_factory,
        news_response,
    ):
        spider = news_spider_factory(
            keywords="nonexistent_keyword"
        )

        items = extract_items(
            list(spider.parse(news_response))
        )

        assert items == []

    def test_empty_page(self, news_spider):
        response = HtmlResponse(
            url="https://habr.com/ru/articles/",
            body=b"<html><body></body></html>",
            encoding="utf-8",
        )

        assert list(news_spider.parse(response)) == []

    def test_statistics(
        self,
        news_spider,
        news_response,
    ):
        list(news_spider.parse(news_response))

        stats = news_spider.crawler.stats

        assert stats.get_value("news/pages_parsed") == 1
        assert stats.get_value("news/articles_found") == 6
        assert stats.get_value("news/items_yielded") == 2


class TestNewsPagination:

    def test_next_page_request(
        self,
        news_spider,
        news_response,
    ):
        requests = extract_requests(
            list(news_spider.parse(news_response))
        )

        assert len(requests) == 1

        assert requests[0].url == (
            "https://habr.com/ru/articles/page2/"
        )

    def test_next_page_callback(
        self,
        news_spider,
        news_response,
    ):
        requests = extract_requests(
            list(news_spider.parse(news_response))
        )

        assert requests[0].callback == news_spider.parse

    def test_max_pages_limit(
        self,
        news_spider_factory,
        news_response,
    ):
        spider = news_spider_factory(max_pages=1)

        results = list(spider.parse(news_response))

        assert len(extract_items(results)) == 2
        assert extract_requests(results) == []

    def test_second_page_pagination(
        self,
        news_spider,
        news_response,
    ):
        response = news_response.replace(
            url="https://habr.com/ru/articles/page2/"
        )

        requests = extract_requests(
            list(news_spider.parse(response))
        )

        assert len(requests) == 1

        assert requests[0].url == (
            "https://habr.com/ru/articles/page3/"
        )

    def test_no_next_page(
        self,
        news_spider,
        news_response,
    ):
        response = news_response.replace(
            url="https://habr.com/ru/articles/page3/"
        )

        requests = extract_requests(
            list(news_spider.parse(response))
        )

        assert requests == []

    def test_duplicates_between_pages(
        self,
        news_spider,
        news_response,
    ):
        first = extract_items(
            list(news_spider.parse(news_response))
        )

        second = extract_items(
            list(news_spider.parse(news_response))
        )

        assert len(first) == 2
        assert second == []