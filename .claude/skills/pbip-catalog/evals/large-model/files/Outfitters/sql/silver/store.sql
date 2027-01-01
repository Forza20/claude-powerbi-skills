create or replace view silver.store as
with cleaned as (
    select s.werks as store_no,
           s.name1 as store_title,
           s.regio as region_cd,
           to_date(s.eroed, 'YYYYMMDD') as opened,
           s.verfl::numeric as sqm,
           coalesce(s.betrp, 'Unknown') as format_cd,
           j.ename as manager
    from bronze.pos_t001w s
    left join bronze.pos_staff j on j.werks = s.werks
)
select c.store_no, c.store_title, c.region_cd, c.opened, c.sqm, c.format_cd, c.manager
from cleaned c;
