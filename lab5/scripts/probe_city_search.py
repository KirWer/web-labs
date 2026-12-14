import time

import requests

from bs4 import BeautifulSoup
from urllib.parse import urlparse


QUERY = "традиционные блюда Казани"

TIMEOUT = 30

HEADERS = {
    "User-Agent": "EducationalWebResearch/1.0",
    "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.8",
}


def probe_duckduckgo(session):
    print("-" * 65)
    print("DuckDuckGo HTML")
    print("-" * 65)

    response = session.get(
        "https://html.duckduckgo.com/html/",
        params={"q": QUERY},
        timeout=TIMEOUT,
    )

    print("HTTP status:", response.status_code)
    print("Response bytes:", len(response.content))

    soup = BeautifulSoup(
        response.text,
        "lxml",
    )

    links = soup.select("a.result__a")

    print("Search results:", len(links))

    for link in links[:5]:
        print("Title:", link.get_text(" ", strip=True))
        print("URL:", link.get("href"))
        print()

    return response.status_code == 200 and bool(links)


def probe_wikipedia(session):
    print("-" * 65)
    print("Wikipedia Search API")
    print("-" * 65)

    response = session.get(
        "https://ru.wikipedia.org/w/api.php",
        params={
            "action": "query",
            "list": "search",
            "srsearch": QUERY,
            "srlimit": 10,
            "format": "json",
        },
        timeout=TIMEOUT,
    )

    print("HTTP status:", response.status_code)
    print("Response bytes:", len(response.content))

    response.raise_for_status()

    results = response.json().get(
        "query", {}
    ).get("search", [])

    print("Search results:", len(results))

    for item in results[:5]:
        print("Title:", item["title"])
        print("Page ID:", item["pageid"])

    return bool(results)


def probe_page(session, url):
    print("-" * 65)
    print("PAGE ACCESS CHECK")
    print("-" * 65)

    response = session.get(
        url,
        timeout=TIMEOUT,
    )

    print("Requested URL:", url)
    print("Final URL:", response.url)
    print("Domain:", urlparse(response.url).hostname)
    print("HTTP status:", response.status_code)
    print("Response bytes:", len(response.content))

    response.raise_for_status()

    soup = BeautifulSoup(
        response.text,
        "lxml",
    )

    for element in soup.select(
        "script, style, nav, footer, header, noscript"
    ):
        element.decompose()

    title = (
        soup.title.get_text(" ", strip=True)
        if soup.title
        else ""
    )

    main = (
        soup.find("article")
        or soup.find("main")
        or soup.body
    )

    text = (
        main.get_text(" ", strip=True)
        if main
        else ""
    )

    print("Title:", title)
    print("Text characters:", len(text))
    print("Text words:", len(text.split()))
    print("Text preview:", text[:500])

    return bool(text)


def main():
    session = requests.Session()
    session.headers.update(HEADERS)

    checks = [
        (
            "DuckDuckGo",
            lambda: probe_duckduckgo(session),
        ),
        (
            "Wikipedia",
            lambda: probe_wikipedia(session),
        ),
        (
            "HTML page",
            lambda: probe_page(
                session,
                "https://ru.wikipedia.org/wiki/"
                "Татарская_кухня",
            ),
        ),
    ]

    results = {}

    print("=" * 65)
    print("CITY WEB SOURCE PROBE")
    print("=" * 65)

    for name, check in checks:
        try:
            results[name] = bool(check())

        except (requests.RequestException, ValueError) as error:
            print("Error:", error)
            results[name] = False

        time.sleep(2)

    session.close()

    print("=" * 65)
    print("PROBE SUMMARY")
    print("=" * 65)

    for name, success in results.items():
        status = "AVAILABLE" if success else "UNAVAILABLE"
        print(f"{name}: {status}")

    print("CITY SOURCE PROBE COMPLETED")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())