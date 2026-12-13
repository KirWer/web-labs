import json

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns


BASE_DIR = Path(__file__).resolve().parents[1]
RESULTS_DIR = BASE_DIR / "results"
PLOTS_DIR = RESULTS_DIR / "plots"


CATEGORY_LABELS = {
    "laptops": "Ноутбуки",
    "phones": "Смартфоны",
    "tablets": "Планшеты",
    "monitors": "Мониторы",
}


STORE_LABELS = {
    "webscraper": "WebScraper.io",
    "demoblaze": "Demoblaze",
}


SPIDER_LABELS = {
    "news": "NewsSpider",
    "ecommerce": "EcommerceSpider",
}


RESOURCE_LABELS = {
    "image": "Изображения",
    "script": "JavaScript",
    "stylesheet": "CSS",
    "xhr": "XHR",
    "fetch": "Fetch",
    "font": "Шрифты",
    "document": "HTML",
}


BLUE = "#2563EB"
GREEN = "#059669"
ORANGE = "#EA580C"
PURPLE = "#7C3AED"
GRAY = "#64748B"


PALETTE = [
    BLUE,
    GREEN,
    ORANGE,
    PURPLE,
]


def configure_style():

    sns.set_theme(
        style="whitegrid",
        context="notebook",
        font="DejaVu Sans",
    )

    plt.rcParams.update({
        "figure.figsize": (10, 6),
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "axes.titlesize": 15,
        "axes.titleweight": "bold",
        "axes.labelsize": 12,
        "xtick.labelsize": 10,
        "ytick.labelsize": 10,
        "legend.fontsize": 10,
        "grid.alpha": 0.25,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "savefig.dpi": 300,
        "savefig.facecolor": "white",
        "axes.unicode_minus": False,
    })


def load_json(filename):

    path = RESULTS_DIR / filename

    with path.open(
        "r",
        encoding="utf-8",
    ) as file:

        return json.load(file)


def load_table(filename):

    return pd.read_csv(
        RESULTS_DIR / filename,
        encoding="utf-8",
    )


def save_plot(fig, filename):

    path = PLOTS_DIR / filename

    fig.tight_layout()

    fig.savefig(
        path,
        dpi=300,
        bbox_inches="tight",
        pad_inches=0.15,
    )

    plt.close(fig)

    assert path.is_file()
    assert path.stat().st_size > 0

    print(
        f"Saved: {filename} "
        f"({path.stat().st_size:,} bytes)"
    )


def add_bar_labels(ax, bars, fmt="%.0f"):

    ax.bar_label(
        bars,
        fmt=fmt,
        padding=5,
        fontsize=10,
        fontweight="medium",
    )

    ax.margins(y=0.15)


# --------------------------------------------------
# 01. Publications by date
# --------------------------------------------------

def plot_news_by_date():

    data = load_table(
        "news_by_date.csv"
    )

    dates = pd.to_datetime(
        data["date"]
    ).dt.strftime("%d.%m.%Y")

    fig, ax = plt.subplots()

    bars = ax.bar(
        dates,
        data["count"],
        color=BLUE,
        width=0.55,
    )

    add_bar_labels(ax, bars)

    ax.set_title(
        "Количество публикаций по датам"
    )

    ax.set_xlabel("Дата публикации")
    ax.set_ylabel("Количество публикаций")

    ax.set_ylim(
        0,
        data["count"].max() * 1.2,
    )

    save_plot(
        fig,
        "01_news_by_date.png",
    )


# --------------------------------------------------
# 02. Title length distribution
# --------------------------------------------------

def plot_title_lengths(news):

    lengths = news["title"].str.len()

    fig, ax = plt.subplots()

    ax.hist(
        lengths,
        bins=12,
        color=BLUE,
        edgecolor="white",
        alpha=0.85,
    )

    ax.axvline(
        lengths.mean(),
        color=ORANGE,
        linestyle="--",
        linewidth=2,
        label=f"Среднее: {lengths.mean():.2f}",
    )

    ax.axvline(
        lengths.median(),
        color=GREEN,
        linestyle="-.",
        linewidth=2,
        label=f"Медиана: {lengths.median():.2f}",
    )

    ax.set_title(
        "Распределение длины заголовков публикаций"
    )

    ax.set_xlabel(
        "Длина заголовка, символов"
    )

    ax.set_ylabel(
        "Количество публикаций"
    )

    ax.legend()

    save_plot(
        fig,
        "02_title_length_distribution.png",
    )


# --------------------------------------------------
# 03. Summary length distribution
# --------------------------------------------------

def plot_summary_lengths(news):

    lengths = news["summary"].str.len()

    fig, ax = plt.subplots()

    ax.hist(
        lengths,
        bins=18,
        color=GREEN,
        edgecolor="white",
        alpha=0.85,
    )

    ax.axvline(
        lengths.mean(),
        color=ORANGE,
        linestyle="--",
        linewidth=2,
        label=f"Среднее: {lengths.mean():.2f}",
    )

    ax.axvline(
        lengths.median(),
        color=BLUE,
        linestyle="-.",
        linewidth=2,
        label=f"Медиана: {lengths.median():.2f}",
    )

    ax.set_title(
        "Распределение длины описаний публикаций"
    )

    ax.set_xlabel(
        "Длина описания, символов"
    )

    ax.set_ylabel(
        "Количество публикаций"
    )

    ax.legend()

    save_plot(
        fig,
        "03_summary_length_distribution.png",
    )


# --------------------------------------------------
# 04. Products by store
# --------------------------------------------------

def plot_products_by_store():

    data = load_table(
        "products_by_store.csv"
    )

    labels = data["store"].map(
        STORE_LABELS
    )

    fig, ax = plt.subplots(
        figsize=(8, 7)
    )

    total = data["count"].sum()

    def format_percentage(percentage):

        count = round(
            percentage * total / 100
        )

        return (
            f"{percentage:.1f}%\n"
            f"({count})"
        )

    ax.pie(
        data["count"],
        labels=labels,
        autopct=format_percentage,
        colors=[BLUE, GREEN],
        startangle=90,
        pctdistance=0.72,
        wedgeprops={
            "width": 0.48,
            "edgecolor": "white",
            "linewidth": 2,
        },
        textprops={
            "fontsize": 11,
        },
    )

    ax.text(
        0,
        0,
        f"{total}\nтоваров",
        ha="center",
        va="center",
        fontsize=18,
        fontweight="bold",
    )

    ax.set_title(
        "Распределение товаров по магазинам"
    )

    save_plot(
        fig,
        "04_products_by_store.png",
    )


# --------------------------------------------------
# 05. Products by category
# --------------------------------------------------

def plot_products_by_category():

    data = load_table(
        "products_by_category.csv"
    )

    labels = data["category"].map(
        CATEGORY_LABELS
    )

    fig, ax = plt.subplots()

    bars = ax.bar(
        labels,
        data["count"],
        color=PALETTE,
        width=0.6,
    )

    add_bar_labels(ax, bars)

    ax.set_title(
        "Количество товаров по категориям"
    )

    ax.set_xlabel("Категория")
    ax.set_ylabel("Количество товаров")

    save_plot(
        fig,
        "05_products_by_category.png",
    )


# --------------------------------------------------
# 06. Products by store and category
# --------------------------------------------------

def plot_store_category():

    data = load_table(
        "products_by_store_category.csv"
    )

    pivot = data.pivot(
        index="category",
        columns="store",
        values="count",
    ).fillna(0)

    pivot = pivot.reindex([
        "laptops",
        "tablets",
        "phones",
        "monitors",
    ])

    pivot = pivot.reindex(
        columns=[
            "webscraper",
            "demoblaze",
        ],
        fill_value=0,
    )

    pivot.index = [
        CATEGORY_LABELS[value]
        for value in pivot.index
    ]

    pivot.columns = [
        STORE_LABELS[value]
        for value in pivot.columns
    ]

    fig, ax = plt.subplots()

    pivot.plot(
        kind="bar",
        ax=ax,
        color=[BLUE, GREEN],
        width=0.75,
    )

    for container in ax.containers:

        labels = [
            str(int(bar.get_height()))
            if bar.get_height() > 0
            else ""
            for bar in container
        ]

        ax.bar_label(
            container,
            labels=labels,
            padding=4,
        )

    ax.set_title(
        "Распределение категорий по магазинам"
    )

    ax.set_xlabel("Категория")
    ax.set_ylabel("Количество товаров")

    ax.tick_params(
        axis="x",
        rotation=0,
    )

    ax.legend(title="Магазин")
    ax.margins(y=0.15)

    save_plot(
        fig,
        "06_products_by_store_category.png",
    )


# --------------------------------------------------
# 07. Price distribution
# --------------------------------------------------

def plot_price_distribution(products):

    prices = products["price"]

    fig, ax = plt.subplots()

    ax.hist(
        prices,
        bins=18,
        color=BLUE,
        edgecolor="white",
        alpha=0.85,
    )

    ax.axvline(
        prices.mean(),
        color=ORANGE,
        linestyle="--",
        linewidth=2,
        label=f"Среднее: {prices.mean():.2f} USD",
    )

    ax.axvline(
        prices.median(),
        color=GREEN,
        linestyle="-.",
        linewidth=2,
        label=f"Медиана: {prices.median():.2f} USD",
    )

    ax.set_title(
        "Распределение стоимости товаров"
    )

    ax.set_xlabel("Стоимость, USD")
    ax.set_ylabel("Количество товаров")

    ax.legend()

    save_plot(
        fig,
        "07_price_distribution.png",
    )


# --------------------------------------------------
# 08. Mean price by category
# --------------------------------------------------

def plot_mean_price_by_category():

    data = load_table(
        "price_statistics.csv"
    )

    data = data.sort_values(
        "mean",
        ascending=False,
    )

    labels = data["category"].map(
        CATEGORY_LABELS
    )

    fig, ax = plt.subplots()

    bars = ax.bar(
        labels,
        data["mean"],
        color=PALETTE,
        width=0.6,
    )

    add_bar_labels(
        ax,
        bars,
        fmt="%.2f",
    )

    ax.set_title(
        "Средняя стоимость товаров по категориям"
    )

    ax.set_xlabel("Категория")

    ax.set_ylabel(
        "Средняя стоимость, USD"
    )

    save_plot(
        fig,
        "08_mean_price_by_category.png",
    )


# --------------------------------------------------
# 09. Price boxplot by category
# --------------------------------------------------

def plot_price_boxplot(products):

    data = products.copy()

    data["category_label"] = (
        data["category"].map(
            CATEGORY_LABELS
        )
    )

    order = [
        "Ноутбуки",
        "Смартфоны",
        "Мониторы",
        "Планшеты",
    ]

    fig, ax = plt.subplots()

    sns.boxplot(
        data=data,
        x="category_label",
        y="price",
        hue="category_label",
        order=order,
        hue_order=order,
        palette=PALETTE,
        legend=False,
        showmeans=True,
        meanprops={
            "marker": "D",
            "markerfacecolor": "white",
            "markeredgecolor": "black",
            "markersize": 5,
        },
        ax=ax,
    )

    counts = (
        data["category_label"]
        .value_counts()
    )

    labels = [
        f"{label}\n(n={counts[label]})"
        for label in order
    ]

    ax.set_xticks(
        range(len(order)),
        labels,
    )

    ax.set_title(
        "Диаграмма размаха цен по категориям"
    )

    ax.set_xlabel("Категория")
    ax.set_ylabel("Стоимость, USD")

    save_plot(
        fig,
        "09_price_boxplot_by_category.png",
    )


# --------------------------------------------------
# 10. Spider execution time
# --------------------------------------------------

def plot_execution_time():

    data = load_table(
        "spider_performance.csv"
    )

    labels = data["spider"].map(
        SPIDER_LABELS
    )

    fig, ax = plt.subplots()

    bars = ax.bar(
        labels,
        data["elapsed_seconds"],
        color=[BLUE, GREEN],
        width=0.5,
    )

    add_bar_labels(
        ax,
        bars,
        fmt="%.2f",
    )

    ax.set_title(
        "Продолжительность работы пауков"
    )

    ax.set_xlabel("Паук")
    ax.set_ylabel("Время выполнения, с")

    save_plot(
        fig,
        "10_spider_execution_time.png",
    )


# --------------------------------------------------
# 11. Spider throughput
# --------------------------------------------------

def plot_spider_throughput():

    data = load_table(
        "spider_performance.csv"
    )

    labels = data["spider"].map(
        SPIDER_LABELS
    )

    fig, ax = plt.subplots()

    bars = ax.bar(
        labels,
        data["records_per_minute"],
        color=[BLUE, GREEN],
        width=0.5,
    )

    add_bar_labels(
        ax,
        bars,
        fmt="%.2f",
    )

    ax.set_title(
        "Сравнение производительности пауков"
    )

    ax.set_xlabel("Паук")

    ax.set_ylabel(
        "Количество записей в минуту"
    )

    save_plot(
        fig,
        "11_spider_throughput.png",
    )


# --------------------------------------------------
# 12. Playwright requests by resource type
# --------------------------------------------------

def plot_playwright_requests():

    data = load_table(
        "playwright_requests.csv"
    )

    data = data.sort_values(
        "count",
        ascending=True,
    )

    labels = data["resource_type"].map(
        RESOURCE_LABELS
    )

    fig, ax = plt.subplots()

    colors = [
        GREEN
        if resource in {"xhr", "fetch"}
        else BLUE
        for resource in data["resource_type"]
    ]

    bars = ax.barh(
        labels,
        data["count"],
        color=colors,
        height=0.65,
    )

    ax.bar_label(
        bars,
        padding=5,
        fontsize=10,
    )

    ax.set_title(
        "Запросы Playwright по типам ресурсов"
    )

    ax.set_xlabel("Количество запросов")
    ax.set_ylabel("Тип ресурса")

    ax.set_xlim(
        0,
        data["count"].max() * 1.2,
    )

    save_plot(
        fig,
        "12_playwright_requests.png",
    )


# --------------------------------------------------
# Main
# --------------------------------------------------

def main():

    configure_style()

    PLOTS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    news = pd.DataFrame(
        load_json("news.json")
    )

    products = pd.DataFrame(
        load_json("products.json")
    )

    analysis = load_json(
        "analysis.json"
    )

    products["price"] = pd.to_numeric(
        products["price"],
        errors="raise",
    )

    assert len(news) == analysis[
        "news"
    ]["records"]

    assert len(products) == analysis[
        "products"
    ]["records"]

    assert np.isfinite(
        products["price"]
    ).all()

    print("=" * 60)
    print("BUILDING LAB 4 PLOTS")
    print("=" * 60)

    print(f"News records: {len(news)}")
    print(f"Product records: {len(products)}")
    print("Image format: PNG")
    print("Resolution: 300 DPI\n")

    plot_news_by_date()

    plot_title_lengths(news)

    plot_summary_lengths(news)

    plot_products_by_store()

    plot_products_by_category()

    plot_store_category()

    plot_price_distribution(products)

    plot_mean_price_by_category()

    plot_price_boxplot(products)

    plot_execution_time()

    plot_spider_throughput()

    plot_playwright_requests()

    expected_files = [
        "01_news_by_date.png",
        "02_title_length_distribution.png",
        "03_summary_length_distribution.png",
        "04_products_by_store.png",
        "05_products_by_category.png",
        "06_products_by_store_category.png",
        "07_price_distribution.png",
        "08_mean_price_by_category.png",
        "09_price_boxplot_by_category.png",
        "10_spider_execution_time.png",
        "11_spider_throughput.png",
        "12_playwright_requests.png",
    ]

    total_size = 0

    for filename in expected_files:

        path = PLOTS_DIR / filename

        assert path.is_file(), (
            f"Missing plot: {filename}"
        )

        assert path.stat().st_size > 0

        total_size += path.stat().st_size

    print("\n" + "=" * 60)
    print("PLOT GENERATION SUMMARY")
    print("=" * 60)

    print(
        f"Generated plots: {len(expected_files)}"
    )

    print("Resolution: 300 DPI")

    print(
        f"Total size: "
        f"{total_size / 1024 / 1024:.2f} MiB"
    )

    print(f"Output directory: {PLOTS_DIR}")

    print("\nALL PLOTS GENERATED SUCCESSFULLY")


if __name__ == "__main__":
    main()