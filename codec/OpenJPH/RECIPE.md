# OpenJPH / HTJ2K (JPEG 2000 Part-15) 0.20
- Source: https://github.com/aous72/OpenJPH, commit `27f647d`
- License: BSD-2-Clause
- Linux:
  ```
  git clone https://github.com/aous72/OpenJPH && cd OpenJPH && git checkout 27f647d
  mkdir build && cd build && cmake .. -DCMAKE_BUILD_TYPE=Release && make -j
  ```
  Binary: `build/bin/ojph_compress`, `build/bin/ojph_expand`.
- Bench row(s): `OpenJPH HTJ2K` (Gray8 + RGB8), reversible
- Note: `ojph_compress` keys off the **file extension** and rejects `.pnm` ("unknown input file
  extension"); datasets must be named `.ppm` / `.pgm`. `example_image/*.pnm` has to be copied to
  `.ppm` for a dry run.
- CLI used by RunBenchmark.py:
  - enc: `ojph_compress -i <in.pnm> -o <out.j2k> -reversible true`
  - dec: `ojph_expand -i <out.j2k> -o <out.pnm>`
