{{
    config(
        materialized='incremental',
        unique_key='event_id',
        incremental_strategy=var('incremental_strategy', 'append')
    )
}}

select
    event_id,
    order_id,
    order_line_id,
    customer_id,
    order_date as event_date,
    product_id,
    product_category,
    quantity,
    unit_price,
    updated_at
from {{ ref('stg_order_lines') }}

{% if is_incremental() %}
    {% if var('incremental_strategy', 'append') == 'append' %}
where event_id > (select coalesce(max(event_id), 0) from {{ this }})
    {% else %}
where updated_at >= (
    select coalesce(max(updated_at), cast('1900-01-01 00:00:00' as timestamp))
    from {{ this }}
)
    {% endif %}
{% endif %}
