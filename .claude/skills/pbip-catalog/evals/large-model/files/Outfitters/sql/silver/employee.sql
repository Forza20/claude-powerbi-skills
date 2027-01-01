create or replace view silver.employee as
select s.pernr as emp_no,
       s.ename as emp_name,
       s.plans as position_text,
       s.werks as store_no,
       to_date(s.begda, 'YYYYMMDD') as hired,
       s.trfgr as pay_grade,
       s.mstbr as mgr_no
from bronze.hr_pa0001 s;
