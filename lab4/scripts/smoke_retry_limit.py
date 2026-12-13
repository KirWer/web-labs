from collections import Counter
from http.server import BaseHTTPRequestHandler
from http.server import ThreadingHTTPServer
from threading import Thread

import scrapy

from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings


REQUEST_COUNTS = Counter()


class RetryLimitHandler(BaseHTTPRequestHandler):

    def do_GET(self):

        REQUEST_COUNTS[self.path] += 1

        if self.path == "/always-429":
            status = 429

        elif self.path == "/always-503":
            status = 503

        else:
            status = 404

        body = f"HTTP {status}".encode("utf-8")

        self.send_response(status)

        self.send_header(
            "Content-Type",
            "text/plain; charset=utf-8",
        )

        self.send_header(
            "Content-Length",
            str(len(body)),
        )

        self.end_headers()

        self.wfile.write(body)

    def log_message(self, format, *args):
        pass


class RetryLimitSpider(scrapy.Spider):

    name = "retry_limit_integration"

    handle_httpstatus_list = [429, 503]

    def __init__(self, base_url, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.start_urls = [
            f"{base_url}/always-429",
            f"{base_url}/always-503",
        ]

        self.final_responses = {}

    def parse(self, response):

        self.final_responses[response.status] = (
            response.meta.get("retry_times", 0)
        )


def main():

    REQUEST_COUNTS.clear()

    server = ThreadingHTTPServer(
        ("127.0.0.1", 0),
        RetryLimitHandler,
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

        retry_limit = settings.getint(
            "RETRY_TIMES"
        )

        assert retry_limit == 3

        process = CrawlerProcess(settings)

        crawler = process.create_crawler(
            RetryLimitSpider
        )

        process.crawl(
            crawler,
            base_url=base_url,
        )

        process.start()

        stats = crawler.stats.get_stats()

        responses = crawler.spider.final_responses

        expected_attempts = retry_limit + 1

        assert (
            REQUEST_COUNTS["/always-429"]
            == expected_attempts
        )

        assert (
            REQUEST_COUNTS["/always-503"]
            == expected_attempts
        )

        assert sum(REQUEST_COUNTS.values()) == 8

        assert responses == {
            429: 3,
            503: 3,
        }

        assert stats.get("retry/count") == 6

        assert stats.get("retry/max_reached") == 2

        assert stats.get(
            "downloader/response_status_count/429"
        ) == 4

        assert stats.get(
            "downloader/response_status_count/503"
        ) == 4

        assert stats.get(
            "downloader/response_status_count/200",
            0,
        ) == 0

        assert stats.get(
            "finish_reason"
        ) == "finished"

        print("\nRETRY LIMIT INTEGRATION SUMMARY")

        print("Configured retry limit:", retry_limit)

        print(
            "HTTP 429 attempts:",
            REQUEST_COUNTS["/always-429"],
        )

        print(
            "HTTP 503 attempts:",
            REQUEST_COUNTS["/always-503"],
        )

        print(
            "Total HTTP requests:",
            sum(REQUEST_COUNTS.values()),
        )

        print(
            "Total retries:",
            stats.get("retry/count"),
        )

        print(
            "Retry limit reached:",
            stats.get("retry/max_reached"),
        )

        print(
            "Finish reason:",
            stats.get("finish_reason"),
        )

        print("HTTP 429 RETRY LIMIT PASSED")
        print("HTTP 503 RETRY LIMIT PASSED")
        print("REAL SCRAPY RETRY LIMIT TEST PASSED")

    finally:

        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


if __name__ == "__main__":
    main()