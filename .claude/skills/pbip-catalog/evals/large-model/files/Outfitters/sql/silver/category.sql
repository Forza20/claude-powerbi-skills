create table silver.category (cat_id text, cat_name text, dept text, div_name text);

insert into silver.category (cat_id, cat_name, dept, div_name)
select s.matkl as cat_id,
       s.wgbez as cat_name,
       s.abtnr as dept,
       s.spart as div_name
from bronze.erp_t023 s;
