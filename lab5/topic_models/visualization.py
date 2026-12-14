from pathlib import Path

import numpy as np

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt


METHOD_LABELS = {
    "lda": "LDA",
    "nmf_frobenius": "NMF Frobenius",
    "nmf_kl": "NMF KL",
}

METHOD_COLORS = {
    "lda": "#2878B5",
    "nmf_frobenius": "#2A9D8F",
    "nmf_kl": "#E9A23B",
}


plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 11,
    "axes.titlesize": 13,
    "axes.labelsize": 11,
    "figure.titlesize": 15,
    "axes.spines.top": False,
    "axes.spines.right": False,
})


def save_figure(figure, path):
    path = Path(path)

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    figure.tight_layout()

    figure.savefig(
        path,
        dpi=300,
        bbox_inches="tight",
        facecolor="white",
    )

    plt.close(figure)

    print("Saved:", path.name)


def plot_dominant_topics(
    document_topic,
    path,
    title,
    color="#2878B5",
):
    n_topics = document_topic.shape[1]

    assigned = document_topic.sum(axis=1) > 0

    dominant = np.argmax(
        document_topic[assigned],
        axis=1,
    )

    counts = np.bincount(
        dominant,
        minlength=n_topics,
    )

    figure, axis = plt.subplots(
        figsize=(10, 5)
    )

    bars = axis.bar(
        np.arange(1, n_topics + 1),
        counts,
        color=color,
    )

    axis.bar_label(
        bars,
        padding=3,
    )

    axis.set_xticks(
        np.arange(1, n_topics + 1)
    )

    axis.set_xlabel("Номер темы")
    axis.set_ylabel("Количество документов")
    axis.set_title(title)

    axis.set_ylim(
        0,
        max(1, counts.max() * 1.15),
    )

    axis.grid(
        axis="y",
        alpha=0.2,
    )

    save_figure(figure, path)

    return counts.tolist()


def plot_document_heatmap(
    document_topic,
    path,
    title,
):
    dominant = np.argmax(
        document_topic,
        axis=1,
    )

    confidence = document_topic.max(
        axis=1
    )

    order = np.lexsort((
        -confidence,
        dominant,
    ))

    sorted_matrix = document_topic[order]

    figure, axis = plt.subplots(
        figsize=(10, 7)
    )

    image = axis.imshow(
        sorted_matrix,
        aspect="auto",
        interpolation="nearest",
        cmap="viridis",
        vmin=0,
        vmax=1,
    )

    n_topics = document_topic.shape[1]

    axis.set_xticks(
        np.arange(n_topics)
    )

    axis.set_xticklabels(
        np.arange(1, n_topics + 1)
    )

    axis.set_xlabel("Номер темы")

    axis.set_ylabel(
        "Документы, отсортированные по теме"
    )

    axis.set_title(title)

    figure.colorbar(
        image,
        ax=axis,
        label="Нормализованный вес",
    )

    save_figure(figure, path)


def plot_coherence_curves(
    experiments,
    best_rows,
    dataset,
    path,
):
    figure, axis = plt.subplots(
        figsize=(11, 6)
    )

    for method, label in METHOD_LABELS.items():

        rows = sorted(
            [
                row
                for row in experiments
                if row["dataset"] == dataset
                and row["method"] == method
            ],
            key=lambda row: row["n_topics"],
        )

        x = [
            row["n_topics"]
            for row in rows
        ]

        y = [
            row["coherence"]
            for row in rows
        ]

        color = METHOD_COLORS[method]

        axis.plot(
            x,
            y,
            marker="o",
            markersize=4,
            linewidth=1.8,
            label=label,
            color=color,
        )

        winner = next(
            row
            for row in best_rows
            if row["dataset"] == dataset
            and row["method"] == method
        )

        axis.scatter(
            winner["n_topics"],
            winner["coherence"],
            marker="*",
            s=200,
            color=color,
            edgecolor="black",
            linewidth=0.7,
            zorder=5,
        )

    axis.set_xticks(
        range(3, 21)
    )

    axis.set_xlabel("Количество тем")

    axis.set_ylabel("Когерентность c_v")

    axis.set_title(
        f"Подбор количества тем: {dataset}"
    )

    axis.legend()

    axis.grid(alpha=0.2)

    save_figure(figure, path)


def plot_baseline_vs_best(
    baseline,
    best_rows,
    dataset,
    path,
):
    methods = list(METHOD_LABELS)

    before = [
        next(
            row["coherence"]
            for row in baseline
            if row["dataset"] == dataset
            and row["method"] == method
        )
        for method in methods
    ]

    winners = [
        next(
            row
            for row in best_rows
            if row["dataset"] == dataset
            and row["method"] == method
        )
        for method in methods
    ]

    after = [
        row["coherence"]
        for row in winners
    ]

    x = np.arange(len(methods))
    width = 0.35

    figure, axis = plt.subplots(
        figsize=(10, 6)
    )

    bars_before = axis.bar(
        x - width / 2,
        before,
        width,
        label="Фиксированное k=10",
        color="#94A3B8",
    )

    bars_after = axis.bar(
        x + width / 2,
        after,
        width,
        label="Оптимальное k",
        color="#2A9D8F",
    )

    axis.bar_label(
        bars_before,
        fmt="%.4f",
        padding=3,
    )

    axis.bar_label(
        bars_after,
        labels=[
            f"{row['coherence']:.4f}\n"
            f"k={row['n_topics']}"
            for row in winners
        ],
        padding=3,
    )

    axis.set_xticks(x)

    axis.set_xticklabels([
        METHOD_LABELS[method]
        for method in methods
    ])

    axis.set_ylim(
        min(0, min(before + after) - 0.05),
        max(1.05, max(before + after) + 0.15),
    )

    axis.set_ylabel("Когерентность c_v")

    axis.set_title(
        f"Эффект автоматического подбора: {dataset}"
    )

    axis.legend()
    axis.grid(axis="y", alpha=0.2)

    save_figure(figure, path)


def plot_grouped_bars(
    rows,
    datasets,
    methods,
    value_key,
    path,
    title,
    ylabel,
    number_format="%.4f",
    log_scale=False,
):
    x = np.arange(len(datasets))

    width = 0.8 / len(methods)

    figure, axis = plt.subplots(
        figsize=(11, 6)
    )

    for index, method in enumerate(methods):

        values = [
            next(
                row[value_key]
                for row in rows
                if row["dataset"] == dataset
                and row["method"] == method
            )
            for dataset in datasets
        ]

        offset = (
            index - (len(methods) - 1) / 2
        ) * width

        bars = axis.bar(
            x + offset,
            values,
            width,
            label=METHOD_LABELS[method],
            color=METHOD_COLORS[method],
        )

        axis.bar_label(
            bars,
            fmt=number_format,
            padding=3,
        )

    axis.set_xticks(x)
    axis.set_xticklabels(datasets)

    axis.set_ylabel(ylabel)
    axis.set_title(title)

    if log_scale:
        axis.set_yscale("log")

    axis.margins(y=0.2)

    axis.legend()
    axis.grid(axis="y", alpha=0.2)

    save_figure(figure, path)


def plot_corpus_topic_weights(
    document_topic,
    records,
    path,
    title,
):
    groups = sorted({
        record["dataset"]
        for record in records
    })

    means = []

    for group in groups:

        mask = np.asarray([
            record["dataset"] == group
            for record in records
        ])

        means.append(
            document_topic[mask].mean(axis=0)
        )

    matrix = np.asarray(means)

    figure, axis = plt.subplots(
        figsize=(11, 4)
    )

    image = axis.imshow(
        matrix,
        aspect="auto",
        cmap="Blues",
        vmin=0,
        vmax=1,
    )

    axis.set_yticks(
        np.arange(len(groups))
    )

    axis.set_yticklabels(groups)

    axis.set_xticks(
        np.arange(matrix.shape[1])
    )

    axis.set_xticklabels(
        np.arange(1, matrix.shape[1] + 1)
    )

    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):

            value = matrix[i, j]

            axis.text(
                j,
                i,
                f"{value:.2f}",
                ha="center",
                va="center",
                color=(
                    "white"
                    if value > 0.5
                    else "black"
                ),
            )

    axis.set_xlabel("Номер темы")

    axis.set_ylabel("Исходный корпус")

    axis.set_title(title)

    figure.colorbar(
        image,
        ax=axis,
        label="Средний тематический вес",
    )

    save_figure(figure, path)