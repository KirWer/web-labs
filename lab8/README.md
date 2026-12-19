# Лабораторная работа № 8 · Сквозной анализ веб-данных

**Интеллектуальный анализ web-данных** · Python 3.12 · Airflow 2.11 · PostgreSQL 16 · Streamlit

Пайплайн собирает документы из четырёх источников, проверяет их структуру, выделяет ключевые слова и обновляет таблицу PostgreSQL. В контрольном прогоне обработано **168 документов**. Повторный запуск оставил 168 уникальных ключей. Два искусственных сбоя остановили обработку до записи в базу.

![Восстановление после двух ошибок](docs/screenshots/recovery.webp)

## Запуск в Windows и PyCharm

Нужны Git и запущенный Docker Desktop с Linux-контейнерами. На первом запуске требуется интернет для загрузки образов и зависимостей.

```powershell
git clone https://github.com/KirWer/web-labs.git
Set-Location web-labs/lab8
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

В новом файле `.env` задайте разные пароли для `POSTGRES_PASSWORD` и `AIRFLOW_ADMIN_PASSWORD`. Для строки подключения используйте длинный случайный пароль из латинских букв и цифр. Значения по умолчанию для пользователя и базы PostgreSQL — `airflow`. Учётные данные применяются при первой инициализации тома. Для работы без Telegram оставьте `LAB8_TOKEN` и `LAB8_CHAT` пустыми. Не публикуйте файл `.env`.

Из папки `lab8` запустите весь стенд одной командой.

```powershell
docker compose up -d --build
```

Проверьте `docker compose ps -a`. Сервис airflow-init завершается с кодом 0. PostgreSQL, scheduler, webserver и dashboard продолжают работать. Сервис dashboard определён в docker-compose.override.yml. Если он не появился в списке, выполните `docker compose -f docker-compose.yml -f docker-compose.override.yml up -d --build`.

1. Откройте [Airflow](http://localhost:8080) и войдите с AIRFLOW_ADMIN_USER и AIRFLOW_ADMIN_PASSWORD из .env.
2. При необходимости запустите lab8_system_check вручную. Он проверяет Python, каталоги и подключение к базе. Отчёт сохраняется в results/system_check.json.
3. Включите **lab8_daily_pipeline**. Он создаётся на паузе. Планировщик может сразу поставить в очередь последний интервал. Дождитесь его завершения или выберите Trigger DAG для ручного запуска.
4. Для штатного режима задайте online=true и fault=none. Если Wikipedia недоступна, задайте online=false для обработки 165 локальных документов. В архивных отчётах сверяйте run_id с выбранным запуском.
5. Откройте [дашборд](http://localhost:8501) и нажмите «Обновить данные». Остановить сервисы с сохранением тома можно командой `docker compose down`.

## Источники и алгоритм

| Практика | Вклад |
|---|---|
| 2 | 34 ресурса металлургической тематики из terms_report.json |
| 3 | Адаптированный клиент Wikimedia запрашивает 3 статьи при online=true |
| 4 | 120 публикаций Habr из выгрузки Scrapy news.json |
| 5 | Модуль vectorization.py строит общую матрицу TF-IDF |
| 6 | 11 семантических описаний видео из semantic_documents.csv |

Локальные снимки лежат в pipeline/inputs. Обновляется по сети только Wikipedia. Повторный анализ видео и загрузка весов не требуются. Названия статей, размер словаря и число ключевых слов задаются в pipeline/settings.json.

| Задача | Операция | Результат |
|---|---|---|
| collect | Проверяет наличие полей и собирает документы | data/raw/documents.json |
| clean | Проверяет типы, нормализует пробелы, исключает пустые поля и неверные URL, удаляет повторы | data/staging/documents.json и data/quarantine/rejected.json |
| enrich | Выбирает до пяти ключевых слов по TF-IDF и проверяет выходную схему | data/mart/documents.json |
| load | Выполняет транзакционный UPSERT по паре source и doc_key | lab8.documents |
| report | Агрегирует метрики и частоты ключевых слов | results/daily_report.json |

Владелец пяти задач — kir. Расписание — ежедневно в 03:00 по Москве, пока работают Docker и планировщик. Настроены catchup=False, один активный запуск, три повтора через 20 секунд и лимит 10 минут на попытку. Файлы этапов общие для последовательных запусков. При повторном выполнении старого этапа после нового прогона следует заново запускать всю цепочку.

## Проверка и эксперименты

В Airflow выберите Trigger DAG. Для каждого опыта дождитесь конечного статуса. Время в таблице складывается из измерений функций и исключает ожидание Airflow.

| Опыт | online | fault | Наблюдение | Сумма, с |
|---|---|---|---|---:|
| 01. Первый запуск | true | none | 168 документов | 4,7207 |
| 02. Повтор | true | none | 168 уникальных ключей | 4,4284 |
| 03. Карантин | true | quarantine | Из 169 записей принято 168, отклонена 1 | 4,6948 |
| 04. Пустой результат | false | empty | collect завершился ошибкой | — |
| 05. Подмена типа title | false | type | clean завершился ошибкой | — |
| 06. Восстановление | true | none | 168 строк, 168 уникальных ключей | 5,6154 |

После обоих сбоев количество строк оставалось равным 168. При отключении Wikipedia ранее записанные статьи остаются в БД. Метрика load.rows_out учитывает как вставки, так и обновления. db_total показывает число строк во всей таблице на момент загрузки.

```powershell
docker compose exec airflow-scheduler airflow dags list-import-errors
docker compose exec airflow-scheduler python -m unittest discover -s /opt/airflow/pipeline -p test_daily.py -v
docker compose exec postgres psql -U airflow -d airflow -c "SELECT COUNT(*) AS total, COUNT(DISTINCT (source, doc_key)) AS unique_keys FROM lab8.documents;"
docker compose exec postgres psql -U airflow -d airflow -c "SELECT source, COUNT(*) FROM lab8.documents GROUP BY source ORDER BY source;"
```

Шесть тестов проверяют локальные источники, ответ Wikipedia с подменой сетевого вызова, карантин и дубли, тип заголовка, пустую загрузку и выходную схему.

## Наблюдаемость

В логах задач есть JSON с run_id, stage, rows_in, rows_out и seconds. При окончательном сбое обработчик сохраняет results/last_failure.json. Для уведомлений создайте бота через [BotFather](https://t.me/BotFather), отправьте ему сообщение, задайте LAB8_TOKEN и LAB8_CHAT в .env и выполните `docker compose up -d`. Проверьте доставку в режиме empty.

| Пустой результат | Неверный тип поля |
|---|---|
| ![Ошибка collect](docs/screenshots/empty.webp) | ![Ошибка clean](docs/screenshots/type.webp) |

![Оповещение о сбое clean](docs/screenshots/telegram.webp)

Дашборд читает JSON в режиме только для чтения. После сбоя в daily_report.json остаётся последний успешный отчёт. Для сохранения истории вручную копируйте его после опытов 01, 02, 03 и 06 в results/experiments под именами 01_first_run.json, 02_repeat_run.json, 03_quarantine.json и 06_recovery.json. Для опытов 04 и 05 сохраняйте last_failure.json как 04_empty_failure.json и 05_type_failure.json. Для опыта 03 дополнительно сохраните data/quarantine/rejected.json как 03_rejected.json.

![Дашборд после восстановления](docs/screenshots/dashboard.webp)

[Показатели при проверке карантина](docs/screenshots/quarantine.webp)

![Эксперименты и сбои в Streamlit](docs/screenshots/experiments.webp)

## Ресурсы и ограничения

Контрольные прогоны использовали локальный Docker без платных облачных вычислений. Денежная стоимость электроэнергии не измерялась. Для оценки измерьте среднюю дополнительную мощность компьютера в кВт и умножьте на полное время прогона в часах и тариф за кВт·ч. Время функций из отчёта не учитывает работу постоянно запущенных сервисов.
