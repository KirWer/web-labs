import asyncio

from unittest.mock import AsyncMock, MagicMock

import pytest

from webscraper.spiders.ecommerce import EcommerceSpider


pytestmark = pytest.mark.unit


@pytest.fixture
def spider():

    spider = EcommerceSpider(
        category="laptops",
        stores="webscraper",
    )

    spider.crawler = MagicMock()

    return spider


@pytest.fixture
def page():

    page = MagicMock()

    page.is_closed.return_value = False

    page.close = AsyncMock()

    return page


def test_catalog_error_closes_page(spider, page):

    page.content = AsyncMock(
        side_effect=RuntimeError("Test rendering error")
    )

    response = MagicMock()

    response.meta = {
        "playwright_page": page,
    }

    async def run():

        return [
            item
            async for item in spider.parse_catalog(
                response,
                "webscraper",
                "laptops",
            )
        ]

    items = asyncio.run(run())

    assert items == []

    page.close.assert_awaited_once()

    spider.crawler.stats.inc_value.assert_any_call(
        "ecommerce/webscraper/errors"
    )


def test_request_error_closes_page(spider, page):

    failure = MagicMock()

    failure.request.url = "https://example.com/catalog"

    failure.request.meta = {
        "playwright_page": page,
    }

    failure.getErrorMessage.return_value = (
        "Test request error"
    )

    asyncio.run(spider.handle_error(failure))

    page.close.assert_awaited_once()

    spider.crawler.stats.inc_value.assert_any_call(
        "ecommerce/request_errors"
    )


def test_request_error_without_page(spider):

    failure = MagicMock()

    failure.request.url = "https://example.com/catalog"

    failure.request.meta = {}

    failure.getErrorMessage.return_value = (
        "Browser page unavailable"
    )

    asyncio.run(spider.handle_error(failure))

    spider.crawler.stats.inc_value.assert_any_call(
        "ecommerce/request_errors"
    )


def test_already_closed_page(spider, page):

    page.is_closed.return_value = True

    failure = MagicMock()

    failure.request.url = "https://example.com/catalog"

    failure.request.meta = {
        "playwright_page": page,
    }

    failure.getErrorMessage.return_value = (
        "Test request error"
    )

    asyncio.run(spider.handle_error(failure))

    page.close.assert_not_awaited()


def test_empty_catalog_closes_page(spider, page):

    page.content = AsyncMock(
        return_value="<html><body></body></html>"
    )

    response = MagicMock()

    response.meta = {
        "playwright_page": page,
    }

    async def run():

        return [
            item
            async for item in spider.parse_catalog(
                response,
                "webscraper",
                "laptops",
            )
        ]

    items = asyncio.run(run())

    assert items == []

    page.close.assert_awaited_once()