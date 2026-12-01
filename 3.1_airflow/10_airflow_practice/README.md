# Lab 10 - Airflow va PostgreSQL

Lab 10 duoc tao tu pipeline Lab 09 nhung luu du lieu vao PostgreSQL thay vi SQLite.

## Cau hinh

Thong tin ket noi lay tu `.env`:

- `POSTGRES_NAME`
- `POSTGRES_USER`
- `POSTGRES_PASSWORD`
- `POSTGRES_PORT`

Trong Docker Compose, task Airflow ket noi den service PostgreSQL qua host `db`.
Docker Compose truyen cac gia tri nay vao moi container Airflow.

## Chay

Khoi dong stack:

```powershell
docker compose --env-file .env --profile airflow -f 1.4_linux_git_docker\docker\docker-compose.yml up -d
```

Bat DAG `gold_sales_pipeline_postgres` tren giao dien Airflow va trigger mot lan.
DAG downstream la `gold_sales_downstream_postgres`.

Kiem tra du lieu trong PostgreSQL:

```powershell
docker compose --env-file .env -f 1.4_linux_git_docker\docker\docker-compose.yml exec db psql -U data_platform -d data_platform -c "SELECT * FROM gold_daily_sales;"
```
