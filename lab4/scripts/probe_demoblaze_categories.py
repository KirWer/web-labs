import asyncio

import scrapy

from parsel import Selector
from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings
from scrapy_playwright.page import PageMethod


class DemoblazeCategoryProbe(scrapy.Spider):
    name = "demoblaze_category_probe"

    allowed_domains = ["demoblaze.com"]

    categories = {
        "phones": "phone",
        "laptops": "notebook",
        "monitors": "monitor",
    }

    def start_requests(self):
        yield scrapy.Request(
            url="https://www.demoblaze.com/",
            callback=self.parse_categories,
            errback=self.handle_error,
            meta={
                "playwright": True,
                "playwright_include_page": True,
                "playwright_page_methods": [
                    PageMethod(
                        "wait_for_selector",
                        "#tbodyid .card",
                        timeout=20000,
                    ),
                ],
            },
        )

    async def parse_categories(self, response):
        page = response.meta["playwright_page"]

        try:
            for category, handler in self.categories.items():
                await asyncio.sleep(2)

                button = page.locator(
                    f'a[onclick="byCat(\'{handler}\')"]'
                )

                # Wait for the category AJAX response.
                async with page.expect_response(
                    lambda r: (
                        "/bycat" in r.url.lower()
                        and r.request.method == "POST"
                    ),
                    timeout=20000,
                ) as response_info:
                    await button.click(timeout=10000)

                api_response = await response_info.value

                assert api_response.ok, (
                    f"Category request failed: {category}"
                )

                payload = await api_response.json()

                expected_ids = {
                    str(product["id"])
                    for product in payload["Items"]
                }

                assert expected_ids, (
                    f"Empty category: {category}"
                )

                # Wait until rendered cards match
                # the products returned by the site.
                actual_ids = set()

                for _ in range(100):
                    html = await page.content()
                    selector = Selector(text=html)

                    links = selector.css(
                        "#tbodyid .card-title a::attr(href)"
                    ).getall()

                    actual_ids = {
                        link.split("idp_=")[-1]
                        for link in links
                        if "idp_=" in link
                    }

                    if actual_ids == expected_ids:
                        break

                    await asyncio.sleep(0.2)

                assert actual_ids == expected_ids, (
                    f"Category DOM mismatch: {category}"
                )

                cards = selector.css("#tbodyid .card")

                print(f"\n--- {category.upper()} ---")
                print("HTTP status:", api_response.status)
                print("Products:", len(cards))
                print("Product IDs:", sorted(actual_ids))

                for card in cards:
                    print(
                        "Title:",
                        card.css(
                            ".card-title a::text"
                        ).get(),
                    )

                    print(
                        "Price:",
                        card.css("h5::text").get(),
                    )

                print(
                    f"{category.upper()} CATEGORY PASSED"
                )

            print(
                "\nDEMOBLAZE CATEGORY SWITCHING PASSED"
            )

        finally:
            if not page.is_closed():
                await page.close()

    async def handle_error(self, failure):
        page = failure.request.meta.get(
            "playwright_page"
        )

        try:
            self.logger.error(
                "Category probe failed: %s",
                failure.getErrorMessage(),
            )

        finally:
            if page is not None:
                if not page.is_closed():
                    await page.close()


def main():
    settings = get_project_settings()

    process = CrawlerProcess(settings)
    process.crawl(DemoblazeCategoryProbe)
    process.start()


if __name__ == "__main__":
    main()