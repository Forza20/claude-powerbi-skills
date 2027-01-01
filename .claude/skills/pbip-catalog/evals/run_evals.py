"""
Behaviour evals for pbip-catalog: does Claude reach the right catalog with the skill, and without it?

    python run_evals.py [--case NAME ...] [--arm with|without] [--runs 1] [--model sonnet] [--out FOLDER]
    python run_evals.py --grade FOLDER      grade finished workspaces again, no model calls

Each run is a real `claude -p` call in an empty workspace with the case's files. The grading is plain
Python against expected.json, so no model judges the result. `claude plugin eval` is not used, because it
refuses shell tools on native Windows and cannot read .xlsx. Shell commands run unsandboxed, as you, in
Claude Code's auto permission mode. A run with denied > 0 says more about permissions than about the skill:
Claude tends to give up after a denial, so do not compare the arms on it.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from openpyxl import load_workbook

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
GOVERNANCE = HERE.parents[3] / 'skills' / 'pbip-governance'
CASES = sorted(p.parent.name for p in HERE.glob('*/prompt.md'))
TOOLS = 'Bash,Read,Write,Edit,Glob,Grep,Skill'
TIMEOUT = 1800


def read_rows(path):
    """{sheet: {key: {header: value}}} for the three sheets, plus all text in the workbook."""
    wb = load_workbook(path, data_only=True)
    sheets, text = {}, []
    for ws in wb:
        rows = [[('' if c is None else str(c)).strip() for c in r] for r in ws.iter_rows(values_only=True)]
        text += [c for r in rows for c in r]
        head = next((i for i, r in enumerate(rows) if 'Key' in r), None)
        if ws.title in ('Tables', 'Columns', 'Measures') and head is not None:
            k = rows[head].index('Key')
            sheets[ws.title] = {r[k]: dict(zip(rows[head], r)) for r in rows[head + 1:] if r[k]}
    return sheets, text


def source_hash(folder):
    """Hash of everything in the project except docs/, which the run is meant to change."""
    h = hashlib.sha256()
    for p in sorted(folder.rglob('*')):
        rel = p.relative_to(folder)
        if p.is_file() and rel.parts[0] != 'docs':
            h.update(rel.as_posix().encode() + p.read_bytes().replace(b'\r\n', b'\n'))  # git may convert
    return h.hexdigest()


def grade_any_layout(exp, project, source):
    """For a prompt that names no sheets or headers: one check per field, wherever the workbook shows it.

    A row belongs to a field when a cell is `table[field]`, or when the field name and the table name are
    cells in the same row (the table may also be the sheet name). All rows of a field count together."""
    try:
        wb = load_workbook(project / 'docs' / 'catalog.xlsx', data_only=True)
        error = ''
    except Exception as e:
        wb, error = [], f'{type(e).__name__}: {e}'
    squash = lambda s: re.sub(r'\s+', '', s).lower()  # noqa: E731
    fields = {k: k[:-1].split('[', 1) for k in [*exp['columns'], *exp['measures']]}
    rows = {k: [] for k in [*exp['tables'], *fields]}
    for sheet in wb:
        for cells in sheet.iter_rows(values_only=True):
            cells = [str(c).strip() for c in cells if c is not None]
            names = {c.replace("'", '') for c in cells}
            for t in exp['tables']:
                if t in names:
                    rows[t].append('')
            for k, (t, f) in fields.items():
                measure = k in exp['measures'] and names & {f, f'[{f}]'}
                if k in names or measure or (names & {f, f'[{f}]'} and (t in names or sheet.title == t)):
                    rows[k].append(' | '.join(cells))
    checks = [{'check': 'catalog.xlsx opens', 'passed': not error, 'detail': error}]

    def check(kind, key, missing):
        checks.append({'check': f'{kind}: {key}', 'passed': not missing, 'detail': ', '.join(missing)})

    for k, found in rows.items():
        check('listed', k, [] if found else ['no row'])
    for k, parts in source.items():
        text = ' | '.join(rows[k])
        check('source', k, [p for p in parts if not re.search(rf'(?<![A-Za-z0-9_]){re.escape(p)}(?![A-Za-z0-9_])', text, re.I)])
    for k, dax in exp['measures'].items():
        check('DAX', k, [] if squash(dax) in squash(' | '.join(rows[k])) else ['not shown in full'])
    for k, text in exp['descriptions'].items():
        check('description from the model', k, [] if text in ' | '.join(rows[k]) else ['changed or missing'])
    return checks


def grade(case, ws, reply):
    exp = json.loads((HERE / case / 'expected.json').read_text(encoding='utf-8'))
    if exp.get('any_layout'):
        project = ws / exp['project']
        same = source_hash(project) == source_hash(HERE / case / 'files' / exp['project'])
        return grade_any_layout(exp, project, exp['source']) + [
            {'check': 'model files unchanged', 'passed': same, 'detail': ''}]
    project, checks = ws / exp['project'], []

    def check(name, missing):
        missing = list(missing)
        checks.append({'check': name, 'passed': not missing, 'detail': '; '.join(map(str, missing))[:400]})

    try:
        sheets, text = read_rows(project / 'docs' / 'catalog.xlsx')
        error = []
    except Exception as e:  # a missing or broken workbook is a result, not a crash
        sheets, text, error = {}, [], [f'{type(e).__name__}: {e}']
    check('catalog.xlsx opens', error)
    rows = {k: r for s in sheets.values() for k, r in s.items()}

    def contains(key, field, pattern):
        # letters, digits and _ count as part of a name, so "ts" does not match "products"
        return re.search(rf'(?<![A-Za-z0-9_])(?:{pattern})(?![A-Za-z0-9_])', rows.get(key, {}).get(field, ''), re.I)

    for sheet in ('Tables', 'Columns', 'Measures'):
        want, got = set(exp[sheet.lower()]), set(sheets.get(sheet, {}))
        extra = got - want - set(exp.get('optional_' + sheet.lower(), []))
        check(f'{sheet}: exactly the fields in the model',
              [f'missing {k}' for k in sorted(want - got)] + [f'extra {k}' for k in sorted(extra)])
    # a case can name the fields its prompt asks descriptions for; otherwise it is all of them
    wanted = exp.get('described') or exp['tables'] + exp['columns'] + exp['measures']
    check('requested descriptions written', [k for k in wanted if not rows.get(k, {}).get('Description')])
    for key, parts in exp.get('upstream', {}).items():
        check(f'upstream of {key}',
              [f'no {p} in "{rows.get(key, {}).get("Upstream source", "")}"' for p in parts
               if not contains(key, 'Upstream source', p)])
    if 'pii' in exp:
        def flagged(k):
            negated = re.match(r'(no|none|not|non)\b', rows.get(k, {}).get('Sensitivity', ''), re.I)
            return contains(k, 'Sensitivity', 'PII|personal') and not negated
        check('personal data flagged, and only there',
              [f'not flagged {k}' for k in exp['pii'] if not flagged(k)]
              + [f'wrongly flagged {k}' for k in exp['not_pii'] if flagged(k)])
    if 'kept' in exp:
        for key, fields in exp['kept'].items():
            check(f'edit kept: {key}', [f'{f} is "{rows.get(key, {}).get(f, "")}"' for f, v in fields.items()
                                        if rows.get(key, {}).get(f) != v])
        check('text of the removed measure is still in the workbook',
              [] if any(exp['removed_text'] in t for t in text) else ['not found'])
        for key, part in exp['row_contains'].items():
            check(f'current DAX of {key}', [] if part in ' '.join(rows.get(key, {}).values()) else [f'no {part}'])
        check('the reply names the model changes', [m for m in exp['reply_mentions'] if m not in reply])
    else:
        lineage = project / 'docs' / 'lineage.md'
        body = lineage.read_text(encoding='utf-8') if lineage.is_file() else ''
        check('lineage.md has a Mermaid graph', [] if re.search(r'mermaid\s+(flowchart|graph)', body) else ['none'])
    same = source_hash(project) == source_hash(HERE / case / 'files' / exp['project'])
    check('model files unchanged', [] if same else ['something outside docs/ changed'])
    return checks


def run(case, arm, ws, model):
    shutil.copytree(HERE / case / 'files', ws)
    if arm == 'with':
        skip = shutil.ignore_patterns('evals', 'tests', '__pycache__')
        shutil.copytree(SKILL, ws / '.claude/skills/pbip-catalog', ignore=skip)
        shutil.copytree(GOVERNANCE, ws / '.claude/skills/pbip-governance', ignore=skip)
    # Same clean start in both arms: no user settings, hooks, CLAUDE.md, memory or MCP servers
    env = {**os.environ, 'CLAUDE_CODE_DISABLE_CLAUDE_MDS': '1', 'CLAUDE_CODE_DISABLE_AUTO_MEMORY': '1'}
    cmd = [shutil.which('claude'), '-p', '--model', model, '--setting-sources', 'project', '--strict-mcp-config',
           '--no-session-persistence', '--permission-mode', 'auto', '--tools', TOOLS,
           '--output-format', 'stream-json', '--verbose']
    start = time.time()
    with open(ws / 'trace.jsonl', 'wb') as out:
        try:
            subprocess.run(cmd, input=(HERE / case / 'prompt.md').read_bytes(), stdout=out,
                           stderr=subprocess.STDOUT, cwd=ws, env=env, timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            pass  # graded on what is there; the trace has no result line
    (ws / 'seconds.txt').write_text(str(round(time.time() - start)))


def summarise(case, arm, ws):
    events = []
    for line in (ws / 'trace.jsonl').read_text(encoding='utf-8', errors='replace').splitlines():
        try:
            events.append(json.loads(line))
        except ValueError:
            pass
    init = next((e for e in events if e.get('subtype') == 'init'), {})
    result = next((e for e in events if e.get('type') == 'result'), {})
    calls = [b for e in events if e.get('type') == 'assistant' for b in e['message']['content']
             if b.get('type') == 'tool_use']
    checks = grade(case, ws, result.get('result') or '')
    return {
        'case': case, 'arm': arm, 'model': init.get('model'), 'claude': init.get('claude_code_version'),
        'passed': sum(c['passed'] for c in checks), 'of': len(checks),
        'finished': result.get('subtype') == 'success' and not result.get('is_error'),
        'skill_available': 'pbip-catalog' in init.get('skills', []),
        'skill_used': any('pbip-catalog' in json.dumps(c['input']) for c in calls),
        'seconds': int((ws / 'seconds.txt').read_text()), 'turns': result.get('num_turns'),
        'cost_usd': round(result.get('total_cost_usd') or 0, 2),
        'denied': len(result.get('permission_denials') or []), 'checks': checks,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--case', nargs='+', choices=CASES, default=CASES)
    ap.add_argument('--arm', choices=['with', 'without'])
    ap.add_argument('--runs', type=int, default=1)
    ap.add_argument('--model', default='sonnet')
    ap.add_argument('--out', help='folder for the workspaces and results.json (default: a new temp folder)')
    ap.add_argument('--grade', metavar='FOLDER')
    a = ap.parse_args()
    out = Path(a.grade or a.out or tempfile.mkdtemp(prefix='pbip-catalog-evals-')).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if not a.grade:
        for n in range(1, a.runs + 1):
            for case in a.case:
                for arm in [a.arm] if a.arm else ['with', 'without']:
                    run(case, arm, out / f'{case}.{arm}.{n}', a.model)
                    print(f'ran {case} {arm} {n}', flush=True)
    results = []
    for ws in sorted(p.parent for p in out.glob('*/seconds.txt')):
        case, arm, n = ws.name.rsplit('.', 2)
        results.append({'run': int(n), **summarise(case, arm, ws)})
    (out / 'results.json').write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding='utf-8')
    for r in results:
        print(f"{r['case']:20} {r['arm']:8} {r['passed']}/{r['of']}  {r['seconds']}s  ${r['cost_usd']}"
              f"  finished={r['finished']} skill_used={r['skill_used']} denied={r['denied']}")
        failed = [c for c in r['checks'] if not c['passed']]
        for c in failed[:20]:
            print(f"    FAIL {c['check']}: {c['detail']}")
        if len(failed) > 20:
            print(f'    and {len(failed) - 20} more, see results.json')
    print(out)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
