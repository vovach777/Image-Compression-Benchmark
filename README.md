# Lossless Image Compression Benchmark — Linux fork

A Linux-native, strictly single-threaded fork of
[WangXuan95/Image-Compression-Benchmark](https://github.com/WangXuan95/Image-Compression-Benchmark)
(GPLv3, see `LICENSE`). The original Windows README with full historical tables is kept in
[`docs/README_upstream.md`](docs/README_upstream.md).

All formats are **strictly lossless**. Every decoded image is compared to its source
**pixel by pixel** (PNM parse, `pixels_in == pixels_out`), so every row reports an honest
`ok/total` count.

- **Codecs**: 16 rows from 10 formats — see [**Format List**](#FormatList) for spec, author,
  licence and Gray8/RGB8 support of each one (`pyr53`, PALIC, PALIC-2 and the fNBLI fork are
  this lab's codecs).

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

`0b11` = Gray8 + RGB8, `0b10` = RGB8 only. `pyr53`, HALIC, `fNBLI` and PALIC-2 handle both;
PALIC is RGB8 only (it rejects PGM with `only binary PPM (P6) is supported`), so it is absent
from the Gray8 dataset.

Every row of **this lab** (`pyr53`, PALIC, PALIC-2, the fNBLI fork) is built with
**clang++ 21.1.8 and `-march=x86-64-v3`** (AVX2), never `-march=native`. The two extra fNBLI
rows that show what the fork changed (upstream, fork-g++) are g++ builds, because upstream
fNBLI does not compile with clang — they are marked as such.

| Codec | Flags as measured | Version | Notes |
|---|---|---|---|
| `pyr53 -t 0` | `pyr53 enc -t 0` / `pyr53 dec` | commit `f7d1852`, clang++ 21.1.8 | this lab's codec, `-O3 -march=x86-64-v3` |
| `pyr53 -s -t 0` | `pyr53 enc -s -t 0` | same | strong mode (FSE tableLog ≤ 12) |
| `pyr53 -t 1024` | `pyr53 enc -t 1024` | same | tiled, random access |
| `PALIC-2 .pln` | `palic-2-linux-x86_64-v3 c` / `d` | v2.0, commit `5569faa` | byte-stream codec, FSE tables built per tile and stored in the file |
| `PALIC 1.0` | `palic c <in> <out> -t 1` / `palic d` | commit `823f804`, clang 21.1.8 | this lab's codec, MIT, adaptive per-tile histograms, **no trained tables**, RGB8 only |
| `fNBLI 0.4 upstream (g++)` | `fNBLI-upstream-gcc <in> -o <out>` | `WangXuan95/NBLI` @ `6561fc8`, g++ 11.4 | unmodified upstream, `-O3 -mavx2 -static`, **AVX2 required** (dies on `SIGILL` without it), no `-x` (CRC off) |
| `fNBLI 0.4 fork (g++)` | `fNBLI-fork-gcc <in> -o <out>` | fork @ `bae8fc8`, g++ 11.4 | same fork, built with g++ `-mavx2 -static` — isolates the rANS gain from the compiler |
| `fNBLI 0.4 fork (clang)` | `fNBLI-fork-clang <in> -o <out>` | fork @ `bae8fc8`, clang++ 21.1.8 | same fork, clang `-march=x86-64-v3 -static`, **AVX2 checked**: prints a message and exits with code 2 instead of `SIGILL`; all three rows produce byte-identical streams |
| `HALIC 0.7.2` | `HALIC_ENCODE_…` / `HALIC_DECODE_…` | 0.7.2 ST x64 AVX2 | **closed-source binary**, not redistributed here |
| `HALIC 0.7.2 FAST` | `…_FAST_…` | 0.7.2 | same, faster and slightly larger |
| `OpenJPEG J2K 5/3` | `opj_compress -threads 1` | 2.4.0 | reversible 5/3, lossless |
| `OpenJPH HTJ2K` | `ojph_compress -reversible true` | `27f647d` | JPEG 2000 Part-15 |
| `WebP lossless` | `cwebp -lossless -q 100` / `dwebp` | 1.2.2 | single-threaded by default (`-mt` not used) |
| `JPEG XL -e1` | `cjxl -d 0 -e 1 --num_threads=0` | 0.13.0 | `--num_threads=0` means "no multithreading" |
| `JPEG XL -e7` | `cjxl -d 0 -e 7 --num_threads=0` | 0.13.0 | |
| `PNG optipng -o2` | Pillow `save(PNG)` + `optipng -o2` | optipng 0.7.7 | universal PNG baseline, decoded via Pillow |

**Roster rule.** A codec whose static tables were trained on the *CLIC 2020 Professional
Train* corpus is not allowed to compete on it — that corpus **is** the CLIC 2021 benchmark
here. This excludes `palic-2r` (PLR/PLS/PLK/RLK) and `R8F*` from the CLIC 2021 table.
**PALIC-2 `.pln` does not fall under this rule**: its FSE tables are carried per tile inside
the `.pln` file rather than baked in from training, so it is measured everywhere.

Dropped on purpose: QOI, `optipng -o5`, `ZPNG -19` (too slow / uninteresting) and all
Windows-only `.exe` entries.

Not included: **JPEG-LS** (CharLS on Linux builds only a library, the CLI app is no longer
shipped), legacy JPEG-family codecs.

---

## Getting the binaries

`BIN_DIR` is a directory holding all executables (or put them on `PATH`).
**No binaries live in this repository** — not even the Windows `.exe` files that upstream
shipped: every codec has a `codec/<NAME>/RECIPE.md` with its source, licence, the exact Linux
build used for the 2026-12-02 run and the CLI the runner calls. `codec/bin/` is git-ignored, and
the closed-source binary (HALIC) must be downloaded from its author and never redistributed.

| codec (bench row) | how to get it on Linux |
|---|---|
| `pyr53` (`-t 0`, `-s -t 0`, `-t 1024`) | build from source, clang `-march=x86-64-v3` → [`codec/pyr53/RECIPE.md`](codec/pyr53/RECIPE.md) |
| `PALIC 1.0` | build from source, cmake + clang `LLR_ARCH=x86-64-v3` → [`codec/PALIC/RECIPE.md`](codec/PALIC/RECIPE.md) |
| `PALIC-2 .pln` | build from `clic-palic2/codec/palic-2` (or use the prebuilt `palic-2-linux-x86_64-v3`) → [`codec/PALIC-2/RECIPE.md`](codec/PALIC-2/RECIPE.md) |
| `fNBLI 0.4` (upstream, fork g++, fork clang) | build the fork from `vovach777/fNBLI`; g++ build of upstream needs the `upng.h` case fix → [`codec/NBLI/RECIPE.md`](codec/NBLI/RECIPE.md) |
| `HALIC 0.7.2` / `FAST` | closed-source: download the author's static Linux x64 AVX2 binaries → [`codec/HALIC/RECIPE.md`](codec/HALIC/RECIPE.md) |
| `OpenJPEG J2K 5/3` | `apt-get install libopenjp2-tools` → [`codec/OpenJPEG/RECIPE.md`](codec/OpenJPEG/RECIPE.md) |
| `OpenJPH HTJ2K` | build `aous72/OpenJPH` → [`codec/OpenJPH/RECIPE.md`](codec/OpenJPH/RECIPE.md) |
| `WebP lossless` | `apt-get install webp` → [`codec/WebP/RECIPE.md`](codec/WebP/RECIPE.md) |
| `JPEG XL -e1/-e7` | static release `jxl-linux-x86_64-static.tar.lz` → [`codec/JPEG-XL/RECIPE.md`](codec/JPEG-XL/RECIPE.md) |
| `PNG optipng -o2` | `apt-get install optipng` + Pillow → [`codec/PNG/RECIPE.md`](codec/PNG/RECIPE.md) |

Codecs that upstream shipped as Windows `.exe` and that this fork does **not** run (`BIM`, `BMF`,
`CALIC`, `EMMA`, `FLIC`, `GRALIC`, `JPEG-LS`, `KVICK`, `LEA`, `MRP`, `PGLZ`, `QIC`, `QLIC2`, `QOI`,
`QOIR`, `ZPNG`, `agiannis_image`, old `NBLI`) each have a `codec/<NAME>/RECIPE.md` that records
where the code came from and marks it "not in the Linux roster". Their executables were removed
from the repository (33 files, including the three ELF binaries); only text, licences and source
archives remain.

```sh
# open-source codecs
sudo apt-get install -y optipng webp libopenjp2-tools lzip

# OpenJPH (HTJ2K)
git clone https://github.com/aous72/OpenJPH.git && cd OpenJPH
mkdir build && cd build && cmake .. -DCMAKE_BUILD_TYPE=Release && make -j   # ojph_compress, ojph_expand

# JPEG XL static binaries (no package in Ubuntu 22.04)
curl -LO https://github.com/libjxl/libjxl/releases/download/v0.13.0/jxl-linux-x86_64-static.tar.lz
lzip -d -c jxl-linux-x86_64-static.tar.lz | tar xf -                        # tools/cjxl, tools/djxl

# pyr53 (clang, AVX2)
git clone https://github.com/vovach777/pyr53 && cd pyr53
make CC=clang CXX=clang++ OPT="-O3 -march=x86-64-v3" -j
make CC=clang CXX=clang++ OPT="-O3 -march=x86-64-v3" test   # 673 checks

# PALIC-2 (prebuilt, x86-64 v3)
curl -LO https://raw.githubusercontent.com/vovach777/clic-palic2/main/codec/bin/palic-2-linux-x86_64-v3

# PALIC (clang, AVX2)
git clone https://github.com/vovach777/palic && cd palic
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=clang++ -DLLR_ARCH=x86-64-v3
cmake --build build --target palic

# fNBLI 0.4 - this lab's fork (upstream source: WangXuan95/NBLI). Build from source:
git clone https://github.com/vovach777/fNBLI && cd fNBLI      # main = bae8fc8
make clean && make CC=clang CXX=clang++ ARCH=-march=x86-64-v3 STATIC=1 build/fNBLI   # clang row
make clean && make CXX=g++ ARCH=-mavx2 STATIC=1 build/fNBLI                          # g++ row
# An older prebuilt binary also exists (no CPU check, dies with SIGILL on non-AVX2 CPUs):
#   https://github.com/vovach777/fNBLI/releases/download/lab-2026-12-01/fNBLI-linux-x86_64-avx2

# fNBLI upstream (g++ only - it does not compile with clang)
git clone https://github.com/WangXuan95/NBLI && cd NBLI
ln -sf uPNG.h src/imageio/uPNG/upng.h   # upstream includes "upng.h", the file is "uPNG.h"
g++ -O3 -mavx2 -static -std=c++17 -x c++ -I src/imageio/uPNG \
    src/fNBLI/main.cpp src/fNBLI/fNBLI.cpp src/imageio/*.c src/imageio/uPNG/uPNG.c -o fNBLI-upstream-gcc

# HALIC 0.7.2 - closed source, obtain the Linux static binaries separately:
#   HALIC_{ENCODE,DECODE}[_FAST]_0.7.2_ST_x64_avx2_Linux_Static
```

---

## Preparing a dataset

The runner reads binary PNM (`P5` gray / `P6` RGB), one directory per dataset.
Use the `.ppm` / `.pgm` extensions — `ojph_compress` dispatches on the extension and rejects
`.pnm`, which is why the shipped `example_image/*.pnm` needs copying to `.ppm` for a dry run.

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

Machine: **AMD Ryzen 9 9900X**, Ubuntu 22.04, clang++ 21.1.8 (every codec of this lab) and
g++ 11.4.0 (only the two fNBLI rows that exist to isolate the fork's gain), Python 3.10 /
Pillow 9.0.1, matplotlib 3.10.9. All four datasets were measured in one session, one row after
another, so the seconds are comparable across rows.
Every codec was pinned to **one core** (`taskset -c 5`, `nice -n 19`), warm page cache;
process startup overhead measured at **0.3 ms** per CLI invocation.

### CLIC 2021 — 585 images, RGB8, 1363.9 Mpx, 4091.8 MB

![CLIC 2021 lossless benchmark](plot/CLIC2021.png)

*Footnote to the plot: 585 images of CLIC 2020 Professional Train (`P6`), 4.09 GB of pixels,
single thread (`taskset -c 5`, `nice -n 19`), warm cache, every row verified pixel-exact
(`585/585`). `pyr53`, `PALIC`, `PALIC-2` and the `fNBLI` fork are this lab's codecs, all built
with **clang++ 21.1.8 `-march=x86-64-v3`**; the `fNBLI` upstream and `fork (g++)` rows are g++
builds that exist only to separate the fork's gain from the compiler's. The `fNBLI` rows were
refreshed on the `bae8fc8` builds in a short follow-up run (bytes unchanged). Numbers from
`results/2026-12-02_clic2021_585_ryzen9900x.md`.*

```sh
python3 plot/plot_results.py -i results/2026-12-02_clic2021_585_ryzen9900x.md \
    -o plot/CLIC2021.png -t 'CLIC 2021 — 585 images, RGB8' --footnote '585 images of the CLIC 2020 Professional Train (P6), 4.09 GB of pixels · single thread (taskset-pinned) · warm cache · every row verified pixel-exact (585/585)  |  pyr53 / PALIC / PALIC-2 / fNBLI fork: this lab, clang++ 21.1.8 -march=x86-64-v3  |  fNBLI upstream and fork-g++ rows: g++ builds, kept to show what the fork changed  |  source: results/2026-12-02_clic2021_585_ryzen9900x.md'
```

The set the upstream README calls **CLIC2021** (CLIC 2020 professional train,
`professional_train_2020_p6`, 585 images, 4.09 GB of PPM). Every row verified pixel-exact
(**585/585** in all 16 rows).

`585 files`, `1363.9 Mpx`, `4091.8 MB` of pixels, single thread, `taskset`-pinned, warm cache.

All four datasets were re-measured in one session on 2026-12-02, one row after another, so the
seconds are comparable. Every row of this lab is a **clang++ 21.1.8 `-march=x86-64-v3`** build
(`pyr53` @ `f7d1852`, `PALIC` @ `823f804`, `PALIC-2` @ `5569faa`, `fNBLI` fork @ `bae8fc8`); the
two extra `fNBLI` rows are g++ builds, because upstream fNBLI does not compile with clang.
Compressed sizes are byte-identical to the earlier gcc-built runs — for `pyr53`, `PALIC-2` and
`fNBLI` on CLIC 2021 they match the previous table to the byte — only the timings changed.
`PALIC` is RGB8 only, so it has no row in the Gray8 table.

| Codec | Bytes | bpp | vs PNG | vs J2K | enc s | enc MP/s | dec s | dec MP/s | ok/total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| fNBLI 0.4 upstream (g++) | 1337587020 | 7.8454 | -30.1% | -9.15% | 26.83 | 50.8 | 17.25 | 79.1 | 585/585 |
| fNBLI 0.4 fork (g++) | 1337587020 | 7.8454 | -30.1% | -9.15% | 19.32 | 70.6 | 18.67 | 73.1 | 585/585 |
| fNBLI 0.4 fork (clang) | 1337587020 | 7.8454 | -30.1% | -9.15% | 15.97 | 85.4 | 15.43 | 88.4 | 585/585 |
| JPEG XL -e7 | 1343487884 | 7.8800 | -29.8% | -8.75% | 714.06 | 1.9 | 141.54 | 9.6 | 585/585 |
| pyr53 -s -t 0 | 1444615807 | 8.4732 | -24.5% | -1.88% | 9.45 | 144.4 | 8.25 | 165.4 | 585/585 |
| pyr53 -t 0 | 1451438299 | 8.5132 | -24.2% | -1.42% | 9.15 | 149.1 | 7.12 | 191.7 | 585/585 |
| pyr53 -t 1024 | 1452934449 | 8.5220 | -24.1% | -1.32% | 9.45 | 144.3 | 7.45 | 183.1 | 585/585 |
| PALIC-2 .pln | 1471694037 | 8.6320 | -23.1% | -0.04% | 8.66 | 157.4 | 9.12 | 149.6 | 585/585 |
| OpenJPEG J2K 5/3 | 1472322726 | 8.6357 | -23.1% | +0.00% | 229.43 | 5.9 | 196.94 | 6.9 | 585/585 |
| HALIC 0.7.2 | 1473482676 | 8.6425 | -23.0% | +0.08% | 7.69 | 177.5 | 15.52 | 87.9 | 585/585 |
| WebP lossless | 1485361628 | 8.7122 | -22.4% | +0.89% | 564.92 | 2.4 | 258.04 | 5.3 | 585/585 |
| PALIC 1.0 | 1504813256 | 8.8262 | -21.4% | +2.21% | 17.67 | 77.2 | 19.46 | 70.1 | 585/585 |
| HALIC 0.7.2 FAST | 1537725512 | 9.0193 | -19.7% | +4.44% | 5.63 | 242.4 | 15.31 | 89.1 | 585/585 |
| OpenJPH HTJ2K | 1579715893 | 9.2656 | -17.5% | +7.29% | 22.50 | 60.6 | 11.86 | 115.0 | 585/585 |
| JPEG XL -e1 | 1654046545 | 9.7016 | -13.6% | +12.34% | 5.93 | 230.1 | 23.70 | 57.5 | 585/585 |
| PNG optipng -o2 | 1914067253 | 11.2267 | +0.0% | +30.00% | 2422.28 | 0.6 | 18.92 | 72.1 | 585/585 |

### Kodak — 24 images, RGB8, 9.4 Mpx, 28.3 MB


| Codec | Bytes | bpp | vs PNG | vs J2K | enc s | enc MP/s | dec s | dec MP/s | ok/total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| JPEG XL -e7 | 10131884 | 8.5889 | -35.3% | -10.29% | 6.69 | 1.4 | 1.25 | 7.5 | 24/24 |
| fNBLI 0.4 upstream (g++) | 10822082 | 9.1740 | -30.9% | -4.18% | 0.20 | 46.7 | 0.14 | 66.6 | 24/24 |
| fNBLI 0.4 fork (g++) | 10822082 | 9.1740 | -30.9% | -4.18% | 0.15 | 64.2 | 0.14 | 67.2 | 24/24 |
| fNBLI 0.4 fork (clang) | 10822082 | 9.1740 | -30.9% | -4.18% | 0.12 | 77.0 | 0.12 | 79.0 | 24/24 |
| pyr53 -s -t 0 | 11182891 | 9.4799 | -28.6% | -0.99% | 0.09 | 110.5 | 0.08 | 114.7 | 24/24 |
| pyr53 -t 0 | 11202406 | 9.4964 | -28.5% | -0.82% | 0.08 | 116.1 | 0.07 | 135.5 | 24/24 |
| pyr53 -t 1024 | 11202502 | 9.4965 | -28.5% | -0.81% | 0.09 | 108.4 | 0.07 | 136.9 | 24/24 |
| WebP lossless | 11286518 | 9.5677 | -28.0% | -0.07% | 11.87 | 0.8 | 1.93 | 4.9 | 24/24 |
| OpenJPEG J2K 5/3 | 11294468 | 9.5744 | -27.9% | +0.00% | 1.70 | 5.6 | 1.47 | 6.4 | 24/24 |
| PALIC-2 .pln | 11641174 | 9.8683 | -25.7% | +3.07% | 0.07 | 135.1 | 0.07 | 137.1 | 24/24 |
| HALIC 0.7.2 | 11913726 | 10.0994 | -24.0% | +5.48% | 0.07 | 135.3 | 0.12 | 77.8 | 24/24 |
| PALIC 1.0 | 12007772 | 10.1791 | -23.4% | +6.32% | 0.14 | 65.3 | 0.15 | 62.1 | 24/24 |
| HALIC 0.7.2 FAST | 12180926 | 10.3259 | -22.3% | +7.85% | 0.06 | 170.4 | 0.12 | 79.4 | 24/24 |
| OpenJPH HTJ2K | 12420370 | 10.5289 | -20.7% | +9.97% | 0.20 | 47.3 | 0.11 | 83.0 | 24/24 |
| JPEG XL -e1 | 12888238 | 10.9255 | -17.7% | +14.11% | 0.06 | 168.3 | 0.19 | 49.1 | 24/24 |
| PNG optipng -o2 | 15666867 | 13.2810 | +0.0% | +38.71% | 13.49 | 0.7 | 0.15 | 63.8 | 24/24 |

### Kodak — 24 images, Gray8, 9.4 Mpx, 9.4 MB

![Kodak Gray8 lossless benchmark](plot/Kodak_gray.png)

*Footnote to the plot: Kodak 24 images converted to **Gray8** (`P5`), 9.4 Mpx, single thread
(`taskset -c 5`), warm cache, every row verified pixel-exact (`24/24`). `pyr53` / `PALIC-2` /
the `fNBLI` fork are this lab's codecs, built with **clang++ 21.1.8 `-march=x86-64-v3`**; the
`fNBLI` upstream and `fork (g++)` rows are g++ builds. `PALIC` is RGB8 only, so it has no row
here. Numbers from `results/2026-12-02_linux-x86_64_ryzen9900x.md` (`kodak_gray`).*

```sh
python3 plot/plot_results.py -i results/2026-12-02_linux-x86_64_ryzen9900x.md \
    --section kodak_gray --offsets gray --legend-outside \
    -o plot/Kodak_gray.png -t 'Kodak — 24 images, Gray8' --footnote 'Kodak 24 images in Gray8 (P5), 9.4 Mpx · single thread (taskset-pinned) · warm cache · every row verified pixel-exact (24/24)  |  pyr53 / PALIC-2 / fNBLI fork: this lab, clang++ 21.1.8 -march=x86-64-v3 · PALIC is RGB8 only, no row here  |  fNBLI upstream and fork-g++ rows: g++ builds  |  source: results/2026-12-02_linux-x86_64_ryzen9900x.md (kodak_gray)'
```


| Codec | Bytes | bpp | vs PNG | vs J2K | enc s | enc MP/s | dec s | dec MP/s | ok/total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| JPEG XL -e7 | 4957065 | 4.2022 | -9.5% | -5.83% | 2.18 | 4.3 | 0.41 | 23.0 | 24/24 |
| fNBLI 0.4 upstream (g++) | 5007374 | 4.2448 | -8.6% | -4.87% | 0.08 | 122.5 | 0.05 | 176.7 | 24/24 |
| fNBLI 0.4 fork (g++) | 5007374 | 4.2448 | -8.6% | -4.87% | 0.06 | 171.2 | 0.06 | 166.8 | 24/24 |
| fNBLI 0.4 fork (clang) | 5007374 | 4.2448 | -8.6% | -4.87% | 0.05 | 202.5 | 0.05 | 194.2 | 24/24 |
| WebP lossless | 5202612 | 4.4103 | -5.0% | -1.16% | 3.01 | 3.1 | 1.35 | 7.0 | 24/24 |
| OpenJPEG J2K 5/3 | 5263826 | 4.4622 | -3.9% | +0.00% | 0.75 | 12.5 | 0.65 | 14.5 | 24/24 |
| PALIC-2 .pln | 5281365 | 4.4771 | -3.6% | +0.33% | 0.03 | 335.5 | 0.03 | 328.5 | 24/24 |
| pyr53 -s -t 0 | 5311851 | 4.5029 | -3.0% | +0.91% | 0.04 | 215.6 | 0.04 | 228.9 | 24/24 |
| pyr53 -t 0 | 5328347 | 4.5169 | -2.7% | +1.23% | 0.04 | 220.1 | 0.04 | 254.6 | 24/24 |
| pyr53 -t 1024 | 5328443 | 4.5170 | -2.7% | +1.23% | 0.04 | 223.0 | 0.04 | 261.1 | 24/24 |
| HALIC 0.7.2 | 5459995 | 4.6285 | -0.3% | +3.73% | 0.03 | 323.1 | 0.05 | 188.6 | 24/24 |
| PNG optipng -o2 | 5478252 | 4.6440 | +0.0% | +4.07% | 3.89 | 2.4 | 0.06 | 162.2 | 24/24 |
| HALIC 0.7.2 FAST | 5496747 | 4.6597 | +0.3% | +4.42% | 0.04 | 261.9 | 0.06 | 171.2 | 24/24 |
| OpenJPH HTJ2K | 5620667 | 4.7647 | +2.6% | +6.78% | 0.09 | 99.8 | 0.06 | 150.7 | 24/24 |
| JPEG XL -e1 | 5713798 | 4.8436 | +4.3% | +8.55% | 0.05 | 207.0 | 0.08 | 116.8 | 24/24 |

### CLIC 2020 professional valid — 41 images, RGB8, 91.5 Mpx, 274.4 MB


| Codec | Bytes | bpp | vs PNG | vs J2K | enc s | enc MP/s | dec s | dec MP/s | ok/total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| fNBLI 0.4 upstream (g++) | 91647078 | 8.0171 | -29.8% | -8.84% | 1.81 | 50.5 | 1.16 | 78.5 | 41/41 |
| fNBLI 0.4 fork (g++) | 91647078 | 8.0171 | -29.8% | -8.84% | 1.29 | 70.6 | 1.25 | 73.0 | 41/41 |
| fNBLI 0.4 fork (clang) | 91647078 | 8.0171 | -29.8% | -8.84% | 1.07 | 85.6 | 1.05 | 87.4 | 41/41 |
| JPEG XL -e7 | 91842620 | 8.0342 | -29.7% | -8.65% | 48.09 | 1.9 | 9.68 | 9.5 | 41/41 |
| pyr53 -s -t 0 | 98516248 | 8.6180 | -24.6% | -2.01% | 0.63 | 146.0 | 0.58 | 156.8 | 41/41 |
| pyr53 -t 0 | 98916068 | 8.6529 | -24.3% | -1.61% | 0.61 | 150.5 | 0.50 | 182.3 | 41/41 |
| pyr53 -t 1024 | 99048997 | 8.6646 | -24.2% | -1.48% | 0.63 | 145.9 | 0.52 | 174.8 | 41/41 |
| HALIC 0.7.2 | 100229433 | 8.7678 | -23.3% | -0.31% | 0.52 | 175.8 | 1.07 | 85.2 | 41/41 |
| PALIC-2 .pln | 100498936 | 8.7914 | -23.1% | -0.04% | 0.59 | 154.5 | 0.64 | 142.7 | 41/41 |
| OpenJPEG J2K 5/3 | 100537413 | 8.7948 | -23.0% | +0.00% | 15.56 | 5.9 | 13.38 | 6.8 | 41/41 |
| WebP lossless | 100687492 | 8.8079 | -22.9% | +0.15% | 37.34 | 2.4 | 18.76 | 4.9 | 41/41 |
| PALIC 1.0 | 103070064 | 9.0163 | -21.1% | +2.52% | 1.23 | 74.4 | 1.36 | 67.4 | 41/41 |
| HALIC 0.7.2 FAST | 105068040 | 9.1911 | -19.6% | +4.51% | 0.38 | 243.8 | 1.04 | 87.6 | 41/41 |
| OpenJPH HTJ2K | 107851533 | 9.4346 | -17.4% | +7.28% | 1.54 | 59.2 | 0.83 | 110.2 | 41/41 |
| JPEG XL -e1 | 113251585 | 9.9070 | -13.3% | +12.65% | 0.40 | 227.1 | 1.67 | 54.9 | 41/41 |
| PNG optipng -o2 | 130619557 | 11.4263 | +0.0% | +29.92% | 167.07 | 0.5 | 1.34 | 68.4 | 41/41 |

**Every row verified pixel-exact: 24/24, 24/24 and 41/41.** HALIC's known decode defect
(5 of 24 gray Kodak images on 0.7.2) did not reproduce here with these builds — if it does on
yours, the row shows e.g. `19/24¹` and the failures are listed under the table instead of
aborting the run.

### Reading the numbers

* **On the full CLIC 2021 set (585 images)** `pyr53 -t 0` lands 1.42% under OpenJPEG J2K and
  24.2% under PNG while decoding at 192 MP/s — **27.8x the J2K decoder** and **2.2x HALIC
  0.7.2**. Only `JPEG XL -e7` and `fNBLI` are smaller (7.4% and 7.9% vs pyr53); `fNBLI` needs
  15.9 s to encode, `JPEG XL -e7` needs 714 s — 78x what `pyr53` requires.
* **On RGB photos** `pyr53` is the best *practical* all-round encoder: 1.4% smaller than
  PALIC-2 and 1.5% smaller than HALIC at 108–154 MP/s encode and 111–184 MP/s decode — an
  order of magnitude faster than WebP, JPEG XL or J2K at comparable or better density.
* **The fork paid off twice.** The three `fNBLI` rows are byte-identical and differ only in
  speed: upstream g++ 26.8/17.3 s, our fork with g++ 19.3/18.7 s, our fork with clang
  16.0/15.4 s — i.e. the faster rANS encoder is worth 1.39x on encode and clang another 1.21x,
  together **1.68x faster than upstream** at exactly the same bytes.
* **On Gray8** `pyr53` beats PNG by only 2.7% and loses to PALIC-2, J2K, WebP and JXL-e7 —
  gray is the weak spot of the 5/3 + QUADCTX design.
* **Tiling is nearly free**: `-t 1024` costs +0.1–0.2% bytes and nothing in speed, and buys
  random access.
* `-s` (strong) is worth 0.2–0.4% of bytes for ~4% encode speed.
* **Timing caveats**: each file is a separate process, so on 24 small Kodak images the 0.3 ms
  process start is ~10-15% of the measured encode time for the fast codecs — compare MP/s on the
  41-image CLIC set, not on Kodak. Numbers are warm-cache; a cold-cache CLI decode is
  dominated by page faults (the hugepages finding in `pyr53`'s history) and is 30–40% slower.

---

## <span id="FormatList">Format List</span>

What each row of the results tables actually is. Upstream keys codecs off `./codec/<NAME>/`;
here every binary is resolved from `BIN_DIR` first, then `PATH`, and **no binaries are committed**
(see [Getting the binaries](#getting-the-binaries)). `✅` / `❌` = supported / not supported.

| Name | Spec / Author | in this benchmark | open source? | Gray8? | RGB8? |
| :--- | :---: | :--- | :---: | :---: | :---: |
| [**pyr53**](https://github.com/vovach777/pyr53) | **this lab** (vovach777), MIT | `pyr53` — built from source, clang++ 21.1.8 `-O3 -march=x86-64-v3` | ✅ | ✅ | ✅ |
| [**PALIC**](https://github.com/vovach777/palic) 1.0 | **this lab** (vovach777), MIT | `palic` — clang++ 21.1.8 `-march=x86-64-v3`; adaptive per-tile histograms, no trained tables | ✅ | ❌ | ✅ |
| [**PALIC-2**](https://github.com/vovach777/clic-palic2) v2.0 | **this lab** (vovach777) | `palic-2-linux-x86_64-v3` (`-march=x86-64-v3`, static) | ✅ | ✅ | ✅ |
| [**fNBLI**](https://github.com/vovach777/fNBLI) v0.4 *(3)* | [X.Wang](https://github.com/WangXuan95) | three rows: `fNBLI-upstream-gcc`, `fNBLI-fork-gcc`, `fNBLI-fork-clang` — upstream vs this lab's fork, g++ vs clang *(1)* | ✅ | ✅ | ✅ |
| [**HALIC**](https://github.com/Hakan-Abbas/HALIC-High-Availability-Lossless-Image-Compression-/releases/tag/0.7.2) 0.7.2 | [Hakan Abbas](https://github.com/Hakan-Abbas) | `HALIC_{ENCODE,DECODE}[_FAST]_0.7.2_ST_x64_avx2_Linux_Static` *(2)* | ❌ | ✅ | ✅ |
| [**OpenJPEG J2K**](https://github.com/uclouvain/openjpeg) 2.4.0 | ISO/IEC 15444-1 | `opj_compress` / `opj_decompress -threads 1` | ✅ | ✅ | ✅ |
| [**OpenJPH HTJ2K**](https://github.com/aous72/OpenJPH) | ISO/IEC 15444-15 | `ojph_compress` / `ojph_expand` | ✅ | ✅ | ✅ |
| [**WebP**](https://developers.google.com/speed/webp/docs/riff_container) lossless | Google | `cwebp -lossless -q 100` / `dwebp` | ✅ | ✅ | ✅ |
| [**JPEG XL**](https://github.com/libjxl/libjxl) -e1 / -e7 | ISO/IEC 18181 | `cjxl -d 0` / `djxl`, `--num_threads=0` | ✅ | ✅ | ✅ |
| [**PNG**](https://optipng.sourceforge.net/) (optipng -o2) | [RFC 2083](https://www.rfc-editor.org/rfc/rfc2083.html) | Pillow `save(PNG)` + `optipng -o2`, decoded via Pillow | ✅ | ✅ | ✅ |

> *(1)*: fNBLI **requires AVX2**. The fork checks for it in a constructor that runs before any
> AVX2 code and, on a CPU without AVX2, prints `fNBLI: this CPU does not support AVX2, which
> fNBLI requires. Use NBLI (scalar) instead.` and exits with code 2 — no `SIGILL`. Upstream does
> not compile with clang and on Linux needs the `upng.h` → `uPNG.h` case fix, hence the g++ rows;
> upstream still dies on `SIGILL` there, which is one more reason the fork is what we ship.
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
