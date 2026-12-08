# PALIC-2 2.0
- Source: https://github.com/vovach777/clic-palic2 — sources under `codec/palic-2`,
  snapshot `plt2@ctx5 5569faa`
- License: see the repository (`codec/palic-2`)
- Linux: clang, AVX2, static:
  ```
  git clone --filter=blob:none --sparse https://github.com/vovach777/clic-palic2 && cd clic-palic2
  git sparse-checkout set codec/palic-2 && cd codec/palic-2
  # compile third_party/fse/*.c and palic-2/palic2.cpp with clang
  #   -O3 -Wno-psabi -march=x86-64-v3 -DFSEU16_MAX_SYMBOL_VALUE=1023 -DPLN_SSE
  # then link statically into palic-2-linux-x86_64-v3
  ```
  A prebuilt `codec/bin/palic-2-linux-x86_64-v3` ships in the same repository.
- Bench row(s): `PALIC-2 .pln` (Gray8 + RGB8). Its FSE tables are carried per tile inside the
  `.pln` file, so it is not covered by the "no tables trained on CLIC train" rule.
- CLI used by RunBenchmark.py:
  - enc: `palic-2-linux-x86_64-v3 c <in.pnm> <out.pln>`
  - dec: `palic-2-linux-x86_64-v3 d <out.pln> <out.pnm>`
