#!/usr/bin/env python3
"""Record the counts the README cites (facts.py) from the committed query output and the
npm/code-search scans. Run from the repo root."""
import json
import re
import os
import sys

sys.path.insert(0, os.getcwd())
import facts  # noqa: E402

# Denominators: root pages per slice (queries/denominators.csv, from queries/denominators.sql)
den = {}
for line in open('queries/denominators.csv').read().split('\n')[1:]:
    if line.strip():
        k, v = line.split(',')
        den[k] = int(v)
facts.record('pages.10k.mobile', den['10k_mobile'], 'Root pages, mobile, top-10k sample table')
facts.record('pages.10k.desktop', den['10k_desktop'], 'Root pages, desktop, top-10k sample table')
facts.record('pages.r100k.mobile', den['r100k'], 'Root pages, mobile, rank = 100000 bucket, 2026-12-01')

for name, f in [('10k', 'queries/scan_10k.json'), ('r100k', 'queries/scan_r100k.json')]:
    rows = json.load(open(f))
    calls = json.load(open(f.replace('.json', '_calls.json')))
    facts.record(f'scan.{name}.responses', len(rows), f'Responses matching a constructor call ({name})')
    facts.record(f'scan.{name}.bodies', len({r["body_fp"] for r in rows}), f'Distinct bodies matching ({name})')
    facts.record(f'scan.{name}.pages', len({r["page"] for r in rows}), f'Distinct pages (root and secondary) with a match ({name})')
    for client in ('mobile', 'desktop'):
        facts.record(f'scan.{name}.rootpages.{client}', len({r["page"] for r in rows if r['client'] == client and r['is_root_page'] == 'true'}),
                     f'{client} root pages with a match ({name})')
    for ev in ('SubmitEvent', 'CommandEvent', 'ToggleEvent'):
        facts.record(f'scan.{name}.{ev}.bodies', len({c['body_fp'] for c in calls if c['event'] == ev}),
                     f'Distinct bodies constructing {ev} ({name})')
        facts.record(f'scan.{name}.{ev}.value.bodies',
                     len({c['body_fp'] for c in calls if c['event'] == ev and c['has_value']}),
                     f'Distinct bodies constructing {ev} with submitter/source ({name})')
        vb = {c['body_fp'] for c in calls if c['event'] == ev and c['has_value']}
        for client in ('mobile', 'desktop'):
            n = len({r['page'] for r in rows if r['body_fp'] in vb and r['client'] == client and r['is_root_page'] == 'true'})
            if name == 'r100k' and client == 'desktop':
                continue
            facts.record(f'scan.{name}.{ev}.value.pages.{client}', n,
                         f'{client} root pages loading a body that constructs {ev} with submitter/source ({name})')

if os.path.exists('code/npm_hits.jsonl'):
    rows = [json.loads(l) for l in open('code/npm_hits.jsonl')]
    ok = {r['package'] for r in rows if 'error' not in r}
    facts.record('npm.packages.scanned', len(ok), 'npm packages downloaded and scanned (latest version)')
    facts.record('npm.packages.ctor', len({r['package'] for r in rows if r.get('event')}),
                 'npm packages with a constructor call')
    facts.record('npm.packages.value', len({r['package'] for r in rows if r.get('has_value')}),
                 'npm packages with a constructor call passing submitter/source (regex, before review)')

import csv  # noqa: E402
rev = list(csv.DictReader(open('review.csv')))
ha = [r for r in rev if r['source'] == 'httparchive']
facts.record('review.httparchive.patterns', len(ha), 'Distinct code patterns in the HTTP Archive scans passing a submitter/source, reviewed')
facts.record('review.httparchive.case.hits', sum(r['cases'] not in ('none',) for r in ha),
             'HTTP Archive patterns where case 1, 2, 3 or 4 applies')
facts.record('review.all.patterns', len(rev), 'Distinct code patterns reviewed (HTTP Archive, npm, code search)')
facts.record('review.ua.patterns', sum(r['cases'].startswith('UA') for r in rev),
             'Reviewed patterns that read a UA-fired submit event\'s submitter after dispatch')

# Exact (Clopper-Pearson) 95% upper bound for 0 hits in n: 1 - 0.025**(1/n)
for key, n in [('10k.mobile', den['10k_mobile']), ('r100k.mobile', den['r100k'])]:
    facts.record(f'bound.{key}.pct', round(100 * (1 - 0.025 ** (1 / n)), 4),
                 f'95% upper bound (%) on root pages hitting case 1-4 via script-created events, 0 of {n} ({key})')

if os.path.exists('code/sg_ctor.jsonl'):
    sg = [json.loads(l) for l in open('code/sg_ctor.jsonl')]
    facts.record('sg.matches', len(sg), 'Sourcegraph public code matches for the three constructors')
    facts.record('sg.repos', len({r['repo'] for r in sg}), 'Repositories with Sourcegraph matches')
    calls = [json.loads(l) for l in open('code/sg_calls.jsonl')]
    facts.record('sg.calls.value', sum(c['has_value'] for c in calls), 'Constructor calls passing submitter/source in non-engine Sourcegraph files')

# Bytes processed per query, from the jobs' statistics.totalBytesProcessed
TIB = 2 ** 40
bytes_ = {'scan_10k': 137197584661, 'scan_r100k': 2011586332885, 'denominators': 3081123}
for k, b in bytes_.items():
    facts.record(f'bytes.{k}.tib', round(b / TIB, 7), f'TiB processed by queries/{k}.sql')
facts.record('bytes.total.tib', round(sum(bytes_.values()) / TIB, 2), 'TiB processed by all queries')
facts.record('budget.tib', 2.3, 'Approved query budget for the run, TiB')
facts.record('snippet.before', 300, 'Characters captured before each constructor call')
facts.record('snippet.after', 500, 'Characters captured after each constructor call')
