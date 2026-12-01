#!/usr/bin/env node
// Checks three KPI rules that pipeline scorecards asked for:
// - direction: a KPI card whose template field is "high is bad" (returns) is not marked Negative when the
//   field is mapped to a measure where high is good (customers); suggest-fields.js sets this for a fallback,
//   gen-report.js warns when a mapping by hand leaves it out
// - rows: Total Orders counts the same rows as Total Revenue, so revenue / orders is the average order value
// - complete months: the month trend is filtered like the month KPI cards; other charts are not
//
//   node tests/kpi-rules.test.js
'use strict';
const fs = require('fs');
const os = require('os');
const path = require('path');
const { spawnSync } = require('child_process');

const SKILL = path.resolve(__dirname, '..');
const GEN = path.join(SKILL, 'scripts', 'gen-report.js');
const SUGGEST = path.join(SKILL, 'scripts', 'suggest-fields.js');
const TPL = JSON.parse(fs.readFileSync(path.join(SKILL, 'templates', 'adventureworks', 'template.json'), 'utf8'));
const TMP = fs.mkdtempSync(path.join(os.tmpdir(), 'pbip-layout-kpi-'));
let failed = 0; let passed = 0;
const check = (name, ok, info) => { if (ok) passed++; else { failed++; console.log(`  FAIL ${name}${info ? ' – ' + String(info).slice(0, 500) : ''}`); } };

const identity = Object.fromEntries(Object.keys(TPL.fields).map((k) => { const m = /^(.+)\[Date Hierarchy\.(.+)\]$/.exec(k); return [k, m ? `${m[1]}[${m[2]}]` : k]; }));
const RETURNS = 'Measure Table[Total Returns]';
const ORDERS = 'Measure Table[Total Orders]';
const RETURNS_KPI = '8b4d191b63e91927eb14';
const TREND = '64eee47205634c27a497';

function build(name, extra) {
  const dir = path.join(TMP, name, 'Test.Report');
  const def = path.join(dir, 'definition');
  fs.mkdirSync(path.join(def, 'pages'), { recursive: true });
  fs.writeFileSync(path.join(def, 'pages', 'pages.json'), JSON.stringify({ pageOrder: [] }));
  fs.writeFileSync(path.join(def, 'report.json'), JSON.stringify({ themeCollection: { baseTheme: { name: 'CY24SU10', reportVersionAtImport: { visual: '1.8.79', report: '2.0.79', page: '1.3.79' }, type: 'SharedResources' } } }));
  const cfgFile = path.join(TMP, name, 'config.json');
  fs.writeFileSync(cfgFile, JSON.stringify({ template: 'adventureworks', pages: TPL.pages.map((p) => p.key), fields: identity, title: 'T', ...extra }));
  const r = spawnSync('node', [GEN, dir, cfgFile], { encoding: 'utf8' });
  let out = {}; try { out = JSON.parse(r.stdout); } catch { /* reported by the checks */ }
  const visuals = {};
  for (const p of fs.readdirSync(path.join(def, 'pages'))) {
    const vd = path.join(def, 'pages', p, 'visuals');
    if (fs.existsSync(vd)) for (const v of fs.readdirSync(vd)) visuals[v] = JSON.parse(fs.readFileSync(path.join(vd, v, 'visual.json'), 'utf8'));
  }
  return { r, out, visuals };
}
const direction = (v) => { const p = v && v.visual.objects.status && v.visual.objects.status[0].properties.direction; return p ? p.expr.Literal.Value : null; };
const warned = (b, re) => (b.out.warnings || []).some((w) => re.test(w));

// ---------- direction ----------
const std = build('std', {});
check('returns mapped to returns: the card stays Negative, no direction warning', std.r.status === 0 && direction(std.visuals[RETURNS_KPI]) === "'Negative'" && !warned(std, /direction/), JSON.stringify(std.out.warnings));
const customers = { ...identity, [RETURNS]: 'Measures[customers]' };
const rev = build('customers', { fields: customers, reverseScales: [RETURNS] });
check('returns mapped to customers with reverseScales: the card is not Negative', rev.r.status === 0 && direction(rev.visuals[RETURNS_KPI]) === "'Positive'", `${direction(rev.visuals[RETURNS_KPI])} ${rev.r.stderr}`);
check('... and the other KPI cards are untouched', ['0bfdf045a5062072de83', 'd44689a4b6b0bc04054b'].every((v) => JSON.stringify(rev.visuals[v].visual.objects.status) === JSON.stringify(std.visuals[v].visual.objects.status)));
const noRev = build('customersnorev', { fields: customers });
check('returns mapped to customers without reverseScales: a warning', noRev.r.status === 0 && warned(noRev, /Total Returns.*direction/), JSON.stringify(noRev.out.warnings));

// ---------- suggest-fields on a small model ----------
function suggest(name, measures, extraCfg) {
  const sm = path.join(TMP, name, 'Test.SemanticModel');
  const td = path.join(sm, 'definition', 'tables');
  fs.mkdirSync(td, { recursive: true });
  fs.writeFileSync(path.join(td, 'Measures.tmdl'), 'table Measures\n' + measures.map((m) => `\n\tmeasure ${m}\n\t\tformatString: #,0\n`).join(''));
  fs.writeFileSync(path.join(td, 'fact_orders.tmdl'), 'table fact_orders\n\tcolumn revenue\n\tcolumn is_revenue_status\n\tcolumn order_id\n');
  fs.writeFileSync(path.join(td, 'dim_date.tmdl'), 'table dim_date\n\tdataCategory: Time\n\tcolumn date\n');
  const cfgFile = path.join(TMP, name, 'config.json');
  fs.writeFileSync(cfgFile, JSON.stringify({ template: 'adventureworks', pages: ['exec'], ...(extraCfg || {}) }));
  const r = spawnSync('node', [SUGGEST, sm, '--config', cfgFile], { encoding: 'utf8' });
  let out = {}; try { out = JSON.parse(r.stdout); } catch { /* reported by the checks */ }
  return { r, out, cfg: JSON.parse(fs.readFileSync(cfgFile, 'utf8')), orders: (out.fields || {})[ORDERS], decision: (out.decisions || []).find((x) => x.field === ORDERS) };
}
const REV_FILTER = 'total_revenue = CALCULATE ( SUM ( fact_orders[revenue] ), fact_orders[is_revenue_status] = TRUE () )';
const REV_PLAIN = 'total_revenue = SUM ( fact_orders[revenue] )';
const ALL = 'total_orders = COUNTROWS ( fact_orders )';
const SAME = 'revenue_orders = CALCULATE ( COUNTROWS ( fact_orders ), fact_orders[is_revenue_status] = TRUE (), NOT ISBLANK ( fact_orders[revenue] ) )';
const BLANK = 'orders_with_revenue = CALCULATE ( COUNTROWS ( fact_orders ), NOT ISBLANK ( fact_orders[revenue] ) )';

const cust = suggest('s-customers', [REV_FILTER, 'customers = DISTINCTCOUNT ( fact_orders[order_id] )']);
check('suggest-fields: a fallback to customers sets reverseScales', (cust.out.fields || {})[RETURNS] === 'Measures[customers]' && (cust.cfg.reverseScales || []).includes(RETURNS), JSON.stringify(cust.cfg.reverseScales) + cust.r.stderr);
const ret = suggest('s-returns', [REV_FILTER, 'returns = COUNTROWS ( fact_orders )']);
check('suggest-fields: a real returns measure does not', (ret.out.fields || {})[RETURNS] === 'Measures[returns]' && !(ret.cfg.reverseScales || []).includes(RETURNS), JSON.stringify(ret.cfg.reverseScales));

// ---------- rows: 100 orders, 80 of them with a revenue status ----------
const rows = Array.from({ length: 100 }, (_, i) => ({ isRevenue: i < 80, revenue: 10 }));
// what each fixture measure counts on those rows, written by hand from its DAX
const counts = { 'Measures[total_orders]': rows.length, 'Measures[revenue_orders]': rows.filter((r) => r.isRevenue && r.revenue != null).length };
const revenue = rows.filter((r) => r.isRevenue).reduce((s, r) => s + r.revenue, 0);
const a = suggest('s-rows', [REV_FILTER, ALL, SAME]);
check('orders: the count of the revenue rows is chosen, so average (10) x orders = revenue', counts[a.orders] * 10 === revenue, a.orders);
check('... and it is listed as a decision', a.decision && /same rows/.test(a.decision.note), JSON.stringify(a.out.decisions));
const b = suggest('s-blank', [REV_PLAIN, ALL, BLANK]);
check('orders: revenue without a filter, but a count of non-blank revenue exists: that count is chosen', b.orders === 'Measures[orders_with_revenue]', b.orders);
const c = suggest('s-none', [REV_FILTER, ALL]);
check('orders: no matching count: the mapping is kept, and a decision says to make one', c.orders === 'Measures[total_orders]' && c.decision && /make/.test(c.decision.note), JSON.stringify(c.out.decisions));
const d = suggest('s-simple', [REV_PLAIN, ALL]);
check('orders: an unfiltered model is left alone, no decision', d.orders === 'Measures[total_orders]' && !d.decision, JSON.stringify(d.out.decisions));
const e = suggest('s-own', [REV_FILTER, ALL, SAME], { fields: { [ORDERS]: 'Measures[total_orders]' } });
check('orders: the user\'s own mapping is kept, with a decision', e.orders === 'Measures[total_orders]' && e.decision, JSON.stringify(e.out.decisions));
const f = suggest('s-multi', ['total_revenue =\n\t\t\tCALCULATE (\n\t\t\t    SUM ( fact_orders[revenue] ),\n\t\t\t    fact_orders[is_revenue_status] = TRUE ()\n\t\t\t)', ALL, SAME]);
check('orders: a multi-line DAX expression is read too', f.orders === 'Measures[revenue_orders]', f.orders);
const g = suggest('s-already', [REV_FILTER, SAME.replace('revenue_orders', 'total_orders')]);
check('orders: a mapping that already counts the revenue rows gives no decision', g.orders === 'Measures[total_orders]' && !g.decision, JSON.stringify(g.out.decisions));
const h = suggest('s-other', [REV_PLAIN, ALL, 'returned_orders = CALCULATE ( COUNTROWS ( fact_orders ), fact_orders[status] = "Returned" )']);
check('orders: a count of other rows (returned orders) is never chosen', h.orders === 'Measures[total_orders]' && !h.decision, h.orders);

const da = suggest('s-danish', ['Omsætning = CALCULATE ( SUM ( fact_orders[revenue] ), fact_orders[is_revenue_status] = TRUE () )', "'Antal ordrer' = COUNTROWS ( fact_orders )", "'Antal ordrer med omsætning' = CALCULATE ( COUNTROWS ( fact_orders ), fact_orders[is_revenue_status] = TRUE (), NOT ISBLANK ( fact_orders[revenue] ) )"]);
check('orders: no name matches (Danish model): the count of the revenue rows is proposed, with a decision', da.orders === 'Measures[Antal ordrer med omsætning]' && da.decision, da.orders);
const no = suggest('s-noname', [REV_PLAIN, "'Antal ordrer' = COUNTROWS ( fact_orders )"]);
check('orders: no name matches and no measure is tied to the revenue rows: stays null', no.out.fields && no.orders === null && !no.decision, no.orders);

const GUESTS = 'guests_with_revenue = CALCULATE ( DISTINCTCOUNT ( fact_orders[guest_key] ), fact_orders[is_revenue_status] = TRUE (), NOT ISBLANK ( fact_orders[revenue] ) )';
const gu = suggest('s-guests', [REV_FILTER, GUESTS, ALL, 'revenue_rows = CALCULATE ( COUNTROWS ( fact_orders ), fact_orders[is_revenue_status] = TRUE () )']);
check('orders: a distinct count of guests is never the order count, even when it comes first', gu.orders === 'Measures[revenue_rows]', gu.orders);
const go = suggest('s-guestsonly', [REV_FILTER, GUESTS, ALL]);
check('... and when only guests fit, a decision says to make one', go.orders === 'Measures[total_orders]' && go.decision && /make/.test(go.decision.note), go.orders);
const di = suggest('s-distinct', [REV_FILTER, ALL, 'orders_distinct = CALCULATE ( DISTINCTCOUNT ( fact_orders[order_id] ), fact_orders[is_revenue_status] = TRUE () )']);
check('... but a distinct count of order ids is', di.orders === 'Measures[orders_distinct]', di.orders);

// ---------- complete months ----------
const cm = build('cm', { completeMonth: 'Calendar Lookup[Is Complete Month]' });
const filtered = (v) => JSON.stringify((v && v.filterConfig) || {}).includes('FilterCompleteMonth');
const all = Object.values(cm.visuals);
check('completeMonth: the month trend is filtered', filtered(cm.visuals[TREND]));
check('completeMonth: the three month KPI cards still are', all.filter((v) => v.visual && v.visual.visualType === 'kpi' && filtered(v)).length === 3);
check('completeMonth: nothing else is (4 visuals in all)', all.filter(filtered).length === 4, all.filter(filtered).map((v) => v.name).join(','));
check('no completeMonth: the trend has no filter, and a warning names it', !filtered(std.visuals[TREND]) && warned(std, /completeMonth.*trend/), JSON.stringify(std.out.warnings));

fs.rmSync(TMP, { recursive: true, force: true });
console.log(`${passed} passed, ${failed} failed`);
process.exit(failed ? 1 : 0);
