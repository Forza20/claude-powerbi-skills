create or replace view gold.dim_carrier as
select x.carrier_no as carrier_id,
       x.carrier as carrier_name,
       x.service as service_level
from silver.carrier x;
