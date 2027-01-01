create or replace view gold.dim_supplier as
select x.vendor_no as supplier_id,
       x.vendor_name as supplier_name,
       x.vendor_country as country,
       x.terms as payment_terms,
       x.lead_days as lead_time_days,
       x.vendor_score as rating
from silver.supplier x;
