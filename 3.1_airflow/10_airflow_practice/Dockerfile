ARG AIRFLOW_BASE_IMAGE=apache/airflow:3.1.7
FROM ${AIRFLOW_BASE_IMAGE}

ARG AIRFLOW_VERSION=3.1.7
ARG PYTHON_VERSION=3.12

USER airflow
RUN pip install --no-cache-dir \
    --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-${AIRFLOW_VERSION}/constraints-${PYTHON_VERSION}.txt" \
    "psycopg[binary]==3.2.9"

# dbt requires newer protobuf than the Airflow constraints allow.
RUN python -m venv /home/airflow/dbt-venv \
    && /home/airflow/dbt-venv/bin/pip install --no-cache-dir \
        "dbt-core>=1.11.0,<1.12.0" \
        "dbt-postgres==1.11.0"