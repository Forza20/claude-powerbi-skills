create or replace view gold.dim_return_reason as
select x.reason_cd as reason_id,
       x.reason as reason_text,
       x.defect_flag as is_defect
from silver.return_reason x;
