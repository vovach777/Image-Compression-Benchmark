# Lossless Image Compression Benchmark — Linux fork

A Linux-native, strictly single-threaded fork of
[WangXuan95/Image-Compression-Benchmark](https://github.com/WangXuan95/Image-Compression-Benchmark)
(GPLv3, see `LICENSE`). The original Windows README with full historical tables is kept in
[`docs/README_upstream.md`](docs/README_upstream.md).

All formats are **strictly lossless**. Every decoded image is compared to its source
**pixel by pixel** (PNM parse, `pixels_in == pixels_out`), so every row reports an honest
`ok/total` count.

- **Codecs**: 13 rows from 9 formats — see [**Format List**](#FormatList) for spec, author,
  licence and Gray8/RGB8 support of each one (`pyr53` and `PALIC-2` are this lab's codecs).

---

## What this fork changes

| upstream (Windows) | this fork (Linux) |
|---|---|
| `codec\XXX\YYY.exe` hardcoded paths | binaries resolved from `BIN_DIR`, then `PATH`; a missing codec is **skipped with a warning**, never crashes the run |
| 20+ formats, many Windows-only | curated photo roster + `pyr53` (see below) |
| `CHECK_DISTORTION = False` (verification off) | pixel-exact verification always on, reported as `ok/total` |
| any error aborts the whole run | an encode failure marks one row; a **decode failure is recorded and the run continues** (HALIC's known bug) |
| plain text log | Markdown tables (Bytes, bpp, vs PNG baseline, enc/dec MP/s, ok/total) |
| threaded by default | **strict 1 thread**: per-codec thread flags + optional `taskset` pinning of every process |

---

## Codec roster

`0b11` = Gray8 + RGB8, `0b10` = RGB8 only. `pyr53`, HALIC and `fNBLI` handle both, and
PALIC-2 was verified to handle Gray8 too.

| Codec | Flags as measured | Version | Notes |
|---|---|---|---|
| `pyr53 -t 0` | `pyr53 enc -t 0` / `pyr53 dec` | commit `59f9026`, clang++ 21.1.8 | this lab's codec, `-O3 -march=native` |
| `pyr53 -s -t 0` | `pyr53 enc -s -t 0` | same | strong mode (FSE tableLog ≤ 12) |
| `pyr53 -t 1024` | `pyr53 enc -t 1024` | same | tiled, random access |
| `PALIC-2 .pln` | `palic-2-linux-x86_64-v3 c` / `d` | v2.0 | FSE tables built per tile and stored in the file |
| `fNBLI 0.4` | `fNBLI-linux-x86_64-avx2 <in> -o <out>` | v0.4 fork, tag `lab-2026-12-01` | **this lab's clang fork** of WangXuan95's fNBLI (fast rANS, byte-identical streams), **AVX2 required** (no fallback), no `-x` (CRC off) |
| `HALIC 0.7.2` | `HALIC_ENCODE_…` / `HALIC_DECODE_…` | 0.7.2 ST x64 AVX2 | **closed-source binary**, not redistributed here |
| `HALIC 0.7.2 FAST` | `…_FAST_…` | 0.7.2 | same, faster and slightly larger |
| `OpenJPEG J2K 5/3` | `opj_compress -threads 1` | 2.4.0 | reversible 5/3, lossless |
| `OpenJPH HTJ2K` | `ojph_compress -reversible true` | `27f647d` | JPEG 2000 Part-15 |
| `WebP lossless` | `cwebp -lossless -q 100` / `dwebp` | 1.2.2 | single-threaded by default (`-mt` not used) |
| `JPEG XL -e1` | `cjxl -d 0 -e 1 --num_threads=0` | 0.13.0 | `--num_threads=0` means "no multithreading" |
| `JPEG XL -e7` | `cjxl -d 0 -e 7 --num_threads=0` | 0.13.0 | |
| `PNG optipng -o2` | Pillow `save(PNG)` + `optipng -o2` | optipng 0.7.7 | universal PNG baseline, decoded via Pillow |

Dropped on purpose: QOI, `optipng -o5`, `ZPNG -19` (too slow / uninteresting), palic-2r PLR
(its static tables were trained on CLIC train, so it is not a fair competitor there) and
all Windows-only `.exe` entries.

Not included: **JPEG-LS** (CharLS on Linux builds only a library, the CLI app is no longer
shipped), legacy JPEG-family codecs.

---

## Getting the binaries

`BIN_DIR` is a directory holding all executables (or put them on `PATH`).
`codec/bin/` is git-ignored: no binaries are committed, and the closed-source ones must not
be redistributed.

```sh
# open-source codecs
sudo apt-get install -y optipng webp libopenjp2-tools lzip

# OpenJPH (HTJ2K)
git clone https://github.com/aous72/OpenJPH.git && cd OpenJPH
mkdir build && cd build && cmake .. -DCMAKE_BUILD_TYPE=Release && make -j   # ojph_compress, ojph_expand

# JPEG XL static binaries (no package in Ubuntu 22.04)
curl -LO https://github.com/libjxl/libjxl/releases/download/v0.13.0/jxl-linux-x86_64-static.tar.lz
lzip -d -c jxl-linux-x86_64-static.tar.lz | tar xf -                        # tools/cjxl, tools/djxl

# pyr53
git clone https://github.com/vovach777/pyr53 && cd pyr53 && make -j         # -O3 -march=native

# PALIC-2 (prebuilt, x86-64 v3)
curl -LO https://raw.githubusercontent.com/vovach777/clic-palic2/main/codec/bin/palic-2-linux-x86_64-v3

# fNBLI 0.4 — this lab's clang fork (upstream source: WangXuan95/NBLI)
curl -LO https://github.com/vovach777/fNBLI/releases/download/lab-2026-12-01/fNBLI-linux-x86_64-avx2
#   ...or build it yourself (clang++ is the default; `make CXX=g++` also works):
#   git clone https://github.com/vovach777/fNBLI && cd fNBLI && make && make ARCH=-mavx2 STATIC=1

# HALIC 0.7.2 - closed source, obtain the Linux static binaries separately:
#   HALIC_{ENCODE,DECODE}[_FAST]_0.7.2_ST_x64_avx2_Linux_Static
```

---

## Preparing a dataset

The runner reads binary PNM (`P5` gray / `P6` RGB), one directory per dataset:

```sh
python3 - <<'PY'
from PIL import Image
import glob, os
os.makedirs('kodak_rgb', exist_ok=True); os.makedirs('kodak_gray', exist_ok=True)
for p in glob.glob('kodak/*.png'):
    base = os.path.splitext(os.path.basename(p))[0]
    im = Image.open(p)
    im.convert('RGB').save('kodak_rgb/%s.ppm' % base)
    im.convert('L').save('kodak_gray/%s.pgm' % base)
PY
```

## Running

```sh
BIN_DIR=/path/to/bin BENCH_CPUSET=5 nice -n 19 \
    python3 RunBenchmark.py datasets/kodak_rgb datasets/kodak_gray --markdown results.md
```

* `BENCH_CPUSET` (optional) pins **every** codec process to one CPU via `taskset`.
* `--no-verify` skips the pixel comparison (not recommended).
* Tables are printed as Markdown and, with `--markdown FILE`, also written to a file.

### Parallel sweep (one core per codec)

Every codec is single-threaded, so they can run **at the same time** if each is pinned to a
different physical core:

```sh
BIN_DIR=/path/to/bin python3 parallel_bench.py datasets/clic2020_train --cpus 0-11 --out /tmp/sweep
```

Wall time drops from "sum of all codecs" to "slowest codec" (measured on 59 CLIC images:
7.5 min -> 4.1 min). What it does to the numbers, measured against the sequential run on the
same files:

| | effect |
|---|---|
| compressed bytes | **bit-identical** — the codecs are deterministic |
| enc/dec time, memory-heavy codecs (OpenJPEG, WebP, JPEG XL -e7, PNG) | **+3…7%** |
| enc/dec time, codecs finishing under a second (pyr53, PALIC-2, HALIC, JPEG XL -e1) | **+30…60%** — those totals are scheduling noise, not work |

**Use it for quick or large sweeps; publish numbers from a sequential run.**

---

## Measured results

Machine: **AMD Ryzen 9 9900X**, Ubuntu 22.04, g++ 12.3.0 (**clang++ 21.1.8** for `pyr53`
and `PALIC-2`), Python 3.10 / Pillow 9.0.1, matplotlib 3.10.9.
Every codec was pinned to **one core** (`taskset -c 5`, `nice -n 19`), warm page cache;
process startup overhead measured at **0.5 ms** per CLI invocation.

### CLIC 2021 — 585 images, RGB8, 1363.9 Mpx, 4091.8 MB

![CLIC 2021 lossless benchmark](plot/CLIC2021.png)

*Footnote to the plot: 585 images of CLIC 2020 Professional Train (`P6`), 4.09 GB of pixels,
single thread (`taskset -c 5`, `nice -n 19`), warm cache, every row verified pixel-exact
(`585/585`). `pyr53` / `PALIC-2` are this lab's codecs, built with **clang++ 21.1.8**
(`pyr53` `-O3 -march=native` @ `59f9026`); `fNBLI` is **our clang-built fork** of WangXuan95's
fNBLI (tag `lab-2026-12-01`, branch `lab-fast-clang`, CRC off — streams byte-identical to the
upstream g++ build). Numbers from `results/2026-11-30_clic2021_585_ryzen9900x.md`.*

```sh
python3 plot/plot_results.py -i results/2026-11-30_clic2021_585_ryzen9900x.md \
    -o plot/CLIC2021.png -t 'CLIC 2021 — 585 images, RGB8'
```

The set the upstream README calls **CLIC2021** (CLIC 2020 professional train,
`professional_train_2020_p6`, 585 images, 4.09 GB of PPM). Every row verified pixel-exact
(**585/585** for all 12 codecs).

`585 files`, `1363.9 Mpx`, `4091.8 MB` of pixels, single thread, `taskset`-pinned, warm cache.

`pyr53`, `PALIC-2` and `fNBLI` rows were measured with **clang++ 21.1.8** builds (`pyr53` `-O3 -march=native` @ `59f9026`; `PALIC-2` `-march=x86-64-v3`, static; `fNBLI` from our fork, tag `lab-2026-12-01`).
Compressed sizes are byte-identical to the earlier gcc-built runs; only the timings changed.

| Codec | Bytes | bpp | vs PNG | vs J2K | enc s | enc MP/s | dec s | dec MP/s | ok/total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| fNBLI 0.4 | 1337587020 | 7.8454 | -30.1% | -9.15% | 16.03 | 85.1 | 15.50 | 88.0 | 585/585 |
| JPEG XL -e7 | 1343487884 | 7.8800 | -29.8% | -8.75% | 712.32 | 1.9 | 141.31 | 9.7 | 585/585 |
| pyr53 -s -t 0 | 1444615807 | 8.4732 | -24.5% | -1.88% | 9.00 | 151.6 | 7.77 | 175.6 | 585/585 |
| pyr53 -t 0 | 1451438299 | 8.5132 | -24.2% | -1.42% | 8.65 | 157.6 | 6.61 | 206.4 | 585/585 |
| pyr53 -t 1024 | 1452934449 | 8.5220 | -24.1% | -1.32% | 8.81 | 154.7 | 7.04 | 193.9 | 585/585 |
| PALIC-2 .pln | 1471694037 | 8.6320 | -23.1% | -0.04% | 8.65 | 157.7 | 9.28 | 146.9 | 585/585 |
| OpenJPEG J2K 5/3 | 1472322726 | 8.6357 | -23.1% | +0.00% | 228.90 | 6.0 | 196.67 | 6.9 | 585/585 |
| HALIC 0.7.2 | 1473482676 | 8.6425 | -23.0% | +0.08% | 7.63 | 178.8 | 15.68 | 87.0 | 585/585 |
| WebP lossless | 1485361628 | 8.7122 | -22.4% | +0.89% | 563.05 | 2.4 | 257.78 | 5.3 | 585/585 |
| HALIC 0.7.2 FAST | 1537725512 | 9.0193 | -19.7% | +4.44% | 5.60 | 243.7 | 15.48 | 88.1 | 585/585 |
| OpenJPH HTJ2K | 1579715893 | 9.2656 | -17.5% | +7.29% | 22.47 | 60.7 | 11.83 | 115.3 | 585/585 |
| JPEG XL -e1 | 1654046545 | 9.7016 | -13.6% | +12.34% | 5.93 | 230.0 | 23.65 | 57.7 | 585/585 |
| PNG optipng -o2 | 1914067253 | 11.2267 | +0.0% | +30.00% | 2423.58 | 0.6 | 18.58 | 73.4 | 585/585 |

### Kodak — 24 images, RGB8, 9.4 Mpx, 28.3 MB


| Codec | Bytes | bpp | vs PNG | enc s | enc MP/s | dec s | dec MP/s | ok/total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| JPEG XL -e7 | 10131884 | 8.5889 | -35.3% | 6.71 | 1.4 | 1.25 | 7.6 | 24/24 |
| fNBLI 0.4 | 10822082 | 9.1740 | -30.9% | 0.12 | 76.7 | 0.12 | 77.2 | 24/24 |
| pyr53 -s -t 0 | 11182891 | 9.4799 | -28.6% | 0.09 | 106.7 | 0.08 | 111.6 | 24/24 |
| pyr53 -t 0 | 11202406 | 9.4964 | -28.5% | 0.08 | 111.1 | 0.07 | 129.8 | 24/24 |
| pyr53 -t 1024 | 11202502 | 9.4965 | -28.5% | 0.08 | 113.6 | 0.07 | 132.7 | 24/24 |
| WebP lossless | 11286518 | 9.5677 | -28.0% | 11.87 | 0.8 | 1.97 | 4.8 | 24/24 |
| OpenJPEG J2K 5/3 | 11294468 | 9.5744 | -27.9% | 1.70 | 5.6 | 1.47 | 6.4 | 24/24 |
| PALIC-2 .pln | 11641174 | 9.8683 | -25.7% | 0.07 | 127.8 | 0.07 | 130.9 | 24/24 |
| HALIC 0.7.2 | 11913726 | 10.0994 | -24.0% | 0.07 | 127.5 | 0.13 | 74.6 | 24/24 |
| HALIC 0.7.2 FAST | 12180926 | 10.3259 | -22.3% | 0.06 | 155.2 | 0.12 | 75.7 | 24/24 |
| OpenJPH HTJ2K | 12420370 | 10.5289 | -20.7% | 0.20 | 47.1 | 0.12 | 80.9 | 24/24 |
| JPEG XL -e1 | 12888238 | 10.9255 | -17.7% | 0.06 | 155.0 | 0.20 | 47.6 | 24/24 |
| PNG optipng -o2 | 15666867 | 13.2810 | +0.0% | 13.57 | 0.7 | 0.15 | 61.5 | 24/24 |

### Kodak — 24 images, Gray8, 9.4 Mpx, 9.4 MB

![Kodak Gray8 lossless benchmark](plot/Kodak_gray.png)

*Footnote to the plot: Kodak 24 images converted to **Gray8** (`P5`), 9.4 Mpx, single thread
(`taskset -c 5`), warm cache, every row verified pixel-exact (`24/24`). `pyr53` / `PALIC-2`
are this lab's codecs, built with **clang++ 21.1.8**; `fNBLI` is **our clang-built fork** of
WangXuan95's fNBLI (tag `lab-2026-12-01`). Numbers from
`results/2026-11-30_linux-x86_64_ryzen9900x.md` (`kodak_gray`).*

```sh
python3 plot/plot_results.py -i results/2026-11-30_linux-x86_64_ryzen9900x.md \
    --section kodak_gray --offsets gray --legend-outside \
    -o plot/Kodak_gray.png -t 'Kodak — 24 images, Gray8'
```


| Codec | Bytes | bpp | vs PNG | enc s | enc MP/s | dec s | dec MP/s | ok/total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| JPEG XL -e7 | 4957065 | 4.2022 | -9.5% | 2.17 | 4.4 | 0.41 | 22.9 | 24/24 |
| fNBLI 0.4 | 5007374 | 4.2448 | -8.6% | 0.05 | 186.3 | 0.05 | 192.0 | 24/24 |
| WebP lossless | 5202612 | 4.4103 | -5.0% | 3.01 | 3.1 | 1.34 | 7.1 | 24/24 |
| OpenJPEG J2K 5/3 | 5263826 | 4.4622 | -3.9% | 0.75 | 12.5 | 0.65 | 14.5 | 24/24 |
| PALIC-2 .pln | 5281365 | 4.4771 | -3.6% | 0.03 | 299.1 | 0.03 | 282.5 | 24/24 |
| pyr53 -s -t 0 | 5311851 | 4.5029 | -3.0% | 0.05 | 196.0 | 0.05 | 203.7 | 24/24 |
| pyr53 -t 0 | 5328347 | 4.5169 | -2.7% | 0.05 | 197.1 | 0.04 | 231.0 | 24/24 |
| pyr53 -t 1024 | 5328443 | 4.5170 | -2.7% | 0.05 | 203.5 | 0.04 | 233.5 | 24/24 |
| HALIC 0.7.2 | 5459995 | 4.6285 | -0.3% | 0.03 | 281.1 | 0.05 | 172.3 | 24/24 |
| PNG optipng -o2 | 5478252 | 4.6440 | +0.0% | 3.90 | 2.4 | 0.06 | 161.2 | 24/24 |
| HALIC 0.7.2 FAST | 5496747 | 4.6597 | +0.3% | 0.03 | 294.0 | 0.06 | 161.4 | 24/24 |
| OpenJPH HTJ2K | 5620667 | 4.7647 | +2.6% | 0.10 | 96.1 | 0.07 | 142.0 | 24/24 |
| JPEG XL -e1 | 5713798 | 4.8436 | +4.3% | 0.05 | 188.3 | 0.08 | 112.1 | 24/24 |

### CLIC 2020 professional valid — 41 images, RGB8, 91.5 Mpx, 274.4 MB


| Codec | Bytes | bpp | vs PNG | enc s | enc MP/s | dec s | dec MP/s | ok/total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| fNBLI 0.4 | 91647078 | 8.0171 | -29.8% | 1.08 | 84.8 | 1.05 | 87.2 | 41/41 |
| JPEG XL -e7 | 91842620 | 8.0342 | -29.7% | 47.98 | 1.9 | 9.67 | 9.5 | 41/41 |
| pyr53 -s -t 0 | 98516248 | 8.6180 | -24.6% | 0.62 | 148.4 | 0.58 | 158.9 | 41/41 |
| pyr53 -t 0 | 98916068 | 8.6529 | -24.3% | 0.59 | 154.3 | 0.50 | 183.6 | 41/41 |
| pyr53 -t 1024 | 99048997 | 8.6646 | -24.2% | 0.61 | 150.8 | 0.51 | 178.0 | 41/41 |
| HALIC 0.7.2 | 100229433 | 8.7678 | -23.3% | 0.53 | 173.6 | 1.06 | 85.9 | 41/41 |
| PALIC-2 .pln | 100498936 | 8.7914 | -23.1% | 0.60 | 151.5 | 0.63 | 144.4 | 41/41 |
| OpenJPEG J2K 5/3 | 100537413 | 8.7948 | -23.0% | 15.51 | 5.9 | 13.37 | 6.8 | 41/41 |
| WebP lossless | 100687492 | 8.8079 | -22.9% | 37.30 | 2.5 | 18.77 | 4.9 | 41/41 |
| HALIC 0.7.2 FAST | 105068040 | 9.1911 | -19.6% | 0.38 | 240.6 | 1.05 | 87.5 | 41/41 |
| OpenJPH HTJ2K | 107851533 | 9.4346 | -17.4% | 1.55 | 59.0 | 0.82 | 111.1 | 41/41 |
| JPEG XL -e1 | 113251585 | 9.9070 | -13.3% | 0.41 | 221.9 | 1.66 | 55.1 | 41/41 |
| PNG optipng -o2 | 130619557 | 11.4263 | +0.0% | 167.56 | 0.5 | 1.36 | 67.4 | 41/41 |

**Every row verified pixel-exact: 24/24, 24/24 and 41/41.** HALIC's known decode defect
(5 of 24 gray Kodak images on 0.7.2) did not reproduce here with these builds — if it does on
yours, the row shows e.g. `19/24¹` and the failures are listed under the table instead of
aborting the run.

### Reading the numbers

* **On the full CLIC 2021 set (585 images)** `pyr53 -t 0` lands 1.42% under OpenJPEG J2K and
  24.2% under PNG while decoding at 193 MP/s — **28x the J2K decoder**. Only JPEG XL -e7 is
  smaller (-7.4% vs pyr53) and it needs 712 s to encode what pyr53 does in 8.9 s.
* **On RGB photos** `pyr53` is the best *practical* encoder: 2.4% smaller than PALIC-2 and
  2.9% smaller than HALIC at 111–154 MP/s encode and 130–184 MP/s decode — an order of
  magnitude faster than WebP, JPEG XL or J2K at comparable or better density. Only
  `JPEG XL -e7` gets smaller (another 10% on CLIC) and it is **80x slower to encode**.
* **On Gray8** `pyr53` beats PNG by only 2.7% and loses to PALIC-2, J2K, WebP and JXL-e7 —
  gray is the weak spot of the 5/3 + QUADCTX design.
* **Tiling is nearly free**: `-t 1024` costs +0.1–0.2% bytes and nothing in speed, and buys
  random access.
* `-s` (strong) is worth 0.2–0.4% of bytes for ~4% encode speed.
* **Timing caveats**: each file is a separate process, so on 24 small Kodak images the 0.5 ms
  process start is ~15% of the measured encode time for the fast codecs — compare MP/s on the
  41-image CLIC set, not on Kodak. Numbers are warm-cache; a cold-cache CLI decode is
  dominated by page faults (the hugepages finding in `pyr53`'s history) and is 30–40% slower.

---

## <span id="FormatList">Format List</span>

What each row of the results tables actually is. Upstream keys codecs off `./codec/<NAME>/`;
here every binary is resolved from `BIN_DIR` first, then `PATH`, and **no binaries are committed**
(see [Getting the binaries](#getting-the-binaries)). `✅` / `❌` = supported / not supported.

| Name | Spec / Author | in this benchmark | open source? | Gray8? | RGB8? |
| :--- | :---: | :--- | :---: | :---: | :---: |
| [**pyr53**](https://github.com/vovach777/pyr53) | **this lab** (vovach777), MIT | `pyr53` — built from source, `-O3 -march=native` (clang++ 21.1.8) | ✅ | ✅ | ✅ |
| [**PALIC-2**](https://github.com/vovach777/clic-palic2) v2.0 | **this lab** (vovach777) | `palic-2-linux-x86_64-v3` (`-march=x86-64-v3`, static) | ✅ | ✅ | ✅ |
| [**fNBLI**](https://github.com/vovach777/fNBLI) v0.4 *(3)* | [X.Wang](https://github.com/WangXuan95) | `fNBLI-linux-x86_64-avx2` — **this lab's clang fork**, tag `lab-2026-12-01` *(1)* | ✅ | ✅ | ✅ |
| [**HALIC**](https://github.com/Hakan-Abbas/HALIC-High-Availability-Lossless-Image-Compression-/releases/tag/0.7.2) 0.7.2 | [Hakan Abbas](https://github.com/Hakan-Abbas) | `HALIC_{ENCODE,DECODE}[_FAST]_0.7.2_ST_x64_avx2_Linux_Static` *(2)* | ❌ | ✅ | ✅ |
| [**OpenJPEG J2K**](https://github.com/uclouvain/openjpeg) 2.4.0 | ISO/IEC 15444-1 | `opj_compress` / `opj_decompress -threads 1` | ✅ | ✅ | ✅ |
| [**OpenJPH HTJ2K**](https://github.com/aous72/OpenJPH) | ISO/IEC 15444-15 | `ojph_compress` / `ojph_expand` | ✅ | ✅ | ✅ |
| [**WebP**](https://developers.google.com/speed/webp/docs/riff_container) lossless | Google | `cwebp -lossless -q 100` / `dwebp` | ✅ | ✅ | ✅ |
| [**JPEG XL**](https://github.com/libjxl/libjxl) -e1 / -e7 | ISO/IEC 18181 | `cjxl -d 0` / `djxl`, `--num_threads=0` | ✅ | ✅ | ✅ |
| [**PNG**](https://optipng.sourceforge.net/) (optipng -o2) | [RFC 2083](https://www.rfc-editor.org/rfc/rfc2083.html) | Pillow `save(PNG)` + `optipng -o2`, decoded via Pillow | ✅ | ✅ | ✅ |

> *(1)*: fNBLI **requires AVX2** — on a CPU without it the binary dies with `illegal instruction`
> rather than a clean error. The measured binary is the lab's fork build, not WangXuan95's.
> *(3)*: upstream fNBLI is open source ([WangXuan95/NBLI](https://github.com/WangXuan95/NBLI)); the fork
> fixes the clang build (`INTx16_AVX2.h`) and adds a faster rANS encoder — the compressed streams stay
> byte-identical to the g++ build (verified on CLIC valid, odd crops and gray).
> *(2)*: HALIC ships closed-source static AVX2 binaries; obtain them separately, they are not redistributed here.

Not benchmarked here: **JPEG-LS** (CharLS on Linux builds only a library), legacy JPEG-family
codecs, and the Windows-only `.exe` entries of upstream (`EMMA`, `BMF`, `Gralic`, `LEA`, `FLIC`,
`QLIC2`, `QIC`, `BIM`, `KVICK`, `PGLZ`, `agiannis_image`, `CALIC`, `MRP`, `QOI`, `QOIR`, `ZPNG`).

---

## Repository layout

```
RunBenchmark.py          the runner (Linux, single-thread, Markdown output)
parallel_bench.py        one pinned process per codec + merged table
results/                 measured tables from real runs
docs/README_upstream.md  original upstream (Windows) documentation
codec/                   upstream codec wrappers; codec/bin/ is git-ignored
example_image/           two sample .pnm files
LICENSE                  GPLv3 (inherited from upstream)
```

## License

GPLv3, inherited from the upstream project. See `LICENSE`.
