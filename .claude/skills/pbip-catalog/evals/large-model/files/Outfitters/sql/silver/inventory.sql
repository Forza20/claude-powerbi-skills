create or replace view silver.inventory as
with cleaned as (
    select s.matnr as sku,
           s.lgnum as whs_no,
           to_date(s.dlinl, 'YYYYMMDD') as counted_on,
           s.labst::numeric as stock_qty,
           s.vmeng::numeric as reserved_qty,
           s.speme::numeric as blocked_qty,
           j.salk3::numeric as stock_amount
    from bronze.wms_mard s
    left join bronze.wms_mbew j on j.matnr = s.matnr
)
select c.sku, c.whs_no, c.counted_on, c.stock_qty, c.reserved_qty, c.blocked_qty, c.stock_amount
from cleaned c;
