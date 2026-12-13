from http.server import BaseHTTPRequestHandler
from http.server import ThreadingHTTPServer
from threading import Thread

import scrapy

from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings
from scrapy_playwright.page import PageMethod


HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Playwright Integration Test</title>
</head>
<body>

    <h1>Dynamic Product Catalog</h1>

    <div id="catalog"></div>

    <script>

        const products = [
            {title: "Lenovo ThinkPad", price: 999.99},
            {title: "ASUS VivoBook", price: 749.50},
            {title: "MacBook Air", price: 1199.00}
        ];

        setTimeout(() => {

            const catalog = document.querySelector(
                "#catalog"
            );

            products.forEach(product => {

                const card = document.createElement(
                    "article"
                );

                card.className = "product-card";

                const title = document.createElement(
                    "h2"
                );

                title.className = "product-title";
                title.textContent = product.title;

                const price = document.createElement(
                    "span"
                );

                price.className = "product-price";
                price.textContent = product.price.toFixed(2);

                card.appendChild(title);
                card.appendChild(price);

                catalog.appendChild(card);

            });

            document.body.dataset.loaded = "true";

        }, 500);

    </script>

</body>
</html>
"""


class PlaywrightTestHandler(BaseHTTPRequestHandler):

    def do_GET(self):

        if self.path != "/catalog":

            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()

            return

        body = HTML.encode("utf-8")

        self.send_response(200)

        self.send_header(
            "Content-Type",
            "text/html; charset=utf-8",
        )

        self.send_header(
            "Content-Length",
            str(len(body)),
        )

        self.end_headers()

        self.wfile.write(body)

    def log_message(self, format, *args):
        pass


class PlaywrightTestSpider(scrapy.Spider):

    name = "playwright_integration"

    def __init__(self, base_url, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.catalog_url = f"{base_url}/catalog"

        self.static_count = None
        self.rendered_count = None

        self.products = []

        self.javascript_executed = False
        self.page_closed = False

    def start_requests(self):

        yield scrapy.Request(
            url=self.catalog_url,
            callback=self.parse_static,
            dont_filter=True,
        )

    def parse_static(self, response):

        assert response.status == 200

        self.static_count = len(
            response.css(".product-card")
        )

        self.logger.info(
            "Static HTML cards: %s",
            self.static_count,
        )

        yield scrapy.Request(
            url=self.catalog_url,
            callback=self.parse_rendered,
            errback=self.handle_error,
            dont_filter=True,
            meta={
                "playwright": True,
                "playwright_include_page": True,
                "playwright_page_methods": [
                    PageMethod(
                        "wait_for_selector",
                        'body[data-loaded="true"]',
                        timeout=10000,
                    ),
                ],
            },
        )

    async def parse_rendered(self, response):

        page = response.meta["playwright_page"]

        try:

            assert response.status == 200

            cards = response.css(".product-card")

            self.rendered_count = len(cards)

            self.javascript_executed = (
                response.css(
                    "body::attr(data-loaded)"
                ).get() == "true"
            )

            for card in cards:

                title = card.css(
                    ".product-title::text"
                ).get()

                price = float(
                    card.css(
                        ".product-price::text"
                    ).get()
                )

                self.products.append({
                    "title": title,
                    "price": price,
                })

            self.logger.info(
                "Rendered HTML cards: %s",
                self.rendered_count,
            )

        finally:

            await page.close()

            self.page_closed = page.is_closed()

    async def handle_error(self, failure):

        page = failure.request.meta.get(
            "playwright_page"
        )

        try:

            self.logger.error(
                "Playwright request failed: %s",
                failure.getErrorMessage(),
            )

        finally:

            if page is not None:

                if not page.is_closed():
                    await page.close()


def main():

    server = ThreadingHTTPServer(
        ("127.0.0.1", 0),
        PlaywrightTestHandler,
    )

    thread = Thread(
        target=server.serve_forever,
        daemon=True,
    )

    thread.start()

    host, port = server.server_address

    base_url = f"http://{host}:{port}"

    try:

        settings = get_project_settings()

        settings.set(
            "ROBOTSTXT_OBEY",
            False,
            priority="cmdline",
        )

        settings.set(
            "AUTOTHROTTLE_ENABLED",
            False,
            priority="cmdline",
        )

        settings.set(
            "DOWNLOAD_DELAY",
            0,
            priority="cmdline",
        )

        settings.set(
            "ITEM_PIPELINES",
            {},
            priority="cmdline",
        )

        process = CrawlerProcess(settings)

        crawler = process.create_crawler(
            PlaywrightTestSpider
        )

        process.crawl(
            crawler,
            base_url=base_url,
        )

        process.start()

        spider = crawler.spider

        stats = crawler.stats.get_stats()

        expected_products = [
            {
                "title": "Lenovo ThinkPad",
                "price": 999.99,
            },
            {
                "title": "ASUS VivoBook",
                "price": 749.50,
            },
            {
                "title": "MacBook Air",
                "price": 1199.00,
            },
        ]

        assert spider.static_count == 0

        assert spider.rendered_count == 3

        assert spider.javascript_executed is True

        assert spider.products == expected_products

        assert spider.page_closed is True

        assert stats.get(
            "playwright/browser_count", 0
        ) == 1

        assert stats.get(
            "playwright/page_count", 0
        ) == 1

        assert spider.page_closed is True

        assert stats.get(
            "log_count/ERROR", 0
        ) == 0

        assert stats.get(
            "finish_reason"
        ) == "finished"

        print("\nPLAYWRIGHT INTEGRATION SUMMARY")

        print(
            "Static HTML cards:",
            spider.static_count,
        )

        print(
            "Rendered HTML cards:",
            spider.rendered_count,
        )

        print(
            "JavaScript executed:",
            spider.javascript_executed,
        )

        print(
            "Products extracted:",
            len(spider.products),
        )

        print(
            "Browsers launched:",
            stats.get("playwright/browser_count"),
        )

        print(
            "Pages opened:",
            stats.get("playwright/page_count"),
        )

        print(
            "Pages closed:",
            int(spider.page_closed),
        )

        print(
            "Page closed:",
            spider.page_closed,
        )

        print(
            "Errors:",
            stats.get("log_count/ERROR", 0),
        )

        print(
            "Finish reason:",
            stats.get("finish_reason"),
        )

        print("STATIC HTML TEST PASSED")
        print("JAVASCRIPT RENDERING TEST PASSED")
        print("PRODUCT EXTRACTION TEST PASSED")
        print("PAGE CLEANUP TEST PASSED")
        print("REAL SCRAPY PLAYWRIGHT TEST PASSED")

    finally:

        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


if __name__ == "__main__":
    main()