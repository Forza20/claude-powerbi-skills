create or replace view silver.shipments as
select s.vbeln as delivery_id,
       s.vgbel as order_id,
       s.tdlnr as carrier_no,
       s.lgnum as whs_no,
       to_date(s.wadat, 'YYYYMMDD') as shipped_on,
       to_date(s.podat, 'YYYYMMDD') as delivered_on,
       s.netwr::numeric as freight,
       s.anzpk::numeric as parcel_count
from bronze.wms_likp s;
