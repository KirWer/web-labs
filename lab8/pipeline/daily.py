"""ЛР 8. Этапы вызываются из Airflow, данные передаются через JSON."""
import csv
import json
import logging
import os
import re
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
INPUT = HERE / "inputs"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def collect(online):
    rows = []
    with (INPUT / "semantic_documents.csv").open(encoding="utf-8-sig", newline="") as f:
        videos = list(csv.DictReader(f))
    for source, records, fields in [
        ("terms", read(INPUT / "terms_report.json"), ("url", "name", "terms")),
        ("news", read(INPUT / "news.json"), ("url", "title", "summary")),
        ("video", videos, ("video_id", "title", "document"))
    ]:
        if not isinstance(records, list) or not records:
            raise ValueError(f"{source}: пустой источник или неверный формат")
        for record in records:
            if not isinstance(record, dict) or not set(fields) <= record.keys():
                raise ValueError(f"{source}: требуются поля {fields}")
            key, title, body = (record[k] for k in fields)
            if source == "terms":
                if not isinstance(body, list) or not all(isinstance(t, str) for t in body):
                    raise TypeError("terms должен быть списком строк")
                body = " ".join(body)
            rows.append(dict(source=source, key=key, title=title, text=body))
    if online:
        from pipeline.wiki import WikimediaClient
        client = WikimediaClient(min_delay=1)
        for title in read(HERE / "settings.json")["wiki_titles"]:
            page = client.get_wikipedia_article(title, include_langlinks=False)
            if not page or not page["text"]:
                raise ValueError(f"Wikipedia: пустой результат для {title}")
            rows.append(dict(source="wiki", key=page["url"], title=page["title"], text=page["text"]))
    return rows


def clean(rows):
    good, bad = {}, []
    for row in rows:
        for field in ("source", "key", "title", "text"):
            if not isinstance(row.get(field), str):
                raise TypeError(f"Ожидалась строка в поле {field}")
        item = {k: " ".join(v.split()) for k, v in row.items()}
        if not all(item.values()):
            bad.append(dict(record=row, reason="Пустое поле"))
        elif item["source"] != "video" and not item["key"].startswith(("https://", "http://")):
            bad.append(dict(record=row, reason="Некорректный URL"))
        else:
            good[item["source"], item["key"]] = item
    return list(good.values()), bad


def enrich(rows):
    from pipeline.vectorization import build_vectorizers, validate_vectorization
    cfg = read(HERE / "settings.json")
    stop = set("как что это для или его она при уже все они так был есть только когда который которые чтобы если того где этот было быть".split())
    docs = []
    for row in rows:
        words = re.findall(r"[а-яёa-z]{3,}", (row["title"] + " " + row["text"]).lower())
        docs.append(" ".join(w for w in words if w not in stop))
    vec = build_vectorizers(docs, max_features=cfg["features"], min_df=1, max_df=1.0)
    validate_vectorization(vec)
    for row, vector in zip(rows, vec.tfidf_matrix):
        pairs = sorted(zip(vector.data, vector.indices), key=lambda x: (-x[0], x[1]))
        row["keywords"] = [str(vec.feature_names[i]) for _, i in pairs[:cfg["keywords"]]]
    validate_output(rows)
    return rows


def validate_output(rows):
    if not rows:
        raise ValueError("Пустой результат")
    for row in rows:
        for field in ("source", "key", "title", "text"):
            if not isinstance(row.get(field), str) or not row[field].strip():
                raise ValueError(f"Ошибка выходной схемы: {field}")
        tags = row.get("keywords")
        if not isinstance(tags, list) or not tags or not all(isinstance(t, str) and t for t in tags):
            raise ValueError(f"Ошибка keywords: {row['key']}")


def load(rows):
    validate_output(rows)
    from airflow.settings import engine
    from sqlalchemy import text
    with engine.begin() as conn:
        conn.execute(text("CREATE SCHEMA IF NOT EXISTS lab8"))
        conn.execute(text("""CREATE TABLE IF NOT EXISTS lab8.documents (
            source TEXT NOT NULL, doc_key TEXT NOT NULL, title TEXT NOT NULL,
            body TEXT NOT NULL, keywords JSONB NOT NULL, PRIMARY KEY(source, doc_key))"""))
        conn.execute(text("""INSERT INTO lab8.documents VALUES
            (:source, :key, :title, :text, CAST(:keywords AS jsonb))
            ON CONFLICT (source, doc_key) DO UPDATE SET
            title=excluded.title, body=excluded.body, keywords=excluded.keywords"""),
            [dict(r, keywords=json.dumps(r["keywords"], ensure_ascii=False)) for r in rows])
        return conn.execute(text("SELECT count(*) FROM lab8.documents")).scalar()


def alert(context):
    import requests
    ti = context["ti"]
    msg = f"ЛР 8: сбой {ti.task_id}, запуск {ti.run_id}. {str(context.get('exception'))[:250]}"
    logging.error(json.dumps({"alert": msg}, ensure_ascii=False))
    save(ROOT / "results/last_failure.json", {"alert": msg})
    token, chat = os.getenv("LAB8_TOKEN"), os.getenv("LAB8_CHAT")
    if token and chat:
        try:
            response = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                                     json={"chat_id": chat, "text": msg}, timeout=10)
            if not response.ok:
                logging.error("Telegram HTTP %s", response.status_code)
        except requests.RequestException:
            logging.error("Telegram недоступен")


def run(stage, **context):
    start = time.monotonic()
    ti = context["ti"]
    params = context["params"]
    paths = dict(collect="raw/documents", clean="staging/documents", enrich="mart/documents")
    data = ROOT / "data"
    stages = ["collect", "clean", "enrich", "load", "report"]
    extra = {}
    n = 0
    try:
        if stage == "collect":
            rows = collect(params["online"])
            n = len(rows)
            if params["fault"] == "empty":
                rows = []
            elif params["fault"] == "type":
                rows[0]["title"] = 123
            elif params["fault"] == "quarantine":
                rows.append(dict(rows[0], title=" "))
                n += 1
        else:
            prev = stages[min(stages.index(stage)-1, 2)]
            rows = read(data / (paths[prev] + ".json"))
            n = len(rows)
            if stage == "clean":
                rows, bad = clean(rows)
                save(data / "quarantine/rejected.json", bad)
                extra.update(rejected=len(bad), duplicates=n-len(rows)-len(bad))
            elif stage == "enrich":
                rows = enrich(rows)
            elif stage == "load":
                extra["db_total"] = load(rows)
            elif stage == "report":
                extra["by_source"] = dict(Counter(r["source"] for r in rows))
                extra["top_terms"] = Counter(w for r in rows for w in r["keywords"]).most_common(15)
                extra["tasks"] = [ti.xcom_pull(task_ids=s) for s in stages[:-1]]
        if not rows:
            raise ValueError("Пустой результат на этапе " + stage)
        if stage in paths:
            save(data / (paths[stage] + ".json"), rows)
        metric = dict(stage=stage, run_id=ti.run_id, rows_in=n, rows_out=len(rows),
                      seconds=round(time.monotonic()-start, 4), **extra)
        if stage == "report":
            save(ROOT / "results/daily_report.json", metric)
        logging.info(json.dumps(metric, ensure_ascii=False))
        return metric
    except Exception as exc:
        logging.error(json.dumps(dict(stage=stage, run_id=ti.run_id, rows_in=n, rows_out=0,
                      seconds=round(time.monotonic()-start, 4), error=str(exc)), ensure_ascii=False))
        raise
