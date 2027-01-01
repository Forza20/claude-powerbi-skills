create or replace view gold.dim_category as
select x.cat_id as category_id,
       x.cat_name as category_name,
       x.dept as department,
       x.div_name as division
from silver.category x;
