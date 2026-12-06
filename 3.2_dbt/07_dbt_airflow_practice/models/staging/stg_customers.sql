-- Chuẩn hóa kiểu dữ liệu và chọn các thuộc tính khách hàng từ Bronze.
select
    customer_id::text as customer_id,
    first_name::text as first_name,
    last_name::text as last_name,
    email::text as email,
    city::text as city,
    customer_segment::text as customer_segment,
    updated_at::timestamp as updated_at
from {{ source('bronze', 'bronze_customers') }}
