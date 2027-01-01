create or replace view silver.currency as
with cleaned as (
    select s.waers as curr_cd,
           s.ltext as curr_text,
           s.symb as curr_symbol
    from bronze.fin_tcurt s
)
select c.curr_cd, c.curr_text, c.curr_symbol
from cleaned c;
