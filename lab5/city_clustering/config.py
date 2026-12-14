from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]

RAW_CITIES_DIR = BASE_DIR / "data" / "raw" / "cities"

DICTIONARIES_DIR = BASE_DIR / "data" / "dictionaries"

RESULTS_DIR = BASE_DIR / "results" / "clusters"

PLOTS_DIR = BASE_DIR / "results" / "plots" / "clusters"


RANDOM_STATE = 42

MIN_SOURCES_PER_CITY = 10

TARGET_SOURCES_PER_CITY = 15

MAX_SOURCES_PER_CITY = 20

MIN_CLUSTERS = 2

MAX_CLUSTERS = 8

REQUEST_TIMEOUT = 30

REQUEST_DELAY = 2.0


CITIES = {
    "perm": {
        "name": "Пермь",
        "region": "Пермский край",
        "query": "традиционные блюда Перми",
    },
    "kungur": {
        "name": "Кунгур",
        "region": "Пермский край",
        "query": "традиционные блюда Кунгура",
    },
    "solikamsk": {
        "name": "Соликамск",
        "region": "Пермский край",
        "query": "традиционные блюда Соликамска",
    },
    "kudymkar": {
        "name": "Кудымкар",
        "region": "Пермский край",
        "query": "традиционные блюда Кудымкара",
    },
    "berezniki": {
        "name": "Березники",
        "region": "Пермский край",
        "query": "традиционные блюда Березников",
    },
    "kazan": {
        "name": "Казань",
        "region": "Татарстан",
        "query": "традиционные блюда Казани",
    },
    "ufa": {
        "name": "Уфа",
        "region": "Башкортостан",
        "query": "традиционные блюда Уфы",
    },
    "yekaterinburg": {
        "name": "Екатеринбург",
        "region": "Свердловская область",
        "query": "традиционные блюда Екатеринбурга",
    },
    "moscow": {
        "name": "Москва",
        "region": "Москва",
        "query": "традиционные блюда Москвы",
    },
    "nizhny_novgorod": {
        "name": "Нижний Новгород",
        "region": "Нижегородская область",
        "query": "традиционные блюда Нижнего Новгорода",
    },
    "saint_petersburg": {
        "name": "Санкт-Петербург",
        "region": "Санкт-Петербург",
        "query": "традиционные блюда Санкт-Петербурга",
    },
    "petrozavodsk": {
        "name": "Петрозаводск",
        "region": "Карелия",
        "query": "традиционные блюда Петрозаводска",
    },
    "novosibirsk": {
        "name": "Новосибирск",
        "region": "Новосибирская область",
        "query": "традиционные блюда Новосибирска",
    },
    "vladivostok": {
        "name": "Владивосток",
        "region": "Приморский край",
        "query": "традиционные блюда Владивостока",
    },
    "khabarovsk": {
        "name": "Хабаровск",
        "region": "Хабаровский край",
        "query": "традиционные блюда Хабаровска",
    },
}