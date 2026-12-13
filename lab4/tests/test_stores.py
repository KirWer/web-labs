import pytest

from webscraper.stores import (
    STORE_ALIASES,
    STORE_LABELS,
    SUPPORTED_STORES,
    normalize_stores,
)


pytestmark = pytest.mark.unit


class TestStoreConfiguration:

    def test_supported_stores(self):
        assert set(SUPPORTED_STORES) == {
            "webscraper",
            "demoblaze",
        }

    def test_store_count(self):
        assert len(SUPPORTED_STORES) == 2

    def test_store_labels(self):
        assert STORE_LABELS == {
            "webscraper": "Web Scraper",
            "demoblaze": "Demoblaze",
        }

    def test_aliases_reference_supported_stores(self):
        for store in STORE_ALIASES.values():
            assert store in SUPPORTED_STORES

    def test_unique_supported_stores(self):
        assert len(SUPPORTED_STORES) == len(
            set(SUPPORTED_STORES)
        )


class TestNormalizeStores:

    @pytest.mark.parametrize(
        "value, expected",
        [
            ("webscraper", ["webscraper"]),
            ("web scraper", ["webscraper"]),
            ("webscraper.io", ["webscraper"]),
            ("demoblaze", ["demoblaze"]),
            ("demo blaze", ["demoblaze"]),
            ("demoblaze.com", ["demoblaze"]),
        ],
    )
    def test_store_aliases(self, value, expected):
        assert normalize_stores(value) == expected

    @pytest.mark.parametrize(
        "value",
        [
            "all",
            "ALL",
            "все",
            "ВСЕ",
            "  all  ",
            "  все  ",
        ],
    )
    def test_all_stores(self, value):
        assert normalize_stores(value) == [
            "webscraper",
            "demoblaze",
        ]

    @pytest.mark.parametrize(
        "value, expected",
        [
            (
                "webscraper,demoblaze",
                ["webscraper", "demoblaze"],
            ),
            (
                "demoblaze,webscraper",
                ["demoblaze", "webscraper"],
            ),
            (
                "webscraper, demoblaze",
                ["webscraper", "demoblaze"],
            ),
            (
                "WEBSCRAPER, DEMOBLAZE",
                ["webscraper", "demoblaze"],
            ),
            (
                "webscraper.io,demoblaze.com",
                ["webscraper", "demoblaze"],
            ),
            (
                "web scraper, demo blaze",
                ["webscraper", "demoblaze"],
            ),
        ],
    )
    def test_multiple_stores(self, value, expected):
        assert normalize_stores(value) == expected

    @pytest.mark.parametrize(
        "value, expected",
        [
            (
                "  WEBSCRAPER  ",
                ["webscraper"],
            ),
            (
                "DemoBlaze",
                ["demoblaze"],
            ),
            (
                "web   scraper",
                ["webscraper"],
            ),
            (
                "\tdemo blaze\n",
                ["demoblaze"],
            ),
        ],
    )
    def test_case_and_whitespace(self, value, expected):
        assert normalize_stores(value) == expected

    @pytest.mark.parametrize(
        "value, expected",
        [
            (
                "webscraper,webscraper",
                ["webscraper"],
            ),
            (
                "demoblaze,demoblaze",
                ["demoblaze"],
            ),
            (
                "webscraper,webscraper.io",
                ["webscraper"],
            ),
            (
                "webscraper,demoblaze,webscraper",
                ["webscraper", "demoblaze"],
            ),
            (
                "demoblaze,webscraper,demoblaze",
                ["demoblaze", "webscraper"],
            ),
        ],
    )
    def test_duplicate_stores(self, value, expected):
        assert normalize_stores(value) == expected

    @pytest.mark.parametrize(
        "value",
        [
            "",
            "   ",
            "unknown",
            "wildberries",
            "ozon",
            "wildberries,ozon",
            "webscraper,unknown",
            "webscraper,",
            ",demoblaze",
            "webscraper,,demoblaze",
            "all,webscraper",
            None,
            123,
            [],
            {},
        ],
    )
    def test_invalid_stores(self, value):
        with pytest.raises(ValueError):
            normalize_stores(value)

    def test_unknown_store_error_message(self):
        with pytest.raises(
            ValueError,
            match="Unsupported store",
        ):
            normalize_stores("unknown")

    def test_empty_store_error_message(self):
        with pytest.raises(
            ValueError,
            match="Store list cannot be empty",
        ):
            normalize_stores("")

    def test_error_contains_available_stores(self):
        with pytest.raises(ValueError) as error:
            normalize_stores("unknown")

        message = str(error.value)

        assert "webscraper" in message
        assert "demoblaze" in message

    def test_result_is_list(self):
        result = normalize_stores("all")

        assert isinstance(result, list)

    def test_independent_results(self):
        first = normalize_stores("all")
        first.clear()

        second = normalize_stores("all")

        assert second == [
            "webscraper",
            "demoblaze",
        ]

    def test_idempotence(self):
        first = normalize_stores(
            "webscraper.io,demoblaze.com"
        )

        second = normalize_stores(
            ",".join(first)
        )

        assert first == second