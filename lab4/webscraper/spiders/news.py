import re

from datetime import datetime, timedelta, timezone

import scrapy

from webscraper.items import NewsItem
from webscraper.loaders import NewsLoader, clean_text


class NewsSpider(scrapy.Spider):
    """Collect articles from server-rendered Habr pages."""

    name = "news"

    allowed_domains = ["habr.com"]

    start_urls = [
        "https://habr.com/ru/articles/"
    ]

    custom_settings = {
        "CLOSESPIDER_ITEMCOUNT": 120,
    }

    def __init__(
        self,
        keywords="",
        days=7,
        max_pages=30,
        limit=120,
        *args,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)

        self.keywords = [
            keyword.strip().casefold()
            for keyword in str(keywords).split(",")
            if keyword.strip()
        ]

        self.days = int(days)
        self.max_pages = int(max_pages)
        self.limit = int(limit)

        if self.days < 1:
            raise ValueError("days must be positive")

        if self.max_pages < 1:
            raise ValueError("max_pages must be positive")

        if self.limit < 1:
            raise ValueError("limit must be positive")

        self.cutoff = (
            datetime.now(timezone.utc)
            - timedelta(days=self.days)
        )

        self.pages_parsed = 0
        self.seen_urls = set()

    @classmethod
    def from_crawler(cls, crawler, *args, **kwargs):
        spider = super().from_crawler(
            crawler,
            *args,
            **kwargs,
        )

        crawler.settings.set(
            "CLOSESPIDER_ITEMCOUNT",
            spider.limit,
            priority="spider",
        )

        return spider

    def matches_keywords(self, title, summary):
        """Check whether at least one keyword matches."""

        if not self.keywords:
            return True

        text = f"{title} {summary}".casefold()

        return any(
            keyword in text
            for keyword in self.keywords
        )

    def parse(self, response):
        self.pages_parsed += 1

        self.crawler.stats.inc_value(
            "news/pages_parsed"
        )

        cards = response.css(
            "article.tm-articles-list__item"
        )

        self.logger.info(
            "Page %s: found %s articles",
            self.pages_parsed,
            len(cards),
        )

        self.crawler.stats.inc_value(
            "news/articles_found",
            len(cards),
        )

        if not cards:
            self.logger.warning(
                "No article cards found: %s",
                response.url,
            )
            return

        for card in cards:
            title = clean_text(
                card.css(
                    "h2 a span::text"
                ).get()
            )

            relative_url = card.css(
                "h2 a::attr(href)"
            ).get()

            raw_date = card.css(
                "time::attr(datetime)"
            ).get()

            summary_parts = card.css(
                ".article-formatted-body"
            ).xpath(
                ".//text()"
            ).getall()

            summary = clean_text(
                " ".join(summary_parts)
            )

            if not all(
                [
                    title,
                    relative_url,
                    raw_date,
                    summary,
                ]
            ):
                self.crawler.stats.inc_value(
                    "news/skipped_missing_fields"
                )
                continue

            try:
                published = datetime.fromisoformat(
                    raw_date.replace("Z", "+00:00")
                )

                if published.tzinfo is None:
                    published = published.replace(
                        tzinfo=timezone.utc
                    )

                published = published.astimezone(
                    timezone.utc
                )

            except (ValueError, TypeError):
                self.crawler.stats.inc_value(
                    "news/skipped_invalid_date"
                )
                continue

            if published < self.cutoff:
                self.crawler.stats.inc_value(
                    "news/skipped_old"
                )
                continue

            if not self.matches_keywords(
                title,
                summary,
            ):
                self.crawler.stats.inc_value(
                    "news/skipped_keywords"
                )
                continue

            url = response.urljoin(relative_url)

            if url in self.seen_urls:
                self.crawler.stats.inc_value(
                    "news/skipped_duplicates"
                )
                continue

            self.seen_urls.add(url)

            loader = NewsLoader(
                item=NewsItem()
            )

            loader.add_value("title", title)
            loader.add_value("url", url)
            loader.add_value("date", raw_date)
            loader.add_value("summary", summary)
            loader.add_value("source", "Habr")

            loader.add_value(
                "collected_at",
                datetime.now(
                    timezone.utc
                ).isoformat(),
            )

            self.crawler.stats.inc_value(
                "news/items_yielded"
            )

            yield loader.load_item()

        if self.pages_parsed >= self.max_pages:
            self.logger.info(
                "Maximum page count reached: %s",
                self.max_pages,
            )
            return

        current_match = re.search(
            r"/page(\d+)/?",
            response.url,
        )

        current_page = (
            int(current_match.group(1))
            if current_match
            else 1
        )

        next_page = current_page + 1

        pagination_links = response.css(
            'a[href*="/page"]::attr(href)'
        ).getall()

        for link in pagination_links:
            match = re.search(
                r"/page(\d+)/?",
                link,
            )

            if match and int(match.group(1)) == next_page:
                yield response.follow(
                    link,
                    callback=self.parse,
                )
                break

        else:
            self.logger.info(
                "Next page not found: %s",
                next_page,
            )