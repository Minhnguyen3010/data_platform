# 04 — Snapshots và SCD Type 2

`customer_history.sql` dùng timestamp strategy trên staging model;
`customer_id` là khóa nghiệp vụ và `updated_at` là dấu thời gian thay đổi. dbt
tạo các cột `dbt_valid_from` và
`dbt_valid_to`; bản hiện hành có `dbt_valid_to` rỗng.

```powershell
dotenv -f ..\.env run -- dbt seed --select raw_customers --target postgres
dotenv -f ..\.env run -- dbt snapshot --target postgres
```

Để thấy phiên bản thứ hai, sửa một khách hàng trong `01_project/seeds/raw_customers.csv`
với giá trị vùng mới và `updated_at` mới hơn, sau đó chạy lại `dbt seed` và
`dbt snapshot`. Snapshot cần giữ state giữa các lần chạy; không dùng
`--full-refresh` để thay thế lịch sử.

Chạy lại downstream models để áp dụng vùng mới chỉ cho doanh thu từ thời điểm
hiệu lực trở đi:

```powershell
dotenv -f ..\.env run -- dbt build --exclude resource_type:seed --target postgres
```
