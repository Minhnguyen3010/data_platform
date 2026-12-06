# 01 — Project, seeds và nguồn dữ liệu

`dbt_project.yml` khai báo project, đường dẫn và materialization theo layer.
Hai CSV trong `seeds/` là dữ liệu lab; dbt nạp chúng thành bảng trong schema
`<target_schema>_raw`. Khai báo source trỏ tới các bảng seed này để minh họa
`source()` và tạo lineage đầu vào.

```powershell
cd 3.2_dbt
if (-not (Test-Path 06_adapters\profiles\profiles.yml)) {
    Copy-Item 06_adapters\profiles\profiles.yml.example 06_adapters\profiles\profiles.yml
}
$env:DBT_PROFILES_DIR = (Resolve-Path 06_adapters\profiles).Path
```

Chạy các lệnh dbt ở thư mục project:

```powershell
dotenv -f ..\.env run -- dbt deps
dotenv -f ..\.env run -- dbt seed --target postgres
```

Source freshness chỉ phù hợp khi đầu vào là bảng nguồn có timestamp nạp đáng
tin cậy; các CSV seed của lab không mô phỏng freshness production.
