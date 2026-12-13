import scrapy

from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings
from scrapy_playwright.page import PageMethod


class EcommerceProbeSpider(scrapy.Spider):
    name = "ecommerce_probe"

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
            "selector": ".thumbnail",
        },
        "demoblaze": {
            "url": "https://www.demoblaze.com/",
            "selector": "#tbodyid .card",
        },
    }

    def start_requests(self):
        for store, config in self.sources.items():
            yield scrapy.Request(
                url=config["url"],
                callback=self.parse_static,
                cb_kwargs={"store": store},
                errback=self.handle_error,
            )

    def parse_static(self, response, store):
        selector = self.sources[store]["selector"]

        print(f"\n--- {store.upper()} STATIC ---")
        print("HTTP status:", response.status)
        print("Response URL:", response.url)
        print("HTML size:", len(response.body))
        print("Static cards:", len(response.css(selector)))

        yield scrapy.Request(
            url=response.url,
            callback=self.parse_rendered,
            cb_kwargs={"store": store},
            errback=self.handle_error,
            dont_filter=True,
            meta={
                "playwright": True,
                "playwright_page_methods": [
                    PageMethod(
                        "wait_for_selector",
                        selector,
                        timeout=20000,
                    ),
                ],
            },
        )

    def parse_rendered(self, response, store):
        selector = self.sources[store]["selector"]

        cards = response.css(selector)

        print(f"\n--- {store.upper()} RENDERED ---")
        print("HTTP status:", response.status)
        print("Response URL:", response.url)
        print("HTML size:", len(response.body))
        print("Rendered cards:", len(cards))

        for index, card in enumerate(cards[:3], 1):
            print(f"\n--- PRODUCT {index} ---")

            if store == "webscraper":
                print(
                    "Title:",
                    card.css(
                        "a.title::attr(title)"
                    ).get()
                    or card.css("a.title::text").get(),
                )

                print(
                    "Price:",
                    card.css(".price::text").get(),
                )

                print(
                    "URL:",
                    card.css(
                        "a.title::attr(href)"
                    ).get(),
                )

                print(
                    "Description:",
                    card.css(
                        ".description::text"
                    ).get(),
                )

                print(
                    "Rating:",
                    card.css(
                        "[data-rating]::attr(data-rating)"
                    ).get(),
                )

            elif store == "demoblaze":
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
                    "URL:",
                    card.css(
                        ".card-title a::attr(href)"
                    ).get(),
                )

                print(
                    "Description:",
                    card.css(
                        ".card-text::text"
                    ).get(),
                )

        print("\n--- PAGINATION ELEMENTS ---")

        elements = response.css(
            ".pagination a, "
            ".pagination button, "
            "#next2, "
            "#prev2"
        )

        for element in elements[:15]:
            print(element.get()[:500])

        print(f"\n{store.upper()} PROBE FINISHED")

    def handle_error(self, failure):
        self.logger.error(
            "Probe failed for %s: %s",
            failure.request.url,
            failure.getErrorMessage(),
        )


def main():
    settings = get_project_settings()

    process = CrawlerProcess(settings)
    process.crawl(EcommerceProbeSpider)
    process.start()


if __name__ == "__main__":
    main()