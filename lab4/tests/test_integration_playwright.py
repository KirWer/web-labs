import subprocess
import sys
from pathlib import Path

import pytest


pytestmark = [
    pytest.mark.integration,
    pytest.mark.browser,
]

BASE_DIR = Path(__file__).resolve().parents[1]


def test_real_scrapy_playwright():

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "scripts.smoke_playwright",
        ],
        cwd=BASE_DIR,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )

    output = result.stdout + "\n" + result.stderr

    assert result.returncode == 0, output

    assert "Static HTML cards: 0" in output

    assert "Rendered HTML cards: 3" in output

    assert "JavaScript executed: True" in output

    assert "Products extracted: 3" in output

    assert "Browsers launched: 1" in output

    assert "Pages opened: 1" in output

    assert "Pages closed: 1" in output

    assert "Page closed: True" in output

    assert "Errors: 0" in output

    assert "Finish reason: finished" in output

    assert "STATIC HTML TEST PASSED" in output

    assert "JAVASCRIPT RENDERING TEST PASSED" in output

    assert "PRODUCT EXTRACTION TEST PASSED" in output

    assert "PAGE CLEANUP TEST PASSED" in output

    assert (
        "REAL SCRAPY PLAYWRIGHT TEST PASSED"
        in output
    )

    assert "Traceback (most recent call last)" not in output