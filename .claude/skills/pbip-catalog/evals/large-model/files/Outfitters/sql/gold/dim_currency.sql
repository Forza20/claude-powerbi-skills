create or replace view gold.dim_currency as
select x.curr_cd as currency_id,
       x.curr_text as currency_name,
       x.curr_symbol as symbol
from silver.currency x;
