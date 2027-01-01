create or replace view gold.dim_customer as
select x.cust_id as customer_id,
       x.full_name as customer_name,
       x.email_address as email,
       x.phone_no as phone,
       x.birth_dt as birth_date,
       x.country_name as country,
       x.city,
       x.zip as postal_code,
       x.segment_cd as segment,
       x.tier as loyalty_tier,
       x.signup_date as joined_on
from silver.customer x;
