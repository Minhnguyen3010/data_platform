select
    order_date as sales_date,
    customer_region,
    product_category,
    count(distinct order_id) as order_count,
    sum(quantity) as quantity_sold,
    cast(sum(sales_amount) as decimal(14, 2)) as gross_sales
from {{ ref('int_order_sales') }}
group by
    order_date,
    customer_region,
    product_category
