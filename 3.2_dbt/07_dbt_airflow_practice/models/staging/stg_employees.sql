-- Chuẩn hóa kiểu dữ liệu nhân viên để dùng trong các mô hình downstream.
select
    employee_id::text as employee_id,
    first_name::text as first_name,
    last_name::text as last_name,
    email::text as email,
    department::text as department,
    hire_date::date as hire_date,
    updated_at::timestamp as updated_at
from {{ source('bronze', 'bronze_employees') }}
