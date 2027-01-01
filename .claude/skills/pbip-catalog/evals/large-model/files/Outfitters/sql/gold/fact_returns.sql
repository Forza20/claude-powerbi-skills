create or replace view gold.fact_returns as
select x.return_id as return_no,
       x.order_id as order_no,
       x.sku as product_id,
       x.store_no as store_id,
       x.reason_cd as reason_id,
       x.returned_on as return_date,
       x.qty as return_quantity,
       x.refund as refund_amount
from silver.returns x;
