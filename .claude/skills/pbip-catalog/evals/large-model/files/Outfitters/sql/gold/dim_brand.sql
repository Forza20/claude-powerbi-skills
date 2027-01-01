create or replace view gold.dim_brand as
select x.brand_cd as brand_id,
       x.brand as brand_name,
       x.origin as country_of_origin,
       x.own_flag as is_own_brand
from silver.brand x;
