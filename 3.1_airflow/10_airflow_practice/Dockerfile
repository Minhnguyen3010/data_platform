ARG AIRFLOW_BASE_IMAGE=apache/airflow:3.1.7
FROM ${AIRFLOW_BASE_IMAGE}

USER root
RUN pip install --no-cache-dir "psycopg[binary]==3.2.9"

USER airflow
