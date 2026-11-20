"""Render the bundled-sequence figures using the original benchmark reports."""

import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from meteor_core.image_io import load_and_bin_raw_fast
from summarize import load_pairs, trail_coverage

CROP = (1510, 160, 1610, 280)
SIZE = (300, 360)
YELLOW = "#ffdb5a"
CYAN = "#53e4ff"
MAGENTA = "#ffaaed"


def crop(image, bounds):
    x0, y0, x1, y1 = bounds
    return image[y0:y1, x0:x1]


def gray(image, low, high, size=SIZE):
    scaled = np.clip((image.astype(np.float32) - low) / (high - low), 0, 1) * 255
    return (
        Image.fromarray(scaled.astype(np.uint8))
        .resize(size, Image.Resampling.NEAREST)
        .convert("RGB")
    )


def polarity(image, limit, size=SIZE):
    values = np.clip(image.astype(np.float32) / limit, -1, 1)
    zero = np.array((40, 43, 49))
    positive = np.array((255, 199, 105))
    negative = np.array((107, 201, 255))
    rgb = (
        zero
        + np.maximum(values, 0)[..., None] * (positive - zero)
        + np.maximum(-values, 0)[..., None] * (negative - zero)
    )
    return Image.fromarray(rgb.astype(np.uint8)).resize(size, Image.Resampling.NEAREST)


def montage(items, columns, path):
    width, height = items[0][0].size
    gap, margin, header = 14, 14, 29
    cell_width, cell_height = width + gap, height + header + gap
    rows = (len(items) + columns - 1) // columns
    canvas = Image.new(
        "RGB",
        (
            2 * margin + columns * cell_width - gap,
            2 * margin + rows * cell_height - gap,
        ),
        "white",
    )
    label = ImageFont.load_default(size=18)
    draw = ImageDraw.Draw(canvas)
    for index, (panel, title) in enumerate(items):
        x = margin + index % columns * cell_width
        y = margin + index // columns * cell_height
        canvas.paste(panel, (x, y + header))
        draw.text((x, y), title, fill="#172432", font=label)
    canvas.save(path, optimize=True)


def draw_segments(panel, segments, bounds, color, width):
    x0, y0, x1, y1 = bounds
    draw = ImageDraw.Draw(panel)
    factor = np.array((panel.width / (x1 - x0), panel.height / (y1 - y0)))
    origin = np.array((x0, y0))
    for start, end in segments:
        draw.line(
            [tuple((np.array(point) - origin) * factor) for point in (start, end)],
            fill=color,
            width=width,
        )


def corridor(panel, label, bounds):
    a, b = np.array(label["axis"])
    dx, dy = b - a
    n = label["half_width_px"] * np.array((-dy, dx)) / np.hypot(dx, dy)
    draw_segments(panel, [(a + n, b + n), (a - n, b - n)], bounds, YELLOW, 2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw_dir", type=Path)
    parser.add_argument("labels", type=Path)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("reports", type=Path, nargs=6, metavar="REPORT")
    args = parser.parse_args()
    labels = {
        label["current"]: label
        for label in json.loads(args.labels.read_text(encoding="utf-8"))
    }
    frames = sorted(file.name for file in args.raw_dir.glob("*.ORF"))
    short = labels["_C140344.ORF"]
    modes = ("hough", "region", "lsd", "lsd", "radon", "region")
    titles = (
        "Hough",
        "Initial region",
        "DoG + LSD",
        "Top-hat + LSD",
        "Radon",
        "Region + RANSAC",
    )
    reports = [load_pairs(path, frames)[short["current"]] for path in args.reports]
    names = [f"_C140{number}.ORF" for number in (337, 338, 339, 343, 344, 345)]
    raws = {name: load_and_bin_raw_fast(str(args.raw_dir / name)) for name in names}
    args.output_dir.mkdir(parents=True, exist_ok=True)
    previous, current = (raws[short[key]] for key in ("previous", "current"))
    signed = current.astype(np.int32) - previous
    absolute = cv2.absdiff(current, previous)
    response = absolute.astype(np.float32)
    dog = cv2.GaussianBlur(response, (0, 0), 1) - cv2.GaussianBlur(response, (0, 0), 3)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    top = cv2.morphologyEx(absolute, cv2.MORPH_TOPHAT, kernel)
    binary = (absolute > 9).astype(np.uint8) * 255
    opening = cv2.morphologyEx(binary, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    low, high = np.percentile(crop(current, CROP), (5, 99.5))
    montage(
        [
            (gray(crop(current, CROP), low, high), "A   Current RAW"),
            (polarity(crop(signed, CROP), 100), "B   Signed difference | ±100 DN"),
            (gray(crop(absolute, CROP), 0, 70), "C   Absolute difference | 0-70 DN"),
            (gray(crop(opening, CROP), 0, 255), "D   Hough input after opening"),
            (gray(crop(dog, CROP), 0, 70), "E   DoG response | 0-70 DN"),
            (gray(crop(top, CROP), 0, 70), "F   White top-hat | 0-70 DN"),
        ],
        3,
        args.output_dir / "bundled-preprocessing.png",
    )

    detection = []
    for title, mode, row in zip(titles, modes, reports, strict=True):
        panel = gray(crop(absolute, CROP), 0, 70)
        corridor(panel, short, CROP)
        if mode == "hough":
            segments = [(line[:2], line[2:]) for line in row["lines"]]
        elif mode == "region":
            regions = row["extras"]["region"]["regions"]
            segments = [
                span
                for region in regions
                if region["accepted"]
                for span in region["axis_support"]
            ]
            if title == "Initial region":
                rejected = max(
                    regions,
                    key=lambda region: trail_coverage(short, region["axis_support"]),
                )
                assert not rejected["accepted"]
                draw_segments(panel, rejected["axis_support"], CROP, MAGENTA, 3)
        else:
            segments = [
                (item["line_xyxy"][:2], item["line_xyxy"][2:])
                for item in row["extras"][mode]["segments"]
                if item["accepted"]
            ]
        draw_segments(panel, segments, CROP, CYAN, 3)
        coverage = 100 * trail_coverage(short, segments)
        detection.append((panel, f"{title}  {coverage:.1f}%"))
    montage(detection, 3, args.output_dir / "bundled-short-trail-detectors.png")

    examples = []
    for name, after, bounds, limit in (
        ("_C140338.ORF", "_C140339.ORF", (1230, 658, 1425, 918), 400),
        ("_C140344.ORF", "_C140345.ORF", CROP, 100),
    ):
        label = labels[name]
        appearance = raws[name].astype(np.int32) - raws[label["previous"]]
        disappearance = raws[after].astype(np.int32) - raws[name]
        for frame, image in ((name, appearance), (after, disappearance)):
            panel = polarity(crop(image, bounds), limit, (324, 432))
            corridor(panel, label, bounds)
            examples.append((panel, f"{frame[5:8]}  |  ±{limit} DN"))
    montage(examples, 2, args.output_dir / "bundled-appearance-disappearance.png")


if __name__ == "__main__":
    main()
