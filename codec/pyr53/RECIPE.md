# pyr53 1.0
- Source: https://github.com/vovach777/pyr53, commit `f7d1852` (the 2026-12-02 run; the repo has
  since advanced to `3ca28cb`, a UB-hygiene fix with byte-identical streams)
- License: MIT
- Linux: build with clang and AVX2 (`-march=x86-64-v3`, not `-march=native`):
  ```
  git clone https://github.com/vovach777/pyr53 && cd pyr53
  make CC=clang CXX=clang++ OPT="-O3 -march=x86-64-v3" -j
  make CC=clang CXX=clang++ OPT="-O3 -march=x86-64-v3" test   # 673 checks
  ```
  (pass `CC`/`CXX` on the command line: `CXX ?= g++` in the Makefile does not override make's
  built-in `CXX`, so otherwise g++ is used silently)
- Bench row(s): `pyr53 -t 0`, `pyr53 -s -t 0`, `pyr53 -t 1024` (Gray8 + RGB8)
- CLI used by RunBenchmark.py:
  - enc: `pyr53 enc [flags] <in.pnm> <out.p53>`
  - dec: `pyr53 dec <out.p53> <out.pnm>`
