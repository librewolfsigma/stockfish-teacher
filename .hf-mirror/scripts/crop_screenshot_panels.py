#!/usr/bin/env python3
"""Systematic panel crops across the 119 Chessigma screenshots.

Right panel (tabs + coach card + PV list + human-stats): every 4th file,
2x3 grids.  Move strip: every 20th file, stacked.  Output in
.downloads/crops/ so the full surface can be studied within the
image-read budget."""
from __future__ import annotations

import glob
import os
from PIL import Image, ImageDraw

SRC = "/home/z/my-project/.downloads/screenshots_extract/*.png"
OUT = "/home/z/my-project/.downloads/crops"
os.makedirs(OUT, exist_ok=True)

RIGHT = (1470, 60, 1910, 660)   # tabs, coach card, PVs, human stats
STRIP = (440, 945, 1330, 1015)  # move chips + nav buttons

files = sorted(glob.glob(SRC))

# --- right-panel sheets: every 4th file, 2 cols x 3 rows -------------
sampled = files[::4]
CELL_W = RIGHT[2] - RIGHT[0] + 8
CELL_H = RIGHT[3] - RIGHT[1] + 26
per_sheet = 6
for sheet_no in range((len(sampled) + per_sheet - 1) // per_sheet):
    chunk = sampled[sheet_no * per_sheet:(sheet_no + 1) * per_sheet]
    sheet = Image.new("RGB", (2 * CELL_W, 3 * CELL_H), "#202020")
    draw = ImageDraw.Draw(sheet)
    for i, path in enumerate(chunk):
        img = Image.open(path).crop(RIGHT)
        x = (i % 2) * CELL_W
        y = (i // 2) * CELL_H
        sheet.paste(img, (x + 4, y + 26))
        idx = files.index(path) + 1
        draw.text((x + 6, y + 6),
                  f"#{idx} {os.path.basename(path)[22:-4]}",
                  fill="#ffe066")
    out = f"{OUT}/right_{sheet_no + 1}.png"
    sheet.save(out)
    print(out, len(chunk), "panels")

# --- move-strip sheet: every 20th file, stacked ----------------------
strip_files = files[::20]
W = STRIP[2] - STRIP[0]
H = STRIP[3] - STRIP[1]
sheet = Image.new("RGB", (W + 8, len(strip_files) * (H + 26)), "#202020")
draw = ImageDraw.Draw(sheet)
for i, path in enumerate(strip_files):
    img = Image.open(path).crop(STRIP)
    y = i * (H + 26)
    sheet.paste(img, (4, y + 26))
    idx = files.index(path) + 1
    draw.text((6, y + 6), f"#{idx} {os.path.basename(path)[22:-4]}",
              fill="#ffe066")
out = f"{OUT}/strips.png"
sheet.save(out)
print(out, len(strip_files), "strips")
