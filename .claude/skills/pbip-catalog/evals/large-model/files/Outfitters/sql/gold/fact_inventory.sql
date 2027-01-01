create or replace view gold.fact_inventory as
select x.sku as product_id,
       x.whs_no as warehouse_id,
       x.counted_on as snapshot_date,
       x.stock_qty as on_hand,
       x.reserved_qty as reserved,
       x.blocked_qty as blocked,
       x.stock_amount as stock_value
from silver.inventory x;
