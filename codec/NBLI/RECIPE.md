# fNBLI 0.4 / NBLI 0.4
- Source: upstream https://github.com/WangXuan95/NBLI (`6561fc8`); this lab's fork
  https://github.com/vovach777/fNBLI (`bae8fc8`)
- License: see the upstream repository
- Linux: the fork builds with clang or g++, static:
  ```
  git clone https://github.com/vovach777/fNBLI && cd fNBLI     # main = bae8fc8
  make clean && make CC=clang CXX=clang++ ARCH=-march=x86-64-v3 STATIC=1 build/fNBLI
  make clean && make CXX=g++ ARCH=-mavx2 STATIC=1 build/fNBLI
  ```
  Upstream does **not** compile with clang, and on case-sensitive filesystems needs
  `ln -sf uPNG.h src/imageio/uPNG/upng.h` (the code includes `"upng.h"`), then:
  ```
  git clone https://github.com/WangXuan95/NBLI && cd NBLI && git checkout 6561fc8
  ln -sf uPNG.h src/imageio/uPNG/upng.h
  g++ -O3 -mavx2 -static -std=c++17 -x c++ -I src/imageio/uPNG \
      src/fNBLI/main.cpp src/fNBLI/fNBLI.cpp src/imageio/*.c src/imageio/uPNG/uPNG.c \
      -o fNBLI-upstream-gcc
  ```
  **AVX2 is required.** The fork checks for it in a constructor that runs before any AVX2 code and
  exits with code 2 and a message on a CPU without AVX2; upstream dies on `SIGILL` there.
  Do **not** use the old `NBLI*.exe` / `fNBLI.exe` that upstream used to ship (removed from this
  repo together with the other binaries).
- Bench row(s): `fNBLI 0.4 upstream (g++)`, `fNBLI 0.4 fork (g++)`, `fNBLI 0.4 fork (clang)` —
  all three produce byte-identical streams (Gray8 + RGB8)
- CLI used by RunBenchmark.py:
  - enc: `fNBLI <in.pnm> -o <out.fnbli>` (CLI-compatible with upstream's `-f` form)
  - dec: `fNBLI <out.fnbli> -o <out.pnm>`
