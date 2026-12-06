select
    cast(event_id as bigint) as event_id,
    cast(order_id as varchar) as order_id,
    cast(order_line_id as integer) as order_line_id,
    cast(customer_id as varchar) as customer_id,
    cast(order_date as date) as order_date,
    cast(product_id as varchar) as product_id,
    cast(product_category as varchar) as product_category,
    cast(quantity as integer) as quantity,
    cast(unit_price as decimal(12, 2)) as unit_price,
    cast(updated_at as timestamp) as updated_at
from {{ source('raw', 'raw_orders') }}
