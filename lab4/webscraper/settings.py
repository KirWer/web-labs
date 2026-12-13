BOT_NAME = "webscraper"

SPIDER_MODULES = ["webscraper.spiders"]
NEWSPIDER_MODULE = "webscraper.spiders"

# Website crawling rules
ROBOTSTXT_OBEY = True

# Request limits
CONCURRENT_REQUESTS = 8
CONCURRENT_REQUESTS_PER_DOMAIN = 2
DOWNLOAD_DELAY = 2
RANDOMIZE_DOWNLOAD_DELAY = True
DOWNLOAD_TIMEOUT = 60

# Retry configuration
RETRY_ENABLED = True
RETRY_TIMES = 3

RETRY_HTTP_CODES = [
    408,
    429,
    500,
    502,
    503,
    504,
]

# Adaptive request throttling
AUTOTHROTTLE_ENABLED = True
AUTOTHROTTLE_START_DELAY = 2
AUTOTHROTTLE_MAX_DELAY = 60
AUTOTHROTTLE_TARGET_CONCURRENCY = 1.0

# HTTP settings
COOKIES_ENABLED = True
TELNETCONSOLE_ENABLED = False

USER_AGENT = "EducationalWebScraper/1.0"

DEFAULT_REQUEST_HEADERS = {
    "Accept": (
        "text/html,application/xhtml+xml,"
        "application/xml;q=0.9,*/*;q=0.8"
    ),
    "Accept-Language": "ru,en;q=0.9",
}

# Item processing pipelines
ITEM_PIPELINES = {
    "webscraper.pipelines.CleaningPipeline": 100,
    "webscraper.pipelines.ValidationPipeline": 200,
    "webscraper.pipelines.DuplicationPipeline": 300,
}

# Scrapy-Playwright integration
DOWNLOAD_HANDLERS = {
    "http": (
        "scrapy_playwright.handler."
        "ScrapyPlaywrightDownloadHandler"
    ),
    "https": (
        "scrapy_playwright.handler."
        "ScrapyPlaywrightDownloadHandler"
    ),
}

TWISTED_REACTOR = (
    "twisted.internet.asyncioreactor."
    "AsyncioSelectorReactor"
)

# Browser configuration
PLAYWRIGHT_BROWSER_TYPE = "chromium"

PLAYWRIGHT_LAUNCH_OPTIONS = {
    "headless": True,
    "timeout": 60000,
}

PLAYWRIGHT_DEFAULT_NAVIGATION_TIMEOUT = 60000
PLAYWRIGHT_MAX_CONTEXTS = 2
PLAYWRIGHT_MAX_PAGES_PER_CONTEXT = 2

# Export configuration
FEED_EXPORT_ENCODING = "utf-8"
FEED_EXPORT_INDENT = 2

# Logging
LOG_ENABLED = True
LOG_LEVEL = "INFO"

LOG_FORMAT = (
    "%(asctime)s [%(name)s] "
    "%(levelname)s: %(message)s"
)

LOG_DATEFORMAT = "%Y-%m-%d %H:%M:%S"

STATS_DUMP = True