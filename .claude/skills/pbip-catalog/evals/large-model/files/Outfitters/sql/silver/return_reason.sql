create or replace view silver.return_reason as
select s.augru as reason_cd,
       s.bezei as reason,
       case when s.defkt = 'X' then 'Yes' else 'No' end as defect_flag
from bronze.pos_rsn s;
