{{
    config(
        materialized='incremental', -- Sử dụng incremental để chỉ đọc các bản ghi mới hoặc cập nhật.
        incremental_strategy='merge', -- Sử dụng chiến lược merge để cập nhật các bản ghi đã tồn tại.
        unique_key='sale_id'
    )
}}

-- Tính doanh thu và chỉ đọc lại các giao dịch mới/cập nhật khi chạy incremental.
select
    sale_id,
    order_id,
    sale_date,
    customer_id,
    employee_id,
    product_id,
    product_name,
    quantity,
    unit_price,
    discount_amount,
    (quantity * unit_price)::numeric(12, 2) as gross_revenue,
    {{ calculate_net_revenue('quantity', 'unit_price', 'discount_amount') }} as net_revenue,
    updated_at
from {{ ref('stg_sales') }}

{% if is_incremental() %}
where updated_at >= (
    select coalesce(max(updated_at), '1900-01-01'::timestamp) - interval '7 days'
    from {{ this }}
)
{% endif %}
