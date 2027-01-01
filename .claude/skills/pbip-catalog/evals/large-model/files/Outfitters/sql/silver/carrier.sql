create or replace view silver.carrier as
with cleaned as (
    select s.tdlnr as carrier_no,
           s.name1 as carrier,
           s.vsart as service
    from bronze.wms_carr s
)
select c.carrier_no, c.carrier, c.service
from cleaned c;
