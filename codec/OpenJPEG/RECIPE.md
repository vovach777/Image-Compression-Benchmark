# OpenJPEG / JPEG 2000 Part-1 (5/3 reversible) 2.4.0
- Source: https://github.com/uclouvain/openjpeg ; package `libopenjp2-tools`
- License: BSD-2-Clause
- Linux: `sudo apt-get install -y libopenjp2-tools` (Ubuntu 22.04 ships 2.4.0)
- Bench row(s): `OpenJPEG J2K 5/3` (Gray8 + RGB8), single-threaded via `-threads 1`
- CLI used by RunBenchmark.py:
  - enc: `opj_compress -i <in.pnm> -o <out.j2k> -threads 1` (lossless 5/3 is the default)
  - dec: `opj_decompress -i <out.j2k> -o <out.pnm> -threads 1`
