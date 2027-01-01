create or replace view silver.web_sessions as
with cleaned as (
    select s.sid as sess_id,
           s.uid as cust_id,
           s.chn as chan_id,
           s.cid as cmp_id,
           to_date(s.ts, 'YYYYMMDD') as visited_on,
           s.pv::numeric as views,
           s.dur::numeric as seconds,
           s.cnv::numeric as conversions
    from bronze.web_evt s
)
select c.sess_id, c.cust_id, c.chan_id, c.cmp_id, c.visited_on, c.views, c.seconds, c.conversions
from cleaned c;
