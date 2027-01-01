create or replace view gold.dim_channel as
select x.chan_id as channel_id,
       x.chan_name as channel_name,
       x.chan_group as channel_group
from silver.channel x;
