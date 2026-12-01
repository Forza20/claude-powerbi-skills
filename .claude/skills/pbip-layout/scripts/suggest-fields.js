#!/usr/bin/env node
// Proposes config.fields for the template: each template field the chosen pages use → the model's
// best match by name (templates/<key>/field-hints.json), else the fallback, else null with the measures.md
// recipe that makes it. A starting point – check the values, the meanings and the decisions it lists.
//
//   node suggest-fields.js "<Name.SemanticModel>" [--template adventureworks] [--pages exec,map,…] [--config <config.json>]
//
// --config: merge into that config (its own non-empty mappings win) and write it back.
// A template with a data contract (business): proposes config.contract instead (contract.json → names).
// Prints JSON { fields, how: { field: "name" | "fallback" | "make: <recipe>" | "none" }, decisions: [...], make: [...] }.
'use strict';
const fs = require('fs');
const path = require('path');

const args = process.argv.slice(2);
const opt = (n) => { const i = args.indexOf(n); return i >= 0 ? args[i + 1] : null; };
const sm = args[0];
if (!sm || sm.startsWith('--')) { console.error('Usage: node suggest-fields.js <Name.SemanticModel> [--template key] [--pages a,b] [--config config.json]'); process.exit(2); }
const cfgPath = opt('--config');
const cfg = cfgPath && fs.existsSync(cfgPath) ? JSON.parse(fs.readFileSync(cfgPath, 'utf8').replace(/^﻿/, '')) : null;
const key = opt('--template') || (cfg && cfg.template) || 'adventureworks';
const TPL = path.join(__dirname, '..', 'templates', key);
const T = JSON.parse(fs.readFileSync(path.join(TPL, 'template.json'), 'utf8'));
const H = fs.existsSync(path.join(TPL, 'field-hints.json')) ? JSON.parse(fs.readFileSync(path.join(TPL, 'field-hints.json'), 'utf8')) : {};
const pages = (opt('--pages') ? opt('--pages').split(',') : cfg && cfg.pages) || T.pages.map((p) => p.key);

// ---------- the model (TMDL) ----------
const unq = (s) => { s = s.trim(); if (s.startsWith("'")) { const e = s.indexOf("'", 1); let i = 1; let out = ''; while (i < s.length) { if (s[i] === "'") { if (s[i + 1] === "'") { out += "'"; i += 2; continue; } break; } out += s[i]; i++; } return out; } return s.split(/[\s=]/)[0]; };
const model = []; // { table, isDate, columns: [], measures: [] }
const DAX = {}; // "Table[Measure]" → its expression
const ref0 = (t, n) => `${t}[${n}]`;
const tdir = path.join(sm, 'definition', 'tables');
for (const f of fs.readdirSync(tdir).filter((x) => x.endsWith('.tmdl'))) {
  let t = null;
  let dax = null; // the measure whose expression the next deeper lines belong to
  for (const line of fs.readFileSync(path.join(tdir, f), 'utf8').split(/\r?\n/)) {
    let m = line.match(/^table\s+(.+)$/);
    if (m) { t = { table: unq(m[1]), isDate: false, columns: [], measures: [] }; model.push(t); continue; }
    if (!t) continue;
    if (/^\tdataCategory:\s*Time/.test(line)) t.isDate = true;
    m = line.match(/^\t(column|measure)\s+('(?:[^']|'')+'|[^\s=]+)/);
    if (m) {
      t[m[1] === 'column' ? 'columns' : 'measures'].push(unq(m[2]));
      dax = m[1] === 'measure' ? unq(m[2]) : null;
      if (dax) DAX[ref0(t.table, dax)] = line.slice(m[0].length).replace(/^\s*=/, '');
      continue;
    }
    if (dax && /^\t\t\t/.test(line)) DAX[ref0(t.table, dax)] += '\n' + line; // properties sit one tab shallower
    else if (dax && line.trim()) dax = null;
  }
}
// no table marked as date table: the one named like a calendar
if (!model.some((t) => t.isDate)) { const c = model.find((t) => /calendar|^date|_date$|dim_?date|dato|kalender/i.test(t.table)); if (c) c.isDate = true; }
const norm = (s) => String(s).toLowerCase().replace(/[æ]/g, 'ae').replace(/[ø]/g, 'oe').replace(/[å]/g, 'aa').replace(/[^a-z0-9]+/g, '_').replace(/^_|_$/g, '');
const ref = ref0;

function find(hint, kind, patterns) {
  for (const p of patterns || []) {
    const re = new RegExp(p);
    for (const t of model) {
      if (kind === 'measure') { const m = t.measures.find((x) => re.test(norm(x))); if (m) return ref(t.table, m); continue; }
      if (hint.table === 'date' ? !t.isDate : hint.table && !new RegExp(hint.table).test(norm(t.table))) continue;
      const c = t.columns.find((x) => re.test(norm(x)));
      if (c) return ref(t.table, c);
    }
  }
  return null;
}

// a template with a data contract (templates/<key>/contract.json, e.g. business): the model's columns are
// mapped to the contract (config.contract); gen-measures.js then makes the measures and config.fields
const CONTRACT = path.join(TPL, 'contract.json');
if (fs.existsSync(CONTRACT)) {
  const K = JSON.parse(fs.readFileSync(CONTRACT, 'utf8')).columns;
  const MODS = fs.existsSync(path.join(TPL, 'modules.json')) ? JSON.parse(fs.readFileSync(path.join(TPL, 'modules.json'), 'utf8')) : { modules: {} };
  const mods = new Set(Object.entries(MODS.modules).filter(([, d]) => d.pages.some((p) => pages.includes(p))).map(([m]) => m));
  const contract = {}; const chow = {}; const missing = [];
  for (const [k, c] of Object.entries(K)) {
    if (c.module !== 'shared' && !mods.has(c.module)) continue;
    if (c.make) { chow[k] = 'made by gen-measures.js'; continue; }
    const own = cfg && cfg.contract && cfg.contract[k];
    if (own) { contract[k] = own; chow[k] = 'config'; continue; }
    const r = find(c, 'column', c.names);
    contract[k] = r; chow[k] = r ? 'name' : c.derive ? `none – derive: ${c.derive}` : 'none';
    if (!r && c.required) missing.push(k);
  }
  const out = { template: key, pages, modules: [...mods], contract, how: chow, requiredMissing: missing,
    next: [
      missing.length ? `Required and not found: ${missing.join(', ')} – map them, or leave the module out.` : null,
      'Check each mapping (meaning, values: contract.json → values; config.values when the model spells them differently), then: node gen-measures.js <config.json> --write-config [--spec choices.json | --tmdl Name.SemanticModel].',
    ].filter(Boolean) };
  if (cfgPath) {
    fs.writeFileSync(cfgPath, JSON.stringify({ ...(cfg || {}), template: key, pages, contract: { ...((cfg && cfg.contract) || {}), ...contract } }, null, 1) + '\n');
    out.written = cfgPath;
  }
  console.log(JSON.stringify(out, null, 1));
  process.exit(0);
}

// ---------- Total Orders counts the same rows as Total Revenue ----------
// Otherwise revenue / orders is not the average order value (all 20,000 orders against 17,250 revenue rows).
const flat = (s) => String(s).toLowerCase().replace(/\s+/g, '').replace(/'/g, '').replace(/true\(\)/g, 'true');
function splitArgs(s) { // top-level commas
  const out = []; let depth = 0; let from = 0; let str = false;
  for (let i = 0; i < s.length; i++) {
    if (s[i] === '"') str = !str;
    if (str) continue;
    if ('([{'.includes(s[i])) depth++;
    else if (')]}'.includes(s[i])) depth--;
    else if (s[i] === ',' && !depth) { out.push(s.slice(from, i)); from = i + 1; }
  }
  return [...out, s.slice(from)];
}
// a measure's expression with references to other measures written out
function expand(r, seen = new Set()) {
  if (!(r in DAX) || seen.has(r)) return '';
  const next = new Set([...seen, r]);
  return DAX[r].replace(/\/\/.*$/gm, '').replace(/(^|[^\w'\]æøåÆØÅ])\[([^\]]+)\]/g, (m, pre, n) => {
    const t = Object.keys(DAX).find((k) => k.endsWith(`[${n}]`));
    return t ? `${pre}(${expand(t, next)})` : m;
  });
}
// the row filters of CALCULATE in flat form: fact[is_revenue]=true, notisblank(fact[revenue])
function rowFilters(expr) {
  const s = flat(expr); const out = new Set();
  for (const m of s.matchAll(/calculate\(/g)) {
    const a = m.index + m[0].length; let depth = 1; let i = a;
    while (i < s.length && depth) { if (s[i] === '(') depth++; else if (s[i] === ')') depth--; i++; }
    for (let p of splitArgs(s.slice(a, i - 1)).slice(1)) {
      const k = /^keepfilters\((.*)\)$/.exec(p); if (k) p = k[1];
      if (/^[^()=<>]+\[[^\]]+\]$/.test(p)) p += '=true';
      out.add(p.replace(/^not\(isblank\((.*)\)\)$/, 'notisblank($1)'));
    }
  }
  return out;
}
// the table and filters of a measure that only counts rows; null = something else (a ratio, a sum)
function rowCount(r) {
  const s = flat(expand(r));
  const m = /^(?:calculate\()?\(*(?:countrows\(([^()[\]]+)\)|distinctcount\(([^()[\]]+)\[([^\]]+)\]\))/.exec(s);
  return m && !/divide\(|\)[-+*/]/.test(s) ? { table: m[1] || m[2], column: m[3] || null, filters: rowFilters(expand(r)) } : null;
}
// a distinct count stands for orders only on an order id, not on a customer or guest key
const ORDER_ID = /order|ordre|booking|invoice|faktura|transaction|receipt/;
function sameRows(revenue, orders) {
  const rev = expand(revenue);
  const sum = /sum\(([^()[\]]+)\[([^\]]+)\]\)/.exec(flat(rev));
  const cur = orders ? rowCount(orders) : null;
  if (!sum || (orders && (!cur || cur.table !== sum[1]))) return { ok: true };
  const need = rowFilters(rev); const blank = `notisblank(${sum[1]}[${sum[2]}])`;
  const covers = (f) => [...need].every((p) => f.has(p)) && [...f].every((p) => need.has(p) || p === blank);
  const best = Object.keys(DAX).map((r) => ({ r, c: rowCount(r) })).filter((x) => x.c && x.c.table === sum[1] && (!x.c.column || ORDER_ID.test(x.c.column)) && covers(x.c.filters))
    .sort((x, y) => y.c.filters.has(blank) - x.c.filters.has(blank))[0];
  // nothing mapped: only a count tied to the revenue rows by a filter is proposed
  if (!cur) return best && best.c.filters.size ? { ok: false, better: best.r } : { ok: true };
  if (covers(cur.filters) && (cur.filters.has(blank) || !best || !best.c.filters.has(blank))) return { ok: true };
  return { ok: false, better: best ? best.r : null };
}

const fields = {}; const how = {}; const decisions = []; const make = new Set(); const reverse = new Set((cfg && cfg.reverseScales) || []);
for (const [tf, f] of Object.entries(T.fields)) {
  if (!f.pages.some((p) => pages.includes(p))) continue;
  const own = cfg && cfg.fields && cfg.fields[tf];
  if (own) { fields[tf] = own; how[tf] = 'config'; continue; }
  const hint = H[tf] || {};
  const kind = f.kind === 'Measure' ? 'measure' : 'column';
  let r = find(hint, kind, hint.names);
  if (r) { fields[tf] = r; how[tf] = 'name'; continue; }
  r = find(hint, kind, hint.fallback);
  if (r && hint.fallbackReverse) reverse.add(tf); // the fallback is high = good, the template's field is not
  if (r) { fields[tf] = r; how[tf] = 'fallback'; if (hint.decision) decisions.push({ field: tf, mapped: r, note: hint.decision }); continue; }
  fields[tf] = null;
  if (hint.make) { how[tf] = `make: ${hint.make}`; make.add(hint.make); } else how[tf] = 'none';
}
const REVENUE = 'Measure Table[Total Revenue]'; const ORDERS = 'Measure Table[Total Orders]';
if (fields[REVENUE] && ORDERS in fields && !(how[ORDERS] === 'none' && cfg && cfg.fields && cfg.fields[ORDERS] === null)) {
  const s = sameRows(fields[REVENUE], fields[ORDERS]);
  if (!s.ok) {
    const old = fields[ORDERS];
    const applied = s.better && how[ORDERS] !== 'config';
    if (applied) { fields[ORDERS] = s.better; how[ORDERS] = 'same rows as revenue'; }
    decisions.push({ field: ORDERS, mapped: fields[ORDERS], note: s.better
      ? `${old ? `${old} does not count the same rows as ${fields[REVENUE]}; ${s.better} does` : `${s.better} counts the same rows as ${fields[REVENUE]}`}${applied ? ' and is used' : ' – recommended'}. Previous Month Orders and the order target must build on the same measure (measures.md "Order count")`
      : `${old} does not count the same rows as ${fields[REVENUE]} – make a count of the revenue rows (measures.md "Order count")` });
  }
}
// the month KPI cards and the month trend are filtered to complete months (gen-report.js → completeMonth)
const completeMonth = (cfg && cfg.completeMonth) || find({ table: 'date' }, 'column', ['complete_month|is_complete|hel_?maaned|fuld_?maaned|komplet']);
const out = { template: key, pages, fields, how, decisions, make: [...make], reverseScales: [...reverse], completeMonth,
  next: [
    make.size ? `Create with measures.md (${[...make].join(', ')}), then run this again.` : null,
    decisions.length ? 'Ask the decisions (SKILL.md step 7) – a fallback changed the meaning.' : null,
    completeMonth ? null : 'No complete-month column in the date table: the month KPI cards can end in an empty month – add a true/false column (e.g. is_complete_month) or accept the warning.',
    Object.values(how).includes('none') ? 'Fields with "none": pick a model field yourself or keep null (ask the user when it removes a visual).' : null,
  ].filter(Boolean) };
if (cfgPath) {
  const merged = { ...(cfg || { template: key }), pages, fields, ...(reverse.size ? { reverseScales: [...reverse] } : {}), ...(completeMonth ? { completeMonth } : {}) };
  fs.writeFileSync(cfgPath, JSON.stringify(merged, null, 1) + '\n');
  out.written = cfgPath;
}
console.log(JSON.stringify(out, null, 1));
