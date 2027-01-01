create or replace view gold.dim_warehouse as
select x.whs_no as warehouse_id,
       x.whs_name as warehouse_name,
       x.region_cd as region_id,
       x.max_pallets as capacity
from silver.warehouse x;
