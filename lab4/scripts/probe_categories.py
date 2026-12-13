import scrapy

from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings
from scrapy_playwright.page import PageMethod


class CategoryProbeSpider(scrapy.Spider):
    name = "category_probe"

    allowed_domains = [
        "webscraper.io",
        "demoblaze.com",
    ]

    def start_requests(self):
        base_url = (
            "https://webscraper.io/test-sites/"
            "e-commerce/ajax"
        )

        catalogs = {
            "phones": f"{base_url}/phones/touch",
            "tablets": f"{base_url}/computers/tablets",
        }

        for category, url in catalogs.items():
            yield scrapy.Request(
                url=url,
                callback=self.parse_webscraper,
                cb_kwargs={"category": category},
                errback=self.handle_error,
                meta={
                    "playwright": True,
                    "playwright_page_methods": [
                        PageMethod(
                            "wait_for_selector",
                            ".thumbnail",
                            timeout=20000,
                        ),
                    ],
                },
            )

        yield scrapy.Request(
            url="https://www.demoblaze.com/",
            callback=self.parse_demoblaze,
            errback=self.handle_error,
            meta={
                "playwright": True,
                "playwright_page_methods": [
                    PageMethod(
                        "wait_for_selector",
                        "#tbodyid .card",
                        timeout=20000,
                    ),
                ],
            },
        )

    def parse_webscraper(
        self,
        response,
        category,
    ):
        cards = response.css(".thumbnail")

        print(
            f"\n--- WEBSCRAPER: "
            f"{category.upper()} ---"
        )

        print("HTTP status:", response.status)
        print("URL:", response.url)
        print("Products:", len(cards))

        for card in cards[:3]:
            print(
                "Title:",
                card.css(
                    "a.title::attr(title)"
                ).get(),
            )

            print(
                "Price:",
                card.css(".price::text").get(),
            )

        print(
            "Pagination:",
            response.css(
                "button.page::attr(data-id)"
            ).getall(),
        )

        if cards:
            print(
                f"WEBSCRAPER {category.upper()} PASSED"
            )

    def parse_demoblaze(self, response):
        print("\n--- DEMOBLAZE CATEGORIES ---")

        elements = response.css(
            "a[onclick*='byCat']"
        )

        for element in elements:
            print("HTML:", element.get())

            print(
                "Category:",
                element.css("::text").get(),
            )

            print(
                "Handler:",
                element.attrib.get("onclick"),
            )

        print("Category elements:", len(elements))

        if elements:
            print("DEMOBLAZE CATEGORY MENU FOUND")

    def handle_error(self, failure):
        self.logger.error(
            "Category probe failed: %s: %s",
            failure.request.url,
            failure.getErrorMessage(),
        )


def main():
    settings = get_project_settings()

    process = CrawlerProcess(settings)
    process.crawl(CategoryProbeSpider)
    process.start()


if __name__ == "__main__":
    main()