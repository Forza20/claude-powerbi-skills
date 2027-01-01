"""
Writes files/ and expected.json for the large-model case. Run it again only to change the case.

The model, the SQL layers and the answer key come from the same specification below, so the key does not
depend on the scripts of the skill. One column is written `gold<silver<bronze`; a shorter form means the name
is the same in the layers left out. Suffix: :n number, :d date, :u upper case, :c yes/no flag, :k coalesce.
`a-b` is a difference of two bronze columns, and `table.column` comes from a joined bronze table.
"""
import json
import re
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE / 'files' / 'Outfitters'

# gold table: (bronze table, columns, rename to friendly names in Power Query)
TABLES = {
    'dim_customer': ('crm_kna1', 'customer_id<cust_id<kunnr customer_name<full_name<name1 email<email_address<smtp_addr:u phone<phone_no<telf1 birth_date<birth_dt<gbdat:d country<country_name<land1:k city<ort01 postal_code<zip<pstlz segment<segment_cd<kdgrp loyalty_tier<tier<crm_loyal.lvl joined_on<signup_date<erdat:d', True),
    'dim_product': ('erp_mara', 'product_id<sku<matnr product_name<sku_text<maktx category_id<cat_id<matkl brand_id<brand_cd<mvgr1 color<colour<farbe:u size<size_cd<groes weight_kg<net_weight<ntgew:n list_price<list_price<stprs:n launch_date<launched<ersda:d is_active<active_flag<lvorm:c', True),
    'dim_category': ('erp_t023', 'category_id<cat_id<matkl category_name<cat_name<wgbez department<dept<abtnr division<div_name<spart', False),
    'dim_brand': ('erp_brand', 'brand_id<brand_cd<mvgr1 brand_name<brand<bezei country_of_origin<origin<herkl:u is_own_brand<own_flag<eigen:c', False),
    'dim_store': ('pos_t001w', 'store_id<store_no<werks store_name<store_title<name1 region_id<region_cd<regio open_date<opened<eroed:d floor_area<sqm<verfl:n store_type<format_cd<betrp:k manager_name<manager<pos_staff.ename', True),
    'dim_region': ('pos_t005s', 'region_id<region_cd<regio region_name<region<bezei country<country_name<land1:k sales_director<director<vkdir', False),
    'dim_employee': ('hr_pa0001', 'employee_id<emp_no<pernr employee_name<emp_name<ename job_title<position_text<plans store_id<store_no<werks hire_date<hired<begda:d salary_band<pay_grade<trfgr manager_id<mgr_no<mstbr', True),
    'dim_supplier': ('erp_lfa1', 'supplier_id<vendor_no<lifnr supplier_name<vendor_name<name1 country<vendor_country<land1:k payment_terms<terms<zterm lead_time_days<lead_days<plifz:n rating<vendor_score<erp_lfm1.score', False),
    'dim_campaign': ('mkt_cmp', 'campaign_id<cmp_id<cid campaign_name<cmp_title<ttl channel_id<chan_id<chn start_date<starts<dt_from:d end_date<ends<dt_to:d budget<budget_amt<bdg:n', True),
    'dim_channel': ('mkt_chn', 'channel_id<chan_id<chn channel_name<chan_name<ttl channel_group<chan_group<grp:k', False),
    'dim_currency': ('fin_tcurt', 'currency_id<curr_cd<waers currency_name<curr_text<ltext symbol<curr_symbol<symb', False),
    'dim_warehouse': ('wms_t300', 'warehouse_id<whs_no<lgnum warehouse_name<whs_name<lnumt region_id<region_cd<regio capacity<max_pallets<kapaz:n', False),
    'dim_return_reason': ('pos_rsn', 'reason_id<reason_cd<augru reason_text<reason<bezei is_defect<defect_flag<defkt:c', False),
    'dim_carrier': ('wms_carr', 'carrier_id<carrier_no<tdlnr carrier_name<carrier<name1 service_level<service<vsart', False),
    'fact_sales': ('pos_vbap', 'order_no<order_id<vbeln line_no<line_id<posnr:n customer_id<cust_id<kunnr product_id<sku<matnr store_id<store_no<werks employee_id<emp_no<pernr campaign_id<cmp_id<cid currency_id<curr_cd<waerk order_date<ordered_on<audat:d quantity<qty<kwmeng:n net_amount<amount_ex_vat<netwr-mwsbp:n discount_amount<discount<kzwi3:n unit_cost<cost_price<wavwr:n', True),
    'fact_returns': ('pos_vbrp', 'return_no<return_id<vbeln order_no<order_id<aubel product_id<sku<matnr store_id<store_no<werks reason_id<reason_cd<augru return_date<returned_on<fkdat:d return_quantity<qty<fkimg:n refund_amount<refund<netwr-bonba:n', True),
    'fact_inventory': ('wms_mard', 'product_id<sku<matnr warehouse_id<whs_no<lgnum snapshot_date<counted_on<dlinl:d on_hand<stock_qty<labst:n reserved<reserved_qty<vmeng:n blocked<blocked_qty<speme:n stock_value<stock_amount<wms_mbew.salk3:n', False),
    'fact_purchases': ('erp_ekpo', 'purchase_no<po_no<ebeln product_id<sku<matnr supplier_id<vendor_no<lifnr warehouse_id<whs_no<lgnum order_date<ordered_on<bedat:d receipt_date<received_on<eindt:d ordered_quantity<qty<menge:n received_quantity<received_qty<wemng:n purchase_amount<po_amount<netwr:n', False),
    'fact_shipments': ('wms_likp', 'shipment_no<delivery_id<vbeln order_no<order_id<vgbel carrier_id<carrier_no<tdlnr warehouse_id<whs_no<lgnum shipped_date<shipped_on<wadat:d delivered_date<delivered_on<podat:d freight_cost<freight<netwr:n parcels<parcel_count<anzpk:n', True),
    'fact_web_sessions': ('web_evt', 'session_id<sess_id<sid customer_id<cust_id<uid channel_id<chan_id<chn campaign_id<cmp_id<cid session_date<visited_on<ts:d page_views<views<pv:n duration_seconds<seconds<dur:n orders<conversions<cnv:n', False),
}
# calculated in Power Query on top of the gold table: (name, expression with the friendly names)
POWER_QUERY = {
    'fact_sales': [('Gross Profit', '[Net Amount] - [Unit Cost] * [Quantity]'), ('Gross Amount', '[Net Amount] + [Discount Amount]')],
    'fact_returns': [('Refund per Unit', '[Refund Amount] / [Return Quantity]')],
    'fact_shipments': [('Freight per Parcel', '[Freight Cost] / [Parcels]')],
    'fact_inventory': [('available', '[on_hand] - [reserved] - [blocked]')],
    'fact_purchases': [('open_quantity', '[ordered_quantity] - [received_quantity]')],
}
# CSV files read directly by Power Query: (file, {column in the file: column in the model})
CSV = {
    'fact_sales_target': ('targets_2026.csv', {'st': 'store_id', 'per': 'target_month', 'tgt_rev': 'target_revenue', 'tgt_u': 'target_units'}),
    'fact_budget': ('finance_budget.csv', {'cc': 'region_id', 'acct': 'account', 'mth': 'budget_month', 'amt': 'budget_amount'}),
    'dim_account': ('chart_of_accounts.csv', {'acct': 'account', 'acct_nm': 'account_name', 'grp': 'account_group'}),
}
RELATIONSHIPS = '''fact_sales.customer_id dim_customer.customer_id|fact_sales.product_id dim_product.product_id
fact_sales.store_id dim_store.store_id|fact_sales.employee_id dim_employee.employee_id|fact_sales.campaign_id dim_campaign.campaign_id
fact_sales.currency_id dim_currency.currency_id|fact_returns.product_id dim_product.product_id|fact_returns.store_id dim_store.store_id
fact_returns.reason_id dim_return_reason.reason_id|fact_inventory.product_id dim_product.product_id
fact_inventory.warehouse_id dim_warehouse.warehouse_id|fact_purchases.product_id dim_product.product_id
fact_purchases.supplier_id dim_supplier.supplier_id|fact_purchases.warehouse_id dim_warehouse.warehouse_id
fact_shipments.carrier_id dim_carrier.carrier_id|fact_shipments.warehouse_id dim_warehouse.warehouse_id
fact_web_sessions.customer_id dim_customer.customer_id|fact_web_sessions.channel_id dim_channel.channel_id
dim_product.category_id dim_category.category_id|dim_product.brand_id dim_brand.brand_id|dim_store.region_id dim_region.region_id
dim_campaign.channel_id dim_channel.channel_id|fact_sales_target.store_id dim_store.store_id
fact_budget.region_id dim_region.region_id|fact_budget.account dim_account.account'''
MEASURES = '''Revenue = SUM(fact_sales[Net Amount])
Gross Revenue = SUM(fact_sales[Gross Amount])
Units Sold = SUM(fact_sales[Quantity])
Orders = DISTINCTCOUNT(fact_sales[Order No])
Customers = DISTINCTCOUNT(fact_sales[Customer Id])
Profit = SUM(fact_sales[Gross Profit])
Discount = SUM(fact_sales[Discount Amount])
Refunds = SUM(fact_returns[Refund Amount])
Units Returned = SUM(fact_returns[Return Quantity])
Stock Value = CALCULATE(SUM(fact_inventory[stock_value]), LASTDATE(dim_date[date]))
Stock Available = CALCULATE(SUM(fact_inventory[available]), LASTDATE(dim_date[date]))
Purchases = SUM(fact_purchases[purchase_amount])
Open Purchase Units = SUM(fact_purchases[open_quantity])
Freight = SUM(fact_shipments[Freight Cost])
Parcels Shipped = SUM(fact_shipments[Parcels])
Sessions = DISTINCTCOUNT(fact_web_sessions[session_id])
Web Orders = SUM(fact_web_sessions[orders])
Target Revenue = SUM(fact_sales_target[target_revenue])
Target Units = SUM(fact_sales_target[target_units])
Budget = SUM(fact_budget[budget_amount])
Net Revenue = [Revenue] - [Refunds]
Margin % = DIVIDE([Profit], [Revenue])
Discount % = DIVIDE([Discount], [Gross Revenue])
Return Rate = DIVIDE([Units Returned], [Units Sold])
Average Order Value = DIVIDE([Revenue], [Orders])
Revenue per Customer = DIVIDE([Revenue], [Customers])
Revenue vs Target = [Revenue] - [Target Revenue]
Revenue vs Target % = DIVIDE([Revenue vs Target], [Target Revenue])
Conversion Rate = DIVIDE([Web Orders], [Sessions])
Freight % = DIVIDE([Freight], [Net Revenue])
Revenue LY = CALCULATE([Revenue], DATEADD(dim_date[date], -1, YEAR))
Revenue Growth % = DIVIDE([Revenue] - [Revenue LY], [Revenue LY])
Revenue YTD = TOTALYTD([Revenue], dim_date[date])
Own Brand Revenue = CALCULATE([Revenue], dim_brand[is_own_brand] = "Yes")
Own Brand Share = DIVIDE([Own Brand Revenue], [Revenue])
Defect Refunds = CALCULATE([Refunds], dim_return_reason[is_defect] = "Yes")
Stock Cover Days = DIVIDE([Stock Available], DIVIDE([Units Sold], 30))
Active Products = CALCULATE(COUNTROWS(dim_product), dim_product[Is Active] = "Yes")
Revenue per m2 = DIVIDE([Revenue], SUM(dim_store[Floor Area]))
Contribution = [Profit] - [Freight] - [Refunds]'''
# descriptions that are already in the model and must come through word for word
DESCRIBED = {
    'dim_customer[Segment]': 'Commercial segment set by the CRM team, reviewed every January.',
    'dim_store[Floor Area]': 'Sales area in square metres, without storage rooms.',
    'dim_supplier[rating]': 'Score from 1 to 5, where 5 is best.',
    'dim_employee[Salary Band]': 'Pay grade. Restricted to HR.',
    'fact_sales[Unit Cost]': 'Cost price at the time of sale, not the current list cost.',
    'fact_inventory[blocked]': 'Units under quality control that cannot be sold.',
    'fact_shipments[Delivered Date]': 'Date of proof of delivery, empty until the carrier confirms.',
    '_Measures[Net Revenue]': 'Revenue after refunds. The figure used in the board report.',
    '_Measures[Active Products]': 'Products that can be ordered today.',
    '_Measures[Contribution]': 'Agreed with Finance in March 2026. Excludes campaign budget.',
}
EXPR = {'n': '{}::numeric', 'd': "to_date({}, 'YYYYMMDD')", 'u': 'upper(trim({}))', '': '{}',
        'c': "case when {0} = 'X' then 'Yes' else 'No' end", 'k': "coalesce({0}, 'Unknown')"}


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8', newline='\n')


def parse(spec):
    """(gold name, silver name, [(bronze table or '', bronze column)], kind)"""
    for item in spec.split():
        names, _, kind = item.partition(':')
        names = names.split('<')
        gold, bronze = names[0], names[-1]
        silver = names[1] if len(names) == 3 else gold
        yield gold, silver, [tuple(('.' + b).split('.')[-2:]) for b in bronze.split('-')], kind


def friendly(name):
    return ' '.join(w.capitalize() for w in name.split('_'))


def quoted(name):
    return f"'{name}'" if re.search(r'\W', name) else name


def column(table, name, dtype='string'):
    note = DESCRIBED.get(f'{table}[{name}]')
    return (f'\t/// {note}\n' if note else '') + \
        f'\tcolumn {quoted(name)}\n\t\tdataType: {dtype}\n\t\tsourceColumn: {name}\n\n'


def partition(table, steps):
    body = ['let'] + [f'    {n} = {e}' + (',' if i < len(steps) - 1 else '') for i, (n, e) in enumerate(steps)]
    body += ['in', f'    {steps[-1][0]}']
    return f'\tpartition {table} = m\n\t\tmode: import\n\t\tsource =\n' + ''.join(f'\t\t\t\t{x}\n' for x in body)


def main():
    shutil.rmtree(HERE / 'files', ignore_errors=True)
    definition = ROOT / 'Outfitters.SemanticModel' / 'definition'
    bronze, source, model, names, order = {}, {}, {}, {}, []
    for i, (table, (btable, spec, rename)) in enumerate(TABLES.items()):
        cols = list(parse(spec))
        entity = table.split('_', 1)[1]
        joined = next((b[0] for c in cols for b in c[2] if b[0]), None)
        select = []
        for gold, silver, sources, kind in cols:
            for bt, bc in sources:
                bronze.setdefault(bt or btable, []).append(bc)
            expr = ' - '.join(EXPR[kind].format(f"{'j' if bt else 's'}.{bc}") for bt, bc in sources)
            select.append(f'{expr} as {silver}')
        key = cols[0][2][0][1]
        if joined:
            bronze[joined].insert(0, key)
        frm = f'bronze.{btable} s' + (f'\nleft join bronze.{joined} j on j.{key} = s.{key}' if joined else '')
        body = 'select ' + ',\n       '.join(select) + f'\nfrom {frm}'
        # three common ways to write the silver layer, in turn
        if i % 3 == 0:
            sql = f'create or replace view silver.{entity} as\n{body};\n'
        elif i % 3 == 1:
            inner = body.replace('\n', '\n    ')
            sql = f'create or replace view silver.{entity} as\nwith cleaned as (\n    {inner}\n)\n' \
                  f'select {", ".join("c." + c[1] for c in cols)}\nfrom cleaned c;\n'
        else:
            sql = f'create table silver.{entity} ({", ".join(c[1] + " text" for c in cols)});\n\n' \
                  f'insert into silver.{entity} ({", ".join(c[1] for c in cols)})\n{body};\n'
        write(ROOT / 'sql' / 'silver' / f'{entity}.sql', sql)
        write(ROOT / 'sql' / 'gold' / f'{table}.sql', f'create or replace view gold.{table} as\nselect ' + ',\n       '.join(
            f'x.{s} as {g}' if s != g else f'x.{g}' for g, s, _, _ in cols) + f'\nfrom silver.{entity} x;\n')
        names[table] = {g: friendly(g) if rename else g for g, *_ in cols}
        steps = [('Source', 'PostgreSQL.Database(Server, Database)'),
                 ('Data', f'Source{{[Schema="gold", Item="{table}"]}}[Data]')]
        if rename:
            pairs = ', '.join(f'{{"{g}", "{n}"}}' for g, n in names[table].items())
            steps.append(('Renamed', f'Table.RenameColumns({steps[-1][0]}, {{{pairs}}})'))
        text = f'table {table}\n\n'
        for gold, _, sources, kind in cols:
            n = names[table][gold]
            text += column(table, n, {'n': 'decimal', 'd': 'dateTime'}.get(kind, 'string'))
            source[f'{table}[{n}]'] = sorted({bt or btable for bt, _ in sources}) + [bc for _, bc in sources]
        for n, expr in POWER_QUERY.get(table, []):
            text += column(table, n, 'decimal')
            steps.append((n.title().replace(' ', '').replace('_', ''),
                          f'Table.AddColumn({steps[-1][0]}, "{n}", each {expr}, type number)'))
            source[f'{table}[{n}]'] = re.findall(r'\[([^\]]+)\]', expr)
        model[table] = text + partition(table, steps)
    for table, (file, cols) in CSV.items():
        pairs = ', '.join(f'{{"{a}", "{b}"}}' for a, b in cols.items() if a != b)
        names[table] = {b: b for b in cols.values()}
        model[table] = f'table {table}\n\n' + ''.join(column(table, b) for b in cols.values()) + partition(table, [
            ('Source', f'Csv.Document(File.Contents("C:\\data\\{file}"), [Delimiter=";", Encoding=65001])'),
            ('Headers', 'Table.PromoteHeaders(Source, [PromoteAllScalars=true])'),
            ('Renamed', f'Table.RenameColumns(Headers, {{{pairs}}})')])
        source.update({f'{table}[{b}]': [file, a] for a, b in cols.items()})
    model['dim_date'] = 'table dim_date\n\n' + column('dim_date', 'date', 'dateTime') + column('dim_date', 'year', 'int64') \
        + column('dim_date', 'month_no', 'int64') + partition('dim_date', [
            ('Days', 'List.Dates(#date(2024, 1, 1), 1096, #duration(1, 0, 0, 0))'),
            ('Dates', 'Table.FromList(Days, Splitter.SplitByNothing(), {"date"})'),
            ('Year', 'Table.AddColumn(Dates, "year", each Date.Year([date]), Int64.Type)'),
            ('Month', 'Table.AddColumn(Year, "month_no", each Date.Month([date]), Int64.Type)')])
    measures = dict(line.split(' = ', 1) for line in MEASURES.splitlines())
    model['_Measures'] = 'table _Measures\n\n' + ''.join(
        (f"\t/// {DESCRIBED[f'_Measures[{n}]']}\n" if f'_Measures[{n}]' in DESCRIBED else '')
        + f'\tmeasure {quoted(n)} = {d}\n\n' for n, d in measures.items())

    for bt, cols in bronze.items():
        order.append(f'create table bronze.{bt} (\n    ' + ',\n    '.join(f'{c} text' for c in dict.fromkeys(cols)) + '\n);\n')
    write(ROOT / 'sql' / 'bronze' / 'tables.sql', '\n'.join(order))
    for table, text in model.items():
        write(definition / 'tables' / f'{table}.tmdl', text)
    write(definition / 'model.tmdl', 'model Model\n\tculture: en-US\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\n'
          + ''.join(f'ref table {t}\n' for t in model))
    write(definition / 'expressions.tmdl', ''.join(
        f'expression {n} = "{v}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n\n'
        for n, v in (('Server', 'localhost'), ('Database', 'outfitters'))))
    rel = ''
    for i, pair in enumerate(re.split(r'[|\n]', RELATIONSHIPS), 1):
        ends = [e.split('.') for e in pair.split()]
        a, b = (f'{t}.{quoted(names[t][c])}' for t, c in ends)
        rel += f'relationship r{i}\n\tfromColumn: {a}\n\ttoColumn: {b}\n\n'
    write(definition / 'relationships.tmdl', rel)
    write(ROOT / 'Outfitters.SemanticModel' / 'definition.pbism', '{\n  "version": "4.0",\n  "settings": {}\n}\n')
    write(ROOT / 'Outfitters.pbip', '{\n  "version": "1.0",\n  "artifacts": [{"report": {"path": "Outfitters.Report"}}]\n}\n')
    columns = list(source) + [f'dim_date[{c}]' for c in ('date', 'year', 'month_no')]
    write(HERE / 'expected.json', json.dumps({
        'project': 'Outfitters', 'any_layout': True, 'tables': list(model), 'columns': columns,
        'measures': {f'_Measures[{n}]': d for n, d in measures.items()},
        'source': source, 'descriptions': DESCRIBED}, indent=1) + '\n')
    assert set(DESCRIBED) <= set(columns) | {f'_Measures[{n}]' for n in measures}
    print(len(model), 'tables', len(columns), 'columns', len(measures), 'measures', len(source), 'with a source')


if __name__ == '__main__':
    main()
