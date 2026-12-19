import json
from pathlib import Path

FILES = [
    ("01_first_run", "Первый запуск"),
    ("02_repeat_run", "Повторная загрузка"),
    ("03_quarantine", "Карантин"),
    ("04_empty_failure", "Пустой результат"),
    ("05_type_failure", "Неверный тип"),
    ("06_recovery", "Восстановление"),
]


def load(root):
    reports, history, alerts, issues = {}, [], {}, []
    root = Path(root)
    paths = [(root / "daily_report.json", "Последний успешный отчёт")]
    paths += [(root / "experiments" / (key + ".json"), label) for key, label in FILES]
    for i, (path, label) in enumerate(paths):
        row = {"Эксперимент": label, "Результат": "Нет файла"}
        try:
            doc = json.loads(path.read_text(encoding="utf-8-sig"))
            if not isinstance(doc, dict):
                raise ValueError("ожидается объект JSON")
            if doc.get("alert"):
                alerts[label] = str(doc["alert"])
                row["Результат"] = "Сбой"
            else:
                tasks = {t["stage"]: t for t in doc["tasks"]}
                tasks["report"] = doc
                order = ["collect", "clean", "enrich", "load", "report"]
                duration = {k: float(tasks[k]["seconds"]) for k in order}
                if not isinstance(doc["by_source"], dict) or not doc["by_source"]:
                    raise ValueError("нет источников")
                terms = {str(k): int(n) for k, n in doc["top_terms"]}
                info = {"Вход": int(tasks["collect"]["rows_in"]),
                        "Выход": int(doc["rows_out"]),
                        "Карантин": int(tasks["clean"]["rejected"]),
                        "Дубли": int(tasks["clean"]["duplicates"]),
                        "В БД": int(tasks["load"]["db_total"]),
                        "Сумма, с": round(sum(duration.values()), 4)}
                row.update(info)
                row["Результат"] = "Успех"
                reports[label] = (doc["run_id"], info, duration, doc["by_source"], terms)
        except FileNotFoundError:
            pass
        except (ValueError, KeyError, TypeError, OSError) as exc:
            issues.append(f"{path.name} — {exc}")
            row["Результат"] = "Ошибка чтения"
        if i:
            history.append(row)
    return reports, history, alerts, issues
