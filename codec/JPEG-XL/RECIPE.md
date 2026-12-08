# JPEG XL 0.13.0
- Source: https://github.com/libjxl/libjxl/releases/tag/v0.13.0 (static Linux binaries)
- License: BSD-3-Clause (libjxl)
- Linux: Ubuntu 22.04 has no package, so untar the static release:
  ```
  curl -LO https://github.com/libjxl/libjxl/releases/download/v0.13.0/jxl-linux-x86_64-static.tar.lz
  lzip -d -c jxl-linux-x86_64-static.tar.lz | tar xf -    # tools/cjxl, tools/djxl
  ```
  (`source.txt` in this folder references v0.9.0, the version upstream used; the bench uses 0.13.0.)
- Bench row(s): `JPEG XL -e1`, `JPEG XL -e7` (Gray8 + RGB8)
- CLI used by RunBenchmark.py:
  - enc: `cjxl <in.pnm> <out.jxl> -d 0 -e <1|7> --num_threads=0`
  - dec: `djxl <out.jxl> <out.pnm> --num_threads=0 --quiet`
