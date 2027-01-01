create table silver.warehouse (whs_no text, whs_name text, region_cd text, max_pallets text);

insert into silver.warehouse (whs_no, whs_name, region_cd, max_pallets)
select s.lgnum as whs_no,
       s.lnumt as whs_name,
       s.regio as region_cd,
       s.kapaz::numeric as max_pallets
from bronze.wms_t300 s;
