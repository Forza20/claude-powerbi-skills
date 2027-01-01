create table silver.region (region_cd text, region text, country_name text, director text);

insert into silver.region (region_cd, region, country_name, director)
select s.regio as region_cd,
       s.bezei as region,
       coalesce(s.land1, 'Unknown') as country_name,
       s.vkdir as director
from bronze.pos_t005s s;
