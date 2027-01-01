create or replace view gold.dim_employee as
select x.emp_no as employee_id,
       x.emp_name as employee_name,
       x.position_text as job_title,
       x.store_no as store_id,
       x.hired as hire_date,
       x.pay_grade as salary_band,
       x.mgr_no as manager_id
from silver.employee x;
