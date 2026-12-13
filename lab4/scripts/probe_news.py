import scrapy

from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings


class NewsProbeSpider(scrapy.Spider):
    name = "news_probe"

    allowed_domains = ["habr.com"]

    start_urls = [
        "https://habr.com/ru/articles/"
    ]

    def parse(self, response):
        print("\n--- NEWS SOURCE PROBE ---")

        print("HTTP status:", response.status)
        print("Response URL:", response.url)
        print("HTML size:", len(response.body))

        print(
            "Page title:",
            response.css("title::text").get(),
        )

        cards = response.css(
            "article.tm-articles-list__item"
        )

        print("Article cards:", len(cards))

        print(
            "Article elements:",
            len(response.css("article")),
        )

        for index, card in enumerate(cards[:3], 1):
            print(f"\n--- ARTICLE {index} ---")

            print(
                "Title:",
                card.css(
                    "h2 a span::text"
                ).get(),
            )

            print(
                "URL:",
                card.css(
                    "h2 a::attr(href)"
                ).get(),
            )

            print(
                "Date:",
                card.css(
                    "time::attr(datetime)"
                ).get(),
            )

            summary = card.css(
                ".article-formatted-body"
            ).xpath(
                ".//text()"
            ).getall()

            summary = " ".join(
                text.strip()
                for text in summary
                if text.strip()
            )

            print("Summary:", summary[:300])

        print(
            "\nPagination links:",
            response.css(
                'a[href*="/page"]::attr(href)'
            ).getall()[:10],
        )

        print("\nNEWS SOURCE PROBE FINISHED")


def main():
    settings = get_project_settings()

    process = CrawlerProcess(settings)
    process.crawl(NewsProbeSpider)
    process.start()


if __name__ == "__main__":
    main()