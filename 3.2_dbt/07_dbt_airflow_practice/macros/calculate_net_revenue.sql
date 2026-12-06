{# Tính doanh thu thuần: số lượng nhân đơn giá rồi trừ khoản giảm giá. #}
{% macro calculate_net_revenue(quantity, unit_price, discount_amount) %}
    ({{ quantity }} * {{ unit_price }} - coalesce({{ discount_amount }}, 0))::numeric(12, 2)
{% endmacro %}
