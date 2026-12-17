#!/usr/bin/env python3
"""Fetch the files behind Sourcegraph hits and extract each constructor call.

Usage: extract_ctors.py SG.jsonl FILEDIR OUT.jsonl

Skips engine, test-suite and docs repos (they implement or document the
events). Downloads each file once from raw.githubusercontent.com into FILEDIR
(via curl), then records every `new (Submit|Command|Toggle)Event(` call with
its argument text (balanced parentheses) and whether it passes a value.
"""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

SKIP = re.compile(r'github\.com/(mozilla-firefox/firefox|BrowserWorks/Waterfox|chromium/chromium|'
                  r'web-platform-tests/wpt|LadybirdBrowser/ladybird|mdn/|sebastienros/jint|'
                  r'AngleSharp/AngleSharp|apple-open-source/macos|brave/brave-core|reisxd/TizenTubeCobalt|'
                  r'WebKit/WebKit|servo/servo|jsdom/jsdom|capricorn86/happy-dom)')
CTOR = re.compile(r'new\s+(SubmitEvent|CommandEvent|ToggleEvent)\s*\(')
EXT = re.compile(r'\.(m?[jt]sx?|cjs|vue|svelte|html?|astro|php|erb|twig)$', re.I)


def args_text(text, start):
    depth, i = 0, start
    while i < len(text) and i < start + 3000:
        c = text[i]
        if c == '(':
            depth += 1
        elif c == ')':
            depth -= 1
            if depth == 0:
                return text[start + 1:i]
        i += 1
    return text[start + 1:start + 600]


def main():
    sg, filedir, out = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
    filedir.mkdir(parents=True, exist_ok=True)
    files = {}
    for line in open(sg):
        r = json.loads(line)
        if SKIP.search(r['repo']) or not EXT.search(r['path']):
            continue
        files[(r['repo'], r['path'])] = True
    with open(out, 'w') as f:
        for repo, path in files:
            owner_repo = repo.removeprefix('github.com/')
            local = filedir / (hashlib.sha1(f'{repo}/{path}'.encode()).hexdigest()[:16] + '.txt')
            if not local.exists():
                url = f'https://raw.githubusercontent.com/{owner_repo}/HEAD/{path}'
                res = subprocess.run(['curl', '-sfL', '--retry', '3', url], capture_output=True, timeout=120)
                if res.returncode != 0:
                    print('fetch failed', repo, path, file=sys.stderr)
                    continue
                local.write_bytes(res.stdout)
            text = local.read_text('utf-8', 'replace')
            for m in CTOR.finditer(text):
                a = args_text(text, m.end() - 1)
                line_no = text.count('\n', 0, m.start()) + 1
                f.write(json.dumps({'repo': repo, 'path': path, 'line': line_no, 'event': m.group(1),
                                    'local': local.name,
                                    'has_value': bool(re.search(r'\b(submitter|source)\b', a)),
                                    'args': a[:800]}) + '\n')
    print('files', len(files), file=sys.stderr)


if __name__ == '__main__':
    main()
