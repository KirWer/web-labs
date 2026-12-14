
import argparse
import csv
import hashlib
import json
import time

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse, urljoin
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup


BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data" / "raw" / "cities"
INPUT_FILE = DATA_DIR / "source_urls_expanded.csv"

USER_AGENT = "EducationalWebResearch/1.0"
TIMEOUT = 25
DEFAULT_DELAY = 3
MIN_WORDS = 30

FIELDS = [
    "id",
    "city_id",
    "url",
    "final_url",
    "domain",
    "title",
    "text",
    "word_count",
    "discovery_method",
    "collected_at",
    "text_sha256",
]


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def text_hash(text):
    normalized = " ".join(text.casefold().split())
    return hashlib.sha256(
        normalized.encode("utf-8")
    ).hexdigest()


def save_json(path, data):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def load_sources(path=INPUT_FILE):
    with path.open(
        encoding="utf-8-sig",
        newline="",
    ) as file:
        rows = list(csv.DictReader(file))

    unique = {}

    for row in rows:
        key = (row["city_id"], row["url"])
        unique[key] = row

    return list(unique.values())


class CityCollector:

    def __init__(self):
        self.session = requests.Session()

        self.session.headers.update({
            "User-Agent": USER_AGENT,
            "Accept-Language": "ru-RU,ru;q=0.9",
        })

        self.robots = {}
        self.blocked_domains = set()
        self.last_request = {}
        self.delays = {}

    def request(self, url):
        domain = urlparse(url).hostname

        if domain in self.blocked_domains:
            raise ValueError("domain_blocked")

        delay = self.delays.get(
            domain,
            DEFAULT_DELAY,
        )

        elapsed = time.monotonic() - (
            self.last_request.get(domain, 0)
        )

        if elapsed < delay:
            time.sleep(delay - elapsed)

        try:
            response = self.session.get(
                url,
                timeout=TIMEOUT,
                allow_redirects=False,
            )
        finally:
            self.last_request[domain] = (
                time.monotonic()
            )

        if response.status_code in {403, 429}:
            self.blocked_domains.add(domain)

            raise ValueError(
                f"http_{response.status_code}"
            )

        return response
    def download_robots(self, url):

        visited = set()

        for _ in range(6):

            if url in visited:
                raise ValueError("robots_redirect_loop")

            visited.add(url)

            parsed = urlparse(url)

            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.hostname
            ):
                raise ValueError("invalid_robots_url")

            response = self.request(url)

            if response.is_redirect:

                location = response.headers.get("Location")

                if not location:
                    raise ValueError("robots_redirect_without_location")

                url = urljoin(url, location)
                continue

            return response

        raise ValueError("robots_too_many_redirects")
    def check_robots(self, url):
        parsed = urlparse(url)

        origin = (
            f"{parsed.scheme}://{parsed.netloc}"
        )

        if origin not in self.robots:

            robots_url = origin + "/robots.txt"

            response = self.download_robots(robots_url)

            parser = RobotFileParser()
            parser.set_url(robots_url)

            if response.status_code in {404, 410}:
                parser.parse([])

            elif response.status_code == 200:
                parser.parse(
                    response.text.splitlines()
                )

            else:
                raise ValueError(
                    "robots_unavailable_"
                    + str(response.status_code)
                )

            delay = parser.crawl_delay(USER_AGENT)
            rate = parser.request_rate(USER_AGENT)

            required_delay = DEFAULT_DELAY

            if delay:
                required_delay = max(
                    required_delay,
                    delay,
                )

            if rate and rate.requests:
                required_delay = max(
                    required_delay,
                    rate.seconds / rate.requests,
                )

            self.delays[parsed.hostname] = (
                required_delay
            )

            self.robots[origin] = parser

        return self.robots[origin].can_fetch(
            USER_AGENT,
            url,
        )

    def download(self, url):

        for _ in range(6):

            parsed = urlparse(url)

            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.hostname
            ):
                raise ValueError("invalid_url")

            if not self.check_robots(url):
                raise ValueError("robots_denied")

            response = self.request(url)

            if response.is_redirect:
                url = urljoin(
                    url,
                    response.headers["Location"],
                )
                continue

            response.raise_for_status()

            if "html" not in response.headers.get(
                "Content-Type", ""
            ).lower():
                raise ValueError("not_html")

            return response

        raise ValueError("too_many_redirects")

    def collect(self, row):

        response = self.download(row["url"])

        soup = BeautifulSoup(
            response.content,
            "lxml",
        )

        title = (
            soup.title.get_text(" ", strip=True)
            if soup.title
            else ""
        )

        for element in soup.select(
            "script, style, nav, footer, header, "
            "noscript, iframe, svg, form, aside"
        ):
            element.decompose()

        main = (
            soup.find("article")
            or soup.find("main")
            or soup.body
        )

        if main is None:
            raise ValueError("empty_html")

        text = " ".join(
            main.get_text(" ", strip=True).split()
        )

        words = len(text.split())

        if words < MIN_WORDS:
            raise ValueError("text_too_short")

        digest = text_hash(text)

        document_id = hashlib.sha256(
            (
                row["city_id"]
                + "|"
                + response.url
            ).encode("utf-8")
        ).hexdigest()[:20]

        domain = urlparse(response.url).hostname

        if domain.startswith("www."):
            domain = domain[4:]

        return {
            "id": document_id,
            "city_id": row["city_id"],
            "url": row["url"],
            "final_url": response.url,
            "domain": domain,
            "title": title,
            "text": text,
            "word_count": words,
            "discovery_method": row["discovery_method"],
            "collected_at": utc_now(),
            "text_sha256": digest,
        }

def load_cached_pages(output_dir):

    paths = [
        BASE_DIR / "data" / "tmp"
        / "city_collection_backup" / "city_pages.json",

        output_dir / "city_pages.json",
    ]

    cache = {}

    for path in paths:

        if not path.exists():
            continue

        records = json.loads(
            path.read_text(encoding="utf-8")
        )

        for record in records:

            if text_hash(record["text"]) != record["text_sha256"]:
                raise ValueError(
                    f"Corrupted cached document: {record['id']}"
                )

            key = (
                record["city_id"],
                record["url"],
            )

            cache[key] = record

    return cache

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--city", default="all")
    parser.add_argument("--input", type=Path, default=INPUT_FILE)
    parser.add_argument("--output", type=Path, default=BASE_DIR / "data/tmp/city_collection_final")
    parser.add_argument("--max-sites", type=int, default=20)
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--retry-errors", action="store_true")
    args = parser.parse_args()
    if args.max_sites < 1:
        parser.error("--max-sites must be positive")
    sources = [r for r in load_sources(args.input) if args.city == "all" or r["city_id"] == args.city]
    if not sources:
        parser.error("No sources found")
    args.output.mkdir(parents=True, exist_ok=True)
    checkpoint = args.output / "checkpoint.json"
    state = json.loads(checkpoint.read_text(encoding="utf-8")) if checkpoint.exists() and not args.refresh else {"pages": [], "errors": []}
    key = lambda r: (r["city_id"], r["url"])
    cache = {} if args.refresh else load_cached_pages(args.output)
    for r in state["pages"]:
        if text_hash(r["text"]) != r["text_sha256"]:
            raise ValueError("Corrupt checkpoint")
        cache[key(r)] = r
    errors = {key(r): r for r in state["errors"]} if not args.retry_errors else {}
    old_errors = BASE_DIR / "data/tmp/city_collection_backup/rejected.json"
    if old_errors.exists() and not args.retry_errors and not args.refresh:
        for r in json.loads(old_errors.read_text(encoding="utf-8")):
            if r["reason"] in {"robots_denied", "http_403", "domain_blocked", "text_too_short", "not_html"}:
                errors.setdefault(key(r), r)
    collector = CityCollector()
    accepted, rejected, skipped = [], [], []
    hashes, urls = set(), set()
    hosts = {}
    cached_count = downloaded_count = 0
    started = utc_now()
    start = time.monotonic()
    interrupted = False
    def persist():
        save_json(checkpoint, {"pages": list(cache.values()), "errors": list(errors.values())})
    try:
        for i, row in enumerate(sources, 1):
            city = row["city_id"]
            domains = hosts.setdefault(city, set())
            k = key(row)
            print(f"[{i}/{len(sources)}] {city} | {time.monotonic()-start:.1f}s | {row['url']}", flush=True)
            if len(domains) >= args.max_sites:
                skipped.append({**row, "reason": "site_limit"})
                continue
            try:
                if k in cache:
                    record = cache[k].copy()
                    record["discovery_method"] = row["discovery_method"]
                    cached_count += 1
                elif k in errors:
                    rejected.append(errors[k])
                    print("[PREVIOUS ERROR]", errors[k]["reason"])
                    continue
                else:
                    record = collector.collect(row)
                    cache[k] = record
                    downloaded_count += 1
                    persist()
                h = (city, record["text_sha256"])
                u = (city, record["final_url"])
                if h in hashes or u in urls:
                    rejected.append({**row, "reason": "duplicate_text_or_url"})
                    continue
                hashes.add(h)
                urls.add(u)
                domains.add(record["domain"])
                accepted.append(record)
                print(f"[OK] {record['word_count']} words | {len(domains)} hosts", flush=True)
            except (requests.RequestException, ValueError, KeyError) as error:
                failure = {**row, "reason": str(error)}
                errors[k] = failure
                rejected.append(failure)
                persist()
                print("[REJECTED]", error, flush=True)
    except KeyboardInterrupt:
        interrupted = True
        print("Interrupted; saving progress.")
    finally:
        collector.session.close()
        persist()
    summary = []
    for city, count in Counter(r["city_id"] for r in sources).items():
        summary.append({"city_id": city, "candidates": count,
                        "downloaded": sum(r["city_id"] == city for r in accepted),
                        "unique_hostnames": len(hosts.get(city, set())),
                        "rejected": sum(r["city_id"] == city for r in rejected),
                        "skipped": sum(r["city_id"] == city for r in skipped)})
    metadata = {"started_at": started, "finished_at": utc_now(), "elapsed_seconds": round(time.monotonic()-start, 3),
                "candidates": len(sources), "downloaded": len(accepted), "rejected": len(rejected),
                "skipped": len(skipped), "unprocessed": len(sources)-len(accepted)-len(rejected)-len(skipped),
                "cache_hits": cached_count, "new_downloads": downloaded_count, "cities": summary,
                "interrupted": interrupted, "status": "preliminary", "relevance_verified": False}
    for name, data in [("city_pages", accepted), ("rejected", rejected), ("skipped", skipped), ("metadata", metadata)]:
        save_json(args.output / (name + ".json"), data)
    temp = args.output / "city_pages.csv.tmp"
    with temp.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(accepted)
    temp.replace(args.output / "city_pages.csv")
    print("FINAL SUMMARY")
    for r in summary:
        print(f"{r['city_id']:20s} | Pages: {r['downloaded']:3d} | Hosts: {r['unique_hostnames']:3d}")
    print(json.dumps({k:v for k,v in metadata.items() if k != "cities"}, indent=2))
    return 130 if interrupted else (0 if accepted else 1)


if __name__ == "__main__":
    raise SystemExit(main())
