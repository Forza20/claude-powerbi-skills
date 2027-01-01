"""
Regression tests for pbip-catalog.

    python -m unittest discover -s .claude/skills/pbip-catalog/tests -v

The unit tests need nothing but Python. The run tests use real pipeline runs and are skipped unless
PBIP_CATALOG_RUNS points at a folder with runs (…/Pipeline/runs). They check that lineage coverage
does not drop below what the runs reached on 2026-11-04.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / 'scripts'
sys.path.insert(0, str(SCRIPTS))

from sql_lineage import SqlLineage            # noqa: E402
from build_catalog import (build, diff_catalog, load_parser, looks_english, merge_editable,  # noqa: E402
                           needs_translation, write_lineage)

SQL = """
create table gold.t1 (a int, b text);
create table bronze.orders (order_id text, amount text);
insert into bronze.orders
select r.f[1], r.f[2]
from (select string_to_array(line, ',') as f from bronze.raw_lines where file_name = 'fact_orders') r;
create or replace procedure p() language plpgsql as $$
begin
  create temporary table tmp_x on commit drop as
  select s.id, upper(s.name) as nm from silver.src s;
  insert into gold.t1 select id, nm from tmp_x;
  with c as (select id * 2 as dbl, name from silver.src2), d (k) as (select dbl from c)
  insert into gold.t2 (k2) select k from d;
  insert into gold.t3 with e as (select x.v from bronze.raw x) select v from e;
  insert into gold.t4 (dt)
  select coalesce(o.d, (select p.d from silver.prev p where p.id = o.id - 1)) from silver.cur o;
end $$;
create view gold.v as with w as (select q.z from silver.q q) select z from w;
create view gold.o as select order_id from bronze.orders;
"""


class SqlLineageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sl = SqlLineage()
        cls.sl.add_sql(SQL)

    def test_temp_table_with_on_commit_drop(self):
        self.assertEqual(self.sl.column_chain('gold.t1', 'a'), 'tmp_x.id ← silver.src.id')
        self.assertIn('tmp_x', self.sl.temp)

    def test_positional_insert(self):
        self.assertTrue(self.sl.column_chain('gold.t1', 'b').startswith('tmp_x.nm ← silver.src.name'))

    def test_cte_before_insert_with_column_list(self):
        self.assertEqual(self.sl.column_chain('gold.t2', 'k2'), 'silver.src2.id')

    def test_cte_after_insert(self):
        self.assertEqual(self.sl.column_chain('gold.t3', 'v'), 'bronze.raw.v')

    def test_cte_in_view(self):
        self.assertEqual(self.sl.column_chain('gold.v', 'z'), 'silver.q.z')

    def test_scalar_subquery_resolved_inside(self):
        chain = self.sl.column_chain('gold.t4', 'dt')
        self.assertIn('silver.cur.d', chain)
        self.assertIn('silver.prev.d', chain)
        self.assertNotIn('silver.cur.p', chain)   # the subquery alias is not a column

    def test_raw_lines_end_at_csv_column(self):
        self.assertTrue(self.sl.column_chain('gold.o', 'order_id').endswith('fact_orders.csv › order_id'))


class StarTests(unittest.TestCase):
    """select * / s.* – also several levels deep, next to a join, and in the insert's own select."""

    @staticmethod
    def chain(sql, table, col):
        sl = SqlLineage()
        sl.add_sql(sql)
        return sl.column_chain(table, col)

    def test_nested_star_next_to_a_join(self):
        self.assertEqual(self.chain("""
            create table bronze.o (a text);
            insert into silver.o (a) select z.a from (
              select s.*, y.n from (select q.*, 1 as k from bronze.o q) s join (select 1 as n) y on true) z;
            """, 'silver.o', 'a'), 'bronze.o.a')

    def test_star_in_the_insert_itself(self):
        # the form of the run 2026-11-05_hotel_s771773: insert … select s.*, … with no column list
        sql = """
            insert into silver.stg
            select s.*, row_number() over (partition by s.id order by s.q) as rn
            from (select a.*, (a.amount is not null)::int as q
                  from (select p.id, p.amt as amount from bronze.b p) a) s;
            insert into gold.f (revenue) select t.amount from silver.stg t;
            """
        self.assertEqual(self.chain(sql, 'gold.f', 'revenue'), 'silver.stg.amount ← bronze.b.amt')

    def test_star_in_the_insert_maps_by_position(self):
        self.assertEqual(self.chain("""
            create table bronze.b (id int, amt numeric);
            create table silver.s (key int, amount numeric, rn int);
            insert into silver.s select b.*, 1 as rn from bronze.b b;
            """, 'silver.s', 'amount'), 'bronze.b.amt')

    def test_two_stars_pick_the_table_that_declares_the_column(self):
        sql = """
            create table bronze.x (id int, a text);
            create table bronze.y (id2 int, b text);
            insert into silver.t (b) select z.b from (select x.*, y.* from bronze.x x join bronze.y y on x.id = y.id2) z;
            """
        self.assertEqual(self.chain(sql, 'silver.t', 'b'), 'bronze.y.b')

    def test_two_stars_of_unknown_tables_are_not_guessed(self):
        sql = """
            insert into silver.t (b) select z.b from (select x.*, y.* from bronze.x x join bronze.y y on x.id = y.id) z;
            """
        self.assertEqual(self.chain(sql, 'silver.t', 'b'), '')

    def test_star_of_a_table_declared_with_like_still_passes_through(self):
        sql = """
            create table silver.stg (like bronze.b, rn int);
            insert into silver.t (a) select z.a from (select * from silver.stg) z;
            """
        self.assertEqual(self.chain(sql, 'silver.t', 'a'), 'silver.stg.a')


class SlotLineageTests(unittest.TestCase):
    """The slot graphs in lineage.md go on from the gold column to the CSV column."""

    @staticmethod
    def lineage(sql_text):
        origin = {'kind': 'source', 'object': 'gold.fact', 'column': 'revenue', 'query': 'fact', 'source': {}}
        col = {'name': 'revenue', 'isHidden': False, 'dataType': 'decimal', 'origin': origin, 'lineage': []}
        measure = {'name': 'Revenue', 'expression': 'SUM(fact[revenue])', 'isHidden': False,
                   'dependencies': {'measures': [], 'columns': [{'table': 'fact', 'column': 'revenue'}], 'tables': []}}
        parsed = {'model': {'name': 'm', 'relationships': [], 'expressions': [], 'tables': [
            {'name': 'fact', 'columns': [col], 'measures': [measure], 'partitions': [], 'isHidden': False}]},
            'report': {'pages': []}}
        slots = [{'slot': 'KPI 1', 'field': 'fact[Revenue]', 'role': 'Value', 'label': ''}]
        sql = None
        if sql_text:
            sql = SqlLineage()
            sql.add_sql(sql_text)
        cat = build(parsed, slots, {}, {}, lambda c, t: '', sql)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'lineage.md'
            write_lineage(parsed, cat, slots, path, 'github', 'm')
            text = path.read_text(encoding='utf-8')
        return text[text.index('## Dashboard slots'):text.index('## Column lineage per table')]

    SQL = """
        create table bronze.o (amount text);
        insert into bronze.o select r.f[1]
        from (select string_to_array(line, ',') as f from bronze.raw_lines where file_name = 'fact_orders') r;
        insert into silver.o (amount) select o.amount from bronze.o o;
        insert into gold.fact (revenue) select s.amount from silver.o s;
        """

    def test_graph_reaches_the_csv_column(self):
        text = self.lineage(self.SQL)
        graph = text[:text.index('| Column |')]
        for node in ('gold.fact.revenue', 'silver.o.amount', 'bronze.o.amount', 'fact_orders.csv › amount'):
            self.assertIn(node, graph)

    def test_graph_edges_run_from_csv_to_gold(self):
        text = self.lineage(self.SQL)
        ids = {label: n for n, label in re.findall(r'(n\d+)\(\["([^"]+)"\]\)', text)}
        edge = lambda a, b: f'{ids[a]} --> {ids[b]}'   # noqa: E731
        self.assertIn(edge('silver.o.amount', 'gold.fact.revenue'), text)
        self.assertIn(edge('bronze.o.amount', 'silver.o.amount'), text)

    def test_without_sql_the_graph_is_unchanged(self):
        text = self.lineage('')
        self.assertIn('gold.fact.revenue', text)
        self.assertNotIn('silver.', text)


class PowerQueryStepTests(unittest.TestCase):
    """The parser names the Power Query steps in Danish; the catalog must recognise and translate them."""

    TMDL = """table dim_item

\tcolumn item_key
\t\tdataType: int64
\t\tsourceColumn: item_key

\tcolumn item
\t\tdataType: string
\t\tsourceColumn: item

\tcolumn total
\t\tdataType: decimal
\t\tsourceColumn: total

\tpartition dim_item = m
\t\tmode: import
\t\tsource =
\t\t\t\tlet
\t\t\t\t    Source = Csv.Document(File.Contents("C:\\data\\items.csv")),
\t\t\t\t    Renamed = Table.RenameColumns(Source, {{"nm", "item"}}),
\t\t\t\t    Typed = Table.TransformColumnTypes(Renamed, {{"item", type text}}),
\t\t\t\t    Total = Table.AddColumn(Typed, "total", each [qty] * [price]),
\t\t\t\t    Keyed = Table.AddIndexColumn(Total, "item_key", 1, 1)
\t\t\t\tin
\t\t\t\t    Keyed
"""

    @classmethod
    def setUpClass(cls):
        parser, _ = load_parser()
        with tempfile.TemporaryDirectory() as d:
            tables = Path(d) / 'Items.SemanticModel' / 'definition' / 'tables'
            tables.mkdir(parents=True)
            (tables / 'dim_item.tmdl').write_text(cls.TMDL, encoding='utf-8')
            parsed = {'model': parser.parse_model(Path(d)), 'report': {'pages': []}}
        cat = build(parsed, [], {}, {}, lambda c, t: '')
        cls.rows = {c['Column']: c for c in cat['columns']}

    def test_calculated_column_shows_its_formula(self):
        self.assertEqual(self.rows['total']['Upstream source'],
                         'Calculated in Power Query (dim_item): [qty] * [price]')

    def test_index_column_is_a_surrogate_key(self):
        self.assertEqual(self.rows['item_key']['Upstream source'], 'Surrogate key generated in Power Query')

    def test_steps_are_in_english_without_the_data_type_step(self):
        self.assertEqual(self.rows['item']['Power Query steps'], 'dim_item: Renamed (nm → item)')


class SourceParameterTests(unittest.TestCase):
    """A server name in a Power Query parameter is not the query the column comes from."""

    TABLE = """table dim_item

\tcolumn item
\t\tdataType: string
\t\tsourceColumn: item

\tpartition dim_item = m
\t\tmode: import
\t\tsource =
\t\t\t\tlet
\t\t\t\t    Source = PostgreSQL.Database(Server, Database),
\t\t\t\t    Data = Source{[Schema="gold", Item="dim_item"]}[Data]
\t\t\t\tin
\t\t\t\t    Data
"""
    PARAMETERS = """expression Server = "localhost" meta [IsParameterQuery=true, Type="Text"]

expression Database = "shop" meta [IsParameterQuery=true, Type="Text"]
"""

    def test_column_is_traced_past_the_parameter_to_the_table(self):
        parser, _ = load_parser()
        with tempfile.TemporaryDirectory() as d:
            definition = Path(d) / 'Items.SemanticModel' / 'definition'
            (definition / 'tables').mkdir(parents=True)
            (definition / 'tables' / 'dim_item.tmdl').write_text(self.TABLE, encoding='utf-8')
            (definition / 'expressions.tmdl').write_text(self.PARAMETERS, encoding='utf-8')
            origin = parser.parse_model(Path(d))['tables'][0]['columns'][0]['origin']
        self.assertEqual((origin['kind'], origin['object'], origin['column'], origin['source']['kind']),
                         ('source', 'gold.dim_item', 'item', 'PostgreSQL'))


class UntracedTests(unittest.TestCase):
    """Columns that should reach the table's database or file, but do not, are reported."""

    DB = {'kind': 'PostgreSQL', 'details': 'localhost'}

    def untraced(self, origin, source=DB, lineage=(), sql=None, prev=None, steps=()):
        col = {'name': 'a', 'isHidden': False, 'dataType': 'string', 'origin': origin, 'lineage': list(lineage)}
        model = {'name': 'm', 'relationships': [], 'expressions': [], 'tables': [
            {'name': 't', 'columns': [col], 'measures': [], 'isHidden': False,
             'partitions': [{'resolvedSource': source, 'steps': list(steps)}]}]}
        cat = build({'model': model, 'report': {'pages': []}}, [], prev or {}, {}, lambda c, t: '', sql)
        return [u['Key'] for u in cat['untraced']]

    LOST = {'kind': 'computed', 'query': 'Server', 'step': '__expr__', 'column': 'a'}
    GOLD = {'kind': 'source', 'object': 'gold.t', 'column': 'a', 'query': 't', 'source': DB}

    def test_trace_that_ends_in_a_parameter_is_reported(self):
        self.assertEqual(self.untraced(self.LOST), ['t[a]'])

    def test_calculated_column_is_not_reported(self):
        step = {'query': 't', 'action': 'Beregnet', 'detail': 'each 1'}
        self.assertEqual(self.untraced({'kind': 'computed', 'query': 't', 'step': 'A'}, lineage=[step]), [])

    def test_calendar_built_from_the_dates_of_another_table_is_not_reported(self):
        step = {'name': 'Start', 'expression': '#date(Date.Year(List.Min(Dates)), 1, 1)'}
        self.assertEqual(self.untraced({'kind': 'computed', 'query': 't', 'step': 'Start'}, steps=[step]), [])

    def test_table_without_an_external_source_is_not_reported(self):
        self.assertEqual(self.untraced(self.LOST, source={'kind': 'Other', 'details': ''}), [])

    def test_text_from_the_user_is_trusted(self):
        prev = {'t[a]': {'Key': 't[a]', 'Upstream source': 'Till system', 'Upstream source (auto)': 'x'}}
        self.assertEqual(self.untraced(self.LOST, prev=prev), [])

    def test_gold_column_missing_in_the_sql_is_reported(self):
        for sql_text, expected in (('create view gold.t as select s.b from silver.s s;', ['t[a]']),
                                   ('create view gold.t as select s.a from silver.s s;', []),
                                   ('create table gold.t (a text);', [])):
            sql = SqlLineage()
            sql.add_sql(sql_text)
            self.assertEqual(self.untraced(self.GOLD, sql=sql), expected, sql_text)


class LanguageTests(unittest.TestCase):
    def test_english(self):
        for t in ['Revenue on paid invoice lines.', 'All measures. The column is a hidden placeholder.',
                  'Account to account manager (many-to-many).']:
            self.assertTrue(looks_english(t), t)

    def test_danish_needs_translation(self):
        for t in ['By hvor hotellet ligger.', 'Alle ordrer uanset status.', 'Omsætning i seneste hele måned.',
                  'Kunder med mindst én Completed/Shipped-ordre.', 'Antal ordrer pr. kunde']:
            self.assertFalse(looks_english(t), t)
            self.assertTrue(needs_translation(t), t)

    def test_english_needs_no_translation(self):
        for t in ['Revenue on paid invoice lines.', 'All measures. The column is a hidden placeholder.',
                  'Account to account manager (many-to-many).', 'Technical key.']:
            self.assertFalse(needs_translation(t), t)

    def test_english_model_text_is_kept(self):
        r = merge_editable('k', 'Revenue on paid lines.', {}, {})
        self.assertEqual((r['Status'], r['Description']), ('From model', 'Revenue on paid lines.'))

    def test_danish_model_text_is_flagged_then_replaced_by_ai(self):
        self.assertEqual(merge_editable('k', 'Omsætning af betalte linjer.', {}, {})['Status'], 'Translate')
        r = merge_editable('k', 'Omsætning af betalte linjer.', {'k': 'Revenue on paid lines.'}, {})
        self.assertEqual((r['Status'], r['Description']), ('AI suggestion', 'Revenue on paid lines.'))

    def test_own_edit_wins_over_translation(self):
        prev = {'k': {'Description': 'My text', 'Status': 'Approved'}}
        r = merge_editable('k', 'Omsætning af betalte linjer.', {'k': 'AI text'}, prev)
        self.assertEqual((r['Status'], r['Description']), ('Approved', 'My text'))


class DiffTests(unittest.TestCase):
    def test_new_and_changed(self):
        old = {'tables': [], 'columns': [], 'measures': [{'Key': 'm[A]', 'DAX': 'SUM(x)', 'Description': 'a'}]}
        new = {'tables': [], 'columns': [],
               'measures': [{'Key': 'm[A]', 'DAX': 'SUM(y)', 'Description': 'a'},
                            {'Key': 'm[B]', 'DAX': '1', 'Description': 'b'}]}
        rows = diff_catalog(old, new)
        self.assertIn(('Changed', 'm[A]', 'DAX'), [(r['Change'], r['Key'], r['Field']) for r in rows])
        self.assertIn(('New', 'm[B]'), [(r['Change'], r['Key']) for r in rows])


RUNS = os.environ.get('PBIP_CATALOG_RUNS')
# minimum gold columns traced to SQL / to a CSV column, reached on 2026-11-04
EXPECTED = {'2026-10-30_retail_s1': (49, 24), '2026-10-30_hotel_s42': (46, 39), '2026-10-30_saas_s7': (50, 43)}


@unittest.skipUnless(RUNS, 'set PBIP_CATALOG_RUNS to the Pipeline/runs folder')
class RunTests(unittest.TestCase):
    def test_sql_coverage(self):
        for run, (traced, csv) in EXPECTED.items():
            mig = Path(RUNS) / run / 'medallion' / 'supabase' / 'migrations'
            if not mig.is_dir():
                continue
            sl = SqlLineage().load([mig])
            gold = [k for k in sl.columns if '_gold.' in k[0]]
            chains = [sl.column_chain(t, c) for t, c in gold]
            with self.subTest(run=run):
                self.assertGreaterEqual(sum(1 for c in chains if c), traced)
                self.assertGreaterEqual(sum(1 for c in chains if '.csv' in c), csv)

    def test_build_with_html(self):
        run = Path(RUNS) / '2026-10-30_saas_s7'
        if not (run / 'pbip').is_dir():
            self.skipTest('saas run missing')
        with tempfile.TemporaryDirectory() as out:
            res = subprocess.run(
                [sys.executable, str(SCRIPTS / 'build_catalog.py'), str(run / 'pbip'), '--out', out,
                 '--layout-config', str(run / 'pbip' / 'docs' / 'layout-config.json'),
                 '--sql', str(run / 'medallion' / 'supabase' / 'migrations'), '--html'],
                capture_output=True, text=True, encoding='utf-8', env={**os.environ, 'PYTHONIOENCODING': 'utf-8'})
            self.assertEqual(res.returncode, 0, res.stderr)
            summary = json.loads(res.stdout)
            self.assertGreaterEqual(summary['lineageHtml']['edges'], 60)
            self.assertLessEqual(summary['lineageHtml']['unused'], 1)
            html = (Path(out) / 'lineage.html').read_text(encoding='utf-8')
            self.assertNotIn('/*__DATA__*/{}', html)


if __name__ == '__main__':
    unittest.main()
