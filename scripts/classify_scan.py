#!/usr/bin/env python3
"""Group scan_10k.json hits by distinct body and constructor call, flag calls
passing a source/submitter.

Usage: classify_scan.py queries/scan_10k.json queries/scan_10k_calls.json
"""
import json
import re
import sys

CTOR = re.compile(r'new\s+(SubmitEvent|CommandEvent|ToggleEvent)\s*\(')


def args(s, start):
    depth = 0
    for i in range(start, len(s)):
        if s[i] == '(':
            depth += 1
        elif s[i] == ')':
            depth -= 1
            if depth == 0:
                return s[start + 1:i]
    return s[start + 1:]


rows = json.load(open(sys.argv[1]))
bodies = {}
for r in rows:
    b = bodies.setdefault(r['body_fp'], {'urls': set(), 'pages': set(), 'calls': {}})
    b['urls'].add(r['url'])
    b['pages'].add((r['client'], r['page'], r['rank'], r['is_root_page']))
    for sn in r['snippets']:
        for m in CTOR.finditer(sn):
            a = args(sn, m.end() - 1)
            b['calls'][(m.group(1), a[:300])] = bool(re.search(r'\b(submitter|source)\b', a))
out = []
for fp, b in bodies.items():
    for (ev, a), hv in b['calls'].items():
        out.append({'body_fp': fp, 'event': ev, 'has_value': hv, 'args': a,
                    'n_pages': len({p[1] for p in b['pages']}), 'pages': sorted({p[1] for p in b['pages']})[:5],
                    'urls': sorted(b['urls'])[:3]})
json.dump(out, open(sys.argv[2], 'w'), indent=1)
print('rows', len(rows), 'bodies', len(bodies), 'pages', len({p[1] for b in bodies.values() for p in b['pages']}))
print('calls', len(out), 'with value', sum(o['has_value'] for o in out))
for ev in ('SubmitEvent', 'CommandEvent', 'ToggleEvent'):
    pv = {p for o in out if o['event'] == ev and o['has_value'] for p in o['pages']}
    print(ev, 'bodies', len({o['body_fp'] for o in out if o['event'] == ev}),
          'bodies w/ value', len({o['body_fp'] for o in out if o['event'] == ev and o['has_value']}))
