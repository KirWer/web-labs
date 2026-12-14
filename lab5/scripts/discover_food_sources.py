import json
import time
from pathlib import Path
from urllib.parse import urlparse, urljoin

import requests
from bs4 import BeautifulSoup


BASE_DIR = Path(__file__).resolve().parents[1]

OUTPUT_DIR = BASE_DIR / "data" / "tmp"

API_URL = "https://ru.wikivoyage.org/w/api.php"

TIMEOUT = 30

CITIES = {
    "perm": "Пермь",
    "kungur": "Кунгур",
    "solikamsk": "Соликамск",
    "kudymkar": "Кудымкар",
    "berezniki": "Березники",
    "kazan": "Казань",
    "ufa": "Уфа",
    "yekaterinburg": "Екатеринбург",
    "moscow": "Москва",
    "nizhny_novgorod": "Нижний Новгород",
    "saint_petersburg": "Санкт-Петербург",
    "petrozavodsk": "Петрозаводск",
    "novosibirsk": "Новосибирск",
    "vladivostok": "Владивосток",
    "khabarovsk": "Хабаровск",
}

FOOD_KEYWORDS = (
    "еда",
    "кухня",
    "питание",
    "ресторан",
    "кафе",
    "поесть",
    "напитки",
)

EXCLUDED_DOMAINS = (
    "vk.com",
    "facebook.com",
    "instagram.com",
    "youtube.com",
    "youtu.be",
    "t.me",
    "ok.ru",
    "wikimedia.org",
    "wikipedia.org",
    "wikivoyage.org",
    "wmflabs.org",
)


def api_request(session, params):

    response = session.get(
        API_URL,
        params={
            **params,
            "format": "json",
        },
        timeout=TIMEOUT,
    )

    response.raise_for_status()

    data = response.json()

    if "error" in data:
        raise ValueError(str(data["error"]))

    time.sleep(2)

    return data["parse"]


def is_allowed_url(url):

    parsed = urlparse(url)

    if parsed.scheme not in {"http", "https"}:
        return False

    domain = parsed.hostname

    if not domain:
        return False

    domain = domain.lower()

    for excluded in EXCLUDED_DOMAINS:

        if (
            domain == excluded
            or domain.endswith("." + excluded)
        ):
            return False

    if parsed.path.lower().endswith((
        ".pdf",
        ".zip",
        ".rar",
        ".jpg",
        ".png",
        ".gpx",
    )):
        return False

    return True


def find_food_sections(sections):

    selected = []

    parent_level = None

    for section in sections:

        title = BeautifulSoup(
            section.get("line", ""),
            "lxml",
        ).get_text(" ", strip=True)

        level = int(section["level"])

        if (
            parent_level is not None
            and level <= parent_level
        ):
            parent_level = None

        is_food = any(
            keyword in title.casefold()
            for keyword in FOOD_KEYWORDS
        )

        if is_food and parent_level is None:
            parent_level = level

        if parent_level is not None:

            selected.append({
                "index": section["index"],
                "title": title,
                "level": level,
            })

    return selected


def extract_section_links(html):

    soup = BeautifulSoup(html, "lxml")

    links = []

    seen = set()

    for element in soup.select("a.external[href]"):

        url = urljoin(
            "https://ru.wikivoyage.org/",
            element["href"],
        )

        url = url.split("#", 1)[0]

        if not is_allowed_url(url):
            continue

        if url in seen:
            continue

        seen.add(url)

        links.append({
            "url": url,
            "domain": urlparse(url).hostname,
            "anchor": element.get_text(
                " ",
                strip=True,
            ),
        })

    return links


def discover_city(session, city_id, city):

    parsed = api_request(
        session,
        {
            "action": "parse",
            "page": city,
            "prop": "sections",
            "redirects": 1,
        },
    )

    sections = find_food_sections(
        parsed.get("sections", [])
    )

    candidates = []

    seen = set()

    for section in sections:

        parsed_section = api_request(
            session,
            {
                "action": "parse",
                "page": city,
                "section": section["index"],
                "prop": "text",
                "redirects": 1,
            },
        )

        html = parsed_section["text"]["*"]

        for link in extract_section_links(html):

            if link["url"] in seen:
                continue

            seen.add(link["url"])

            candidates.append({
                "city_id": city_id,
                "city": city,
                "section": section["title"],
                "discovery_method": (
                    "wikivoyage_food_section"
                ),
                **link,
            })

    return {
        "city_id": city_id,
        "city": city,
        "sections": sections,
        "candidates": candidates,
        "unique_domains": len({
            item["domain"]
            for item in candidates
        }),
    }


def main():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    results = []
    errors = []

    print("=" * 70)
    print("FOOD SOURCE DISCOVERY")
    print("=" * 70)

    with requests.Session() as session:

        session.headers.update({
            "User-Agent": (
                "EducationalWebResearch/1.0"
            ),
            "Accept-Language": (
                "ru-RU,ru;q=0.9"
            ),
        })

        for city_id, city in CITIES.items():

            print("-" * 70)
            print("City:", city)

            try:

                result = discover_city(
                    session,
                    city_id,
                    city,
                )

                results.append(result)

                print(
                    "Food sections:",
                    len(result["sections"]),
                )

                print(
                    "Candidate URLs:",
                    len(result["candidates"]),
                )

                print(
                    "Unique domains:",
                    result["unique_domains"],
                )

                for item in result["candidates"]:
                    print("URL:", item["url"])

            except (
                requests.RequestException,
                ValueError,
                KeyError,
            ) as error:

                errors.append({
                    "city_id": city_id,
                    "city": city,
                    "error": str(error),
                })

                print("Error:", error)

    output = {
        "cities_requested": len(CITIES),
        "cities_processed": len(results),
        "cities_failed": len(errors),
        "total_candidates": sum(
            len(row["candidates"])
            for row in results
        ),
        "results": results,
        "errors": errors,
    }

    path = (
        OUTPUT_DIR
        / "food_source_candidates.json"
    )

    path.write_text(
        json.dumps(
            output,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print("=" * 70)
    print("FINAL SUMMARY")
    print("=" * 70)

    for row in results:

        print(
            f"{row['city_id']:20s} | "
            f"URLs: {len(row['candidates']):3d} | "
            f"Domains: {row['unique_domains']:3d}"
        )

    print("-" * 70)

    print("Cities requested:", len(CITIES))
    print("Cities processed:", len(results))
    print("Cities failed:", len(errors))

    print(
        "Total candidate URLs:",
        output["total_candidates"],
    )

    print("Paid services: 0")
    print("API keys required: 0")
    print("Output:", path)

    print("FOOD SOURCE DISCOVERY COMPLETED")
    print("=" * 70)

    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())