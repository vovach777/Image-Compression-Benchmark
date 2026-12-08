# PNG baseline — Pillow + optipng 0.7.7
- Source: https://optipng.sourceforge.net/ ; encoders via Pillow
- License: Zlib (optipng), HPND (Pillow)
- Linux: `sudo apt-get install -y optipng` (Ubuntu 22.04 ships 0.7.7) + `pip install Pillow`
- Bench row(s): `PNG optipng -o2` (Gray8 + RGB8) — the universal baseline
- CLI used by RunBenchmark.py:
  - enc: Pillow `Image.save(<tmp>.png)`, then `optipng -o2 -quiet -force -out <out.png> <tmp>.png`
  - dec: Pillow `Image.open(<out.png>)`
