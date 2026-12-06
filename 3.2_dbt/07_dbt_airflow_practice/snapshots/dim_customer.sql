{% snapshot dim_customer %}

{{
    config(
        target_schema='p07_snapshots',
        unique_key='customer_id',
        strategy='timestamp',
        updated_at='updated_at',
        invalidate_hard_deletes=True
    )
}}

-- Lưu từng phiên bản khách hàng khi updated_at thay đổi (SCD Type 2).
select
    customer_id,
    first_name,
    last_name,
    email,
    city,
    customer_segment,
    updated_at
from {{ ref('stg_customers') }}

{% endsnapshot %}
