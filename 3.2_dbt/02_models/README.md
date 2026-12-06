# 02 — Models, ref, layer và materialization

Luồng model trong project:

```text
source(raw) → staging views → intermediate views → marts tables
```

- `staging`: đổi tên/cast kiểu dữ liệu, một model cho mỗi đầu vào.
- `intermediate`: join dòng đơn hàng với khách hàng bằng `ref()`.
- `marts`: aggregate doanh thu theo ngày, khu vực và nhóm sản phẩm.

`dbt_project.yml` mặc định materialize staging/intermediate thành `view`, marts
thành `table`. Mô tả model và cột, generic tests, unit test cùng lineage được
đọc từ YAML cạnh model.

## Chạy riêng luồng `02_models`

Chạy từ thư mục project `3.2_dbt`, không chạy lệnh dbt bên trong từng thư mục
con. Trên database rỗng, tạo profile và nạp seed trước:

```powershell
$env:DBT_PROFILES_DIR = (Resolve-Path 06_adapters\profiles).Path
dotenv -f ..\.env run -- dbt deps
dotenv -f ..\.env run -- dbt seed --target postgres
```

Chạy mart cùng toàn bộ upstream dependencies của nó:

```powershell
dotenv -f ..\.env run -- dbt build --select +fct_daily_sales --exclude resource_type:seed --target postgres
```

dbt lần theo dependency graph và chạy theo thứ tự: `stg_order_lines` cùng
`stg_customers` → snapshot `customer_history` → `int_order_sales` →
`fct_daily_sales`, rồi chạy tests liên quan. Dấu `+` trước tên model có nghĩa là
chọn cả upstream dependencies. Snapshot là dependency của intermediate model,
nên chỉ chạy `dbt run --select fct_daily_sales` sẽ không dựng snapshot trên
database mới; lệnh đó chỉ phù hợp sau khi các dependency đã tồn tại.

Muốn chạy toàn bộ models trong `02_models` kèm dependencies, dùng:

```powershell
dotenv -f ..\.env run -- dbt build --select +path:02_models --exclude resource_type:seed --target postgres
```

dbt chạy trong venv trên máy; PostgreSQL có thể là service Compose `db` hoặc
server cài riêng. Để xem graph đã được dbt phân giải trước khi chạy, dùng:
`dotenv -f ..\.env run -- dbt ls --select +fct_daily_sales`.

## Chạy và xem lineage

```powershell
dotenv -f ..\.env run -- dbt docs generate --target postgres
dotenv -f ..\.env run -- dbt docs serve --host 127.0.0.1
```

Mở URL được in ra bởi `dbt docs serve`; mục Lineage hiển thị quan hệ
`source → ref → mart`.
