create table silver.purchases (po_no text, sku text, vendor_no text, whs_no text, ordered_on text, received_on text, qty text, received_qty text, po_amount text);

insert into silver.purchases (po_no, sku, vendor_no, whs_no, ordered_on, received_on, qty, received_qty, po_amount)
select s.ebeln as po_no,
       s.matnr as sku,
       s.lifnr as vendor_no,
       s.lgnum as whs_no,
       to_date(s.bedat, 'YYYYMMDD') as ordered_on,
       to_date(s.eindt, 'YYYYMMDD') as received_on,
       s.menge::numeric as qty,
       s.wemng::numeric as received_qty,
       s.netwr::numeric as po_amount
from bronze.erp_ekpo s;
