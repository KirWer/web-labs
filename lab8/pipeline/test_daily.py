import unittest
from unittest.mock import patch
from pipeline import daily as d


class TestDaily(unittest.TestCase):
    def test_sources(self):
        rows, bad = d.clean(d.collect(False))
        self.assertEqual(len(rows), 165)
        self.assertFalse(bad)
        d.validate_output(d.enrich(rows))

    def test_online_mock(self):
        with patch("pipeline.wiki.WikimediaClient._get_json", return_value={
            "query": {"pages": [{"title": "Статья", "extract": "Пример текста"}]}}):
            self.assertEqual(len(d.collect(True)), 168)

    def test_quarantine_and_duplicate(self):
        row = d.collect(False)[0]
        good, bad = d.clean([row, row, dict(row, title=" ")])
        self.assertEqual((len(good), len(bad)), (1, 1))

    def test_type(self):
        with self.assertRaises(TypeError):
            d.clean([dict(d.collect(False)[0], title=1)])

    def test_empty(self):
        with self.assertRaises(ValueError):
            d.load([])

    def test_output(self):
        with self.assertRaises(ValueError):
            d.validate_output([dict(d.collect(False)[0], keywords="bad")])
