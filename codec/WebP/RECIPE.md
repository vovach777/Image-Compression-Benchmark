# WebP lossless 1.2.2
- Source: https://chromium.googlesource.com/webm/libwebp ; package `webp`
- License: BSD-3-Clause
- Linux: `sudo apt-get install -y webp` (Ubuntu 22.04 ships 1.2.2)
- Bench row(s): `WebP lossless` (Gray8 + RGB8). Single-threaded on purpose: `-mt` is **not** used.
- CLI used by RunBenchmark.py:
  - enc: `cwebp -lossless -q 100 <in.pnm> -o <out.webp>`
  - dec: `dwebp <out.webp> -o <out.pnm>`
