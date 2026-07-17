#!/usr/bin/env python3
"""Create color and gray-scale contact sheets from rendered PDF pages."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def build_contact_sheet(image_dir: Path, output: Path, grayscale_output: Path, columns: int = 2) -> dict:
    try:
        from PIL import Image, ImageDraw, ImageOps
    except ImportError as exc:
        raise RuntimeError("Pillow is required for contact-sheet generation") from exc

    files = sorted(image_dir.glob("page-*.png"))
    if not files:
        raise RuntimeError(f"No page PNGs found in {image_dir}")
    thumb_w, thumb_h = 420, 594
    cell_w, cell_h = 440, 630
    cells = []
    gray_cells = []
    for file in files:
        image = Image.open(file).convert("RGB")
        image.thumbnail((thumb_w, thumb_h))
        cell = Image.new("RGB", (cell_w, cell_h), "white")
        cell.paste(image, ((cell_w - image.width) // 2, 24))
        ImageDraw.Draw(cell).text((8, 6), file.stem, fill="black")
        cells.append(ImageOps.expand(cell, border=1, fill="gray"))
        gray = ImageOps.grayscale(image).convert("RGB")
        gray_cell = Image.new("RGB", (cell_w, cell_h), "white")
        gray_cell.paste(gray, ((cell_w - gray.width) // 2, 24))
        ImageDraw.Draw(gray_cell).text((8, 6), file.stem, fill="black")
        gray_cells.append(ImageOps.expand(gray_cell, border=1, fill="gray"))

    rows = (len(cells) + columns - 1) // columns
    sheet = Image.new("RGB", (columns * (cell_w + 2), rows * (cell_h + 2)), (232, 232, 232))
    gray_sheet = Image.new("RGB", sheet.size, (232, 232, 232))
    for index, cell in enumerate(cells):
        x = (index % columns) * (cell_w + 2)
        y = (index // columns) * (cell_h + 2)
        sheet.paste(cell, (x, y))
        gray_sheet.paste(gray_cells[index], (x, y))
    output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output)
    gray_sheet.save(grayscale_output)
    return {"pages": len(files), "color": str(output), "grayscale": str(grayscale_output)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image_dir", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("grayscale_output", type=Path)
    args = parser.parse_args()
    try:
        report = build_contact_sheet(args.image_dir, args.output, args.grayscale_output)
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

