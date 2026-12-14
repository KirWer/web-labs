import time

import requests


TIMEOUT = 30

HEADERS = {
    "User-Agent": "EducationalWebResearch/1.0",
    "Accept-Language": "ru-RU,ru;q=0.9",
}

CITIES = [
    "Пермь",
    "Кунгур",
    "Казань",
]


def probe_wikivoyage(session, city):
    print("-" * 70)
    print("WIKIVOYAGE:", city)

    response = session.get(
        "https://ru.wikivoyage.org/w/api.php",
        params={
            "action": "parse",
            "page": city,
            "prop": "sections|externallinks",
            "format": "json",
        },
        timeout=TIMEOUT,
    )

    print("HTTP status:", response.status_code)

    response.raise_for_status()

    data = response.json()

    if "error" in data:
        print("API error:", data["error"])
        return False

    parsed = data.get("parse", {})

    sections = parsed.get("sections", [])
    links = parsed.get("externallinks", [])

    print("Sections:", len(sections))
    print("External links:", len(links))

    food_sections = []

    for section in sections:

        title = section.get("line", "")

        if any(
            word in title.lower()
            for word in [
                "еда",
                "кухня",
                "питание",
                "ресторан",
                "кафе",
                "поесть",
                "напитки",
            ]
        ):
            food_sections.append(title)

    print("Food sections:", food_sections)

    for link in links[:15]:
        print("URL:", link)

    return bool(parsed)


def probe_wikipedia_links(session, city):
    print("-" * 70)
    print("WIKIPEDIA EXTERNAL LINKS:", city)

    response = session.get(
        "https://ru.wikipedia.org/w/api.php",
        params={
            "action": "query",
            "titles": city,
            "prop": "extlinks",
            "ellimit": 100,
            "format": "json",
            "formatversion": 2,
        },
        timeout=TIMEOUT,
    )

    print("HTTP status:", response.status_code)

    response.raise_for_status()

    pages = response.json().get(
        "query", {}
    ).get("pages", [])

    links = []

    for page in pages:
        links.extend(
            page.get("extlinks", [])
        )

    print("External links:", len(links))

    for item in links[:10]:
        print("URL:", item)

    return bool(links)


def probe_common_crawl(session):
    print("-" * 70)
    print("COMMON CRAWL INDEX")

    response = session.get(
        "https://index.commoncrawl.org/collinfo.json",
        timeout=TIMEOUT,
    )

    print("HTTP status:", response.status_code)

    response.raise_for_status()

    indexes = response.json()

    print("Available indexes:", len(indexes))

    if not indexes:
        return False

    latest = indexes[0]

    print("Latest index:", latest.get("id"))
    print("Index API:", latest.get("cdx-api"))

    return True


def main():
    print("=" * 70)
    print("FREE CITY DATA SOURCES PROBE")
    print("=" * 70)

    results = {}

    with requests.Session() as session:

        session.headers.update(HEADERS)

        checks = []

        for city in CITIES:

            checks.append((
                f"Wikivoyage: {city}",
                lambda city=city:
                    probe_wikivoyage(session, city),
            ))

            checks.append((
                f"Wikipedia: {city}",
                lambda city=city:
                    probe_wikipedia_links(session, city),
            ))

        checks.append((
            "Common Crawl",
            lambda: probe_common_crawl(session),
        ))

        for name, check in checks:

            try:
                results[name] = bool(check())

            except (
                requests.RequestException,
                ValueError,
            ) as error:

                print("Error:", error)

                results[name] = False

            time.sleep(2)

    print("=" * 70)
    print("FINAL SUMMARY")
    print("=" * 70)

    for name, success in results.items():

        status = (
            "AVAILABLE"
            if success
            else "UNAVAILABLE"
        )

        print(f"{name}: {status}")

    print("Checks:", len(results))
    print("Available:", sum(results.values()))
    print("Paid services: 0")
    print("API keys required: 0")

    print("FREE SOURCE PROBE COMPLETED")
    print("=" * 70)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())