import subprocess
import sys
from pathlib import Path

import pytest


pytestmark = pytest.mark.integration

BASE_DIR = Path(__file__).resolve().parents[1]


def test_real_scrapy_retry():

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "scripts.smoke_retry",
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

    assert "HTTP 429 RETRY PASSED" in output

    assert "HTTP 503 RETRY PASSED" in output

    assert "Total retries: 4" in output

    assert "Successful responses: 2" in output

    assert "REAL SCRAPY RETRY TEST PASSED" in output

    assert "Traceback (most recent call last)" not in output



def test_real_scrapy_retry_limit():

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "scripts.smoke_retry_limit",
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

    assert "Configured retry limit: 3" in output

    assert "HTTP 429 attempts: 4" in output

    assert "HTTP 503 attempts: 4" in output

    assert "Total HTTP requests: 8" in output

    assert "Total retries: 6" in output

    assert "Retry limit reached: 2" in output

    assert "Finish reason: finished" in output

    assert "HTTP 429 RETRY LIMIT PASSED" in output

    assert "HTTP 503 RETRY LIMIT PASSED" in output

    assert (
        "REAL SCRAPY RETRY LIMIT TEST PASSED"
        in output
    )

    assert "Traceback (most recent call last)" not in output