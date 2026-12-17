#!/usr/bin/env python3
"""Parse a Sourcegraph streaming-search response (saved by curl) into JSON lines.

Usage: sg_parse.py QUERY < response.txt >> out.jsonl
"""
import json
import sys

query = sys.argv[1]
event = None
for line in sys.stdin:
    line = line.rstrip('\n')
    if line.startswith('event: '):
        event = line[7:]
    elif line.startswith('data: ') and event == 'matches':
        for m in json.loads(line[6:]):
            if m.get('type') != 'content':
                continue
            for cm in m.get('chunkMatches') or []:
                print(json.dumps({'query': query, 'repo': m['repository'], 'path': m['path'],
                                  'line': cm['contentStart']['line'] + 1, 'preview': cm['content'][:1200]}))
            for lm in m.get('lineMatches') or []:
                print(json.dumps({'query': query, 'repo': m['repository'], 'path': m['path'],
                                  'line': lm['lineNumber'] + 1, 'preview': lm['line'][:400]}))
    elif line.startswith('data: ') and event in ('alert', 'error'):
        print(event, line[6:500], file=sys.stderr)
    elif line.startswith('data: ') and event == 'progress':
        last = line[6:]
print('progress', json.loads(last).get('matchCount'), json.loads(last).get('skipped', [])[:3] and [s['reason'] for s in json.loads(last)['skipped']], file=sys.stderr)
