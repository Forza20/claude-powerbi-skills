create view gold.fact_orders as
select o.order_id, o.customer_id, o.order_date, o.amount_ex_vat as net_amount
from silver.orders o;

create view gold.dim_customer as
select c.customer_id, c.country_name as country, c.revenue_band as segment
from silver.customers c;
