create or replace view silver.supplier as
with cleaned as (
    select s.lifnr as vendor_no,
           s.name1 as vendor_name,
           coalesce(s.land1, 'Unknown') as vendor_country,
           s.zterm as terms,
           s.plifz::numeric as lead_days,
           j.score as vendor_score
    from bronze.erp_lfa1 s
    left join bronze.erp_lfm1 j on j.lifnr = s.lifnr
)
select c.vendor_no, c.vendor_name, c.vendor_country, c.terms, c.lead_days, c.vendor_score
from cleaned c;
