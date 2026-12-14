
import csv
import json
import time

from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

import requests


BASE_DIR = Path(__file__).resolve().parents[1]

SOURCE_FILE = (
    BASE_DIR / "data/raw/cities/source_urls.csv"
)

OUTPUT_FILE = (
    BASE_DIR / "data/raw/cities/source_urls_expanded.csv"
)

CACHE_DIR = BASE_DIR / "data/tmp/osm_discovery"

API_URL = "https://overpass-api.de/api/interpreter"

CITIES = {
    "perm": (58.0105, 56.2502),
    "kungur": (57.4288, 56.9438),
    "solikamsk": (59.6483, 56.7710),
    "kudymkar": (59.0167, 54.6500),
    "berezniki": (59.4070, 56.8040),
    "kazan": (55.7963, 49.1088),
    "ufa": (54.7388, 55.9721),
    "yekaterinburg": (56.8389, 60.6057),
    "moscow": (55.7558, 37.6173),
    "nizhny_novgorod": (56.2965, 43.9361),
    "saint_petersburg": (59.9343, 30.3351),
    "petrozavodsk": (61.7891, 34.3597),
    "novosibirsk": (55.0084, 82.9357),
    "vladivostok": (43.1155, 131.8855),
    "khabarovsk": (48.4802, 135.0719),
}

EXCLUDED_DOMAINS = {
    "vk.com",
    "vk.ru",
    "ok.ru",
    "instagram.com",
    "facebook.com",
    "t.me",
    "telegram.me",
    "yandex.ru",
    "yandex.com",
    "2gis.ru",
    "google.com",
    "goo.gl",
    "wa.me",
    "whatsapp.com",
}

FIELDS = [
    "city_id",
    "url",
    "discovery_method",
]

MAX_NEW_PER_CITY = 30
REQUEST_DELAY = 30


def get_domain(url):

    host = urlparse(url).hostname or ""

    host = host.lower()

    if host.startswith("www."):
        host = host[4:]

    return host


def normalize_url(value):

    value = value.strip()

    if not value:
        return None

    if not value.startswith(("http://", "https://")):
        value = "https://" + value

    parsed = urlparse(value)

    if not parsed.hostname:
        return None

    domain = get_domain(value)

    if "." not in domain:
        return None

    for excluded in EXCLUDED_DOMAINS:

        if (
            domain == excluded
            or domain.endswith("." + excluded)
        ):
            return None

    return value


def build_query(lat, lon):

    return f"""
[out:json][timeout:60];
(
  nwr["amenity"~"^(restaurant|cafe|fast_food)$"]
     ["website"](around:8000,{lat},{lon});

  nwr["amenity"~"^(restaurant|cafe|fast_food)$"]
     ["contact:website"](around:8000,{lat},{lon});
);
out tags;
"""


def fetch_city(session, city_id, lat, lon):

    cache_file = CACHE_DIR / f"{city_id}.json"

    if cache_file.exists():

        print("[CACHE]", city_id)

        return json.loads(
            cache_file.read_text(encoding="utf-8")
        )

    for attempt in range(3):

        response = session.post(
            API_URL,
            data={"data": build_query(lat, lon)},
            timeout=90,
        )

        if response.status_code not in {502, 504}:
            break

        if attempt == 2:
            break

        delay = 60 * (attempt + 1)

        retry_after = response.headers.get("Retry-After", "")

        if retry_after.isdigit():
            delay = max(delay, int(retry_after))
        elif retry_after:
            break

        print(
            f"[RETRY] HTTP {response.status_code}. "
            f"Waiting {delay} seconds..."
        )

        time.sleep(delay)

    if response.status_code in {403, 429, 503, 504}:

        raise RuntimeError(
            f"Overpass HTTP {response.status_code}. "
            f"Retry-After: "
            f"{response.headers.get('Retry-After', 'not specified')}"
        )

    response.raise_for_status()

    data = response.json()

    if data.get("remark"):
        raise RuntimeError(data["remark"])

    if "elements" not in data:
        raise RuntimeError("Invalid Overpass response")

    cache_file.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    time.sleep(REQUEST_DELAY)

    return data


def extract_sources(city_id, data, existing_domains):

    candidates = []

    for element in data.get("elements", []):

        tags = element.get("tags", {})

        for field in ("website", "contact:website"):

            value = tags.get(field, "")

            for item in value.split(";"):

                url = normalize_url(item)

                if not url:
                    continue

                domain = get_domain(url)

                if domain in existing_domains:
                    continue

                candidates.append({
                    "city_id": city_id,
                    "url": url,
                    "discovery_method": "openstreetmap",
                })

                existing_domains.add(domain)

                if len(candidates) >= MAX_NEW_PER_CITY:
                    return candidates

    return candidates


def save_sources(rows):

    temporary = OUTPUT_FILE.with_suffix(".tmp")

    with temporary.open(
        "w",
        encoding="utf-8",
        newline="",
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=FIELDS,
        )

        writer.writeheader()
        writer.writerows(rows)

    temporary.replace(OUTPUT_FILE)


def main():

    CACHE_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    with SOURCE_FILE.open(
        encoding="utf-8-sig",
        newline="",
    ) as file:

        original = list(csv.DictReader(file))

    rows = original.copy()

    if OUTPUT_FILE.exists():

        with OUTPUT_FILE.open(
            encoding="utf-8-sig",
            newline="",
        ) as file:

            rows.extend(csv.DictReader(file))

    rows = list({
        (row["city_id"], row["url"]): row
        for row in rows
    }.values())

    initial_count = len(rows)

    session = requests.Session()

    session.headers.update({
        "User-Agent": "EducationalWebResearch/1.0"
    })

    failed = []

    print("=" * 70)
    print("AUTOMATIC CITY SOURCE DISCOVERY")
    print("=" * 70)
    print("Original sources:", len(original))

    try:

        for index, (city_id, coords) in enumerate(
            CITIES.items(), 1
        ):

            print("-" * 70)
            print(f"[{index}/{len(CITIES)}] {city_id}")

            domains = {
                get_domain(row["url"])
                for row in rows
                if row["city_id"] == city_id
            }

            try:

                data = fetch_city(
                    session,
                    city_id,
                    *coords,
                )

                already_added = sum(
                    row["city_id"] == city_id
                    and row["discovery_method"] == "openstreetmap"
                    for row in rows
                )

                remaining = max(
                    0,
                    MAX_NEW_PER_CITY - already_added,
                )

                new_rows = extract_sources(
                    city_id,
                    data,
                    domains,
                )[:remaining]

                rows.extend(new_rows)

                save_sources(rows)

                print(
                    "OSM objects:",
                    len(data["elements"]),
                )

                print(
                    "New websites:",
                    len(new_rows),
                )

            except (
                requests.RequestException,
                RuntimeError,
                ValueError,
            ) as error:

                failed.append(city_id)

                print("[ERROR]", error)
                print("Stopping requests to API")
                break

    finally:

        session.close()
        save_sources(rows)

    counts = Counter(
        row["city_id"]
        for row in rows
    )

    print("=" * 70)
    print("FINAL DISCOVERY SUMMARY")
    print("=" * 70)

    for city_id in CITIES:

        domains = {
            get_domain(row["url"])
            for row in rows
            if row["city_id"] == city_id
        }

        print(
            f"{city_id:20s} | "
            f"URLs: {counts[city_id]:3d} | "
            f"Hosts: {len(domains):3d}"
        )

    print("-" * 70)
    print("Original sources:", len(original))
    print("Added this run:", len(rows) - initial_count)
    print("Total sources:", len(rows))
    print("Failed cities:", failed)
    print("Output:", OUTPUT_FILE)

    print(
        "Source: OpenStreetMap contributors"
    )

    print(
        "License: https://www.openstreetmap.org/copyright"
    )

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
