from pathlib import Path
from datetime import datetime

import pytest
import scrapy

from scrapy.http import HtmlResponse
from scrapy.exceptions import DropItem
from scrapy_playwright.page import PageMethod

from webscraper.items import ProductItem
from webscraper.spiders.ecommerce import EcommerceSpider
from webscraper.pipelines import (
    CleaningPipeline,
    ValidationPipeline,
    DuplicationPipeline,
)


pytestmark = pytest.mark.unit

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def ecommerce_spider_factory(spider):

    def create(**kwargs):
        instance = EcommerceSpider(**kwargs)
        instance.crawler = spider.crawler
        return instance

    return create


@pytest.fixture
def ecommerce_spider(ecommerce_spider_factory):
    return ecommerce_spider_factory()


@pytest.fixture
def webscraper_response():
    return HtmlResponse(
        url=(
            "https://webscraper.io/test-sites/"
            "e-commerce/ajax/computers/laptops"
        ),
        body=(
            FIXTURES / "webscraper_page.html"
        ).read_bytes(),
        encoding="utf-8",
    )


@pytest.fixture
def demoblaze_response():
    return HtmlResponse(
        url="https://www.demoblaze.com/",
        body=(
            FIXTURES / "demoblaze_page.html"
        ).read_bytes(),
        encoding="utf-8",
    )


def extract_webscraper_products(spider, response):
    products = []

    for card in response.css(".thumbnail"):
        item = spider.extract_product(
            card,
            response,
            "webscraper",
            "laptops",
        )

        if item is not None:
            products.append(item)

    return products


def extract_demoblaze_products(spider, response):
    products = []

    for card in response.css("#tbodyid .card"):
        item = spider.extract_product(
            card,
            response,
            "demoblaze",
            "laptops",
        )

        if item is not None:
            products.append(item)

    return products


class TestEcommerceConfiguration:

    def test_inheritance(self):
        assert issubclass(
            EcommerceSpider,
            scrapy.Spider,
        )

    def test_spider_name(self):
        assert EcommerceSpider.name == "ecommerce"

    def test_allowed_domains(self):
        assert set(EcommerceSpider.allowed_domains) == {
            "webscraper.io",
            "demoblaze.com",
        }

    def test_default_arguments(self):
        spider = EcommerceSpider()

        assert spider.category == "all"
        assert spider.stores == [
            "webscraper",
            "demoblaze",
        ]
        assert spider.max_pages == 20

    def test_custom_arguments(self):
        spider = EcommerceSpider(
            category="НОУТБУКИ",
            stores="demoblaze",
            max_pages="2",
        )

        assert spider.category == "laptops"
        assert spider.stores == ["demoblaze"]
        assert spider.max_pages == 2

    @pytest.mark.parametrize(
        "kwargs",
        [
            {"category": "unknown"},
            {"stores": "unknown"},
            {"stores": "wildberries,ozon"},
            {"max_pages": 0},
            {"max_pages": -1},
            {"max_pages": "invalid"},
            {
                "category": "tablets",
                "stores": "demoblaze",
            },
            {
                "category": "monitors",
                "stores": "webscraper",
            },
        ],
    )
    def test_invalid_arguments(self, kwargs):
        with pytest.raises(ValueError):
            EcommerceSpider(**kwargs)


class TestCatalogSelection:

    @pytest.mark.parametrize(
        "category, stores, expected",
        [
            ("all", "all", 6),
            ("electronics", "all", 6),
            ("laptops", "all", 2),
            ("phones", "all", 2),
            ("tablets", "all", 1),
            ("monitors", "all", 1),
            ("all", "webscraper", 3),
            ("all", "demoblaze", 3),
            ("laptops", "webscraper", 1),
            ("laptops", "demoblaze", 1),
            ("ноутбуки", "all", 2),
            ("смартфоны", "all", 2),
        ],
    )
    def test_catalog_count(
        self,
        category,
        stores,
        expected,
    ):
        spider = EcommerceSpider(
            category=category,
            stores=stores,
        )

        assert len(
            list(spider.get_catalogs())
        ) == expected

    def test_webscraper_categories(self):
        spider = EcommerceSpider(
            stores="webscraper"
        )

        catalogs = list(spider.get_catalogs())

        assert {
            category
            for _, category, _ in catalogs
        } == {
            "laptops",
            "phones",
            "tablets",
        }

    def test_demoblaze_categories(self):
        spider = EcommerceSpider(
            stores="demoblaze"
        )

        catalogs = list(spider.get_catalogs())

        assert {
            category
            for _, category, _ in catalogs
        } == {
            "laptops",
            "phones",
            "monitors",
        }

    def test_store_filter(self):
        spider = EcommerceSpider(
            stores="webscraper"
        )

        assert all(
            store == "webscraper"
            for store, _, _ in spider.get_catalogs()
        )

    def test_category_filter(self):
        spider = EcommerceSpider(
            category="laptops"
        )

        assert all(
            category == "laptops"
            for _, category, _ in spider.get_catalogs()
        )

    def test_unique_catalogs(self, ecommerce_spider):
        catalogs = list(
            ecommerce_spider.get_catalogs()
        )

        assert len(catalogs) == len(set(catalogs))


class TestStartRequests:

    def test_request_count(self, ecommerce_spider):
        requests = list(
            ecommerce_spider.start_requests()
        )

        assert len(requests) == 6

    def test_request_types(self, ecommerce_spider):
        requests = list(
            ecommerce_spider.start_requests()
        )

        assert all(
            isinstance(request, scrapy.Request)
            for request in requests
        )

    def test_playwright_enabled(self, ecommerce_spider):
        for request in ecommerce_spider.start_requests():
            assert request.meta["playwright"] is True

    def test_include_page(self, ecommerce_spider):
        for request in ecommerce_spider.start_requests():
            assert (
                request.meta["playwright_include_page"]
                is True
            )

    def test_page_methods(self, ecommerce_spider):
        for request in ecommerce_spider.start_requests():
            methods = request.meta[
                "playwright_page_methods"
            ]

            assert len(methods) == 1

            assert isinstance(
                methods[0],
                PageMethod,
            )

            assert methods[0].method == (
                "wait_for_selector"
            )

    def test_callbacks(self, ecommerce_spider):
        for request in ecommerce_spider.start_requests():
            assert request.callback == (
                ecommerce_spider.parse_catalog
            )

    def test_errbacks(self, ecommerce_spider):
        for request in ecommerce_spider.start_requests():
            assert request.errback == (
                ecommerce_spider.handle_error
            )

    def test_callback_arguments(self, ecommerce_spider):
        for request in ecommerce_spider.start_requests():
            assert set(request.cb_kwargs) == {
                "store",
                "category",
            }

    def test_demoblaze_dont_filter(
        self,
        ecommerce_spider,
    ):
        for request in ecommerce_spider.start_requests():
            if request.cb_kwargs["store"] == "demoblaze":
                assert request.dont_filter is True

    def test_webscraper_duplicate_filter(
        self,
        ecommerce_spider,
    ):
        for request in ecommerce_spider.start_requests():
            if request.cb_kwargs["store"] == "webscraper":
                assert request.dont_filter is False


class TestWebScraperExtraction:

    def test_extracted_count(
        self,
        ecommerce_spider,
        webscraper_response,
    ):
        items = extract_webscraper_products(
            ecommerce_spider,
            webscraper_response,
        )

        assert len(items) == 3

    def test_product_item_type(
        self,
        ecommerce_spider,
        webscraper_response,
    ):
        items = extract_webscraper_products(
            ecommerce_spider,
            webscraper_response,
        )

        assert items

        assert all(
            isinstance(item, ProductItem)
            for item in items
        )

    def test_title_attribute(
        self,
        ecommerce_spider,
        webscraper_response,
    ):
        items = extract_webscraper_products(
            ecommerce_spider,
            webscraper_response,
        )

        assert items[0]["title"] == "Lenovo ThinkPad"

    def test_title_fallback(
        self,
        ecommerce_spider,
        webscraper_response,
    ):
        items = extract_webscraper_products(
            ecommerce_spider,
            webscraper_response,
        )

        assert items[1]["title"] == "ASUS VivoBook"

    def test_price_extraction(
        self,
        ecommerce_spider,
        webscraper_response,
    ):
        items = extract_webscraper_products(
            ecommerce_spider,
            webscraper_response,
        )

        assert items[0]["price"] == "$999.99"
        assert items[1]["price"] == "$749.50"

    def test_explicit_rating(
        self,
        ecommerce_spider,
        webscraper_response,
    ):
        items = extract_webscraper_products(
            ecommerce_spider,
            webscraper_response,
        )

        assert items[0]["rating"] == "4.5"

    def test_stars_without_explicit_rating(
        self,
        ecommerce_spider,
        webscraper_response,
    ):
        items = extract_webscraper_products(
            ecommerce_spider,
            webscraper_response,
        )

        assert items[1].get("rating") is None

    def test_absolute_url(
        self,
        ecommerce_spider,
        webscraper_response,
    ):
        items = extract_webscraper_products(
            ecommerce_spider,
            webscraper_response,
        )

        assert items[0]["url"] == (
            "https://webscraper.io/test-sites/"
            "e-commerce/ajax/product/101"
        )

    def test_description(
        self,
        ecommerce_spider,
        webscraper_response,
    ):
        items = extract_webscraper_products(
            ecommerce_spider,
            webscraper_response,
        )

        assert items[0]["description"] == (
            "Intel Core i5, 16 GB RAM, 512 GB SSD"
        )

    def test_currency(
        self,
        ecommerce_spider,
        webscraper_response,
    ):
        items = extract_webscraper_products(
            ecommerce_spider,
            webscraper_response,
        )

        assert all(
            item["currency"] == "USD"
            for item in items
        )

    def test_category_and_store(
        self,
        ecommerce_spider,
        webscraper_response,
    ):
        items = extract_webscraper_products(
            ecommerce_spider,
            webscraper_response,
        )

        for item in items:
            assert item["category"] == "laptops"
            assert item["store"] == "webscraper"

    @pytest.mark.parametrize("index", [2, 3])
    def test_missing_fields(
        self,
        ecommerce_spider,
        webscraper_response,
        index,
    ):
        card = webscraper_response.css(
            ".thumbnail"
        )[index]

        item = ecommerce_spider.extract_product(
            card,
            webscraper_response,
            "webscraper",
            "laptops",
        )

        assert item is None

    def test_skipped_statistics(
        self,
        ecommerce_spider,
        webscraper_response,
    ):
        extract_webscraper_products(
            ecommerce_spider,
            webscraper_response,
        )

        assert ecommerce_spider.crawler.stats.get_value(
            "ecommerce/skipped_missing_fields"
        ) == 2

    def test_collected_at(
        self,
        ecommerce_spider,
        webscraper_response,
    ):
        items = extract_webscraper_products(
            ecommerce_spider,
            webscraper_response,
        )

        for item in items:
            timestamp = datetime.fromisoformat(
                item["collected_at"]
            )

            assert timestamp.tzinfo is not None


class TestDemoblazeExtraction:

    def test_extracted_count(
        self,
        ecommerce_spider,
        demoblaze_response,
    ):
        items = extract_demoblaze_products(
            ecommerce_spider,
            demoblaze_response,
        )

        assert len(items) == 3

    def test_titles(
        self,
        ecommerce_spider,
        demoblaze_response,
    ):
        items = extract_demoblaze_products(
            ecommerce_spider,
            demoblaze_response,
        )

        assert [
            item["title"]
            for item in items
        ] == [
            "Sony Vaio i5",
            "Sony Vaio i7",
            "MacBook Air",
        ]

    def test_prices(
        self,
        ecommerce_spider,
        demoblaze_response,
    ):
        items = extract_demoblaze_products(
            ecommerce_spider,
            demoblaze_response,
        )

        assert [
            item["price"]
            for item in items
        ] == [
            "$790",
            "$790",
            "$700",
        ]

    def test_absolute_url(
        self,
        ecommerce_spider,
        demoblaze_response,
    ):
        items = extract_demoblaze_products(
            ecommerce_spider,
            demoblaze_response,
        )

        assert items[0]["url"] == (
            "https://www.demoblaze.com/"
            "prod.html?idp_=8"
        )

    def test_missing_ratings(
        self,
        ecommerce_spider,
        demoblaze_response,
    ):
        items = extract_demoblaze_products(
            ecommerce_spider,
            demoblaze_response,
        )

        assert all(
            item.get("rating") is None
            for item in items
        )

    def test_description(
        self,
        ecommerce_spider,
        demoblaze_response,
    ):
        items = extract_demoblaze_products(
            ecommerce_spider,
            demoblaze_response,
        )

        assert items[0]["description"] == (
            "Intel Core i5 laptop with 8 GB RAM."
        )

    def test_category_store_currency(
        self,
        ecommerce_spider,
        demoblaze_response,
    ):
        items = extract_demoblaze_products(
            ecommerce_spider,
            demoblaze_response,
        )

        for item in items:
            assert item["category"] == "laptops"
            assert item["store"] == "demoblaze"
            assert item["currency"] == "USD"

    def test_missing_price(
        self,
        ecommerce_spider,
        demoblaze_response,
    ):
        card = demoblaze_response.css(
            "#tbodyid .card"
        )[3]

        item = ecommerce_spider.extract_product(
            card,
            demoblaze_response,
            "demoblaze",
            "laptops",
        )

        assert item is None

    def test_skipped_statistics(
        self,
        ecommerce_spider,
        demoblaze_response,
    ):
        extract_demoblaze_products(
            ecommerce_spider,
            demoblaze_response,
        )

        assert ecommerce_spider.crawler.stats.get_value(
            "ecommerce/skipped_missing_fields"
        ) == 1


class TestPaginationSelector:

    def test_empty_previous_links(self):
        selector = EcommerceSpider.new_link_selector(
            "a.title",
            [],
        )

        assert selector == "a.title[href]"

    def test_single_previous_link(self):
        selector = EcommerceSpider.new_link_selector(
            "a.title",
            ["/product/1"],
        )

        assert selector == (
            'a.title[href]:not([href="/product/1"])'
        )

    def test_multiple_previous_links(self):
        selector = EcommerceSpider.new_link_selector(
            "a.title",
            ["/product/1", "/product/2"],
        )

        assert selector.count(":not(") == 2

    def test_selector_excludes_old_links(
        self,
        webscraper_response,
    ):
        selector = EcommerceSpider.new_link_selector(
            "a.title",
            [
                "/test-sites/e-commerce/ajax/product/101",
                "/test-sites/e-commerce/ajax/product/102",
            ],
        )

        links = webscraper_response.css(
            selector + "::attr(href)"
        ).getall()

        assert links == [
            "/test-sites/e-commerce/ajax/product/103"
        ]


class TestEcommercePipelineChain:

    def test_webscraper_pipeline(
        self,
        ecommerce_spider,
        webscraper_response,
    ):
        items = extract_webscraper_products(
            ecommerce_spider,
            webscraper_response,
        )

        cleaning = CleaningPipeline()
        validation = ValidationPipeline()
        duplication = DuplicationPipeline()

        duplication.open_spider(ecommerce_spider)

        accepted = []
        dropped = 0

        for item in items:
            try:
                item = cleaning.process_item(
                    item,
                    ecommerce_spider,
                )

                item = validation.process_item(
                    item,
                    ecommerce_spider,
                )

                item = duplication.process_item(
                    item,
                    ecommerce_spider,
                )

                accepted.append(item)

            except DropItem:
                dropped += 1

        assert len(accepted) == 2
        assert dropped == 1

        assert accepted[0]["title"] == "lenovo thinkpad"
        assert accepted[0]["price"] == 999.99
        assert accepted[0]["rating"] == 4.5
        assert accepted[1]["rating"] is None

    def test_demoblaze_pipeline(
        self,
        ecommerce_spider,
        demoblaze_response,
    ):
        items = extract_demoblaze_products(
            ecommerce_spider,
            demoblaze_response,
        )

        cleaning = CleaningPipeline()
        validation = ValidationPipeline()
        duplication = DuplicationPipeline()

        duplication.open_spider(ecommerce_spider)

        accepted = []

        for item in items:
            item = cleaning.process_item(
                item,
                ecommerce_spider,
            )

            item = validation.process_item(
                item,
                ecommerce_spider,
            )

            item = duplication.process_item(
                item,
                ecommerce_spider,
            )

            accepted.append(item)

        assert len(accepted) == 3

        assert accepted[0]["title"] == "sony vaio i5"
        assert accepted[0]["price"] == 790.0

        assert all(
            item["rating"] is None
            for item in accepted
        )