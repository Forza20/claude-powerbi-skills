Catalog: Orders

Build the data catalog for the PBIP project in ./Orders. I need docs/catalog.xlsx and docs/lineage.md inside the Orders folder. The model reads from PostgreSQL, and the SQL that builds the gold layer is in Orders/sql.

In catalog.xlsx I want the sheets Tables, Columns and Measures with one row per item and these columns: Key (`table` for tables, `table[field]` for columns and measures), Description and Upstream source. Upstream source must follow each column all the way back to its bronze table and column. Write the missing descriptions yourself, in English.

Nobody can answer questions during this run, so finish without asking.
