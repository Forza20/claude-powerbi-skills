create or replace view gold.dim_product as
select x.sku as product_id,
       x.sku_text as product_name,
       x.cat_id as category_id,
       x.brand_cd as brand_id,
       x.colour as color,
       x.size_cd as size,
       x.net_weight as weight_kg,
       x.list_price,
       x.launched as launch_date,
       x.active_flag as is_active
from silver.product x;
