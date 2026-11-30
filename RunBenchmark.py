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
    python3 RunBenchmark.py <img_dir> [<img_dir> ...] [--markdown out.md] [--no-verify]

Environment:
    BIN_DIR     directory with codec binaries (default: this repo's codec/bin, then PATH)
    BENCH_CPUSET  CPU list to pin every codec process to (e.g. "5"); empty = no pinning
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


# ----------------------------------------------------------------------------- helpers
def find_bin(name):
    """Resolve a codec binary: BIN_DIR first, then PATH. Returns None if absent."""
    cand = os.path.join(BIN_DIR, name)
    if os.path.isfile(cand) and os.access(cand, os.X_OK):
        return cand
    return shutil.which(name)


def run(cmd):
    """Run one shell command single-threaded (optionally pinned). Returns (rc, output)."""
    full = ('taskset -c %s ' % CPUSET if CPUSET else '') + cmd
    r = subprocess.run(full, shell=True, capture_output=True)
    return r.returncode, (r.stderr.decode('utf-8', 'replace') + r.stdout.decode('utf-8', 'replace'))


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
    im = Image.open(src)
    im.convert('RGB' if channels == 3 else 'L').save(dst)


def png_baseline_enc(optipng):
    def enc(src, dst):
        tmp = dst + '.raw.png'
        pil_to_png(src, tmp)
        rc, out = run('%s -o2 -quiet -force -out %s %s' % (optipng, dst, tmp))
        os.remove(tmp)
        if rc != 0:
            raise RuntimeError(out)
    return enc


def measure_startup():
    """Median wall time of spawning a trivial process - the floor of every CLI measurement."""
    t = []
    for _ in range(25):
        t0 = time.time()
        run('/bin/true')
        t.append(time.time() - t0)
    t.sort()
    return t[len(t) // 2] * 1000.0


# ----------------------------------------------------------------------------- codec table
# mask: 0b11 = Gray8 + RGB8, 0b10 = RGB8 only, 0b01 = Gray8 only
def build_codecs():
    C = []

    def add(name, mask, suffix, requires, enc, dec, note=''):
        bins = [find_bin(b) for b in requires] if requires else []
        if requires and not all(bins):
            missing = [b for b, r in zip(requires, bins) if not r]
            return None, '%s: binary not found (%s)' % (name, ', '.join(missing))
        C.append(dict(name=name, mask=mask, suffix=suffix, enc=enc, dec=dec, note=note))
        return True, None

    skipped = []

    # --- pyr53 (this lab's codec) ---
    pyr53 = find_bin('pyr53')
    if not pyr53:
        skipped.append('pyr53: binary not found')
    else:
        def mk_pyr53(flags):
            def enc(src, dst):
                rc, out = run('%s enc %s %s %s' % (pyr53, flags, src, dst))
                if rc != 0: raise RuntimeError(out)
            def dec(src, dst):
                rc, out = run('%s dec %s %s' % (pyr53, src, dst))
                if rc != 0: raise RuntimeError(out)
            return enc, dec
        for label, flags in [('pyr53 -t 0', '-t 0'), ('pyr53 -s -t 0', '-s -t 0'),
                             ('pyr53 -t 1024', '-t 1024')]:
            e, d = mk_pyr53(flags)
            C.append(dict(name=label, mask=0b11, suffix='.p53', enc=e, dec=d, note=''))

    # --- PALIC-2 (.pln) ---
    pal = find_bin('palic-2-linux-x86_64-v3')
    if not pal:
        skipped.append('PALIC-2: binary not found')
    else:
        def enc(src, dst):
            rc, out = run('%s c %s %s' % (pal, src, dst))
            if rc != 0: raise RuntimeError(out)
        def dec(src, dst):
            rc, out = run('%s d %s %s' % (pal, src, dst))
            if rc != 0: raise RuntimeError(out)
        C.append(dict(name='PALIC-2 .pln', mask=0b11, suffix='.pln', enc=enc, dec=dec, note=''))

    # --- HALIC 0.7.2 and FAST (closed-source static AVX2 binaries) ---
    for label, en, de, sfx in [
        ('HALIC 0.7.2', 'HALIC_ENCODE_0.7.2_ST_x64_avx2_Linux_Static',
         'HALIC_DECODE_0.7.2_ST_x64_avx2_Linux_Static', '.halic'),
        ('HALIC 0.7.2 FAST', 'HALIC_ENCODE_FAST_0.7.2_ST_x64_avx2_Linux_Static',
         'HALIC_DECODE_FAST_0.7.2_ST_x64_avx2_Linux_Static', '.halicf')]:
        ebin, dbin = find_bin(en), find_bin(de)
        if not (ebin and dbin):
            skipped.append('%s: binary not found' % label)
            continue

        def mk(ebin, dbin):
            def enc(src, dst):
                rc, out = run('%s %s %s' % (ebin, src, dst))
                if rc != 0: raise RuntimeError(out)
            def dec(src, dst):
                rc, out = run('%s %s %s' % (dbin, src, dst))
                if rc != 0: raise RuntimeError(out)
            return enc, dec
        e, d = mk(ebin, dbin)
        C.append(dict(name=label, mask=0b11, suffix=sfx, enc=e, dec=d,
                      note='closed-source binary'))

    # --- OpenJPEG (J2K, reversible 5/3) ---
    oj = find_bin('opj_compress'); ojd = find_bin('opj_decompress')
    if not (oj and ojd):
        skipped.append('OpenJPEG: opj_compress/opj_decompress not found')
    else:
        def enc(src, dst):
            rc, out = run('%s -i %s -o %s -threads 1' % (oj, src, dst))
            if rc != 0: raise RuntimeError(out)
        def dec(src, dst):
            rc, out = run('%s -i %s -o %s -threads 1' % (ojd, src, dst))
            if rc != 0: raise RuntimeError(out)
        C.append(dict(name='OpenJPEG J2K 5/3', mask=0b11, suffix='.j2k', enc=enc, dec=dec, note=''))

    # --- OpenJPH (HTJ2K, reversible) ---
    jph = find_bin('ojph_compress'); jphd = find_bin('ojph_expand')
    if not (jph and jphd):
        skipped.append('OpenJPH: ojph_compress/ojph_expand not found')
    else:
        def enc(src, dst):
            rc, out = run('%s -i %s -o %s -reversible true' % (jph, src, dst))
            if rc != 0: raise RuntimeError(out)
        def dec(src, dst):
            rc, out = run('%s -i %s -o %s' % (jphd, src, dst))
            if rc != 0: raise RuntimeError(out)
        C.append(dict(name='OpenJPH HTJ2K', mask=0b11, suffix='.j2k', enc=enc, dec=dec, note=''))

    # --- WebP lossless ---
    cw, dw = find_bin('cwebp'), find_bin('dwebp')
    if not (cw and dw) or Image is None:
        skipped.append('WebP: cwebp/dwebp or Pillow not found')
    else:
        def enc(src, dst):
            rc, out = run('%s -lossless -q 100 %s -o %s' % (cw, src, dst))
            if rc != 0: raise RuntimeError(out)
        def dec(src, dst):
            png = dst + '.webp.png'
            rc, out = run('%s %s -o %s' % (dw, src, png))
            if rc != 0: raise RuntimeError(out)
            pil_from_png(png, dst, DEC_CUR['ch'])
            os.remove(png)
        C.append(dict(name='WebP lossless', mask=0b11, suffix='.webp', enc=enc, dec=dec, note=''))

    # --- JPEG XL ---
    cj, dj = find_bin('cjxl'), find_bin('djxl')
    if not (cj and dj):
        skipped.append('JPEG XL: cjxl/djxl not found')
    else:
        def mk_cjxl(effort):
            def enc(src, dst):
                rc, out = run('%s %s %s -d 0 -e %d --num_threads=0 --quiet' % (cj, src, dst, effort))
                if rc != 0: raise RuntimeError(out)
            def dec(src, dst):
                rc, out = run('%s %s %s --num_threads=0 --quiet' % (dj, src, dst))
                if rc != 0: raise RuntimeError(out)
            return enc, dec
        for effort in (1, 7):
            e, d = mk_cjxl(effort)
            C.append(dict(name='JPEG XL -e%d' % effort, mask=0b11, suffix='.jxl', enc=e, dec=d, note=''))

    # --- PNG baseline: Pillow encode + optipng -o2 ---
    opt = find_bin('optipng')
    if not opt or Image is None:
        skipped.append('PNG baseline: optipng or Pillow not found')
    else:
        def dec(src, dst):
            pil_from_png(src, dst, DEC_CUR['ch'])
        C.append(dict(name='PNG optipng -o2', mask=0b11, suffix='.png',
                      enc=png_baseline_enc(opt), dec=dec, note='universal PNG baseline'))

    return C, skipped


DEC_CUR = {'ch': 3}        # channels of the image currently being decoded (for PNG/WebP)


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

    support = 0b11
    for c in codecs:
        support &= c['mask']
    usable = [c for c in codecs if c['mask'] & support]
    total_px = sum(f[3] * f[4] for f in files)
    total_by = sum(f[5] for f in files)

    rows = []
    for c in usable:
        dst_dir = tempfile.mkdtemp(prefix='bench_')
        enc_bytes, enc_time, dec_time = 0, 0.0, 0.0
        ok = 0
        fails = []
        err = None

        t0 = time.time()
        preds = []
        for (full, fname, ch, w, h, nbytes) in files:
            DEC_CUR['ch'] = ch
            out = os.path.join(dst_dir, os.path.splitext(fname)[0] + c['suffix'])
            preds.append((full, fname, ch, w, h, out))
            try:
                c['enc'](full, out)
                enc_bytes += os.path.getsize(out)
            except Exception as e:
                err = 'encode failed on %s: %s' % (fname, str(e)[:120])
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
                    os.remove(dec_f)
                except Exception as e:
                    fails.append(fname + ' (' + str(e).splitlines()[0][:80] + ')')
            dec_time = time.time() - t1

        shutil.rmtree(dst_dir, ignore_errors=True)

        rows.append(dict(name=c['name'], note=c['note'], err=err, ok=ok, total=len(files),
                         nbytes=enc_bytes, enc_time=enc_time, dec_time=dec_time,
                         fails=fails, pixels=total_px, raw_bytes=total_by))

    return dict(files=len(files), total_px=total_px, total_by=total_by, rows=rows)


def fmt_table(res, label):
    png = next((r for r in res['rows'] if r['name'].startswith('PNG') and r['err'] is None), None)
    lines = []
    lines.append('### %s' % label)
    lines.append('')
    lines.append('`%d files`, `%.1f Mpx`, `%.1f MB` of pixels, single thread.'
                 % (res['files'], res['total_px'] / 1e6, res['total_by'] / 1e6))
    lines.append('')
    lines.append('| Codec | Bytes | bpp | vs PNG | enc s | enc MP/s | dec s | dec MP/s | ok/total |')
    lines.append('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    for r in res['rows']:
        if r['err']:
            lines.append('| %s | — | — | — | — | — | — | — | 0/%d |' % (r['name'], r['total']))
            continue
        bpp = 8.0 * r['nbytes'] / r['pixels']
        vs = ('%+.1f%%' % (100.0 * (r['nbytes'] / png['nbytes'] - 1))) if png else '—'
        enc_mp = r['pixels'] / r['enc_time'] / 1e6 if r['enc_time'] > 0 else 0
        dec_mp = r['pixels'] / r['dec_time'] / 1e6 if r['dec_time'] > 0 else 0
        okc = '%d/%d%s' % (r['ok'], r['total'], '¹' if r['ok'] < r['total'] else '')
        lines.append('| %s | %d | %.4f | %s | %.2f | %.1f | %.2f | %.1f | %s |'
                     % (r['name'], r['nbytes'], bpp, vs, r['enc_time'], enc_mp,
                        r['dec_time'], dec_mp, okc))
    lines.append('')
    bad = [r for r in res['rows'] if r['fails']]
    if bad:
        lines.append('¹ decode/verify failures:')
        for r in bad:
            lines.append('  * **%s** — %d/%d failed: %s'
                         % (r['name'], r['total'] - r['ok'], r['total'], ', '.join(r['fails'][:6])
                            + (' …' if len(r['fails']) > 6 else '')))
        lines.append('')
    return '\n'.join(lines)


def main():
    argv = [a for a in sys.argv[1:]]
    md_path = None
    verify = True
    if '--no-verify' in argv:
        argv.remove('--no-verify')
        verify = False
    if '--markdown' in argv:
        i = argv.index('--markdown')
        md_path = argv[i + 1]
        del argv[i:i + 2]
    if not argv:
        print(__doc__)
        return 1

    codecs, skipped = build_codecs()
    if not codecs:
        print('*** no codec binaries found (set BIN_DIR)')
        return 1

    print('codecs: %d active, single-thread%s' % (len(codecs), (', pinned to CPU %s' % CPUSET) if CPUSET else ''))
    for s in skipped:
        print('  skipped: %s' % s)
    startup_ms = measure_startup()
    print('process startup overhead: %.1f ms per CLI invocation (every image is one process)' % startup_ms)

    out_md = []
    out_md.append('# Lossless image compression benchmark — measured results\n')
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
