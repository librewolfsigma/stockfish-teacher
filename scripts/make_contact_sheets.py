#!/usr/bin/env python3
"""Contact sheets for the Chessigma screenshot survey: 119 thumbs on 4
labeled grids so every screen can be identified before reading any
full-res image (image-read budget)."""
from __future__ import annotations

import glob
from PIL import Image, ImageDraw

FILES = sorted(glob.glob(
    "/home/z/my-project/.downloads/screenshots_extract/*.png"))
OUT = "/home/z/my-project/.downloads/sheets"

COLS, ROWS = 5, 6
CELL_W, CELL_H = 384, 232   # 1920x1032 -> 384x206 + 26px caption strip

import os
os.makedirs(OUT, exist_ok=True)

per_sheet = COLS * ROWS
for sheet_no in range((len(FILES) + per_sheet - 1) // per_sheet):
    chunk = FILES[sheet_no * per_sheet:(sheet_no + 1) * per_sheet]
    sheet = Image.new("RGB", (COLS * CELL_W, ROWS * CELL_H), "#202020")
    draw = ImageDraw.Draw(sheet)
    for i, path in enumerate(chunk):
        img = Image.open(path).resize((CELL_W, CELL_H - 26))
        x, y = (i % COLS) * CELL_W, (i // COLS) * CELL_H
        sheet.paste(img, (x, y + 26))
        label = f"#{sheet_no * per_sheet + i + 1} " + \
            os.path.basename(path).replace("Screenshot 2026-12-07 ", "")
        draw.text((x + 4, y + 6), label, fill="#ffe066")
    out = f"{OUT}/sheet_{sheet_no + 1}.png"
    sheet.save(out)
    print(out, len(chunk), "thumbs")
