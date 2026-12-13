from collections import Counter
from http.server import BaseHTTPRequestHandler
from http.server import ThreadingHTTPServer
from threading import Thread

import scrapy

from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings


REQUEST_COUNTS = Counter()


class RetryTestHandler(BaseHTTPRequestHandler):

    def do_GET(self):

        REQUEST_COUNTS[self.path] += 1

        attempt = REQUEST_COUNTS[self.path]

        if self.path == "/retry-429":
            status = 429 if attempt <= 2 else 200

        elif self.path == "/retry-503":
            status = 503 if attempt <= 2 else 200

        else:
            status = 404

        body = f"HTTP {status}, attempt {attempt}"

        encoded = body.encode("utf-8")

        self.send_response(status)

        self.send_header(
            "Content-Type",
            "text/plain; charset=utf-8",
        )

        self.send_header(
            "Content-Length",
            str(len(encoded)),
        )

        self.end_headers()

        self.wfile.write(encoded)

    def log_message(self, format, *args):
        pass


class RetryTestSpider(scrapy.Spider):

    name = "retry_integration"

    def __init__(self, base_url, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.start_urls = [
            f"{base_url}/retry-429",
            f"{base_url}/retry-503",
        ]

        self.successful_responses = {}

    def parse(self, response):

        self.successful_responses[response.url] = {
            "status": response.status,
            "retry_times": response.meta.get(
                "retry_times", 0
            ),
        }


def main():

    REQUEST_COUNTS.clear()

    server = ThreadingHTTPServer(
        ("127.0.0.1", 0),
        RetryTestHandler,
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

        settings.set(
            "DOWNLOAD_HANDLERS",
            {
                "http": (
                    "scrapy.core.downloader.handlers."
                    "http11.HTTP11DownloadHandler"
                ),
            },
            priority="cmdline",
        )

        process = CrawlerProcess(settings)

        crawler = process.create_crawler(
            RetryTestSpider
        )

        process.crawl(
            crawler,
            base_url=base_url,
        )

        process.start()

        stats = crawler.stats.get_stats()

        responses = (
            crawler.spider.successful_responses
        )

        assert REQUEST_COUNTS["/retry-429"] == 3
        assert REQUEST_COUNTS["/retry-503"] == 3

        assert len(responses) == 2

        for response in responses.values():

            assert response["status"] == 200
            assert response["retry_times"] == 2

        assert stats.get("retry/count") == 4

        assert stats.get(
            "downloader/response_status_count/429"
        ) == 2

        assert stats.get(
            "downloader/response_status_count/503"
        ) == 2

        assert stats.get(
            "downloader/response_status_count/200"
        ) == 2

        assert stats.get(
            "retry/max_reached", 0
        ) == 0

        assert stats.get(
            "log_count/ERROR", 0
        ) == 0

        assert stats.get(
            "finish_reason"
        ) == "finished"

        print("\nRETRY INTEGRATION SUMMARY")

        print(
            "HTTP 429 attempts:",
            REQUEST_COUNTS["/retry-429"],
        )

        print(
            "HTTP 503 attempts:",
            REQUEST_COUNTS["/retry-503"],
        )

        print(
            "Total retries:",
            stats.get("retry/count"),
        )

        print(
            "Successful responses:",
            len(responses),
        )

        print(
            "Errors:",
            stats.get("log_count/ERROR", 0),
        )

        print("HTTP 429 RETRY PASSED")
        print("HTTP 503 RETRY PASSED")
        print("REAL SCRAPY RETRY TEST PASSED")

    finally:

        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


if __name__ == "__main__":
    main()