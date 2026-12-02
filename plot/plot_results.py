#!/usr/bin/env python3
"""
Generate WangXuan95-style two-panel (Compression time vs Size, Decompression time vs Size)
Pareto plots from Markdown benchmark tables in results/*.md.

Usage:
    python3 plot/plot_results.py \
        --input results/2026-12-02_clic2021_585_ryzen9900x.md \
        --output plot/CLIC2021.png
"""

import argparse
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, FixedFormatter


# Codec family visual style (matching upstream WangXuan95 color/marker conventions)
FAMILIES = [
    ("pyr53",        {"color": "#0055FF", "marker": "o", "ms": 9.5, "ls": "--", "lw": 1.6, "zorder": 6}),
    ("PALIC-2",      {"color": "#9B1FE8", "marker": "H", "ms": 9.0, "ls": "--", "lw": 1.2, "zorder": 5}),
    ("HALIC 0.7.2",  {"color": "#111111", "marker": "p", "ms": 9.5, "ls": "--", "lw": 1.2, "zorder": 5}),
    ("JPEG XL",      {"color": "#008000", "marker": "s", "ms": 8.5, "ls": "--", "lw": 1.2, "zorder": 4}),
    ("OpenJPEG J2K", {"color": "#C45C5C", "marker": "^", "ms": 9.0, "ls": "--", "lw": 1.2, "zorder": 4}),
    ("OpenJPH HTJ2K",{"color": "#B5A800", "marker": "s", "ms": 8.5, "ls": "--", "lw": 1.2, "zorder": 4}),
    ("WebP lossless",{"color": "#00B0C4", "marker": "v", "ms": 9.0, "ls": "--", "lw": 1.2, "zorder": 4}),
    ("PNG optipng",  {"color": "#EE1111", "marker": "D", "ms": 8.5, "ls": "--", "lw": 1.2, "zorder": 4}),
    ("fNBLI",        {"color": "#E86A00", "marker": "X", "ms": 9.0, "ls": "--", "lw": 1.2, "zorder": 5}),
    ("PALIC",        {"color": "#C2185B", "marker": "P", "ms": 8.5, "ls": "--", "lw": 1.2, "zorder": 5}),
]


def classify_family(codec_name: str) -> str:
    low = codec_name.lower()
    if low.startswith("pyr53"):
        return "pyr53"
    if low.startswith("palic-2"):
        return "PALIC-2"
    if low.startswith("palic"):
        return "PALIC"
    if low.startswith("halic"):
        return "HALIC 0.7.2"
    if low.startswith("jpeg xl") or low.startswith("jxl"):
        return "JPEG XL"
    if low.startswith("openjpeg"):
        return "OpenJPEG J2K"
    if low.startswith("openjph"):
        return "OpenJPH HTJ2K"
    if low.startswith("webp"):
        return "WebP lossless"
    if low.startswith("png"):
        return "PNG optipng"
    if low.startswith("fnbli"):
        return "fNBLI"
    return codec_name


def short_label(codec_name: str) -> str:
    repl = {
        "pyr53 -s -t 0": "pyr53 -s",
        "pyr53 -t 0": "pyr53",
        "pyr53 -t 1024": "pyr53 -t1024",
        "PALIC-2 .pln": "PALIC-2",
        "PALIC 1.0": "PALIC",
        "fNBLI 0.4 upstream (g++)": "fNBLI upstream",
        "fNBLI 0.4 fork (g++)": "fNBLI fork g++",
        "fNBLI 0.4 fork (clang)": "fNBLI fork clang",
        "HALIC 0.7.2": "HALIC",
        "HALIC 0.7.2 FAST": "HALIC FAST",
        "OpenJPEG J2K 5/3": "OpenJPEG J2K",
        "OpenJPH HTJ2K": "OpenJPH",
        "WebP lossless": "WebP",
        "JPEG XL -e1": "JXL -e1",
        "JPEG XL -e7": "JXL -e7",
        "PNG optipng -o2": "PNG (optipng -o2)",
    }
    return repl.get(codec_name, codec_name)


def parse_markdown_table(md_path: Path, section: str | None = None):
    """Parse the first Markdown benchmark table (or the one under `### <section>`)."""
    text = md_path.read_text(encoding="utf-8")
    if section:
        chunks = re.split(r"(?m)^### ", text)
        for chunk in chunks[1:]:
            head = chunk.splitlines()[0].strip() if chunk.splitlines() else ""
            if head.lower().startswith(section.lower()):
                text = "### " + chunk
                break
        else:
            raise SystemExit(f"Section {section!r} not found in {md_path}")
    title = ""
    rows = []
    headers = None

    for line in text.splitlines():
        s = line.strip()
        if not title and s.startswith("### "):
            title = s[4:].strip()
        elif not title and s.startswith("# "):
            title = s[2:].strip()

        if not s.startswith("|"):
            if rows:
                break
            continue

        cells = [c.strip().strip("*") for c in s.strip("|").split("|")]
        if all(re.fullmatch(r"[-: ]+", c) for c in cells):
            continue
        if headers is None:
            headers = [c.lower() for c in cells]
            continue

        col = dict(zip(headers, cells))
        if "codec" not in col or "bytes" not in col or "enc s" not in col or "dec s" not in col:
            continue
        try:
            bytes_val = int(col["bytes"].replace(",", "").replace(" ", ""))
            enc_s = float(col["enc s"])
            dec_s = float(col["dec s"])
        except ValueError:
            continue

        rows.append({
            "codec": col["codec"].strip("`"),
            "bytes": bytes_val,
            "size_mb": bytes_val / 1e6,
            "enc_s": enc_s,
            "dec_s": dec_s,
        })

    return title, rows


def power_of_two_ticks(vmin: float, vmax: float):
    ticks = []
    v = 1.0
    while v > vmin:
        v /= 2.0
    while v < vmin * 0.75:
        v *= 2.0
    # Use step of 4x (matching upstream 16, 64, 256, 1024, 4096) when span is wide, else 2x
    span = vmax / max(vmin, 1e-6)
    mult = 4.0 if span > 120 else 2.0
    # Start on a clean power of 2
    p = 1.0
    while p * 2.0 <= vmin:
        p *= 2.0
    if mult == 4.0 and p in (2.0, 8.0, 32.0):
        p *= 2.0
    t = p
    while t <= vmax * 1.6:
        if t >= vmin * 0.6:
            ticks.append(t)
        t *= mult
    return ticks


# Label offset tables (dx, dy in points, ha, va), one set per dataset shape.
CLIC_ENC_OFFSETS = {
        "pyr53 -s -t 0":    (10, -10, "left",  "top"),
        "pyr53 -t 0":       (11,  -1, "left",  "center"),
        "pyr53 -t 1024":    (11,   8, "left",  "bottom"),
        "PALIC-2 .pln":     (0,   11, "center","bottom"),
        "HALIC 0.7.2":      (-10, -2, "right", "center"),
        "HALIC 0.7.2 FAST": (9,    4, "left",  "bottom"),
        "OpenJPEG J2K 5/3": (0,  -14, "center","top"),
        "OpenJPH HTJ2K":    (9,    2, "left",  "center"),
        "WebP lossless":    (0,   10, "center","bottom"),
        "JPEG XL -e1":      (9,    4, "left",  "bottom"),
        "JPEG XL -e7":      (0,  -14, "center","top"),
        "PNG optipng -o2":  (-10, -2, "right", "center"),
        "PALIC 1.0":        (10, -2, "left",  "center"),
        "fNBLI 0.4 fork (clang)":    (-2, -16, "center","top"),
        "fNBLI 0.4 fork (g++)":      (0,   15, "center","bottom"),
        "fNBLI 0.4 upstream (g++)":  (12,   0, "left",  "center"),
}
CLIC_DEC_OFFSETS = {
        "pyr53 -s -t 0":    (6,  -13, "left",  "top"),
        "pyr53 -t 0":       (-10,  0, "right", "center"),
        "pyr53 -t 1024":    (-4,  13, "right", "bottom"),
        "PALIC-2 .pln":     (0,   11, "center","bottom"),
        "HALIC 0.7.2":      (10,  -2, "left",  "center"),
        "HALIC 0.7.2 FAST": (10,   3, "left",  "bottom"),
        "OpenJPEG J2K 5/3": (-9,   0, "right", "center"),
        "OpenJPH HTJ2K":    (9,    2, "left",  "center"),
        "WebP lossless":    (-8,   8, "right", "bottom"),
        "JPEG XL -e1":      (9,    3, "left",  "center"),
        "JPEG XL -e7":      (0,  -14, "center","top"),
        "PNG optipng -o2":  (9,    0, "left",  "center"),
        "PALIC 1.0":        (10,  -6, "left",  "center"),
        "fNBLI 0.4 fork (clang)":    (-4, -16, "center","top"),
        "fNBLI 0.4 upstream (g++)":  (0,   15, "center","bottom"),
        "fNBLI 0.4 fork (g++)":      (13,   -2, "left",  "center"),
}
GRAY_ENC_OFFSETS = {
    "pyr53 -s -t 0":    (10,  -9, "left",  "top"),
    "pyr53 -t 0":       (11,   2, "left",  "center"),
    "pyr53 -t 1024":    (-4,  13, "right", "bottom"),
    "PALIC-2 .pln":     (-9,  -2, "right", "center"),
    "HALIC 0.7.2":      (-9,  -7, "right", "top"),
    "HALIC 0.7.2 FAST": (-9,   7, "right", "bottom"),
    "OpenJPEG J2K 5/3": (-9,  -8, "right", "top"),
    "OpenJPH HTJ2K":    (9,    2, "left",  "center"),
    "WebP lossless":    (0,   11, "center","bottom"),
    "JPEG XL -e1":      (9,    3, "left",  "center"),
    "JPEG XL -e7":      (0,  -13, "center","top"),
    "PNG optipng -o2":  (0,   11, "center","bottom"),
    "fNBLI 0.4 fork (clang)":    (0,  -16, "center","top"),
    "fNBLI 0.4 upstream (g++)":  (11,   0, "left",  "center"),
    "fNBLI 0.4 fork (g++)":      (0,    15, "center","bottom"),
}
GRAY_DEC_OFFSETS = {
    "pyr53 -s -t 0":    (10, -10, "left",  "top"),
    "pyr53 -t 0":       (11,   3, "left",  "center"),
    "pyr53 -t 1024":    (-4,  13, "right", "bottom"),
    "PALIC-2 .pln":     (-9,   0, "right", "center"),
    "HALIC 0.7.2":      (-9,  -9, "right", "top"),
    "HALIC 0.7.2 FAST": (13,  15, "left",  "bottom"),
    "OpenJPEG J2K 5/3": (-9,   0, "right", "center"),
    "OpenJPH HTJ2K":    (9,    2, "left",  "center"),
    "WebP lossless":    (0,   11, "center","bottom"),
    "JPEG XL -e1":      (9,    3, "left",  "center"),
    "JPEG XL -e7":      (0,  -13, "center","top"),
    "PNG optipng -o2":  (16,  -13, "left",  "top"),
    "fNBLI 0.4 fork (clang)":    (0,   -15, "center","top"),
    "fNBLI 0.4 upstream (g++)":  (0,    13, "center","bottom"),
    "fNBLI 0.4 fork (g++)":      (11,   -6, "left",  "top"),
}
OFFSET_SETS = {"clic": (CLIC_ENC_OFFSETS, CLIC_DEC_OFFSETS),
               "gray": (GRAY_ENC_OFFSETS, GRAY_DEC_OFFSETS)}


def draw_plot(title: str, rows, out_path: Path, footnote: str = "",
              offsets_set: str = "clic", legend_outside: bool = False):
    fig, axes = plt.subplots(1, 2, figsize=(15.0, 8.2), sharey=True)

    # Group rows by family
    grouped = {}
    for r in rows:
        fam = classify_family(r["codec"])
        grouped.setdefault(fam, []).append(r)

    # Per-point label offsets (dx, dy in points, ha, va) tuned per dataset
    enc_offsets, dec_offsets = OFFSET_SETS.get(offsets_set, OFFSET_SETS["clic"])

    panels = [
        (axes[0], "enc_s", "Compression time (s)",   enc_offsets, "center right", 0.58, 1.65),
        (axes[1], "dec_s", "Decompression time (s)", dec_offsets, "upper right",  0.46, 1.65),
    ]

    all_sizes = [r["size_mb"] for r in rows]
    span = max(all_sizes) - min(all_sizes)
    pad = max(span * 0.22, 0.04 * max(all_sizes))
    ymin = min(all_sizes) - pad
    ymax = max(all_sizes) + pad
    if ymin < 0:
        ymin = 0.0

    for ax, xkey, xlabel, offsets, leg_loc, xpad_l, xpad_r in panels:
        xs_all = [r[xkey] for r in rows]
        xmin = min(xs_all) * xpad_l
        xmax = max(xs_all) * xpad_r

        for fam, style in FAMILIES:
            pts = grouped.get(fam)
            if not pts:
                continue
            pts_sorted = sorted(pts, key=lambda r: r[xkey])
            xs = [p[xkey] for p in pts_sorted]
            ys = [p["size_mb"] for p in pts_sorted]
            if len(pts_sorted) > 1:
                ax.plot(xs, ys, color=style["color"], linestyle=style["ls"],
                        linewidth=style["lw"], zorder=style["zorder"] - 1)
            ax.plot(xs, ys, color=style["color"], marker=style["marker"],
                    markersize=style["ms"], linestyle="None",
                    markeredgecolor="white", markeredgewidth=0.6,
                    label=fam, zorder=style["zorder"])

            for p in pts_sorted:
                dx, dy, ha, va = offsets.get(p["codec"], (8, 4, "left", "bottom"))
                fw = "bold" if fam == "pyr53" else "normal"
                tc = "#0033AA" if fam == "pyr53" else "#222222"
                ax.annotate(
                    short_label(p["codec"]),
                    (p[xkey], p["size_mb"]),
                    xytext=(dx, dy),
                    textcoords="offset points",
                    fontsize=8.5,
                    fontweight=fw,
                    color=tc,
                    ha=ha,
                    va=va,
                    zorder=8,
                )

        ax.set_xscale("log", base=2)
        ax.set_xlim(xmin, xmax)
        ax.set_ylim(ymin, ymax)

        ticks = power_of_two_ticks(xmin, xmax)
        ax.xaxis.set_major_locator(FixedLocator(ticks))
        ax.xaxis.set_major_formatter(FixedFormatter([f"{int(t) if t >= 1 else t:g}" for t in ticks]))
        ax.minorticks_off()

        ax.set_xlabel(xlabel, fontsize=14, labelpad=6)
        ax.grid(True, which="major", color="#BBBBBB", linewidth=0.75)
        ax.tick_params(axis="both", labelsize=12)
        if not legend_outside:
            ax.legend(loc=leg_loc, fontsize=9.5, frameon=True, framealpha=0.92, edgecolor="#CCCCCC")

    axes[0].set_ylabel("Compressed Size (MB)", fontsize=14, labelpad=6)
    axes[1].tick_params(axis="y", labelleft=True)

    suptitle = title if title else "Lossless Image Compression Benchmark"
    fig.suptitle(f"{suptitle}  (← faster, ↓ smaller)", fontsize=14, fontweight="bold", y=0.98)
    if legend_outside:
        handles, labels = axes[1].get_legend_handles_labels()
        fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, 0.006),
                   ncol=7, fontsize=9.5, frameon=True, framealpha=0.92, edgecolor="#CCCCCC")

    if footnote and legend_outside:
        fig.text(0.5, 0.098, footnote, ha="center", va="bottom", fontsize=8.6,
                 color="#555555", wrap=True)
        fig.tight_layout(rect=[0, 0.135, 1, 0.945], w_pad=2.2)
    elif footnote:
        fig.text(0.5, 0.010, footnote, ha="center", va="bottom", fontsize=8.6,
                 color="#555555", wrap=True)
        fig.tight_layout(rect=[0, 0.062, 1, 0.955], w_pad=2.2)
    else:
        fig.tight_layout(rect=[0, 0, 1, 0.955], w_pad=2.2)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    print(f"Saved {out_path} ({len(rows)} codecs)")


def main():
    ap = argparse.ArgumentParser(description="Plot lossless codec benchmark results.")
    ap.add_argument("--input", "-i", type=Path,
                    default=Path("results/2026-12-02_clic2021_585_ryzen9900x.md"),
                    help="Path to Markdown results file")
    ap.add_argument("--output", "-o", type=Path,
                    default=Path("plot/CLIC2021.png"),
                    help="Output PNG path")
    ap.add_argument("--title", "-t", type=str, default="",
                    help="Optional custom plot title")
    ap.add_argument("--footnote", "-f", type=str, default="",
                    help="Optional footnote line drawn under the panels")
    ap.add_argument("--offsets", type=str, default="clic",
                    help="Label offset set: clic | gray | none")
    ap.add_argument("--legend-outside", action="store_true",
                    help="Draw one shared legend under the panels instead of per-axes legends")
    ap.add_argument("--section", "-s", type=str, default="",
                    help="Pick the table under this '### heading' (for multi-dataset files)")
    args = ap.parse_args()

    title, rows = parse_markdown_table(args.input, args.section or None)
    if not rows:
        raise SystemExit(f"No benchmark rows parsed from {args.input}")
    draw_plot(args.title or title, rows, args.output, args.footnote,
              args.offsets, args.legend_outside)


if __name__ == "__main__":
    main()
