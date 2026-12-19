"""Run from lab8 after staging, before committing. Reads the Git index only."""
from pathlib import Path
import subprocess
import re
import sys

def git(*args):
    return subprocess.check_output(["git", *args], cwd=Path(__file__).resolve().parent)

required = """README.md .env.example .gitignore Dockerfile requirements.txt config.yaml
docker-compose.yml docker-compose.override.yml dags/lab8_daily_pipeline.py dags/system_check.py
pipeline/__init__.py pipeline/diagnostics.py pipeline/daily.py pipeline/settings.json
pipeline/wiki.py pipeline/vectorization.py pipeline/test_daily.py pipeline/inputs/news.json
pipeline/inputs/semantic_documents.csv pipeline/inputs/terms_report.json
dashboard/app.py dashboard/model.py dashboard/Dockerfile dashboard/requirements.txt""".split()
required += ["docs/screenshots/"+x+".webp" for x in "dashboard empty quarantine recovery telegram type".split()]
required += ["results/experiments/"+x+".json" for x in
             "01_first_run 02_repeat_run 03_quarantine 03_rejected 04_empty_failure 05_type_failure 06_recovery".split()]
files = set(git("ls-files","-z","--",".").decode().strip("\0").split("\0"))
errors = ["Missing: "+name for name in sorted(set(required)-files)]
for name in sorted(files):
    path = Path(name)
    if not name:
        continue
    if (path.name.startswith(".env") and path.name != ".env.example") or name.startswith(("logs/","data/")):
        errors.append("Unexpected: "+name)
    if path.suffix in (".py",".json",".md",".yaml",".yml",".example",".txt"):
        data = git("show",":./"+name)
        if re.search(rb"\d{7,12}:[A-Za-z0-9_-]{30,}", data):
            errors.append("Possible bot token: "+name)
print("\n".join(errors) if errors else "OK: required files in Git index, no obvious Telegram token.")
sys.exit(bool(errors))
