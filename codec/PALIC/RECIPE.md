# PALIC 1.0
- Source: https://github.com/vovach777/palic, commit `823f804`
- License: MIT
- Linux: clang, AVX2:
  ```
  git clone https://github.com/vovach777/palic && cd palic
  cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=clang++ -DLLR_ARCH=x86-64-v3
  cmake --build build --target palic
  ```
- Bench row(s): `PALIC 1.0` — **RGB8 only** (P6). It rejects PGM (`only binary PPM (P6) is
  supported`), so it has no row on the Gray8 dataset.
- CLI used by RunBenchmark.py:
  - enc: `palic c <in.ppm> <out.lrn> -t 1`
  - dec: `palic d <out.lrn> <out.ppm> -t 1`
