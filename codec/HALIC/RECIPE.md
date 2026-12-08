# HALIC 0.7.2
- Source: https://github.com/Hakan-Abbas/HALIC-High-Availability-Lossless-Image-Compression/releases/tag/0.7.2
- License: **closed-source binary, not redistributed here**
- Linux: download the author's static Linux x64 AVX2 builds and put them in `codec/bin/`:
  - `HALIC_ENCODE_0.7.2_ST_x64_avx2_Linux_Static`
  - `HALIC_DECODE_0.7.2_ST_x64_avx2_Linux_Static`
  - `HALIC_ENCODE_FAST_0.7.2_ST_x64_avx2_Linux_Static`
  - `HALIC_DECODE_FAST_0.7.2_ST_x64_avx2_Linux_Static`
  The Windows `HALIC072*.exe` files that upstream shipped were removed from this repo.
- Bench row(s): `HALIC 0.7.2`, `HALIC 0.7.2 FAST` (Gray8 + RGB8). Known decode defect on some
  builds (reported as `ok/total` < 1, listed under the table).
- CLI used by RunBenchmark.py:
  - enc: `HALIC_ENCODE[_FAST]_0.7.2... <in.pnm> <out.halic>`
  - dec: `HALIC_DECODE[_FAST]_0.7.2... <out.halic> <out.pnm>`
