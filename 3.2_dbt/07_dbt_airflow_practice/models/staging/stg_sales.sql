-- Chuẩn hóa giao dịch bán hàng; một dòng tương ứng một sale_id.
select
    sale_id::integer as sale_id,
    order_id::text as order_id,
    sale_date::date as sale_date,
    customer_id::text as customer_id,
    employee_id::text as employee_id,
    product_id::text as product_id,
    product_name::text as product_name,
    quantity::integer as quantity,
    unit_price::numeric(12, 2) as unit_price,
    discount_amount::numeric(12, 2) as discount_amount,
    updated_at::timestamp as updated_at
from {{ source('bronze', 'bronze_sales') }}
