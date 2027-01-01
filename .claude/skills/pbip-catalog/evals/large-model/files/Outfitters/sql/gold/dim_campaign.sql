create or replace view gold.dim_campaign as
select x.cmp_id as campaign_id,
       x.cmp_title as campaign_name,
       x.chan_id as channel_id,
       x.starts as start_date,
       x.ends as end_date,
       x.budget_amt as budget
from silver.campaign x;
