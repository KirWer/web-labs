import asyncio
import json
from webscraper.stores import normalize_stores
from datetime import datetime, timezone

import scrapy

from parsel import Selector
from scrapy_playwright.page import PageMethod

from webscraper.categories import normalize_category
from webscraper.items import ProductItem
from webscraper.loaders import ProductLoader


class EcommerceSpider(scrapy.Spider):
    """Collect products from JavaScript-driven demo stores."""

    name = "ecommerce"

    allowed_domains = [
        "webscraper.io",
        "demoblaze.com",
    ]

    sources = {
        "webscraper": {
            "cards": ".thumbnail",
            "links": "a.title",
        },
        "demoblaze": {
            "cards": "#tbodyid .card",
            "links": ".card-title a",
        },
    }

    webscraper_catalogs = {
        "laptops": (
            "https://webscraper.io/test-sites/"
            "e-commerce/ajax/computers/laptops"
        ),
        "phones": (
            "https://webscraper.io/test-sites/"
            "e-commerce/ajax/phones/touch"
        ),
        "tablets": (
            "https://webscraper.io/test-sites/"
            "e-commerce/ajax/computers/tablets"
        ),
    }

    demoblaze_categories = {
        "phones": "phone",
        "laptops": "notebook",
        "monitors": "monitor",
    }

    def __init__(
            self,
            category="all",
            stores="all",
            max_pages=20,
            *args,
            **kwargs,
    ):
        super().__init__(*args, **kwargs)

        self.category = normalize_category(category)
        self.stores = normalize_stores(stores)
        self.max_pages = int(max_pages)

        if self.max_pages < 1:
            raise ValueError(
                "max_pages must be positive"
            )

        if not list(self.get_catalogs()):
            raise ValueError(
                f"No catalogs for category "
                f"{self.category!r} in selected stores: "
                f"{', '.join(self.stores)}"
            )
    def get_catalogs(self):
        if "webscraper" in self.stores:
            for category, url in self.webscraper_catalogs.items():
                if self.category in (
                    "all",
                    "electronics",
                    category,
                ):
                    yield "webscraper", category, url

        if "demoblaze" in self.stores:
            for category in self.demoblaze_categories:
                if self.category in (
                    "all",
                    "electronics",
                    category,
                ):
                    yield (
                        "demoblaze",
                        category,
                        "https://www.demoblaze.com/",
                    )
    def start_requests(self):
        catalogs = list(self.get_catalogs())

        if not catalogs:
            raise ValueError(
                f"No catalogs for category: "
                f"{self.category}"
            )

        self.logger.info(
            "Selected category: %s",
            self.category,
        )

        self.logger.info(
            "Selected catalogs: %s",
            len(catalogs),
        )

        for store, category, url in catalogs:
            config = self.sources[store]

            self.logger.info(
                "Selected catalog: %s / %s",
                store,
                category,
            )

            yield scrapy.Request(
                url=url,
                callback=self.parse_catalog,
                cb_kwargs={
                    "store": store,
                    "category": category,
                },
                errback=self.handle_error,

                # Demoblaze categories share one URL.
                dont_filter=(store == "demoblaze"),

                meta={
                    "playwright": True,
                    "playwright_include_page": True,
                    "playwright_page_methods": [
                        PageMethod(
                            "wait_for_selector",
                            config["cards"],
                            timeout=20000,
                        ),
                    ],
                },
            )

    def extract_product(
        self,
        card,
        response,
        store,
        category,
    ):
        if store == "webscraper":
            title = (
                card.css(
                    "a.title::attr(title)"
                ).get()
                or card.css(
                    "a.title::text"
                ).get()
            )

            price = card.css(
                ".price::text"
            ).get()

            relative_url = card.css(
                "a.title::attr(href)"
            ).get()

            description = " ".join(
                card.css(".description")
                .xpath(".//text()")
                .getall()
            )

            rating = card.css(
                "[data-rating]::attr(data-rating)"
            ).get()

        else:
            title = card.css(
                ".card-title a::text"
            ).get()

            price = card.css(
                "h5::text"
            ).get()

            relative_url = card.css(
                ".card-title a::attr(href)"
            ).get()

            description = " ".join(
                card.css(".card-text")
                .xpath(".//text()")
                .getall()
            )

            rating = None

        if not all([
            title,
            price,
            relative_url,
        ]):
            self.crawler.stats.inc_value(
                "ecommerce/skipped_missing_fields"
            )

            return None

        loader = ProductLoader(
            item=ProductItem()
        )

        loader.add_value("title", title)
        loader.add_value("price", price)
        loader.add_value("currency", "USD")

        if rating is not None:
            loader.add_value("rating", rating)

        loader.add_value(
            "url",
            response.urljoin(relative_url),
        )

        loader.add_value(
            "description",
            description,
        )

        loader.add_value(
            "category",
            category,
        )

        loader.add_value(
            "store",
            store,
        )

        loader.add_value(
            "collected_at",
            datetime.now(
                timezone.utc
            ).isoformat(),
        )

        return loader.load_item()

    @staticmethod
    def new_link_selector(
        base_selector,
        previous_links,
    ):
        selector = base_selector + "[href]"

        for link in previous_links:
            selector += (
                f":not([href={json.dumps(link)}])"
            )

        return selector

    async def select_demoblaze_category(
        self,
        page,
        category,
    ):
        handler = self.demoblaze_categories[
            category
        ]

        button = page.locator(
            f'a[onclick="byCat(\'{handler}\')"]'
        )

        await asyncio.sleep(2)

        async with page.expect_response(
            lambda r: (
                "/bycat" in r.url.lower()
                and r.request.method == "POST"
            ),
            timeout=20000,
        ) as response_info:
            await button.click(timeout=10000)

        api_response = await response_info.value

        if not api_response.ok:
            raise RuntimeError(
                f"Category request failed: "
                f"{category}"
            )

        payload = await api_response.json()

        expected_ids = {
            str(product["id"])
            for product in payload["Items"]
        }

        if not expected_ids:
            raise RuntimeError(
                f"Empty category: {category}"
            )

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
                self.logger.info(
                    "Demoblaze category %s: "
                    "%s products confirmed",
                    category,
                    len(actual_ids),
                )

                return

            await asyncio.sleep(0.2)

        raise RuntimeError(
            f"Category DOM mismatch: {category}"
        )

    async def parse_catalog(
        self,
        response,
        store,
        category,
    ):
        page = response.meta["playwright_page"]

        config = self.sources[store]

        seen_pages = set()

        try:
            if store == "demoblaze":
                await self.select_demoblaze_category(
                    page,
                    category,
                )

            for page_number in range(
                1,
                self.max_pages + 1,
            ):
                html = await page.content()

                selector = Selector(text=html)

                cards = selector.css(
                    config["cards"]
                )

                links = selector.css(
                    config["links"] + "::attr(href)"
                ).getall()

                if not cards or not links:
                    self.logger.warning(
                        "%s / %s: empty page %s",
                        store,
                        category,
                        page_number,
                    )

                    break

                signature = tuple(sorted(links))

                if signature in seen_pages:
                    self.logger.warning(
                        "%s / %s: repeated page %s",
                        store,
                        category,
                        page_number,
                    )

                    break

                seen_pages.add(signature)

                self.crawler.stats.inc_value(
                    f"ecommerce/{store}/pages"
                )

                self.crawler.stats.inc_value(
                    f"ecommerce/{store}/cards",
                    len(cards),
                )

                self.crawler.stats.inc_value(
                    f"ecommerce/{store}/"
                    f"{category}/cards",
                    len(cards),
                )

                self.logger.info(
                    "%s / %s: page %s, products %s",
                    store,
                    category,
                    page_number,
                    len(cards),
                )

                for card in cards:
                    item = self.extract_product(
                        card,
                        response,
                        store,
                        category,
                    )

                    if item is not None:
                        self.crawler.stats.inc_value(
                            f"ecommerce/{store}/yielded"
                        )

                        yield item

                if page_number >= self.max_pages:
                    break

                # All products of a Demoblaze category
                # are displayed on a single page.
                if store == "demoblaze":
                    break

                next_selector = (
                    "button.page"
                    f"[data-id='{page_number + 1}']"
                )

                next_button = page.locator(
                    next_selector
                ).first

                if await next_button.count() == 0:
                    break

                if not await next_button.is_visible():
                    break

                if not await next_button.is_enabled():
                    break

                new_selector = self.new_link_selector(
                    config["links"],
                    links,
                )

                await asyncio.sleep(2)

                await next_button.click(
                    timeout=10000
                )

                await page.wait_for_selector(
                    new_selector,
                    state="visible",
                    timeout=20000,
                )

        except Exception:
            self.crawler.stats.inc_value(
                f"ecommerce/{store}/errors"
            )

            self.logger.exception(
                "Catalog processing failed: %s / %s",
                store,
                category,
            )

        finally:
            if not page.is_closed():
                await page.close()

    async def handle_error(self, failure):
        page = failure.request.meta.get(
            "playwright_page"
        )

        try:
            self.crawler.stats.inc_value(
                "ecommerce/request_errors"
            )

            self.logger.error(
                "Request failed: %s: %s",
                failure.request.url,
                failure.getErrorMessage(),
            )

        finally:
            if page is not None:
                if not page.is_closed():
                    await page.close()