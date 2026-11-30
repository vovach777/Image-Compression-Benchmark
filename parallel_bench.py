#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Run every codec in its own process, one core each, and merge the tables.

Why: each codec is single-threaded, so pinning codec i to physical core i keeps
them from stealing CPU from each other and turns the wall time from "sum of all
codecs" into "slowest codec" (measured: 7.5 min -> 4.1 min on 59 CLIC images).

Accuracy cost (measured on the same 59 images, sequential vs 12 parallel):
  * compressed bytes: bit-identical (the codecs are deterministic)
  * enc time: +3..7% on memory-heavy codecs (OpenJPEG, WebP, JPEG XL -e7, PNG),
    +30..60% on codecs whose whole run is under a second (pyr53, PALIC-2, HALIC,
    JPEG XL -e1) - those numbers are dominated by scheduling noise, not by work.
So: use this mode for quick/large sweeps; publish numbers from a sequential run.

Usage:
    python3 parallel_bench.py <img_dir> [<img_dir> ...] [--cpus 0-11] [--out DIR]
"""
import os
import sys
import subprocess
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import RunBenchmark as RB


def parse_table(path):
    """Parse the Markdown table produced by RunBenchmark.py into rows."""
    rows, header = [], None
    for ln in open(path):
        if not ln.startswith('|'):
            continue
        cells = [c.strip() for c in ln.strip().strip('|').split('|')]
        if header is None:
            header = cells
            continue
        if set(cells[0]) <= set('-: '):
            continue
        rows.append(cells)
    return header, rows


def main():
    argv = sys.argv[1:]
    cpus, out_dir = None, None
    if '--cpus' in argv:
        i = argv.index('--cpus'); cpus = argv[i + 1]; del argv[i:i + 2]
    if '--out' in argv:
        i = argv.index('--out'); out_dir = argv[i + 1]; del argv[i:i + 2]
    if not argv:
        print(__doc__); return 1

    codecs, skipped = RB.build_codecs()
    if not codecs:
        print('*** no codec binaries found (set BIN_DIR)'); return 1
    for s in skipped:
        print('skipped: %s' % s)
    if cpus:
        parts = cpus.split('-')
        cpu_list = (list(range(int(parts[0]), int(parts[1]) + 1)) if len(parts) == 2
                    else [int(c) for c in cpus.split(',')])
    else:
        cpu_list = list(range(len(codecs)))
    if len(cpu_list) < len(codecs):
        cpu_list = (cpu_list * len(codecs))[:len(codecs)]

    tmp = out_dir or tempfile.mkdtemp(prefix='parbench_')
    os.makedirs(tmp, exist_ok=True)
    procs = []
    for cpu, c in zip(cpu_list, codecs):
        env = dict(os.environ, BENCH_CPUSET=str(cpu))
        env.setdefault('BIN_DIR', RB.BIN_DIR)
        md = os.path.join(tmp, 'codec_%02d.md' % cpu)
        log = os.path.join(tmp, 'codec_%02d.log' % cpu)
        print('cpu %2d <- %s' % (cpu, c['name']))
        procs.append((c['name'], cpu, md, subprocess.Popen(
            [sys.executable, os.path.join(HERE, 'RunBenchmark.py')] + argv +
            ['--only', '^%s$' % c['name'].replace('.', r'\.'), '--markdown', md],
            env=env, stdout=open(log, 'w'), stderr=subprocess.STDOUT)))
    for name, cpu, md, p in procs:
        p.wait()
        print('  done cpu %2d %-20s rc=%d' % (cpu, name, p.returncode))
    merge(tmp, argv[0])
    print('PARALLEL-DONE, partial tables in %s' % tmp)
    return 0


def merge(tmp, label):
    """Merge the single-codec partial tables into one table."""
    import re
    res, meta = [], None
    for fn in sorted(os.listdir(tmp)):
        if not fn.endswith('.md'):
            continue
        txt = open(os.path.join(tmp, fn)).read()
        m = re.search(r'`(\d+) files`, `([\d.]+) Mpx`, `([\d.]+) MB`', txt)
        if m:
            meta = (int(m.group(1)), float(m.group(2)) * 1e6, float(m.group(3)) * 1e6)
        header, rows = parse_table(os.path.join(tmp, fn))
        res.extend(rows)
    if not res:
        print('nothing to merge')
        return
    png = next((r for r in res if r[0].startswith('PNG')), None)
    print('\n### %s (parallel run, one core per codec)\n' % label)
    print('`%d files`, `%.1f Mpx`, `%.1f MB` of pixels. Bytes are bit-identical to a '
          'sequential run; times are 3-7%% higher on memory-heavy codecs and 30-60%% higher '
          'on sub-second ones.' % (meta[0], meta[1] / 1e6, meta[2] / 1e6))
    print()
    print('| Codec | Bytes | bpp | vs PNG | enc s | enc MP/s | dec s | dec MP/s | ok/total |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    for r in sorted(res, key=lambda r: int(r[1]) if r[1].isdigit() else 1 << 62):
        if png and r[1].isdigit() and png[1].isdigit():
            try:
                r = list(r)
                r[3] = '%+.1f%%' % (100.0 * (int(r[1]) / int(png[1]) - 1))
            except (ValueError, ZeroDivisionError):
                pass
        print('| ' + ' | '.join(r) + ' |')


if __name__ == '__main__':
    sys.exit(main())
