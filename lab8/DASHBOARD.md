# Панель ЛР 8

Распакуйте в lab8 рядом с docker-compose.yml. При наличии своего docker-compose.override.yml объедините блоки services вручную. В PowerShell из lab8 выполните:

```powershell
docker compose config --services
docker compose up -d --build dashboard
docker compose ps dashboard
```

Откройте http://localhost:8501 и нажмите «Обновить данные» после новых прогонов. Обычная команда docker compose up -d --build запускает весь проект вместе с панелью. Если Compose не обнаружил дополнение автоматически, используйте docker compose -f docker-compose.yml -f docker-compose.override.yml up -d --build dashboard.

Панель читает только результаты из results/daily_report.json и results/experiments. Значение «В БД» относится к моменту загрузки. Уведомления относятся к сохранённым экспериментам 04 и 05. Для проверки интерфейса на тестовых данных установите зависимости dashboard/requirements.txt и запустите python dashboard/test_dashboard.py.
