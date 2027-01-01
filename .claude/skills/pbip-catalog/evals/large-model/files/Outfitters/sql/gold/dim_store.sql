create or replace view gold.dim_store as
select x.store_no as store_id,
       x.store_title as store_name,
       x.region_cd as region_id,
       x.opened as open_date,
       x.sqm as floor_area,
       x.format_cd as store_type,
       x.manager as manager_name
from silver.store x;
