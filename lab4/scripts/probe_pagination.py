import json

import scrapy

from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings
from scrapy_playwright.page import PageMethod


class PaginationProbeSpider(scrapy.Spider):
    name = "pagination_probe"

    allowed_domains = [
        "webscraper.io",
        "demoblaze.com",
    ]

    sources = {
        "webscraper": {
            "url": (
                "https://webscraper.io/test-sites/"
                "e-commerce/ajax/computers/laptops"
            ),
            "cards": ".thumbnail",
            "links": "a.title",
            "next": "button.page[data-id='2']",
        },
        "demoblaze": {
            "url": "https://www.demoblaze.com/",
            "cards": "#tbodyid .card",
            "links": ".card-title a",
            "next": "#next2",
        },
    }

    def start_requests(self):
        for store, config in self.sources.items():
            yield scrapy.Request(
                config["url"],
                callback=self.parse_first_page,
                cb_kwargs={"store": store},
                errback=self.handle_error,
                meta={
                    "playwright": True,
                    "playwright_page_methods": [
                        PageMethod(
                            "wait_for_selector",
                            config["cards"],
                            timeout=20000,
                        ),
                    ],
                },
            )

    def print_ratings(self, cards):
        for card in cards:
            title = card.css(
                "a.title::attr(title)"
            ).get()

            rating = len(
                card.css(".ratings .ws-icon-star")
            )

            icons = card.css(
                ".ratings span.ws-icon::attr(class)"
            ).getall()

            print(
                f"Title: {title} | "
                f"Rating: {rating} | "
                f"Icons: {icons}"
            )

    def parse_first_page(self, response, store):
        config = self.sources[store]

        cards = response.css(config["cards"])

        links = response.css(
            config["links"] + "::attr(href)"
        ).getall()

        print(f"\n--- {store.upper()} PAGE 1 ---")
        print("Cards:", len(cards))
        print("Product links:", links)

        if store == "webscraper":
            print("\n--- RATINGS PAGE 1 ---")
            self.print_ratings(cards)

            print(
                "\nPagination buttons:",
                response.css(
                    "button.page::attr(data-id)"
                ).getall(),
            )

        if not links:
            self.logger.error(
                "No product links found: %s",
                store,
            )
            return

        # Select a product link that was not
        # present on the previous page.
        new_link_selector = (
            config["links"] + "[href]"
        )

        for link in links:
            new_link_selector += (
                f":not([href={json.dumps(link)}])"
            )

        yield scrapy.Request(
            config["url"],
            callback=self.parse_second_page,
            cb_kwargs={
                "store": store,
                "first_links": links,
            },
            errback=self.handle_error,
            dont_filter=True,
            meta={
                "playwright": True,
                "playwright_page_methods": [
                    PageMethod(
                        "wait_for_selector",
                        config["cards"],
                        timeout=20000,
                    ),
                    PageMethod(
                        "click",
                        config["next"],
                    ),
                    PageMethod(
                        "wait_for_selector",
                        new_link_selector,
                        state="visible",
                        timeout=20000,
                    ),
                ],
            },
        )

    def parse_second_page(
        self,
        response,
        store,
        first_links,
    ):
        config = self.sources[store]

        cards = response.css(config["cards"])

        links = response.css(
            config["links"] + "::attr(href)"
        ).getall()

        new_links = set(links) - set(first_links)

        print(f"\n--- {store.upper()} PAGE 2 ---")
        print("Cards:", len(cards))
        print("Product links:", links)
        print("New products:", len(new_links))

        assert links, "Second page is empty"

        assert new_links, (
            "Pagination did not load new products"
        )

        if store == "webscraper":
            print("\n--- RATINGS PAGE 2 ---")
            self.print_ratings(cards)

        print(
            f"{store.upper()} PAGINATION PASSED"
        )

    def handle_error(self, failure):
        self.logger.error(
            "Pagination probe failed: %s: %s",
            failure.request.url,
            failure.getErrorMessage(),
        )


def main():
    settings = get_project_settings()

    process = CrawlerProcess(settings)
    process.crawl(PaginationProbeSpider)
    process.start()


if __name__ == "__main__":
    main()