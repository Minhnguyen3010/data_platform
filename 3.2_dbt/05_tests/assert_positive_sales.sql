select *
from {{ ref('fct_daily_sales') }}
where gross_sales < 0
