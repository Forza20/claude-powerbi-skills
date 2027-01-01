create or replace view silver.returns as
select s.vbeln as return_id,
       s.aubel as order_id,
       s.matnr as sku,
       s.werks as store_no,
       s.augru as reason_cd,
       to_date(s.fkdat, 'YYYYMMDD') as returned_on,
       s.fkimg::numeric as qty,
       s.netwr::numeric - s.bonba::numeric as refund
from bronze.pos_vbrp s;
