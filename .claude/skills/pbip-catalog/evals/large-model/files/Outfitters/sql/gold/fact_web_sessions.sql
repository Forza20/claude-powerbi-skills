create or replace view gold.fact_web_sessions as
select x.sess_id as session_id,
       x.cust_id as customer_id,
       x.chan_id as channel_id,
       x.cmp_id as campaign_id,
       x.visited_on as session_date,
       x.views as page_views,
       x.seconds as duration_seconds,
       x.conversions as orders
from silver.web_sessions x;
