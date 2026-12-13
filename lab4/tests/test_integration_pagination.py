import subprocess
import sys
from pathlib import Path

import pytest


pytestmark = [
    pytest.mark.integration,
    pytest.mark.browser,
]

BASE_DIR = Path(__file__).resolve().parents[1]


def test_real_ecommerce_pagination():

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "scripts.smoke_pagination",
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

    assert "Pages parsed: 3" in output

    assert "Cards found: 6" in output

    assert "Products collected: 6" in output

    assert "Unique URLs: 6" in output

    assert "Cleaning processed: 6" in output

    assert "Validation accepted: 6" in output

    assert "Deduplication unique: 6" in output

    assert "Dropped items: 0" in output

    assert "Page closed: True" in output

    assert "Errors: 0" in output

    assert "Finish reason: finished" in output

    assert "DYNAMIC PAGINATION TEST PASSED" in output

    assert "PRODUCT VALIDATION TEST PASSED" in output

    assert "PIPELINE CHAIN TEST PASSED" in output

    assert "PAGE CLEANUP TEST PASSED" in output

    assert (
        "REAL ECOMMERCE PAGINATION TEST PASSED"
        in output
    )

    assert "Traceback (most recent call last)" not in output