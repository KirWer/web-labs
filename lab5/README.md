# ЛР5 — Векторный анализ веб-данных

Ляхин Кирилл Дмитриевич, АСУ9-25-1м.

Тематическое моделирование (LDA, NMF с потерями Frobenius и KL) и кластеризация городов по частотности упоминаний блюд (KMeans, Ward, Spectral).

Репозиторий: https://github.com/KirWer/web-labs. Коммит экспериментального кода: `acf79e8857317af226be6b672658667520bab4ca`. Демонстрационный скрипт и документация добавляются после экспериментов.

## Установка (Windows, PowerShell)

```powershell
git clone https://github.com/KirWer/web-labs.git
cd web-labs/lab5
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
```

Проверено на Python 3.12.10. Все команды ниже выполняются из `lab5`. При первом создании TextPreprocessor автоматически загружаются stopwords, wordnet, omw-1.4 и averaged_perceptron_tagger_eng; требуется интернет. Отдельная проверка: `python -m topic_models.nltk_resources --check-only` после первого запуска.

## Быстрая проверка

```powershell
python demo_topics.py
python -m pytest -q
python cluster_cities.py --site-dishes data/raw/cities/site_dishes.json --output results/smoke/cities
```

Демонстрационный скрипт использует искусственные тексты, не заменяет экспериментальные корпуса и сохраняет результаты в `results/smoke/`. Кластеризация использует сохранённые фактические упоминания блюд. Ожидается 101 успешный тест (в проверенном окружении 14 предупреждений). Для первого запуска NLTK нужен интернет.

## Структура

- `topic_models/` — предобработка, векторизация, модели, coherence и подбор числа тем.
- `city_clustering/` — словарное извлечение, матрица, кластеризация, визуализация и оценка устойчивости.
- `scripts/` — сбор данных, эксперименты и валидаторы.
- `data/raw/cities/` — источники и сохранённые данные о блюдах.
- `tests/` — pytest-тесты.
- `results/topics/`, `results/plots/topics/` — итоговые тематические эксперименты и 39 графиков.
- `results/clusters/final/`, `results/clusters/bootstrap/` — итоговые кластеры, семь графиков и оценка устойчивости.
- `docs/` — отчёт.

## Сбор и обработка веб-данных

Выполнять в отдельной рабочей копии, чтобы не перезаписывать опубликованные результаты. Полные скачанные тексты и обработанные корпуса не включены в Git. Повторный сбор зависит от доступности сайтов и не гарантирует идентичный исторический корпус.

```powershell
python -m scripts.collect_news --limit 500 --days 90 --max-pages 50
python -m scripts.collect_products
python -m scripts.validate_datasets
python -m scripts.preprocess_datasets --dataset all
python -m scripts.validate_processed
```

Валидаторы ориентированы на экспериментальные размеры и структуру данных; при изменении источников возможны расхождения. Новости — заголовки и аннотации Habr, 500 документов. Фактический период публикаций: 10.12.2026 07:35:51 — 13.12.2026 21:03:57 UTC (85,468333 часа), а 90 дней — запрошенное окно отбора. Товары — 340 описаний из демонстрационных каталогов WebScraper и DummyJSON. 582 демонстрационных отзыва (21 уникальный текст) сохранены отдельно и исключены из тематического корпуса. После очистки: 500 новостных и 326 товарных документов, всего 826.

## Тематическое моделирование

```powershell
python topic_modeling.py --dataset news --method lda --topics auto --output results/smoke/news_topics
python topic_modeling.py --dataset products --method nmf --topics 15 --output results/smoke/product_categories
python topic_modeling.py --dataset mixed --method both --topics 10 --compare --output results/smoke/mixed
```

LDA использует CountVectorizer, NMF — TF-IDF. NMF: init='nndsvda', max_iter=2000, random_state=42; Frobenius — solver='cd', KL — solver='mu'. Coherence c_v вычисляется Gensim на токенах, отфильтрованных по словарю векторизатора. Автоматический подбор проверяет k от 3 до 20.

Полный цикл экспериментов (перезаписывает соответствующие результаты):

```powershell
python -m scripts.run_lda --dataset all --topics 10
python -m scripts.run_nmf --dataset all --variant both --topics 10 --max-iter 2000
python -m scripts.evaluate_coherence
python -m scripts.select_topics --dataset all --method all --min-topics 3 --max-topics 20 --top-words 10
python -m scripts.validate_topic_selection
python -m scripts.build_topic_plots
python -m scripts.validate_topic_plots
```

### Результаты c_v при k=10

| Корпус | LDA | NMF Frobenius | NMF KL |
|---|---:|---:|---:|
| News | 0.330034 | 0.480052 | 0.366169 |
| Products | 0.473063 | 0.703752 | 0.562226 |
| Mixed | 0.539314 | 0.782882 | 0.556382 |

В 162 экспериментах подбора максимумы NMF Frobenius: news k=4 (0.553589), products k=5 (0.800152), mixed k=6 (0.816287). Полные таблицы — в `results/topics/topic_selection/`. Различия языка и предметной области смешанного корпуса затрудняют интерпретацию тем.

## Кластеризация городов

```powershell
python cluster_cities.py --site-dishes data/raw/cities/site_dishes.json --output results/smoke/cities
```

Для повторного сбора страниц по сохранённому списку URL (необязательно для воспроизведения кластеризации):

```powershell
python -m scripts.collect_city_food --input data/raw/cities/source_urls_revision.csv --output data/tmp/city_collection_revision --max-sites 35
```

Новый сбор требует повторного аудита источников; прежние решения проверки нельзя автоматически переносить на изменившиеся страницы. Использованы словарь блюд, частота присутствия блюда на уникальных сайтах города, L2-нормализация, перебор k=2..8 и silhouette. Ward использует евклидову геометрию, Spectral — косинусное сходство. Графики включают PCA, дендрограмму, тепловую карту и кривые качества.

| Метод | k | Silhouette |
|---|---:|---:|
| KMeans | 2 | 0.091571 |
| Ward | 2 | 0.091571 |
| Spectral | 3 | 0.096889 |

Матрица 15 × 99, 99 пар город–сайт. Из 192 загруженных страниц принято 108, отклонено 49, 35 остались без окончательного решения. Только два города достигли 10 сайтов; у Березников один сайт. Результаты предварительные: низкий silhouette и низкая bootstrap-устойчивость не позволяют считать кластеры надёжной типологией региональной кухни. Средний ARI по 200 повторным выборкам на метод: 0.2420, 0.2509, 0.3242 соответственно. Итоги сохранены в `results/clusters/bootstrap/`.

## Воспроизводимость

В чистой локальной копии установлены зависимости, пройдены 101 тест, проверена автоматическая загрузка NLTK, воспроизведены три метода кластеризации и семь графиков. После локального копирования исходных исторических корпусов повторены предобработка и три модели Mixed при k=10; значения c_v совпали до шести знаков. Точное воспроизведение исторического тематического эксперимента требует исходных корпусов; публичная копия предоставляет сборщики, демонстрационный запуск и сохранённые результаты, но не полный исторический текстовый снимок.
