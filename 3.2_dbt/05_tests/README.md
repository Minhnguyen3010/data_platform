# 05 — Data tests, unit tests và tài liệu

- YAML khai báo generic tests: `not_null`, `unique`, `relationships`,
  `accepted_values`, `dbt_utils.unique_combination_of_columns` và
  `dbt_expectations.expect_column_values_to_be_between`.
- `assert_positive_sales.sql` là singular test: trả về dòng lỗi nếu doanh thu
  âm; test pass khi query trả về 0 dòng.
- `daily_sales_aggregates_order_lines` là unit test với fixture đầu vào/kết quả
  mong đợi, dùng tính năng dbt 1.8+.
- Mô tả cột/model giúp `dbt docs generate` tạo catalog; lineage sinh từ
  `source()` và `ref()`.

Chạy:

```powershell
dotenv -f ..\.env run -- dbt deps
dotenv -f ..\.env run -- dbt test --target postgres
dotenv -f ..\.env run -- dbt test --select "test_type:unit" --target postgres
dotenv -f ..\.env run -- dbt docs generate --target postgres
```
