create or replace view silver.channel as
select s.chn as chan_id,
       s.ttl as chan_name,
       coalesce(s.grp, 'Unknown') as chan_group
from bronze.mkt_chn s;
