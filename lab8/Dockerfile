FROM apache/airflow:2.11.0-python3.12

USER airflow

COPY requirements.txt /requirements.txt

RUN pip install --no-cache-dir \
    "apache-airflow==2.11.0" \
    -r /requirements.txt