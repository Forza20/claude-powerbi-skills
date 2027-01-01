create table silver.sales (order_id text, line_id text, cust_id text, sku text, store_no text, emp_no text, cmp_id text, curr_cd text, ordered_on text, qty text, amount_ex_vat text, discount text, cost_price text);

insert into silver.sales (order_id, line_id, cust_id, sku, store_no, emp_no, cmp_id, curr_cd, ordered_on, qty, amount_ex_vat, discount, cost_price)
select s.vbeln as order_id,
       s.posnr::numeric as line_id,
       s.kunnr as cust_id,
       s.matnr as sku,
       s.werks as store_no,
       s.pernr as emp_no,
       s.cid as cmp_id,
       s.waerk as curr_cd,
       to_date(s.audat, 'YYYYMMDD') as ordered_on,
       s.kwmeng::numeric as qty,
       s.netwr::numeric - s.mwsbp::numeric as amount_ex_vat,
       s.kzwi3::numeric as discount,
       s.wavwr::numeric as cost_price
from bronze.pos_vbap s;
