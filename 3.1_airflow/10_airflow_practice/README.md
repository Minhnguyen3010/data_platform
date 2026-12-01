# Lab 10 - Airflow va PostgreSQL

Lab 10 duoc tao tu pipeline Lab 09 nhung luu du lieu vao PostgreSQL thay vi SQLite.

## Cau hinh

Thong tin ket noi lay tu `.env`:

- `POSTGRES_HOST`
- `POSTGRES_PORT`
- `POSTGRES_NAME`
- `POSTGRES_USER`
- `POSTGRES_PASSWORD`

Lab ket noi den PostgreSQL remote theo `POSTGRES_HOST` va `POSTGRES_PORT` trong `.env`;
database la `POSTGRES_NAME`. May chay Airflow can truy cap duoc PostgreSQL nay qua
mang. Service `db` trong Docker Compose la mot PostgreSQL rieng va khong duoc Lab 10
su dung.

## Chay

Khoi dong stack:

```powershell
docker compose --env-file .env --profile airflow -f 1.4_linux_git_docker\docker\docker-compose.yml up -d --build --force-recreate
```

Bat DAG `gold_sales_pipeline_postgres` tren giao dien Airflow va trigger mot lan.
DAG downstream la `gold_sales_downstream_postgres`.

Airflow dung custom image de cai `psycopg` cho DAG processor, scheduler va worker.
Khi cap nhat dependency, build lai image va recreate cac container bang lenh tren.
Co the kiem tra driver tren DAG processor:

```powershell
docker compose --env-file .env --profile airflow -f 1.4_linux_git_docker\docker\docker-compose.yml exec airflow-dag-processor python -c "import psycopg; print(psycopg.__version__)"
```

De kiem tra du lieu, ket noi SQL client toi host, port, va database trong `.env`,
sau do chay `SELECT * FROM gold_daily_sales;`.
