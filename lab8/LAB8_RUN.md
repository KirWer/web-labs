# ЛР 8. Ежедневный анализ веб-документов

Дополнение к уже работающему проекту lab8 с Airflow 2.11, LocalExecutor, PostgreSQL 16 и DAG system_check. Распакуйте в lab8. В архиве requirements.txt заменяет ранее пустой файл. Если туда уже внесены зависимости, добавьте строку scikit-learn==1.6.1 вручную.

## Запуск из PowerShell в lab8

```powershell
docker compose up -d --build
docker compose exec airflow-scheduler airflow dags list-import-errors
docker compose exec airflow-scheduler python -m unittest discover -s /opt/airflow/pipeline -p test_daily.py
```

Откройте http://localhost:8080 и выберите lab8_daily_pipeline. DAG изначально приостановлен. Включение разрешает планировщику сразу запустить последний доступный интервал. Плановый запуск в 03:00 по Москве использует online=true и fault=none. Для ручной проверки без сети выберите Trigger DAG, выключите online и оставьте fault=none. При одновременных запусках второй дождётся первого.

## Происхождение данных

В pipeline/inputs находятся снимки terms_report.json из ЛР 2, news.json из ЛР 4 и semantic_documents.csv из ЛР 6. Видео повторно не обрабатываются. Клиент ЛР 3 адаптирован для запросов без перевода и загрузки картинок. Названия статей и настройки TF-IDF заданы в pipeline/settings.json. Из ЛР 5 взят модуль vectorization.py. Текст заголовка и документа преобразуется в TF-IDF, для каждой строки выбирается до пяти слов с наибольшим весом. Это выделение ключевых слов, отдельная тематическая модель не обучается.

## Проверка результата

```powershell
Get-Content .\results\daily_report.json -Encoding UTF8
docker compose exec postgres psql -U airflow -d airflow -c "SELECT source,count(*) FROM lab8.documents GROUP BY source ORDER BY source;"
```

Повторите запуск с теми же параметрами и сравните числа. Вход без сети содержит 34 ресурса, 120 новостей и 11 видео. В онлайн-режиме запрашиваются ещё три статьи. В таблице остаются ранее загруженные статьи даже после автономного запуска. Ключ UPSERT состоит из источника и URL или video_id. Отдельная схема lab8 находится в базе airflow. Метрика collect.rows_in считает прочитанные документы. У load.rows_out учитываются все обработанные строки, включая обновления. db_total показывает размер всей таблицы.

## Эксперименты

При ручном запуске выключите online. Значение fault=quarantine добавит запись с пустым названием, проверьте data/quarantine/rejected.json. Значение type вызовет ошибку типа в clean, empty остановит collect. В обоих случаях загрузка не начнётся. Дождитесь окончания трёх повторных попыток, сохраните скриншот Graph и проверьте results/last_failure.json. Файлы этапов и daily_report.json отражают последние успешные записи, проверяйте run_id. Для восстановления выберите none. Для сдачи нужны скриншоты успеха и сбоя именно основного DAG.

По умолчанию оповещение записывается в лог и файл. Для Telegram добавьте в .env значения LAB8_TOKEN и LAB8_CHAT, а в общий блок environment с якорем &airflow-env в docker-compose.yml добавьте строки с тем же отступом, что у PYTHONPATH.

```yaml
LAB8_TOKEN: ${LAB8_TOKEN:-}
LAB8_CHAT: ${LAB8_CHAT:-}
```

Выполните docker compose up -d и проверьте доставку тестовым сбоем. Не публикуйте .env и токен. Для остановки без удаления тома используйте docker compose down. Перед публикацией проверьте git status, включая наличие pipeline/inputs.
