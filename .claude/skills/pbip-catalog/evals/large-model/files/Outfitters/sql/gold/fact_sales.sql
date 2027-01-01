create or replace view gold.fact_sales as
select x.order_id as order_no,
       x.line_id as line_no,
       x.cust_id as customer_id,
       x.sku as product_id,
       x.store_no as store_id,
       x.emp_no as employee_id,
       x.cmp_id as campaign_id,
       x.curr_cd as currency_id,
       x.ordered_on as order_date,
       x.qty as quantity,
       x.amount_ex_vat as net_amount,
       x.discount as discount_amount,
       x.cost_price as unit_cost
from silver.sales x;
