"""Batch mode: many products in one go.

    python batch.py fetch <list file> <jobs_dir>     # one URL per line (.txt), or a .csv with a column named url
                                                     # (an Excel sheet must be saved as CSV first: .xlsx is not read)
    python batch.py build <jobs_dir> [--no-render]   # make.py for every job folder that has a spec.json
    python batch.py status <jobs_dir>                # table: fetched / spec written / built / all checks OK / verdict

'fetch' only downloads the pages (job folder = <jobs_dir>/<site>_<product no>, the same rule as fetch_page.py --jobs). Writing each spec.json is the analysis
step and is done per product (docs/ANALYSIS_CHECKLIST.md); 'build' and 'status' then run unattended.
"""
import csv
import json
import os
import re
import subprocess
import sys

PKG = os.path.dirname(os.path.abspath(__file__))


def read_list(path):
    rows = []
    if path.lower().endswith(('.xlsx', '.xls')):
        sys.exit('batch.py reads .txt (one URL per line) or .csv (column "url"). Save the Excel sheet as CSV first.')
    if path.lower().endswith('.csv'):
        with open(path, encoding='utf-8-sig') as f:
            for r in csv.DictReader(f):
                if (r.get('url') or '').strip():
                    rows.append(r)
    else:
        rows = [{'url': ln.strip()} for ln in open(path, encoding='utf-8') if ln.strip() and not ln.startswith('#')]
    return rows


def slug(row):
    """Job folder name: the one rule shared with fetch_page.py --jobs (<site>_<product number>)."""
    sys.path.insert(0, PKG)
    from fetch_page import job_slug
    return job_slug(row['url'])


def main():
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == 'fetch':
        for row in read_list(args[0]):
            job = os.path.join(args[1], slug(row))
            if os.path.exists(os.path.join(job, 'page', 'page.json')):
                print('SKIP (already fetched)', job)
                continue
            r = subprocess.run([sys.executable, os.path.join(PKG, 'fetch_page.py'), row['url'], job], capture_output=True, text=True)
            print((r.stdout or r.stderr).strip().splitlines()[-1] if (r.stdout or r.stderr).strip() else 'no output', '->', job)
    elif cmd == 'build':
        for name in sorted(os.listdir(args[0])):
            job = os.path.join(args[0], name)
            if os.path.exists(os.path.join(job, 'spec.json')):
                r = subprocess.run([sys.executable, os.path.join(PKG, 'make.py'), job, *args[1:]], capture_output=True, text=True)
                lines = [ln for ln in r.stdout.splitlines() if ln.startswith(('OK', 'FAIL', 'ALL OK', 'SOME'))]
                print(name, '->', (lines or [(r.stderr.strip().splitlines() or ['no output'])[-1]])[-1][:200])
    elif cmd == 'status':
        print(f"{'job':28} {'page':5} {'spec':5} {'files':6} {'checks':7} verdict")
        for name in sorted(os.listdir(args[0])):
            job = os.path.join(args[0], name)
            if not os.path.isdir(job):
                continue
            qcp = os.path.join(job, 'out', 'QC.json')
            qc = json.load(open(qcp, encoding='utf-8')) if os.path.exists(qcp) else None
            spec = json.load(open(os.path.join(job, 'spec.json'), encoding='utf-8')) if os.path.exists(os.path.join(job, 'spec.json')) else None
            print(f"{name:28} {'yes' if os.path.exists(os.path.join(job, 'page', 'page.json')) else '-':5} {'yes' if spec else '-':5} "
                  f"{len(qc['variants']) if qc else '-':<6} {('OK' if qc['all_ok'] else 'FAIL') if qc else '-':7} {(spec or {}).get('review', {}).get('verdict', '')}")
    else:
        print(__doc__)


if __name__ == '__main__':
    main()
