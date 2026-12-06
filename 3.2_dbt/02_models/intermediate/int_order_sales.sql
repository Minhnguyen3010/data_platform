select
    orders.event_id,
    orders.order_id,
    orders.order_line_id,
    orders.order_date,
    customers.customer_id,
    customers.region as customer_region,
    orders.product_id,
    orders.product_category,
    orders.quantity,
    orders.unit_price,
    cast(orders.quantity * orders.unit_price as decimal(14, 2)) as sales_amount,
    orders.updated_at
from {{ ref('stg_order_lines') }} as orders
inner join {{ ref('customer_history') }} as customers
    on orders.customer_id = customers.customer_id
    and orders.order_date >= cast(customers.dbt_valid_from as date)
    and (
        customers.dbt_valid_to is null
        or orders.order_date < cast(customers.dbt_valid_to as date)
    )
