create table silver.campaign (cmp_id text, cmp_title text, chan_id text, starts text, ends text, budget_amt text);

insert into silver.campaign (cmp_id, cmp_title, chan_id, starts, ends, budget_amt)
select s.cid as cmp_id,
       s.ttl as cmp_title,
       s.chn as chan_id,
       to_date(s.dt_from, 'YYYYMMDD') as starts,
       to_date(s.dt_to, 'YYYYMMDD') as ends,
       s.bdg::numeric as budget_amt
from bronze.mkt_cmp s;
