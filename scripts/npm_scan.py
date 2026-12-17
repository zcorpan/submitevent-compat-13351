#!/usr/bin/env python3
"""Download npm packages' latest tarballs and grep them for script-created
SubmitEvent, CommandEvent and ToggleEvent objects.

Usage: npm_scan.py PKGDIR OUT.jsonl PACKAGE [PACKAGE ...]

Tarballs are extracted (data only, no scripts run) under PKGDIR/<name>.
Each output line is one constructor call with the surrounding source.
"""
import io
import subprocess
import json
import re
import shutil
import sys
import tarfile
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

CTOR = re.compile(r'new\s+(SubmitEvent|CommandEvent|ToggleEvent)\s*\(')
EXT = ('.js', '.mjs', '.cjs', '.ts', '.tsx', '.jsx')


def fetch(name, pkgdir):
    meta_url = 'https://registry.npmjs.org/' + urllib.parse.quote(name, safe='@') + '/latest'
    meta = json.loads(subprocess.run(['curl', '-sfL', '--retry', '4', '--retry-all-errors', meta_url],
                                     check=True, capture_output=True, timeout=120).stdout)
    version = meta['version']
    tar_url = meta['dist']['tarball']
    data = subprocess.run(['curl', '-sfL', '--retry', '4', '--retry-all-errors', tar_url],
                          check=True, capture_output=True, timeout=600).stdout
    dest = pkgdir / name.replace('/', '__')
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(data)) as t:
        members = [m for m in t.getmembers() if not Path(m.name).name.startswith('.env') and '.github' not in Path(m.name).parts]
        t.extractall(dest, members=members, filter='data')
    return version, dest


def scan(name, pkgdir):
    try:
        version, dest = fetch(name, pkgdir)
    except Exception as e:  # noqa: BLE001
        return [{'package': name, 'error': str(e)[:200]}]
    hits = []
    for p in dest.rglob('*'):
        if not p.is_file() or not p.name.endswith(EXT) or p.name.endswith('.d.ts'):
            continue
        try:
            text = p.read_text('utf-8', 'replace')
        except OSError:
            continue
        for m in CTOR.finditer(text):
            ctx = text[max(0, m.start() - 300): m.end() + 500]
            hits.append({'package': name, 'version': version,
                         'file': str(p.relative_to(dest)), 'offset': m.start(),
                         'event': m.group(1),
                         'has_value': bool(re.search(r'\b(submitter|source)\b', text[m.end(): m.end() + 400])),
                         'context': ctx})
    if not hits:
        hits.append({'package': name, 'version': version, 'none': True})
        shutil.rmtree(dest, ignore_errors=True)  # keep only packages with hits
    return hits


def main():
    pkgdir, out, names = Path(sys.argv[1]), sys.argv[2], sys.argv[3:]
    with ThreadPoolExecutor(6) as ex, open(out, 'a') as f:
        for hits in ex.map(lambda n: scan(n, pkgdir), names):
            for h in hits:
                f.write(json.dumps(h) + '\n')
                if 'error' in h:
                    print('ERR', h['package'], h['error'], file=sys.stderr)
                elif not h.get('none'):
                    print(h['package'], h['version'], h['event'], h['file'], 'value' if h['has_value'] else '-', file=sys.stderr)


if __name__ == '__main__':
    main()
