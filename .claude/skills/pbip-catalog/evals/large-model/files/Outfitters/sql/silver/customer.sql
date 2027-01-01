create or replace view silver.customer as
select s.kunnr as cust_id,
       s.name1 as full_name,
       upper(trim(s.smtp_addr)) as email_address,
       s.telf1 as phone_no,
       to_date(s.gbdat, 'YYYYMMDD') as birth_dt,
       coalesce(s.land1, 'Unknown') as country_name,
       s.ort01 as city,
       s.pstlz as zip,
       s.kdgrp as segment_cd,
       j.lvl as tier,
       to_date(s.erdat, 'YYYYMMDD') as signup_date
from bronze.crm_kna1 s
left join bronze.crm_loyal j on j.kunnr = s.kunnr;
