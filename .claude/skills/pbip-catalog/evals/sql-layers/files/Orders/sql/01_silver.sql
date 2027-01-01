create table bronze.shop_orders (ordno text, custno text, orddt text, amt text, vat text);
create table bronze.crm_cust (cid text, cntry_cd text, rev_band text);

create view silver.orders as
select o.ordno::int as order_id,
       o.custno::int as customer_id,
       o.orddt::date as order_date,
       (o.amt::numeric - o.vat::numeric) as amount_ex_vat
from bronze.shop_orders o;

create view silver.customers as
select c.cid::int as customer_id,
       case when c.cntry_cd = 'DK' then 'Denmark' else c.cntry_cd end as country_name,
       c.rev_band as revenue_band
from bronze.crm_cust c;
