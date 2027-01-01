create or replace view gold.fact_shipments as
select x.delivery_id as shipment_no,
       x.order_id as order_no,
       x.carrier_no as carrier_id,
       x.whs_no as warehouse_id,
       x.shipped_on as shipped_date,
       x.delivered_on as delivered_date,
       x.freight as freight_cost,
       x.parcel_count as parcels
from silver.shipments x;
