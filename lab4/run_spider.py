import argparse

from pathlib import Path

from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings

from webscraper.spiders.news import NewsSpider
from webscraper.spiders.ecommerce import EcommerceSpider


BASE_DIR = Path(__file__).resolve().parent


def positive_int(value):
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(
            "Value must be an integer"
        )

    if number < 1:
        raise argparse.ArgumentTypeError(
            "Value must be positive"
        )

    return number


def build_parser():
    parser = argparse.ArgumentParser(
        description=(
            "Educational web scraper "
            "using Scrapy and Playwright"
        )
    )

    parser.add_argument(
        "--spider",
        required=True,
        choices=["news", "ecommerce"],
        help="Spider to run",
    )

    parser.add_argument(
        "--keywords",
        default="",
        help="Comma-separated news keywords",
    )

    parser.add_argument(
        "--days",
        type=positive_int,
        default=7,
        help="News publication period in days",
    )

    parser.add_argument(
        "--category",
        default="all",
        help="Product category in Russian or English",
    )

    parser.add_argument(
        "--stores",
        default="all",
        help=(
            "Comma-separated stores: "
            "webscraper, demoblaze, or all"
        ),
    )

    parser.add_argument(
        "--output",
        required=True,
        help="Output file in JSON or CSV format",
    )

    parser.add_argument(
        "--max-pages",
        type=positive_int,
        default=None,
        help="Maximum pages per catalog",
    )

    parser.add_argument(
        "--limit",
        type=positive_int,
        default=120,
        help="Target number of news items",
    )

    parser.add_argument(
        "--log-file",
        default=None,
        help="Optional log file path",
    )

    return parser


def resolve_path(value):
    path = Path(value)

    if not path.is_absolute():
        path = BASE_DIR / path

    return path.resolve()


def prepare_spider(args):
    if args.spider == "news":
        spider_class = NewsSpider

        spider_kwargs = {
            "keywords": args.keywords,
            "days": args.days,
            "max_pages": args.max_pages or 30,
            "limit": args.limit,
        }

    else:
        spider_class = EcommerceSpider

        spider_kwargs = {
            "category": args.category,
            "stores": args.stores,
            "max_pages": args.max_pages or 20,
        }

    # Validate arguments before starting Scrapy.
    spider_class(**spider_kwargs)

    return spider_class, spider_kwargs


def main():
    parser = build_parser()
    args = parser.parse_args()

    output_path = resolve_path(args.output)

    output_format = (
        output_path.suffix.lower().lstrip(".")
    )

    if output_format not in ("json", "csv"):
        parser.error(
            "Output file must have .json or .csv extension"
        )

    try:
        spider_class, spider_kwargs = prepare_spider(args)

    except ValueError as exc:
        parser.error(str(exc))

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    settings = get_project_settings()

    settings.setmodule(
        "webscraper.settings",
        priority="project",
    )

    settings.set(
        "FEEDS",
        {
            output_path.as_uri(): {
                "format": output_format,
                "encoding": "utf-8",
                "overwrite": True,
                "store_empty": True,
            }
        },
        priority="cmdline",
    )

    if args.log_file:
        log_path = resolve_path(args.log_file)

        log_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        settings.set(
            "LOG_FILE",
            str(log_path),
            priority="cmdline",
        )

        settings.set(
            "LOG_FILE_APPEND",
            False,
            priority="cmdline",
        )

    print("Selected spider:", args.spider)
    print("Spider arguments:", spider_kwargs)
    print("Output:", output_path)
    print("Format:", output_format)

    process = CrawlerProcess(settings)

    crawler = process.create_crawler(
        spider_class
    )

    process.crawl(
        crawler,
        **spider_kwargs,
    )

    process.start()

    stats = crawler.stats.get_stats()

    item_count = stats.get(
        "item_scraped_count",
        0,
    )

    finish_reason = stats.get(
        "finish_reason",
        "unknown",
    )

    errors = stats.get(
        "log_count/ERROR",
        0,
    )

    print("\nCRAWL SUMMARY")
    print("Spider:", args.spider)
    print("Items collected:", item_count)
    print("Finish reason:", finish_reason)
    print("Errors:", errors)
    print("Output:", output_path)

    if errors or item_count == 0:
        print("CRAWL FAILED OR EMPTY")
        return 1

    if finish_reason not in (
        "finished",
        "closespider_itemcount",
    ):
        print("CRAWL INTERRUPTED")
        return 1

    if not output_path.is_file():
        print("OUTPUT FILE NOT FOUND")
        return 1

    print("CRAWL COMPLETED SUCCESSFULLY")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())