import os
import streamlit as st
import plotly.graph_objects as go
from model import load

st.set_page_config(page_title="ЛР 8 · Веб-данные", layout="wide")
st.markdown("""<style>.block-container{padding-top:3.6rem;max-width:1450px}
[data-testid="stMetric"]{background:#edf6f5;padding:12px 16px;border-radius:12px}
h1,h3{color:#14374b}</style>""", unsafe_allow_html=True)
st.caption("ЛАБОРАТОРНАЯ 08   /   AIRFLOW   ·   POSTGRESQL")
st.title("Анализ веб-данных")
reports, history, alerts, issues = load(os.getenv("REPORT_DIR", "/reports"))
for issue in issues:
    st.warning(issue)


def bars(values, color, height):
    labels = list(values)
    fig = go.Figure(go.Bar(y=labels, x=list(values.values()), orientation="h",
                           marker_color=color, text=list(values.values()),
                           textposition="outside", cliponaxis=False,
                           hovertemplate="%{y} · %{x}<extra></extra>"))
    fig.update_layout(height=height, margin=dict(t=6, b=6, l=0, r=55),
                      plot_bgcolor="white", font=dict(color="#16394c", size=13),
                      bargap=.4, xaxis=dict(visible=False, rangemode="tozero"),
                      yaxis=dict(autorange="reversed", automargin=True))
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


a, b = st.columns([4, 1], vertical_alignment="bottom")
b.button("Обновить данные", use_container_width=True)
if reports:
    selected = a.selectbox("Сохранённый запуск", list(reports))
    run_id, info, duration, sources, terms = reports[selected]
    st.caption(f"Airflow  ·  {run_id}")
    for col, (name, value) in zip(st.columns(6), info.items()):
        col.metric(name, value)
    overview, experiments = st.tabs(["Показатели запуска", "Эксперименты и сбои"])
    with overview:
        left, right = st.columns(2, gap="large")
        with left:
            st.subheader("Документы по источникам")
            names = dict(news="Habr", terms="Металлургия", video="Видео", wiki="Wikipedia")
            bars({names.get(k,k):v for k,v in sorted(sources.items(), key=lambda p:-p[1])},
                 "#087f77", 190)
            st.subheader("Время этапов, с")
            bars(duration, "#4166a5", 215)
            st.caption("Сумма времени функций без ожидания и накладных расходов Airflow.")
        with right:
            st.subheader("Ключевые слова TF-IDF")
            st.caption("Число документов, в которых слово вошло в список ключевых.")
            bars(terms, "#26788e", 470)
        st.caption("Показатели взяты из JSON на момент запуска. После сбоя сохраняется предыдущий успешный отчёт.")
else:
    st.info("Успешных отчётов пока нет. Запустите lab8_daily_pipeline и обновите данные.")
    experiments = st.container()

with experiments:
    st.subheader("Шесть проверок пайплайна")
    st.dataframe([{k:str(r.get(k, "—")) for k in ("Эксперимент","Результат","Вход","Выход","Карантин","Дубли","В БД","Сумма, с")} for r in history],
                 use_container_width=True, hide_index=True)
    st.caption("Прочерк означает отсутствие метрики. Файл 03_rejected.json дополняет эксперимент с карантином.")
    for label, message in alerts.items():
        st.error(f"{label} · {message}")
    baseline = history[0].get("В БД")
    repeat = history[1].get("В БД")
    if baseline is not None and repeat is not None:
        st.info(f"Изменение числа строк в БД после повторной загрузки — {repeat-baseline:+d}.")
