create or replace view silver.product as
with cleaned as (
    select s.matnr as sku,
           s.maktx as sku_text,
           s.matkl as cat_id,
           s.mvgr1 as brand_cd,
           upper(trim(s.farbe)) as colour,
           s.groes as size_cd,
           s.ntgew::numeric as net_weight,
           s.stprs::numeric as list_price,
           to_date(s.ersda, 'YYYYMMDD') as launched,
           case when s.lvorm = 'X' then 'Yes' else 'No' end as active_flag
    from bronze.erp_mara s
)
select c.sku, c.sku_text, c.cat_id, c.brand_cd, c.colour, c.size_cd, c.net_weight, c.list_price, c.launched, c.active_flag
from cleaned c;
