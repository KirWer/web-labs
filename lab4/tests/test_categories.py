import pytest

from webscraper.categories import (
    CATEGORY_ALIASES,
    CATEGORY_LABELS,
    normalize_category,
    get_category_label,
)


pytestmark = pytest.mark.unit


class TestNormalizeCategory:

    @pytest.mark.parametrize(
        "value, expected",
        [
            ("all", "all"),
            ("все", "all"),
            ("все товары", "all"),

            ("laptop", "laptops"),
            ("laptops", "laptops"),
            ("ноутбук", "laptops"),
            ("ноутбуки", "laptops"),

            ("phone", "phones"),
            ("phones", "phones"),
            ("smartphone", "phones"),
            ("smartphones", "phones"),
            ("телефон", "phones"),
            ("телефоны", "phones"),
            ("смартфон", "phones"),
            ("смартфоны", "phones"),

            ("tablet", "tablets"),
            ("tablets", "tablets"),
            ("планшет", "tablets"),
            ("планшеты", "tablets"),

            ("monitor", "monitors"),
            ("monitors", "monitors"),
            ("монитор", "monitors"),
            ("мониторы", "monitors"),

            ("electronics", "electronics"),
            ("электроника", "electronics"),
        ],
    )
    def test_category_aliases(self, value, expected):
        assert normalize_category(value) == expected

    @pytest.mark.parametrize(
        "value, expected",
        [
            ("НОУТБУКИ", "laptops"),
            ("Ноутбуки", "laptops"),
            ("LAPTOPS", "laptops"),
            ("  ноутбуки  ", "laptops"),
            ("  ВСЕ   ТОВАРЫ  ", "all"),
            ("\tсмартфоны\n", "phones"),
        ],
    )
    def test_case_and_whitespace(self, value, expected):
        assert normalize_category(value) == expected

    @pytest.mark.parametrize(
        "value",
        [
            "",
            "   ",
            "unknown",
            "одежда",
            "обувь",
            "laptops,phones",
            None,
            123,
            [],
            {},
        ],
    )
    def test_invalid_category(self, value):
        with pytest.raises(ValueError):
            normalize_category(value)

    def test_error_message(self):
        with pytest.raises(
            ValueError,
            match="Unsupported category",
        ):
            normalize_category("unknown")

    def test_all_aliases_have_labels(self):
        for category in CATEGORY_ALIASES.values():
            assert category in CATEGORY_LABELS

    def test_idempotence(self):
        for category in CATEGORY_LABELS:
            normalized = normalize_category(category)

            assert normalize_category(normalized) == normalized


class TestCategoryLabels:

    @pytest.mark.parametrize(
        "value, expected",
        [
            ("all", "Все товары"),
            ("laptops", "Ноутбуки"),
            ("phones", "Смартфоны"),
            ("tablets", "Планшеты"),
            ("monitors", "Мониторы"),
            ("electronics", "Электроника"),
        ],
    )
    def test_category_labels(self, value, expected):
        assert get_category_label(value) == expected

    def test_russian_alias(self):
        assert get_category_label("ноутбук") == "Ноутбуки"

    def test_uppercase_alias(self):
        assert get_category_label("LAPTOPS") == "Ноутбуки"

    def test_invalid_label(self):
        with pytest.raises(ValueError):
            get_category_label("unknown")