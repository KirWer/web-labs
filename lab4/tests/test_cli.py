import argparse
from pathlib import Path

import pytest

from run_spider import (
    BASE_DIR,
    positive_int,
    build_parser,
    resolve_path,
    prepare_spider,
    main,
)

from webscraper.spiders.news import NewsSpider
from webscraper.spiders.ecommerce import EcommerceSpider


pytestmark = pytest.mark.unit


class TestPositiveInt:

    @pytest.mark.parametrize(
        "value, expected",
        [
            ("1", 1),
            ("7", 7),
            ("20", 20),
            ("120", 120),
            ("001", 1),
            (" 5 ", 5),
        ],
    )
    def test_valid_values(self, value, expected):
        assert positive_int(value) == expected

    @pytest.mark.parametrize(
        "value",
        [
            "0",
            "-1",
            "-100",
            "abc",
            "1.5",
            "",
            " ",
        ],
    )
    def test_invalid_values(self, value):
        with pytest.raises(argparse.ArgumentTypeError):
            positive_int(value)


class TestArgumentParser:

    def test_parser_type(self):
        assert isinstance(
            build_parser(),
            argparse.ArgumentParser,
        )

    def test_news_defaults(self):
        args = build_parser().parse_args([
            "--spider", "news",
            "--output", "news.json",
        ])

        assert args.spider == "news"
        assert args.keywords == ""
        assert args.days == 7
        assert args.category == "all"
        assert args.stores == "all"
        assert args.output == "news.json"
        assert args.max_pages is None
        assert args.limit == 120
        assert args.log_file is None

    def test_ecommerce_defaults(self):
        args = build_parser().parse_args([
            "--spider", "ecommerce",
            "--output", "products.csv",
        ])

        assert args.spider == "ecommerce"
        assert args.category == "all"
        assert args.stores == "all"
        assert args.output == "products.csv"

    def test_news_custom_arguments(self):
        args = build_parser().parse_args([
            "--spider", "news",
            "--keywords", "Python,AI",
            "--days", "14",
            "--max-pages", "5",
            "--limit", "100",
            "--output", "results/news.json",
            "--log-file", "results/logs/news.log",
        ])

        assert args.keywords == "Python,AI"
        assert args.days == 14
        assert args.max_pages == 5
        assert args.limit == 100
        assert args.output == "results/news.json"
        assert args.log_file == "results/logs/news.log"

    def test_ecommerce_custom_arguments(self):
        args = build_parser().parse_args([
            "--spider", "ecommerce",
            "--category", "ноутбуки",
            "--stores", "webscraper,demoblaze",
            "--max-pages", "2",
            "--output", "results/products.csv",
        ])

        assert args.category == "ноутбуки"
        assert args.stores == "webscraper,demoblaze"
        assert args.max_pages == 2

    @pytest.mark.parametrize(
        "arguments",
        [
            [],
            ["--spider", "news"],
            ["--output", "news.json"],
            [
                "--spider", "unknown",
                "--output", "news.json",
            ],
            [
                "--spider", "news",
                "--output", "news.json",
                "--days", "0",
            ],
            [
                "--spider", "news",
                "--output", "news.json",
                "--days", "-7",
            ],
            [
                "--spider", "news",
                "--output", "news.json",
                "--limit", "0",
            ],
            [
                "--spider", "ecommerce",
                "--output", "products.csv",
                "--max-pages", "0",
            ],
            [
                "--spider", "news",
                "--output", "news.json",
                "--unknown-option",
            ],
        ],
    )
    def test_invalid_arguments(self, arguments):
        with pytest.raises(SystemExit) as error:
            build_parser().parse_args(arguments)

        assert error.value.code == 2

    def test_help(self, capsys):
        with pytest.raises(SystemExit) as error:
            build_parser().parse_args(["--help"])

        assert error.value.code == 0

        output = capsys.readouterr().out

        for argument in [
            "--spider",
            "--keywords",
            "--days",
            "--category",
            "--stores",
            "--output",
            "--max-pages",
            "--limit",
            "--log-file",
        ]:
            assert argument in output


class TestResolvePath:

    def test_base_directory(self):
        assert isinstance(BASE_DIR, Path)
        assert BASE_DIR.is_absolute()
        assert (BASE_DIR / "run_spider.py").is_file()

    def test_relative_path(self):
        result = resolve_path("results/news.json")

        assert result == (
            BASE_DIR / "results/news.json"
        ).resolve()

    def test_absolute_path(self, tmp_path):
        path = tmp_path / "products.csv"

        assert resolve_path(str(path)) == path.resolve()

    def test_parent_directory(self):
        result = resolve_path("../test.json")

        assert result == (
            BASE_DIR.parent / "test.json"
        ).resolve()

    def test_result_is_absolute(self):
        assert resolve_path("news.json").is_absolute()

    def test_independent_of_working_directory(
        self,
        monkeypatch,
        tmp_path,
    ):
        monkeypatch.chdir(tmp_path)

        assert resolve_path("news.json") == (
            BASE_DIR / "news.json"
        ).resolve()


class TestPrepareSpider:

    def test_news_spider(self):
        args = build_parser().parse_args([
            "--spider", "news",
            "--output", "news.json",
        ])

        spider_class, kwargs = prepare_spider(args)

        assert spider_class is NewsSpider

        assert kwargs == {
            "keywords": "",
            "days": 7,
            "max_pages": 30,
            "limit": 120,
        }

    def test_news_custom_arguments(self):
        args = build_parser().parse_args([
            "--spider", "news",
            "--keywords", "Python,AI",
            "--days", "14",
            "--max-pages", "5",
            "--limit", "100",
            "--output", "news.json",
        ])

        spider_class, kwargs = prepare_spider(args)

        assert spider_class is NewsSpider

        assert kwargs == {
            "keywords": "Python,AI",
            "days": 14,
            "max_pages": 5,
            "limit": 100,
        }

    def test_ecommerce_spider(self):
        args = build_parser().parse_args([
            "--spider", "ecommerce",
            "--output", "products.csv",
        ])

        spider_class, kwargs = prepare_spider(args)

        assert spider_class is EcommerceSpider

        assert kwargs == {
            "category": "all",
            "stores": "all",
            "max_pages": 20,
        }

    def test_ecommerce_custom_arguments(self):
        args = build_parser().parse_args([
            "--spider", "ecommerce",
            "--category", "ноутбуки",
            "--stores", "demoblaze",
            "--max-pages", "2",
            "--output", "products.csv",
        ])

        spider_class, kwargs = prepare_spider(args)

        assert spider_class is EcommerceSpider

        assert kwargs == {
            "category": "ноутбуки",
            "stores": "demoblaze",
            "max_pages": 2,
        }

        spider = spider_class(**kwargs)

        assert spider.category == "laptops"
        assert spider.stores == ["demoblaze"]

    @pytest.mark.parametrize(
        "category, stores",
        [
            ("unknown", "all"),
            ("laptops", "unknown"),
            ("laptops", "wildberries,ozon"),
            ("tablets", "demoblaze"),
            ("monitors", "webscraper"),
        ],
    )
    def test_invalid_ecommerce_configuration(
        self,
        category,
        stores,
    ):
        args = build_parser().parse_args([
            "--spider", "ecommerce",
            "--category", category,
            "--stores", stores,
            "--output", "products.csv",
        ])

        with pytest.raises(ValueError):
            prepare_spider(args)


class TestMainValidation:

    @pytest.mark.parametrize(
        "filename",
        [
            "news.txt",
            "news.xlsx",
            "news.xml",
            "news",
        ],
    )
    def test_invalid_output_format(
        self,
        monkeypatch,
        capsys,
        filename,
    ):
        monkeypatch.setattr(
            "sys.argv",
            [
                "run_spider.py",
                "--spider", "news",
                "--output", filename,
            ],
        )

        with pytest.raises(SystemExit) as error:
            main()

        assert error.value.code == 2

        assert (
            "Output file must have .json or .csv extension"
            in capsys.readouterr().err
        )

    @pytest.mark.parametrize(
        "category, stores",
        [
            ("unknown", "all"),
            ("laptops", "unknown"),
            ("laptops", "wildberries,ozon"),
            ("tablets", "demoblaze"),
        ],
    )
    def test_invalid_configuration(
        self,
        monkeypatch,
        category,
        stores,
    ):
        monkeypatch.setattr(
            "sys.argv",
            [
                "run_spider.py",
                "--spider", "ecommerce",
                "--category", category,
                "--stores", stores,
                "--output", "products.csv",
            ],
        )

        with pytest.raises(SystemExit) as error:
            main()

        assert error.value.code == 2

    def test_invalid_arguments_do_not_start_crawler(
        self,
        monkeypatch,
    ):
        def forbidden_crawler(*args, **kwargs):
            pytest.fail(
                "Crawler must not start with invalid arguments"
            )

        monkeypatch.setattr(
            "run_spider.CrawlerProcess",
            forbidden_crawler,
        )

        monkeypatch.setattr(
            "sys.argv",
            [
                "run_spider.py",
                "--spider", "ecommerce",
                "--stores", "unknown",
                "--output", "products.csv",
            ],
        )

        with pytest.raises(SystemExit) as error:
            main()

        assert error.value.code == 2