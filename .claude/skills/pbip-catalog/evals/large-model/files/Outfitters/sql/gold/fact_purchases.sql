create or replace view gold.fact_purchases as
select x.po_no as purchase_no,
       x.sku as product_id,
       x.vendor_no as supplier_id,
       x.whs_no as warehouse_id,
       x.ordered_on as order_date,
       x.received_on as receipt_date,
       x.qty as ordered_quantity,
       x.received_qty as received_quantity,
       x.po_amount as purchase_amount
from silver.purchases x;
