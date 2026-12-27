#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.13"
# dependencies = ["pillow>=12"]
# ///
"""Join labelled screenshots into a readable sheet for the design concept pick.

Usage: uv run scripts/dev/concept_sheet.py --out sheet.png "B1 Next skill card=b1.png" "B2 Four levels=b2.png" ...
Wide shots go two to a row, then phone shots three to a row, in the order given, each at one
width so text stays readable (Viktor, 2026-12-07: six shots in one row could not be read).
Capture the shots cropped to the part that changed, at full scale (`verify.md`).
uv installs Pillow on the first run.
"""

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

COLUMNS = {"wide": 2, "tall": 3}
CELL_WIDTH = {"wide": 1300, "tall": 600}
GAP = 32
LABEL_HEIGHT = 60


def load(spec: str) -> tuple[str, Image.Image]:
    label, _, path = spec.rpartition("=")
    if not label:
        raise SystemExit(f"Expected LABEL=path, got {spec!r}")
    return label, Image.open(Path(path)).convert("RGB")


def fitted(image: Image.Image, width: int) -> Image.Image:
    return image.resize((width, round(image.height * width / image.width)), Image.LANCZOS)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", required=True)
    parser.add_argument("shots", nargs="+", help="LABEL=path")
    args = parser.parse_args()

    shots: dict[str, list[tuple[str, Image.Image]]] = {"wide": [], "tall": []}
    for label, image in map(load, args.shots):
        kind = "wide" if image.width >= image.height else "tall"
        shots[kind].append((label, fitted(image, CELL_WIDTH[kind])))

    # Each grid row is (kind, its shots); a row is as tall as its tallest shot.
    rows = [
        (kind, items[i : i + COLUMNS[kind]])
        for kind, items in shots.items()
        for i in range(0, len(items), COLUMNS[kind])
    ]
    width = GAP + max(COLUMNS[kind] * (CELL_WIDTH[kind] + GAP) for kind, _ in rows)
    heights = [LABEL_HEIGHT + max(image.height for _, image in row) for _, row in rows]
    sheet = Image.new("RGB", (width, GAP + sum(h + GAP for h in heights)), "white")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=36)

    y = GAP
    for (kind, row), height in zip(rows, heights):
        x = GAP
        for label, image in row:
            draw.text((x, y + 8), label, fill="black", font=font)
            sheet.paste(image, (x, y + LABEL_HEIGHT))
            x += CELL_WIDTH[kind] + GAP
        y += height + GAP

    sheet.save(args.out)
    print(args.out)


if __name__ == "__main__":
    main()
