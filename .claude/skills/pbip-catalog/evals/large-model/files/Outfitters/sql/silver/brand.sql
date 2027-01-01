create or replace view silver.brand as
select s.mvgr1 as brand_cd,
       s.bezei as brand,
       upper(trim(s.herkl)) as origin,
       case when s.eigen = 'X' then 'Yes' else 'No' end as own_flag
from bronze.erp_brand s;
