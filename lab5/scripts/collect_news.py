import argparse
import csv
import hashlib
import json
import logging
import time

from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import requests

from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


BASE_DIR = Path(__file__).resolve().parents[1]

BASE_URL = "https://habr.com"
ARTICLES_URL = f"{BASE_URL}/ru/articles/"
ROBOTS_URL = f"{BASE_URL}/robots.txt"

USER_AGENT = "EducationalWebResearch/1.0"
TIMEOUT = 30
DELAY = 2

OUTPUT_DIR = BASE_DIR / "data" / "raw" / "news"

FIELDS = [
    "id",
    "title",
    "summary",
    "text",
    "published_at",
    "url",
    "source",
    "language",
    "collected_at",
]

logger = logging.getLogger(__name__)


def positive_int(value):
    number = int(value)

    if number <= 0:
        raise argparse.ArgumentTypeError(
            "Value must be positive"
        )

    return number


def build_parser():
    parser = argparse.ArgumentParser(
        description="Collect Habr article summaries"
    )

    parser.add_argument(
        "--limit",
        type=positive_int,
        default=500,
    )

    parser.add_argument(
        "--days",
        type=positive_int,
        default=90,
    )

    parser.add_argument(
        "--max-pages",
        type=positive_int,
        default=50,
    )

    return parser


def create_session():
    retry = Retry(
        total=3,
        connect=3,
        read=3,
        status=3,
        backoff_factor=2,
        status_forcelist=[
            429, 500, 502, 503, 504
        ],
        allowed_methods=["GET"],
        respect_retry_after_header=True,
    )

    session = requests.Session()

    session.mount(
        "https://",
        HTTPAdapter(max_retries=retry),
    )

    session.headers.update({
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "ru,en;q=0.9",
    })

    return session


def load_robots(session):
    response = session.get(
        ROBOTS_URL,
        timeout=TIMEOUT,
    )

    if response.status_code == 404:
        return None

    response.raise_for_status()

    robots = RobotFileParser()
    robots.set_url(ROBOTS_URL)
    robots.parse(response.text.splitlines())

    return robots


def clean_text(value):
    return " ".join(value.split())


def parse_datetime(value):
    result = datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )

    if result.tzinfo is None:
        result = result.replace(
            tzinfo=timezone.utc
        )

    return result.astimezone(timezone.utc)


def page_url(page):
    if page == 1:
        return ARTICLES_URL

    return f"{ARTICLES_URL}page{page}/"


def extract_articles(html, current_url):
    soup = BeautifulSoup(html, "lxml")

    cards = soup.select(
        "article.tm-articles-list__item"
    )

    articles = []

    for card in cards:
        title_node = card.select_one("h2 a")
        date_node = card.select_one("time")

        summary_node = card.select_one(
            ".article-formatted-body"
        )

        if not all([
            title_node,
            date_node,
            summary_node,
        ]):
            continue

        title = clean_text(
            title_node.get_text(" ", strip=True)
        )

        summary = clean_text(
            summary_node.get_text(" ", strip=True)
        )

        href = title_node.get("href")
        raw_date = date_node.get("datetime")

        if not all([
            title,
            summary,
            href,
            raw_date,
        ]):
            continue

        try:
            published_at = parse_datetime(
                raw_date
            )
        except (ValueError, TypeError):
            continue

        url = urljoin(current_url, href)

        if urlparse(url).hostname != "habr.com":
            continue

        article_id = (
            urlparse(url)
            .path.rstrip("/")
            .split("/")[-1]
        )

        if not article_id.isdigit():
            continue

        articles.append({
            "id": article_id,
            "title": title,
            "summary": summary,
            "text": f"{title}. {summary}",
            "published_at": (
                published_at.isoformat()
            ),
            "url": url,
            "source": "habr",
            "language": "ru",
            "collected_at": datetime.now(
                timezone.utc
            ).isoformat(),
        })

    return cards, articles


def text_hash(text):
    normalized = clean_text(text).casefold()

    return hashlib.sha256(
        normalized.encode("utf-8")
    ).hexdigest()


def collect_news(limit, days, max_pages):
    started_at = datetime.now(timezone.utc)
    start_time = time.monotonic()

    cutoff = started_at - timedelta(days=days)

    records = []
    seen_ids = set()
    seen_urls = set()
    seen_texts = set()

    stats = {
        "pages_requested": 0,
        "pages_successful": 0,
        "cards_found": 0,
        "invalid_records": 0,
        "outside_period": 0,
        "duplicates": 0,
        "request_errors": 0,
    }

    stop_reason = "max_pages_reached"

    with create_session() as session:
        robots = load_robots(session)

        for page in range(1, max_pages + 1):
            url = page_url(page)

            if robots is not None:
                if not robots.can_fetch(
                    USER_AGENT, url
                ):
                    stop_reason = "robots_disallowed"

                    logger.warning(
                        "Robots policy disallows %s",
                        url,
                    )

                    break

            crawl_delay = (
                robots.crawl_delay(USER_AGENT)
                if robots is not None
                else None
            )

            time.sleep(
                max(DELAY, crawl_delay or 0)
            )

            stats["pages_requested"] += 1

            try:
                response = session.get(
                    url,
                    timeout=TIMEOUT,
                )

                response.raise_for_status()

            except requests.RequestException as error:
                stats["request_errors"] += 1

                logger.error(
                    "Page %s failed: %s",
                    page,
                    error,
                )

                stop_reason = "request_error"
                break

            stats["pages_successful"] += 1

            cards, articles = extract_articles(
                response.content,
                response.url,
            )

            stats["cards_found"] += len(cards)

            stats["invalid_records"] += (
                len(cards) - len(articles)
            )

            if not cards:
                stop_reason = "empty_page"
                break

            added = 0

            for article in articles:
                published = parse_datetime(
                    article["published_at"]
                )

                if (
                    published < cutoff
                    or published > started_at
                ):
                    stats["outside_period"] += 1
                    continue

                digest = text_hash(
                    article["text"]
                )

                if (
                    article["id"] in seen_ids
                    or article["url"] in seen_urls
                    or digest in seen_texts
                ):
                    stats["duplicates"] += 1
                    continue

                seen_ids.add(article["id"])
                seen_urls.add(article["url"])
                seen_texts.add(digest)

                records.append(article)
                added += 1

                if len(records) >= limit:
                    break

            logger.info(
                "Page %02d | cards=%d | "
                "added=%d | total=%d/%d",
                page,
                len(cards),
                added,
                len(records),
                limit,
            )

            if len(records) >= limit:
                stop_reason = "limit_reached"
                break

    finished_at = datetime.now(timezone.utc)

    dates = [
        parse_datetime(record["published_at"])
        for record in records
    ]

    earliest = min(dates) if dates else None
    latest = max(dates) if dates else None

    actual_span_hours = (
        (latest - earliest).total_seconds() / 3600
        if dates
        else None
    )

    metadata = {
        "source": "habr",
        "source_url": ARTICLES_URL,
        "document_type": "article_summary",
        "requested_limit": limit,
        "requested_days": days,
        "requested_max_pages": max_pages,
        "requested_cutoff_utc": cutoff.isoformat(),
        "collection_started_at": (
            started_at.isoformat()
        ),
        "collection_finished_at": (
            finished_at.isoformat()
        ),
        "elapsed_seconds": round(
            time.monotonic() - start_time, 3
        ),
        "actual_earliest_publication": (
            earliest.isoformat()
            if earliest else None
        ),
        "actual_latest_publication": (
            latest.isoformat()
            if latest else None
        ),
        "actual_span_hours": (
            round(actual_span_hours, 6)
            if actual_span_hours is not None
            else None
        ),
        "actual_span_days": (
            round(actual_span_hours / 24, 6)
            if actual_span_hours is not None
            else None
        ),
        "records_collected": len(records),
        "stop_reason": stop_reason,
        "statistics": stats,
    }

    return records, metadata


def save_results(records, metadata):
    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    json_path = OUTPUT_DIR / "news.json"
    csv_path = OUTPUT_DIR / "news.csv"
    metadata_path = OUTPUT_DIR / "metadata.json"

    with json_path.open(
        "w", encoding="utf-8"
    ) as file:
        json.dump(
            records,
            file,
            ensure_ascii=False,
            indent=2,
        )

    with csv_path.open(
        "w",
        encoding="utf-8",
        newline="",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=FIELDS,
        )

        writer.writeheader()
        writer.writerows(records)

    metadata["files"] = {}

    for path in [json_path, csv_path]:
        metadata["files"][path.name] = {
            "bytes": path.stat().st_size,
            "sha256": hashlib.sha256(
                path.read_bytes()
            ).hexdigest(),
        }

    with metadata_path.open(
        "w", encoding="utf-8"
    ) as file:
        json.dump(
            metadata,
            file,
            ensure_ascii=False,
            indent=2,
        )

    print("\nSaved files:")

    for path in [
        json_path,
        csv_path,
        metadata_path,
    ]:
        print(
            path.relative_to(BASE_DIR),
            "|",
            path.stat().st_size,
            "bytes",
        )


def main():
    args = build_parser().parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format=(
            "%(asctime)s | "
            "%(levelname)s | %(message)s"
        ),
    )

    if args.max_pages > 50:
        raise SystemExit(
            "Maximum supported pages: 50"
        )

    records, metadata = collect_news(
        limit=args.limit,
        days=args.days,
        max_pages=args.max_pages,
    )

    print("\n" + "=" * 65)
    print("NEWS COLLECTION SUMMARY")
    print("=" * 65)

    print(
        json.dumps(
            metadata,
            ensure_ascii=False,
            indent=2,
        )
    )

    if not records:
        print("[ERROR] No records collected")
        return 1

    save_results(records, metadata)

    if metadata["statistics"]["request_errors"]:
        print("[WARNING] Collection interrupted")
        return 1

    if len(records) < args.limit:
        print("[WARNING] Requested limit not reached")
        return 1

    print("\nNEWS COLLECTION COMPLETED")
    print("=" * 65)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())