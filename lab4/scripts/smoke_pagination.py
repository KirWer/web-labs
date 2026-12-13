from http.server import BaseHTTPRequestHandler
from http.server import ThreadingHTTPServer
from threading import Thread

from scrapy import signals
from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings

from webscraper.spiders.ecommerce import EcommerceSpider


HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Pagination Integration Test</title>
</head>
<body>

    <div id="catalog"></div>

    <div id="pagination">
        <button class="page" data-id="1">1</button>
        <button class="page" data-id="2">2</button>
        <button class="page" data-id="3">3</button>
    </div>

    <script>

        function renderPage(page) {

            const catalog = document.querySelector(
                "#catalog"
            );

            catalog.innerHTML = "";

            for (let i = 1; i <= 2; i++) {

                const id = (page - 1) * 2 + i;

                const card = document.createElement(
                    "div"
                );

                card.className = "thumbnail";

                card.innerHTML = `
                    <a class="title"
                       title="Test Laptop ${id}"
                       href="/product/${id}">
                        Test Laptop ${id}
                    </a>

                    <h4 class="price">
                        $${(id * 100).toFixed(2)}
                    </h4>

                    <p class="description">
                        Test product description ${id}
                    </p>

                    <span data-rating="4.5"></span>
                `;

                catalog.appendChild(card);
            }
        }

        document.querySelectorAll(
            "button.page"
        ).forEach(button => {

            button.addEventListener("click", () => {

                const page = Number(
                    button.dataset.id
                );

                setTimeout(() => {
                    renderPage(page);
                }, 300);

            });

        });

        setTimeout(() => {
            renderPage(1);
        }, 300);

    </script>

</body>
</html>
"""


class PaginationHandler(BaseHTTPRequestHandler):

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


class PaginationTestSpider(EcommerceSpider):

    name = "pagination_integration"

    allowed_domains = ["127.0.0.1"]

    def __init__(self, base_url, *args, **kwargs):

        self.webscraper_catalogs = {
            "laptops": f"{base_url}/catalog",
        }

        super().__init__(*args, **kwargs)

        self.page_closed = False

    async def parse_catalog(
        self,
        response,
        store,
        category,
    ):

        page = response.meta["playwright_page"]

        try:

            async for item in super().parse_catalog(
                response,
                store,
                category,
            ):

                yield item

        finally:

            self.page_closed = page.is_closed()


def main():

    server = ThreadingHTTPServer(
        ("127.0.0.1", 0),
        PaginationHandler,
    )

    thread = Thread(
        target=server.serve_forever,
        daemon=True,
    )

    thread.start()

    host, port = server.server_address

    base_url = f"http://{host}:{port}"

    collected_items = []

    def collect_item(item, response, spider):

        collected_items.append(dict(item))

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

        process = CrawlerProcess(settings)

        crawler = process.create_crawler(
            PaginationTestSpider
        )

        crawler.signals.connect(
            collect_item,
            signal=signals.item_scraped,
            weak=False,
        )

        process.crawl(
            crawler,
            base_url=base_url,
            category="laptops",
            stores="webscraper",
            max_pages=3,
        )

        process.start()

        stats = crawler.stats.get_stats()

        spider = crawler.spider

        assert len(collected_items) == 6

        urls = {
            item["url"]
            for item in collected_items
        }

        assert len(urls) == 6

        expected_urls = {
            f"{base_url}/product/{i}"
            for i in range(1, 7)
        }

        assert urls == expected_urls

        expected_titles = {
            f"test laptop {i}"
            for i in range(1, 7)
        }

        actual_titles = {
            item["title"]
            for item in collected_items
        }

        assert actual_titles == expected_titles

        for item in collected_items:

            product_id = int(
                item["url"].rsplit("/", 1)[-1]
            )

            assert item["title"] == (
                f"test laptop {product_id}"
            )

            assert item["price"] == (
                product_id * 100.0
            )

            assert item["rating"] == 4.5

            assert item["currency"] == "USD"

            assert item["category"] == "laptops"

            assert item["store"] == "webscraper"

            assert item["collected_at"]

        assert stats.get(
            "ecommerce/webscraper/pages"
        ) == 3

        assert stats.get(
            "ecommerce/webscraper/cards"
        ) == 6

        assert stats.get(
            "ecommerce/webscraper/yielded"
        ) == 6

        assert stats.get(
            "pipeline/cleaning/processed"
        ) == 6

        assert stats.get(
            "pipeline/validation/accepted"
        ) == 6

        assert stats.get(
            "pipeline/duplicates/unique"
        ) == 6

        assert stats.get(
            "item_scraped_count"
        ) == 6

        assert stats.get(
            "item_dropped_count", 0
        ) == 0

        assert stats.get(
            "ecommerce/webscraper/errors", 0
        ) == 0

        assert stats.get(
            "ecommerce/request_errors", 0
        ) == 0

        assert stats.get(
            "log_count/ERROR", 0
        ) == 0

        assert stats.get(
            "finish_reason"
        ) == "finished"

        assert spider.page_closed is True

        print("\nPAGINATION INTEGRATION SUMMARY")

        print(
            "Pages parsed:",
            stats.get("ecommerce/webscraper/pages"),
        )

        print(
            "Cards found:",
            stats.get("ecommerce/webscraper/cards"),
        )

        print(
            "Products collected:",
            len(collected_items),
        )

        print("Unique URLs:", len(urls))

        print(
            "Cleaning processed:",
            stats.get("pipeline/cleaning/processed"),
        )

        print(
            "Validation accepted:",
            stats.get("pipeline/validation/accepted"),
        )

        print(
            "Deduplication unique:",
            stats.get("pipeline/duplicates/unique"),
        )

        print(
            "Dropped items:",
            stats.get("item_dropped_count", 0),
        )

        print("Page closed:", spider.page_closed)

        print(
            "Errors:",
            stats.get("log_count/ERROR", 0),
        )

        print(
            "Finish reason:",
            stats.get("finish_reason"),
        )

        print("DYNAMIC PAGINATION TEST PASSED")
        print("PRODUCT VALIDATION TEST PASSED")
        print("PIPELINE CHAIN TEST PASSED")
        print("PAGE CLEANUP TEST PASSED")
        print("REAL ECOMMERCE PAGINATION TEST PASSED")

    finally:

        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


if __name__ == "__main__":
    main()