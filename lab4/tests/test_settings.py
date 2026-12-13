import ast
from collections import Counter
from pathlib import Path

import pytest

from scrapy.settings import Settings
from scrapy.utils.misc import load_object

from webscraper import settings


pytestmark = pytest.mark.unit

SETTINGS_PATH = Path(settings.__file__)


class TestSettingsStructure:

    def test_settings_file_exists(self):
        assert SETTINGS_PATH.is_file()

    def test_valid_python_syntax(self):
        source = SETTINGS_PATH.read_text(
            encoding="utf-8"
        )

        tree = ast.parse(source)

        assert isinstance(tree, ast.Module)

    def test_no_duplicate_settings(self):
        source = SETTINGS_PATH.read_text(
            encoding="utf-8"
        )

        tree = ast.parse(source)
        names = []

        for node in tree.body:
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        if target.id.isupper():
                            names.append(target.id)

            elif isinstance(node, ast.AnnAssign):
                if isinstance(node.target, ast.Name):
                    if node.target.id.isupper():
                        names.append(node.target.id)

        duplicates = {
            name: count
            for name, count in Counter(names).items()
            if count > 1
        }

        assert not duplicates, (
            f"Duplicate settings: {duplicates}"
        )

    def test_bot_name(self):
        assert settings.BOT_NAME == "webscraper"

    def test_spider_modules(self):
        assert settings.SPIDER_MODULES == [
            "webscraper.spiders"
        ]

    def test_new_spider_module(self):
        assert settings.NEWSPIDER_MODULE == (
            "webscraper.spiders"
        )

    def test_scrapy_settings_loading(self):
        config = Settings()

        config.setmodule(
            "webscraper.settings",
            priority="project",
        )

        assert config.get("BOT_NAME") == "webscraper"


class TestRequestSettings:

    def test_robots_txt(self):
        assert settings.ROBOTSTXT_OBEY is True

    def test_concurrent_requests(self):
        assert settings.CONCURRENT_REQUESTS == 8

    def test_concurrent_requests_per_domain(self):
        assert (
            settings.CONCURRENT_REQUESTS_PER_DOMAIN
            == 2
        )

    def test_concurrency_consistency(self):
        assert (
            0
            < settings.CONCURRENT_REQUESTS_PER_DOMAIN
            <= settings.CONCURRENT_REQUESTS
        )

    def test_download_delay(self):
        assert settings.DOWNLOAD_DELAY == 2

    def test_randomized_delay(self):
        assert (
            settings.RANDOMIZE_DOWNLOAD_DELAY
            is True
        )

    def test_download_timeout(self):
        assert settings.DOWNLOAD_TIMEOUT == 60

    def test_user_agent(self):
        assert isinstance(settings.USER_AGENT, str)
        assert settings.USER_AGENT.strip()

    def test_default_headers(self):
        assert "Accept" in (
            settings.DEFAULT_REQUEST_HEADERS
        )

        assert "Accept-Language" in (
            settings.DEFAULT_REQUEST_HEADERS
        )

    def test_cookies_enabled(self):
        assert settings.COOKIES_ENABLED is True

    def test_telnet_disabled(self):
        assert settings.TELNETCONSOLE_ENABLED is False


class TestRetrySettings:

    def test_retry_enabled(self):
        assert settings.RETRY_ENABLED is True

    def test_retry_times(self):
        assert settings.RETRY_TIMES == 3

    @pytest.mark.parametrize(
        "status_code",
        [408, 429, 500, 502, 503, 504],
    )
    def test_retry_http_codes(self, status_code):
        assert status_code in (
            settings.RETRY_HTTP_CODES
        )

    def test_unique_retry_codes(self):
        codes = settings.RETRY_HTTP_CODES

        assert len(codes) == len(set(codes))

    def test_success_not_retried(self):
        assert 200 not in settings.RETRY_HTTP_CODES


class TestAutoThrottleSettings:

    def test_autothrottle_enabled(self):
        assert settings.AUTOTHROTTLE_ENABLED is True

    def test_start_delay(self):
        assert settings.AUTOTHROTTLE_START_DELAY == 2

    def test_max_delay(self):
        assert settings.AUTOTHROTTLE_MAX_DELAY == 60

    def test_delay_consistency(self):
        assert (
            0
            < settings.AUTOTHROTTLE_START_DELAY
            <= settings.AUTOTHROTTLE_MAX_DELAY
        )

    def test_target_concurrency(self):
        assert (
            settings.AUTOTHROTTLE_TARGET_CONCURRENCY
            == 1.0
        )


class TestPipelineSettings:

    def test_pipeline_count(self):
        assert len(settings.ITEM_PIPELINES) == 3

    def test_cleaning_priority(self):
        assert settings.ITEM_PIPELINES[
            "webscraper.pipelines.CleaningPipeline"
        ] == 100

    def test_validation_priority(self):
        assert settings.ITEM_PIPELINES[
            "webscraper.pipelines.ValidationPipeline"
        ] == 200

    def test_duplication_priority(self):
        assert settings.ITEM_PIPELINES[
            "webscraper.pipelines.DuplicationPipeline"
        ] == 300

    def test_pipeline_execution_order(self):
        ordered = sorted(
            settings.ITEM_PIPELINES,
            key=settings.ITEM_PIPELINES.get,
        )

        assert ordered == [
            "webscraper.pipelines.CleaningPipeline",
            "webscraper.pipelines.ValidationPipeline",
            "webscraper.pipelines.DuplicationPipeline",
        ]

    def test_unique_priorities(self):
        priorities = list(
            settings.ITEM_PIPELINES.values()
        )

        assert len(priorities) == len(
            set(priorities)
        )

    @pytest.mark.parametrize(
        "pipeline_path",
        [
            "webscraper.pipelines.CleaningPipeline",
            "webscraper.pipelines.ValidationPipeline",
            "webscraper.pipelines.DuplicationPipeline",
        ],
    )
    def test_pipeline_import(self, pipeline_path):
        pipeline_class = load_object(pipeline_path)

        assert callable(
            pipeline_class.process_item
        )


class TestPlaywrightSettings:

    @pytest.mark.parametrize(
        "protocol",
        ["http", "https"],
    )
    def test_download_handlers(self, protocol):
        assert settings.DOWNLOAD_HANDLERS[
            protocol
        ] == (
            "scrapy_playwright.handler."
            "ScrapyPlaywrightDownloadHandler"
        )

    def test_download_handler_import(self):
        handler = load_object(
            settings.DOWNLOAD_HANDLERS["https"]
        )

        assert callable(handler)

    def test_asyncio_reactor(self):
        assert settings.TWISTED_REACTOR == (
            "twisted.internet.asyncioreactor."
            "AsyncioSelectorReactor"
        )

    def test_browser_type(self):
        assert (
            settings.PLAYWRIGHT_BROWSER_TYPE
            == "chromium"
        )

    def test_headless_mode(self):
        assert settings.PLAYWRIGHT_LAUNCH_OPTIONS[
            "headless"
        ] is True

    def test_launch_timeout(self):
        assert settings.PLAYWRIGHT_LAUNCH_OPTIONS[
            "timeout"
        ] == 60000

    def test_navigation_timeout(self):
        assert (
            settings.PLAYWRIGHT_DEFAULT_NAVIGATION_TIMEOUT
            == 60000
        )

    def test_max_contexts(self):
        assert settings.PLAYWRIGHT_MAX_CONTEXTS == 2

    def test_max_pages_per_context(self):
        assert (
            settings.PLAYWRIGHT_MAX_PAGES_PER_CONTEXT
            == 2
        )


class TestExportSettings:

    def test_utf8_encoding(self):
        assert settings.FEED_EXPORT_ENCODING == "utf-8"

    def test_json_indent(self):
        assert settings.FEED_EXPORT_INDENT == 2


class TestLoggingSettings:

    def test_logging_enabled(self):
        assert settings.LOG_ENABLED is True

    def test_log_level(self):
        assert settings.LOG_LEVEL == "INFO"

    def test_log_format(self):
        assert "%(asctime)s" in settings.LOG_FORMAT
        assert "%(name)s" in settings.LOG_FORMAT
        assert "%(levelname)s" in settings.LOG_FORMAT
        assert "%(message)s" in settings.LOG_FORMAT

    def test_log_date_format(self):
        assert settings.LOG_DATEFORMAT == (
            "%Y-%m-%d %H:%M:%S"
        )

    def test_statistics_enabled(self):
        assert settings.STATS_DUMP is True