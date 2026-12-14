from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup


USER_AGENT = "EducationalWebResearch/1.0"
TIMEOUT = 30

SOURCES = {
    "habr": "https://habr.com/ru/articles/",
    "webscraper_ajax": (
        "https://webscraper.io/test-sites/"
        "e-commerce/ajax/computers/laptops"
    ),
    "webscraper_static": (
        "https://webscraper.io/test-sites/"
        "e-commerce/allinone"
    ),
    "demoblaze": "https://www.demoblaze.com/",
}


def check_robots(session, url):
    parsed = urlparse(url)

    robots_url = (
        f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    )

    response = session.get(
        robots_url,
        timeout=TIMEOUT,
    )

    print("Robots URL:", robots_url)
    print("Robots status:", response.status_code)

    if response.status_code == 404:
        print("Robots policy: no robots.txt found")
        return True

    if response.status_code != 200:
        print("Robots policy: unable to verify")
        return False

    parser = RobotFileParser()
    parser.set_url(robots_url)
    parser.parse(response.text.splitlines())

    allowed = parser.can_fetch(USER_AGENT, url)

    print("Allowed:", allowed)

    return allowed


def inspect_habr(soup):
    articles = soup.select("article.tm-articles-list__item")

    print("Article cards:", len(articles))

    for article in articles[:3]:
        title = article.select_one("h2 a")
        date = article.select_one("time")
        summary = article.select_one(".article-formatted-body")

        print("-" * 50)

        print(
            "Title:",
            title.get_text(" ", strip=True)
            if title else None,
        )

        print(
            "Link:",
            title.get("href") if title else None,
        )

        print(
            "Date:",
            date.get("datetime") if date else None,
        )

        text = (
            summary.get_text(" ", strip=True)
            if summary else ""
        )

        print("Summary length:", len(text))

    pagination = soup.select('a[href*="/page"]')

    print("Pagination links:", len(pagination))

    print(
        "Pagination examples:",
        [a.get("href") for a in pagination[:5]],
    )


def inspect_webscraper(soup):
    cards = soup.select(".thumbnail")

    print("Product cards:", len(cards))

    for card in cards[:3]:
        title = card.select_one("a.title")
        price = card.select_one(".price")
        description = card.select_one(".description")

        print("-" * 50)

        print(
            "Title:",
            title.get("title")
            or title.get_text(" ", strip=True)
            if title else None,
        )

        print(
            "Price:",
            price.get_text(" ", strip=True)
            if price else None,
        )

        text = (
            description.get_text(" ", strip=True)
            if description else ""
        )

        print("Description:", text)
        print("Description length:", len(text))

    links = sorted({
        a.get("href")
        for a in soup.select("a[href]")
        if "/computers" in a.get("href", "")
        or "/phones" in a.get("href", "")
    })

    print("Category links:", links[:15])


def inspect_demoblaze(soup):
    cards = soup.select("#tbodyid .card")

    print("Static product cards:", len(cards))

    scripts = [
        script.get("src")
        for script in soup.select("script[src]")
    ]

    print("JavaScript files:", scripts[:15])


def probe_source(session, name, url):
    print("\n" + "=" * 70)
    print("SOURCE:", name)
    print("URL:", url)
    print("=" * 70)

    try:
        if not check_robots(session, url):
            print("[SKIPPED] Robots policy")
            return False

        response = session.get(
            url,
            timeout=TIMEOUT,
        )

        print("HTTP status:", response.status_code)
        print("Final URL:", response.url)
        print("Response bytes:", len(response.content))
        print("Encoding:", response.encoding)
        print("Elapsed seconds:", response.elapsed.total_seconds())

        response.raise_for_status()

        soup = BeautifulSoup(
            response.content,
            "lxml",
        )

        print(
            "Page title:",
            soup.title.get_text(" ", strip=True)
            if soup.title else None,
        )

        if name == "habr":
            inspect_habr(soup)

        elif name.startswith("webscraper"):
            inspect_webscraper(soup)

        elif name == "demoblaze":
            inspect_demoblaze(soup)

        print("[OK] HTTP probe completed")

        return True

    except requests.RequestException as error:
        print("[ERROR]", type(error).__name__, str(error))
        return False


def main():
    results = {}

    with requests.Session() as session:
        session.headers.update({
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "ru,en;q=0.9",
        })

        for name, url in SOURCES.items():
            results[name] = probe_source(
                session,
                name,
                url,
            )

    print("\n" + "=" * 70)
    print("SOURCE PROBE SUMMARY")
    print("=" * 70)

    for name, success in results.items():
        status = "OK" if success else "FAILED/SKIPPED"
        print(f"{name:<25} {status}")

    print(
        "Successful HTTP probes:",
        f"{sum(results.values())}/{len(results)}",
    )

    print("=" * 70)


if __name__ == "__main__":
    main()