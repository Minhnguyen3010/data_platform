select
    cast(customer_id as varchar) as customer_id,
    cast(first_name as varchar) as first_name,
    cast(last_name as varchar) as last_name,
    cast(email as varchar) as email,
    cast(city as varchar) as city,
    cast(region as varchar) as region,
    cast(customer_segment as varchar) as customer_segment,
    cast(signup_date as date) as signup_date,
    cast(updated_at as timestamp) as updated_at
from {{ source('raw', 'raw_customers') }}
