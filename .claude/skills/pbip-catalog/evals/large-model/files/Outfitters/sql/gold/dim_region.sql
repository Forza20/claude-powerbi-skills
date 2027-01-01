create or replace view gold.dim_region as
select x.region_cd as region_id,
       x.region as region_name,
       x.country_name as country,
       x.director as sales_director
from silver.region x;
