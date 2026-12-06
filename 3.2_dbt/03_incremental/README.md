# 03 — Incremental và chiến lược nạp

`fct_order_events` là model incremental với `event_id` làm `unique_key`.
Mặc định model dùng append cho nguồn event bất biến, có `event_id` tăng dần:

```powershell
dotenv -f ..\.env run -- dbt build --select fct_order_events --target postgres
```

Chọn strategy khác khi adapter và bảng đích hỗ trợ:

```powershell
dotenv -f ..\.env run -- dbt build --select fct_order_events --target postgres --vars "{incremental_strategy: merge}"
dotenv -f ..\.env run -- dbt build --select fct_order_events --target postgres --full-refresh
```

- **append**: mẫu trong project; chỉ lấy `event_id` lớn hơn watermark. Phù hợp
  event bất biến, không xử lý được event đến muộn có ID thấp hơn watermark.
- **merge**: model hỗ trợ chọn strategy `merge` bằng biến ở trên; nó lọc lại
  từ watermark `updated_at` để adapter upsert theo `event_id`. Adapter phải hỗ
  trợ merge và `unique_key` phải đúng grain.
- **insert_overwrite**: thay partition, thường cần khai báo partition theo
  adapter; không bật trong model dùng chung vì cấu hình partition khác nhau.
- **microbatch**: cấu hình `event_time`, `begin` và `batch_size`; cần dbt phiên
  bản hỗ trợ microbatch (dbt 1.9+) và adapter có triển khai strategy này.

Ví dụ cấu hình Spark cho insert-overwrite (dựng một model riêng và chọn
partition phù hợp với storage):

```sql
{{
    config(
        materialized='incremental',
        incremental_strategy='insert_overwrite',
        partition_by=['event_date']
    )
}}
```

Ví dụ microbatch cho model event trên phiên bản dbt/adapter hỗ trợ:

```sql
{{
    config(
        materialized='incremental',
        incremental_strategy='microbatch',
        event_time='event_date',
        begin='2024-01-01',
        batch_size='day'
    )
}}
```

Không phải adapter nào cũng hỗ trợ cùng strategy. Kiểm tra ma trận hỗ trợ của
đúng phiên bản adapter trước khi đổi biến; `--full-refresh` dựng lại bảng từ đầu.
