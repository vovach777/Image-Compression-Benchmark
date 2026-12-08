#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Lossless image compression benchmark, Linux / single-threaded.

Fork of WangXuan95/Image-Compression-Benchmark adapted for Linux:
  * no Windows .exe assumptions - every codec binary is resolved from BIN_DIR or PATH
  * missing optional binaries are skipped with a warning instead of crashing the run
  * strict single-threaded execution (per-codec thread flags + optional CPU pinning)
  * pixel-exact lossless verification (PNM parse, pixels_in == pixels_out), ok/total
  * graceful handling of decode failures (records them, never aborts the run)
  * Markdown output with Bytes, bpp, vs PNG baseline, enc/dec MP/s, ok/total

Usage:
    python3 RunBenchmark.py <img_dir> [<img_dir> ...]
                            [--markdown out.md] [--no-verify] [--only REGEX]

Environment:
    BIN_DIR       directory with codec binaries (default: this repo's codec/bin, then PATH)
    BENCH_CPUSET  CPU list to pin every codec process to (e.g. "5"); empty = no pinning

Every codec is executed as an argv list (no shell), so file names with spaces,
parentheses or quotes are handled correctly.
"""
import sys
import os
import time
import shutil
import subprocess
import tempfile

try:
    from PIL import Image
except ImportError:                                  # PNG baseline becomes unavailable
    Image = None

REPO = os.path.dirname(os.path.abspath(__file__))
BIN_DIR = os.environ.get('BIN_DIR') or os.path.join(REPO, 'codec', 'bin')
CPUSET = os.environ.get('BENCH_CPUSET', '').strip()

DEC_CUR = {'ch': 3}        # channels of the image currently being decoded (PNG/WebP paths)


# ----------------------------------------------------------------------------- helpers
def find_bin(name):
    """Resolve a codec binary: BIN_DIR first, then PATH. Returns None if absent."""
    cand = os.path.join(BIN_DIR, name)
    if os.path.isfile(cand) and os.access(cand, os.X_OK):
        return cand
    return shutil.which(name)


def run(argv):
    """Run one command as an argv list, single-threaded (optionally pinned)."""
    full = (['taskset', '-c', CPUSET] if CPUSET else []) + [str(a) for a in argv]
    r = subprocess.run(full, capture_output=True)
    return r.returncode, (r.stderr.decode('utf-8', 'replace') + r.stdout.decode('utf-8', 'replace'))


def must(argv):
    rc, out = run(argv)
    if rc != 0:
        raise RuntimeError('exit %d: %s' % (rc, ' '.join(str(a) for a in argv)) + ' | ' + out.strip()[-200:])


def parse_pnm(path):
    """Parse binary PNM (P5/P6). Skips comments and arbitrary whitespace.
    Returns (channels, width, height, pixel_bytes) or raises ValueError."""
    with open(path, 'rb') as f:
        blob = f.read()
    pos = 0

    def token():
        nonlocal pos
        while True:
            while pos < len(blob) and blob[pos:pos + 1].isspace():
                pos += 1
            if pos < len(blob) and blob[pos:pos + 1] == b'#':
                while pos < len(blob) and blob[pos:pos + 1] not in (b'\n', b'\r'):
                    pos += 1
                continue
            break
        start = pos
        while pos < len(blob) and not blob[pos:pos + 1].isspace():
            pos += 1
        return blob[start:pos]

    magic = token()
    if magic not in (b'P5', b'P6'):
        raise ValueError('%s: not a binary PNM (magic=%r)' % (path, magic))
    width, height, maxval = int(token()), int(token()), int(token())
    pos += 1                                   # exactly one whitespace before pixel data
    ch = 3 if magic == b'P6' else 1
    data = blob[pos:]
    if maxval != 255:
        raise ValueError('%s: only 8-bit PNM supported (maxval=%d)' % (path, maxval))
    if len(data) != ch * width * height:
        raise ValueError('%s: pixel data %d bytes, expected %d' % (path, len(data), ch * width * height))
    return ch, width, height, data


def pil_to_png(src, dst):
    Image.open(src).save(dst, 'PNG')


def pil_from_png(src, dst, channels):
    Image.open(src).convert('RGB' if channels == 3 else 'L').save(dst)


def measure_startup():
    """Median wall time of spawning a trivial process - the floor of every CLI measurement."""
    t = []
    for _ in range(25):
        t0 = time.time()
        run(['/bin/true'])
        t.append(time.time() - t0)
    t.sort()
    return t[len(t) // 2] * 1000.0


# ----------------------------------------------------------------------------- codec table
# mask: 0b11 = Gray8 + RGB8, 0b10 = RGB8 only, 0b01 = Gray8 only
def build_codecs():
    C, skipped = [], []

    def need(*names):
        got = [find_bin(n) for n in names]
        if not all(got):
            return None, [n for n, g in zip(names, got) if not g]
        return got, None

    # --- pyr53 (this lab's codec) ---
    [pyr53], miss = need('pyr53')
    if miss:
        skipped.append('pyr53: binary not found')
    else:
        for label, flags in [('pyr53 -t 0', ['-t', '0']),
                             ('pyr53 -s -t 0', ['-s', '-t', '0']),
                             ('pyr53 -t 1024', ['-t', '1024'])]:
            C.append(dict(name=label, mask=0b11, suffix='.p53', note='',
                          enc=lambda s, d, f=flags: must([pyr53, 'enc'] + f + [s, d]),
                          dec=lambda s, d: must([pyr53, 'dec', s, d])))

    # --- PALIC-2 (.pln): verified to handle both RGB8 and Gray8 ---
    [palic], miss = need('palic-2-linux-x86_64-v3')
    if miss:
        skipped.append('PALIC-2: binary not found')
    else:
        C.append(dict(name='PALIC-2 .pln', mask=0b11, suffix='.pln', note='',
                      enc=lambda s, d: must([palic, 'c', s, d]),
                      dec=lambda s, d: must([palic, 'd', s, d])))

    # --- PALIC (adaptive per-tile histograms, no trained tables; RGB8 only) ---
    [pali], miss = need('palic')
    if miss:
        skipped.append('PALIC: binary not found')
    else:
        C.append(dict(name='PALIC 1.0', mask=0b10, suffix='.lrn',
                      note='MIT, adaptive, no trained tables',
                      enc=lambda s, d: must([pali, 'c', s, d, '-t', '1']),
                      dec=lambda s, d: must([pali, 'd', s, d, '-t', '1'])))

    # --- fNBLI: upstream g++ vs our fork built with g++ and with clang ---
    for label, bname, note in [
        ('fNBLI 0.4 upstream (g++)', 'fNBLI-upstream-gcc', 'g++ -O3 -mavx2, static'),
        ('fNBLI 0.4 fork (g++)', 'fNBLI-fork-gcc', 'our fork, g++ -mavx2, static'),
        ('fNBLI 0.4 fork (clang)', 'fNBLI-fork-clang', 'our fork, clang -march=x86-64-v3, static')]:
        [fb], miss = need(bname)
        if miss:
            skipped.append('%s: binary not found (%s)' % (label, bname))
            continue
        C.append(dict(name=label, mask=0b11, suffix='.fnbli', note=note,
                      enc=lambda s, d, e=fb: must([e, s, '-o', d]),
                      dec=lambda s, d, e=fb: must([e, s, '-o', d])))

    # --- HALIC 0.7.2 and FAST (closed-source static AVX2 binaries) ---
    for label, en, de, sfx in [
        ('HALIC 0.7.2', 'HALIC_ENCODE_0.7.2_ST_x64_avx2_Linux_Static',
         'HALIC_DECODE_0.7.2_ST_x64_avx2_Linux_Static', '.halic'),
        ('HALIC 0.7.2 FAST', 'HALIC_ENCODE_FAST_0.7.2_ST_x64_avx2_Linux_Static',
         'HALIC_DECODE_FAST_0.7.2_ST_x64_avx2_Linux_Static', '.halicf')]:
        got, miss = need(en, de)          # need() returns (None, missing) when a binary is absent
        if miss:
            skipped.append('%s: binary not found (%s)' % (label, ', '.join(miss)))
            continue
        ebin, dbin = got
        C.append(dict(name=label, mask=0b11, suffix=sfx, note='closed-source binary',
                      enc=lambda s, d, e=ebin: must([e, s, d]),
                      dec=lambda s, d, e=dbin: must([e, s, d])))

    # --- OpenJPEG (J2K, reversible 5/3) ---
    (oj, ojd), miss = need('opj_compress', 'opj_decompress')
    if miss:
        skipped.append('OpenJPEG: %s not found' % ', '.join(miss))
    else:
        C.append(dict(name='OpenJPEG J2K 5/3', mask=0b11, suffix='.j2k', note='',
                      enc=lambda s, d: must([oj, '-i', s, '-o', d, '-threads', '1']),
                      dec=lambda s, d: must([ojd, '-i', s, '-o', d, '-threads', '1'])))

    # --- OpenJPH (HTJ2K, reversible) ---
    (jph, jphd), miss = need('ojph_compress', 'ojph_expand')
    if miss:
        skipped.append('OpenJPH: %s not found' % ', '.join(miss))
    else:
        C.append(dict(name='OpenJPH HTJ2K', mask=0b11, suffix='.j2k', note='',
                      enc=lambda s, d: must([jph, '-i', s, '-o', d, '-reversible', 'true']),
                      dec=lambda s, d: must([jphd, '-i', s, '-o', d])))

    # --- WebP lossless (decode goes through PNG because dwebp -pgm emits raw YUV) ---
    (cw, dw), miss = need('cwebp', 'dwebp')
    if miss or Image is None:
        skipped.append('WebP: %s not found%s' % (', '.join(miss) if miss else 'binaries',
                                                 '' if Image else ' or Pillow missing'))
    else:
        def webp_dec(s, d):
            png = d + '.webp.png'
            must([dw, s, '-o', png])
            pil_from_png(png, d, DEC_CUR['ch'])
            os.remove(png)
        C.append(dict(name='WebP lossless', mask=0b11, suffix='.webp', note='',
                      enc=lambda s, d: must([cw, '-lossless', '-q', '100', s, '-o', d]),
                      dec=webp_dec))

    # --- JPEG XL ---
    (cj, dj), miss = need('cjxl', 'djxl')
    if miss:
        skipped.append('JPEG XL: %s not found' % ', '.join(miss))
    else:
        for effort in (1, 7):
            C.append(dict(name='JPEG XL -e%d' % effort, mask=0b11, suffix='.jxl', note='',
                          enc=lambda s, d, e=effort: must([cj, s, d, '-d', '0', '-e', str(e),
                                                           '--num_threads=0', '--quiet']),
                          dec=lambda s, d: must([dj, s, d, '--num_threads=0', '--quiet'])))

    # --- PNG baseline: Pillow encode + optipng -o2 ---
    [opt], miss = need('optipng')
    if miss or Image is None:
        skipped.append('PNG baseline: optipng or Pillow not found')
    else:
        def png_enc(s, d):
            tmp = d + '.raw.png'
            pil_to_png(s, tmp)
            must([opt, '-o2', '-quiet', '-force', '-out', d, tmp])
            os.remove(tmp)
        C.append(dict(name='PNG optipng -o2', mask=0b11, suffix='.png', note='universal PNG baseline',
                      enc=png_enc,
                      dec=lambda s, d: pil_from_png(s, d, DEC_CUR['ch'])))

    return C, skipped


# ----------------------------------------------------------------------------- benchmark core
def bench_dataset(src_path, codecs, verify=True):
    files = []
    for fname in sorted(os.listdir(src_path)):
        if os.path.splitext(fname)[1].lower() not in ('.pgm', '.ppm', '.pnm'):
            continue
        full = os.path.join(src_path, fname)
        try:
            ch, w, h, data = parse_pnm(full)
        except ValueError as e:
            print('  skip %s (%s)' % (fname, e))
            continue
        files.append((full, fname, ch, w, h, len(data)))
    if not files:
        return None

    # Dataset channel mask: a codec only runs if it supports every channel present.
    ds_mask = 0b11
    for f in files:
        ds_mask &= (0b01 if f[2] == 1 else 0b10)
    usable = [c for c in codecs if (c['mask'] & ds_mask) == ds_mask]
    total_px = sum(f[3] * f[4] for f in files)
    total_by = sum(f[5] for f in files)

    rows = []
    for c in usable:
        dst_dir = tempfile.mkdtemp(prefix='bench_')
        enc_bytes, dec_time = 0, 0.0
        ok, fails, err = 0, [], None

        t0 = time.time()
        preds = []
        for (full, fname, ch, w, h, nbytes) in files:
            DEC_CUR['ch'] = ch
            out = os.path.join(dst_dir, 'enc_' + os.path.splitext(fname)[0] + c['suffix'])
            preds.append((full, fname, ch, w, h, out))
            try:
                c['enc'](full, out)
                enc_bytes += os.path.getsize(out)
            except Exception as e:
                err = 'encode failed on %s: %s' % (fname, str(e)[:160])
                break
        enc_time = time.time() - t0

        if err is None:
            t1 = time.time()
            for (full, fname, ch, w, h, enc_f) in preds:
                ext = '.ppm' if ch == 3 else '.pgm'
                dec_f = os.path.join(dst_dir, 'dec_' + os.path.splitext(fname)[0] + ext)
                try:
                    c['dec'](enc_f, dec_f)
                    if verify:
                        ch2, w2, h2, d2 = parse_pnm(dec_f)
                        _, _, _, d1 = parse_pnm(full)
                        if ch2 == ch and w2 == w and h2 == h and d2 == d1:
                            ok += 1
                        else:
                            fails.append(fname + ' (pixel mismatch)')
                    else:
                        ok += 1
                except Exception as e:
                    fails.append(fname + ' (' + str(e).splitlines()[0][:80] + ')')
                finally:
                    if os.path.exists(dec_f):
                        os.remove(dec_f)
            dec_time = time.time() - t1

        shutil.rmtree(dst_dir, ignore_errors=True)
        rows.append(dict(name=c['name'], note=c['note'], err=err, ok=ok, total=len(files),
                         nbytes=enc_bytes, enc_time=enc_time, dec_time=dec_time,
                         fails=fails, pixels=total_px, raw_bytes=total_by))
    return dict(files=len(files), total_px=total_px, total_by=total_by, rows=rows)


def fmt_table(res, label):
    png = next((r for r in res['rows'] if r['name'].startswith('PNG') and r['err'] is None), None)
    j2k = next((r for r in res['rows'] if r['name'].startswith('OpenJPEG') and r['err'] is None), None)
    L = ['### %s' % label, '',
         '`%d files`, `%.1f Mpx`, `%.1f MB` of pixels, single thread.' %
         (res['files'], res['total_px'] / 1e6, res['total_by'] / 1e6), '',
         '| Codec | Bytes | bpp | vs PNG | vs J2K | enc s | enc MP/s | dec s | dec MP/s | ok/total |',
         '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in res['rows']:
        if r['err']:
            L.append('| %s | — | — | — | — | — | — | — | — | 0/%d |' % (r['name'], r['total']))
            continue
        bpp = 8.0 * r['nbytes'] / r['pixels']
        vs = ('%+.1f%%' % (100.0 * (r['nbytes'] / png['nbytes'] - 1))) if png else '—'
        vsj = ('%+.2f%%' % (100.0 * (r['nbytes'] / j2k['nbytes'] - 1))) if j2k else '—'
        enc_mp = r['pixels'] / r['enc_time'] / 1e6 if r['enc_time'] > 0 else 0
        dec_mp = r['pixels'] / r['dec_time'] / 1e6 if r['dec_time'] > 0 else 0
        okc = '%d/%d%s' % (r['ok'], r['total'], '¹' if r['ok'] < r['total'] else '')
        L.append('| %s | %d | %.4f | %s | %s | %.2f | %.1f | %.2f | %.1f | %s |'
                 % (r['name'], r['nbytes'], bpp, vs, vsj, r['enc_time'], enc_mp,
                    r['dec_time'], dec_mp, okc))
    L.append('')
    errs = [r for r in res['rows'] if r['err']]
    if errs:
        L.append('Errors:')
        for r in errs:
            L.append('  * **%s** — %s' % (r['name'], r['err']))
        L.append('')
    bad = [r for r in res['rows'] if r['fails']]
    if bad:
        L.append('¹ decode/verify failures:')
        for r in bad:
            L.append('  * **%s** — %d/%d failed: %s'
                     % (r['name'], r['total'] - r['ok'], r['total'], ', '.join(r['fails'][:6])
                        + (' …' if len(r['fails']) > 6 else '')))
        L.append('')
    return '\n'.join(L)


def main():
    argv = sys.argv[1:]
    md_path, only, verify = None, None, True
    for flag, setter in (('--no-verify', None), ('--markdown', None), ('--only', None)):
        pass
    if '--no-verify' in argv:
        argv.remove('--no-verify')
        verify = False
    for flag in ('--markdown', '--only'):
        if flag in argv:
            i = argv.index(flag)
            val = argv[i + 1]
            del argv[i:i + 2]
            if flag == '--markdown':
                md_path = val
            else:
                only = val
    if not argv:
        print(__doc__)
        return 1

    codecs, skipped = build_codecs()
    if only:
        import re as _re
        codecs = [c for c in codecs if _re.search(only, c['name'])]
    if not codecs:
        print('*** no codec binaries found (set BIN_DIR)')
        return 1

    print('codecs: %d active, single-thread%s' % (len(codecs), (', pinned to CPU %s' % CPUSET) if CPUSET else ''))
    for s in skipped:
        print('  skipped: %s' % s)
    print('process startup overhead: %.1f ms per CLI invocation (every image is one process)'
          % measure_startup())

    out_md = ['# Lossless image compression benchmark — measured results\n']
    for d in argv:
        label = os.path.basename(os.path.normpath(d))
        print('\n=== %s ===' % d)
        res = bench_dataset(d, codecs, verify)
        if res is None:
            print('  no PNM images')
            continue
        tbl = fmt_table(res, label)
        print(tbl)
        out_md.append(tbl)

    if md_path:
        with open(md_path, 'w') as f:
            f.write('\n'.join(out_md) + '\n')
        print('\nmarkdown written to %s' % md_path)
    return 0


if __name__ == '__main__':
    sys.exit(main())
