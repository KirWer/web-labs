import csv
import json
import subprocess
import sys

from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread


BASE_DIR = Path(__file__).resolve().parents[1]


def build_html():

    published = datetime.now(
        timezone.utc
    ).isoformat()

    cards = []

    for i in range(1, 4):

        cards.append(f"""
            <article class="tm-articles-list__item">

                <h2>
                    <a href="/articles/{i}/">
                        <span>ТЕСТОВАЯ НОВОСТЬ {i}</span>
                    </a>
                </h2>

                <time datetime="{published}"></time>

                <div class="article-formatted-body">
                    ОПИСАНИЕ ПУБЛИКАЦИИ {i}
                </div>

            </article>
        """)

    return (
        "<html><head>"
        '<meta charset="UTF-8">'
        "</head><body>"
        + "".join(cards)
        + "</body></html>"
    )


class ExportHandler(BaseHTTPRequestHandler):

    def do_GET(self):

        if self.path == "/robots.txt":

            body = b"User-agent: *\nAllow: /"

            content_type = "text/plain"

        elif self.path == "/articles/":

            body = build_html().encode("utf-8")

            content_type = "text/html; charset=utf-8"

        else:

            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()

            return

        self.send_response(200)

        self.send_header(
            "Content-Type",
            content_type,
        )

        self.send_header(
            "Content-Length",
            str(len(body)),
        )

        self.end_headers()

        self.wfile.write(body)

    def log_message(self, format, *args):
        pass


CLI_WRAPPER = """
import sys

from webscraper.spiders.news import NewsSpider

base_url = sys.argv.pop(1)

NewsSpider.start_urls = [
    base_url + "/articles/"
]

NewsSpider.allowed_domains = [
    "127.0.0.1"
]

import run_spider

raise SystemExit(run_spider.main())
"""


def run_export(base_url, output_path, log_path):

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            CLI_WRAPPER,
            base_url,
            "--spider",
            "news",
            "--days",
            "7",
            "--max-pages",
            "1",
            "--limit",
            "10",
            "--output",
            str(output_path),
            "--log-file",
            str(log_path),
        ],
        cwd=BASE_DIR,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )

    output = result.stdout + "\n" + result.stderr

    assert result.returncode == 0, output

    assert (
        "CRAWL COMPLETED SUCCESSFULLY"
        in output
    ), output

    assert "Items collected: 3" in output

    assert output_path.is_file()

    assert log_path.is_file()

    assert output_path.stat().st_size > 0

    log_text = log_path.read_text(
        encoding="utf-8"
    )

    assert "Spider opened" in log_text

    assert "Spider closed" in log_text

    assert "ERROR:" not in log_text

    assert "Traceback" not in log_text

    assert "Launching browser" not in log_text


def read_json(path):

    with path.open(
        "r",
        encoding="utf-8",
    ) as file:

        return json.load(file)


def read_csv(path):

    with path.open(
        "r",
        encoding="utf-8",
        newline="",
    ) as file:

        return list(csv.DictReader(file))


def validate_records(records, base_url):

    expected_fields = {
        "title",
        "date",
        "url",
        "summary",
        "source",
        "collected_at",
    }

    assert len(records) == 3

    assert len({
        record["url"]
        for record in records
    }) == 3

    for record in records:

        assert set(record) == expected_fields

        assert all(
            record[field]
            for field in expected_fields
        )

        assert record["title"] == (
            record["title"].lower()
        )

        assert record["summary"] == (
            record["summary"].lower()
        )

        assert record["source"] == "habr"

        assert record["url"].startswith(
            base_url + "/articles/"
        )

        article_id = record["url"].rstrip(
            "/"
        ).rsplit("/", 1)[-1]

        assert record["title"] == (
            f"тестовая новость {article_id}"
        )

        assert record["summary"] == (
            f"описание публикации {article_id}"
        )

        datetime.fromisoformat(record["date"])

        collected_at = datetime.fromisoformat(
            record["collected_at"]
        )

        assert collected_at.tzinfo is not None


def comparable_records(records):

    result = []

    for record in records:

        result.append({
            key: value
            for key, value in record.items()
            if key != "collected_at"
        })

    return sorted(
        result,
        key=lambda record: record["url"],
    )


def main():

    server = ThreadingHTTPServer(
        ("127.0.0.1", 0),
        ExportHandler,
    )

    thread = Thread(
        target=server.serve_forever,
        daemon=True,
    )

    thread.start()

    host, port = server.server_address

    base_url = f"http://{host}:{port}"

    try:

        with TemporaryDirectory() as temp_dir:

            directory = Path(temp_dir)

            json_path = directory / "news.json"

            csv_path = directory / "news.csv"

            json_log = directory / "news_json.log"

            csv_log = directory / "news_csv.log"

            run_export(
                base_url,
                json_path,
                json_log,
            )

            run_export(
                base_url,
                csv_path,
                csv_log,
            )

            json_records = read_json(json_path)

            csv_records = read_csv(csv_path)

            validate_records(
                json_records,
                base_url,
            )

            validate_records(
                csv_records,
                base_url,
            )

            assert comparable_records(
                json_records
            ) == comparable_records(
                csv_records
            )

            # Проверка перезаписи JSON.

            run_export(
                base_url,
                json_path,
                json_log,
            )

            overwritten_json = read_json(
                json_path
            )

            validate_records(
                overwritten_json,
                base_url,
            )

            assert comparable_records(
                overwritten_json
            ) == comparable_records(
                json_records
            )

            # Проверка перезаписи CSV.

            run_export(
                base_url,
                csv_path,
                csv_log,
            )

            overwritten_csv = read_csv(
                csv_path
            )

            validate_records(
                overwritten_csv,
                base_url,
            )

            assert comparable_records(
                overwritten_csv
            ) == comparable_records(
                csv_records
            )

            print("\nEXPORT INTEGRATION SUMMARY")

            print(
                "JSON records:",
                len(json_records),
            )

            print(
                "CSV records:",
                len(csv_records),
            )

            print(
                "JSON after overwrite:",
                len(overwritten_json),
            )

            print(
                "CSV after overwrite:",
                len(overwritten_csv),
            )

            print("Required fields: 6")

            print("Encoding: UTF-8")

            print("JSON EXPORT TEST PASSED")

            print("CSV EXPORT TEST PASSED")

            print("EXPORT CONSISTENCY TEST PASSED")

            print("UNICODE TEST PASSED")

            print("OUTPUT OVERWRITE TEST PASSED")

            print("LOGGING TEST PASSED")

            print("REAL CLI EXPORT TEST PASSED")

    finally:

        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


if __name__ == "__main__":
    main()