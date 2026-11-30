#!/usr/bin/env python3
"""Heuristic QA for a print-ready KDP paperback wrap.

The checker deliberately reports design heuristics rather than pretending that
an image can be fully understood mechanically.  Geometry is expressed in
output pixels; inch values in the geometry file are converted with ``dpi``.

Usage:
  python3 cover_qa.py WRAP.png GEOMETRY.json [--out-json X]
         [--out-overlay X.png] [--dead-threshold 0.18]
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any, Iterable

from PIL import Image, ImageDraw, ImageFilter, ImageFont
import numpy as np


try:
    RESAMPLE_BOX = Image.Resampling.BOX
    RESAMPLE_LANCZOS = Image.Resampling.LANCZOS
except AttributeError:  # Pillow < 9
    RESAMPLE_BOX = Image.BOX
    RESAMPLE_LANCZOS = Image.LANCZOS


CHECK_ORDER = [
    "WHITESPACE",
    "RESOLUTION",
    "SPINE TEXT",
    "SEAM DETECTION",
    "BARCODE / SAFE ZONE",
    "CONTRAST",
]
STATUS_RANK = {"PASS": 0, "WARN": 1, "FAIL": 2}


def _status_max(*statuses: str) -> str:
    return max(statuses, key=lambda value: STATUS_RANK.get(value, 0))


def _box_int(box: Iterable[float], width: int, height: int) -> list[int]:
    values = list(box)
    if len(values) != 4:
        raise ValueError(f"box must have four coordinates: {values!r}")
    x0, y0, x1, y1 = [int(round(float(v))) for v in values]
    x0, x1 = sorted((x0, x1))
    y0, y1 = sorted((y0, y1))
    return [max(0, min(width, x0)), max(0, min(height, y0)),
            max(0, min(width, x1)), max(0, min(height, y1))]


def _box_area(box: Iterable[float]) -> float:
    x0, y0, x1, y1 = [float(v) for v in box]
    return max(0.0, x1 - x0) * max(0.0, y1 - y0)


def _intersection_area(a: Iterable[float], b: Iterable[float]) -> float:
    ax0, ay0, ax1, ay1 = [float(v) for v in a]
    bx0, by0, bx1, by1 = [float(v) for v in b]
    return max(0.0, min(ax1, bx1) - max(ax0, bx0)) * max(
        0.0, min(ay1, by1) - max(ay0, by0)
    )


def _clip_box(box: Iterable[float], width: int, height: int) -> list[int]:
    return _box_int(box, width, height)


def _dominant_colour(patch: np.ndarray) -> np.ndarray:
    """Return the centre of the most common 16-level RGB quantisation bin."""
    if patch.size == 0:
        return np.array([128.0, 128.0, 128.0], dtype=np.float32)
    pixels = patch.reshape(-1, 3)
    if len(pixels) > 250_000:
        step = max(1, len(pixels) // 250_000)
        pixels = pixels[::step]
    quant = (pixels.astype(np.uint16) >> 4)
    codes = quant[:, 0] * 256 + quant[:, 1] * 16 + quant[:, 2]
    counts = np.bincount(codes.astype(np.int32), minlength=4096)
    code = int(counts.argmax())
    return np.array(
        [(code // 256) * 16 + 8, ((code // 16) % 16) * 16 + 8,
         (code % 16) * 16 + 8],
        dtype=np.float32,
    )


def _luminance(rgb: np.ndarray) -> np.ndarray:
    return (0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] +
            0.0722 * rgb[..., 2]).astype(np.float32)


def _small_luma_and_gradient(arr: np.ndarray, max_side: int = 1000) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Make a small luminance, high-pass, and gradient map once per cover."""
    h, w = arr.shape[:2]
    scale = min(1.0, max_side / max(h, w))
    sw = max(2, int(round(w * scale)))
    sh = max(2, int(round(h * scale)))
    small_rgb = np.asarray(
        Image.fromarray(arr).resize((sw, sh), RESAMPLE_BOX),
        dtype=np.uint8,
    )
    luma = _luminance(small_rgb)
    blurred = np.asarray(
        Image.fromarray(np.clip(luma, 0, 255).astype(np.uint8)).filter(
            ImageFilter.GaussianBlur(radius=2.0)
        ),
        dtype=np.float32,
    )
    high_pass = np.abs(luma - blurred)
    gx = np.zeros_like(luma)
    gy = np.zeros_like(luma)
    gx[:, 1:] = np.abs(luma[:, 1:] - luma[:, :-1])
    gy[1:, :] = np.abs(luma[1:, :] - luma[:-1, :])
    gradient = np.hypot(gx, gy).astype(np.float32)
    return luma, high_pass, gradient


def _connected_components(mask: np.ndarray) -> list[list[tuple[int, int]]]:
    """Simple 4-neighbour BFS for the small grid masks used by this tool."""
    height, width = mask.shape
    seen = np.zeros_like(mask, dtype=bool)
    components: list[list[tuple[int, int]]] = []
    for row, col in zip(*np.where(mask & ~seen)):
        row = int(row)
        col = int(col)
        if seen[row, col]:
            continue
        seen[row, col] = True
        stack = [(row, col)]
        component: list[tuple[int, int]] = []
        while stack:
            r, c = stack.pop()
            component.append((r, c))
            for nr, nc in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
                if 0 <= nr < height and 0 <= nc < width and mask[nr, nc] and not seen[nr, nc]:
                    seen[nr, nc] = True
                    stack.append((nr, nc))
        components.append(component)
    return components


def _merge_boxes(boxes: list[list[int]], gap: int = 0) -> list[list[int]]:
    """Merge overlapping or very-near boxes without pulling in distant regions."""
    merged = [list(box) for box in boxes]
    changed = True
    while changed:
        changed = False
        output: list[list[int]] = []
        while merged:
            current = merged.pop()
            i = 0
            while i < len(merged):
                other = merged[i]
                separated = (
                    current[2] + gap < other[0] or other[2] + gap < current[0] or
                    current[3] + gap < other[1] or other[3] + gap < current[1]
                )
                if not separated:
                    current = [
                        min(current[0], other[0]), min(current[1], other[1]),
                        max(current[2], other[2]), max(current[3], other[3]),
                    ]
                    merged.pop(i)
                    changed = True
                    i = 0
                else:
                    i += 1
            output.append(current)
        merged = output
    return merged


def resolve_geometry(raw: dict[str, Any], image_size: tuple[int, int]) -> dict[str, Any]:
    """Resolve defaults while retaining the input object for the report echo."""
    width, height = image_size
    dpi = float(raw.get("dpi", 300))
    if dpi <= 0:
        raise ValueError("dpi must be positive")
    required = ("bleed", "trim_w", "trim_h", "spine_w")
    missing = [key for key in required if key not in raw]
    if missing:
        raise ValueError("geometry is missing: " + ", ".join(missing))
    bleed = float(raw["bleed"])
    trim_w = float(raw["trim_w"])
    trim_h = float(raw["trim_h"])
    spine_w = float(raw["spine_w"])

    panels = raw.get("panels") or {}
    panel_boxes: dict[str, list[float]] = {
        "back": list(panels.get("back", [bleed, bleed, bleed + trim_w, bleed + trim_h])),
        "front": list(panels.get("front", [bleed + trim_w + spine_w, bleed,
                                                bleed + 2 * trim_w + spine_w,
                                                bleed + trim_h])),
        "spine": list(panels.get("spine", [bleed + trim_w, bleed,
                                               bleed + trim_w + spine_w,
                                               bleed + trim_h])),
    }
    barcode_spec = raw.get("barcode") or {}
    if raw.get("barcode_box") is not None:
        barcode_box = list(raw["barcode_box"])
    else:
        bw = float(barcode_spec.get("w_in", 2.0)) * dpi
        bh = float(barcode_spec.get("h_in", 1.2)) * dpi
        margin = float(barcode_spec.get("margin_in", 0.25)) * dpi
        back = panel_boxes["back"]
        bx1 = back[2] - margin
        by1 = back[3] - margin
        barcode_box = [bx1 - bw, by1 - bh, bx1, by1]
    ignore_boxes = [list(box) for box in (raw.get("ignore_boxes") or [])]
    return {
        "raw": raw,
        "dpi": dpi,
        "bleed": bleed,
        "trim_w": trim_w,
        "trim_h": trim_h,
        "spine_w": spine_w,
        "spine_w_in": spine_w / dpi,
        "safe_margin_in": float(raw.get("safe_margin_in", 0.125)),
        "panel_boxes": panel_boxes,
        "barcode_box": barcode_box,
        "ignore_boxes": ignore_boxes,
        "image_size": [width, height],
    }


def _grid_cell_boxes(panel: list[float], cols: int = 6, rows: int = 8) -> list[list[list[int]]]:
    x0, y0, x1, y1 = panel
    cells: list[list[list[int]]] = []
    for row in range(rows):
        row_cells: list[list[int]] = []
        cy0 = y0 + (y1 - y0) * row / rows
        cy1 = y0 + (y1 - y0) * (row + 1) / rows
        for col in range(cols):
            cx0 = x0 + (x1 - x0) * col / cols
            cx1 = x0 + (x1 - x0) * (col + 1) / cols
            row_cells.append([int(round(cx0)), int(round(cy0)),
                              int(round(cx1)), int(round(cy1))])
        cells.append(row_cells)
    return cells


def _position_for_region(box: list[int], panel: list[float]) -> str:
    px0, py0, px1, py1 = panel
    cx = (box[0] + box[2]) / 2
    cy = (box[1] + box[3]) / 2
    fx = (cx - px0) / max(1.0, px1 - px0)
    fy = (cy - py0) / max(1.0, py1 - py0)
    horiz = "left edge" if fx < 0.33 else "right edge" if fx > 0.67 else ""
    vert = "top edge" if fy < 0.33 else "bottom edge" if fy > 0.67 else ""
    if horiz and vert:
        return f"{vert}, {horiz}"
    if horiz or vert:
        return horiz or vert
    return "centre"


def check_whitespace(
    arr: np.ndarray,
    geom: dict[str, Any],
    dead_threshold: float,
    gradient: np.ndarray,
) -> dict[str, Any]:
    """Find low-ink grid cells; all cells count, including safe-margin cells."""
    height, width = arr.shape[:2]
    barcode = geom["barcode_box"]
    ignore_boxes = geom["ignore_boxes"]
    panel_results: dict[str, Any] = {}
    all_boxes: list[list[int]] = []
    all_suggestions: list[dict[str, Any]] = []
    dead_space_pct: dict[str, float] = {}

    # The image is sampled at the small gradient map's native resolution.
    gh, gw = gradient.shape
    for panel_name in ("back", "front"):
        panel = geom["panel_boxes"][panel_name]
        panel_box = _clip_box(panel, width, height)
        px0, py0, px1, py1 = panel_box
        cell_boxes = _grid_cell_boxes(panel)
        eligible = np.ones((8, 6), dtype=bool)
        dead = np.zeros((8, 6), dtype=bool)
        metrics: list[dict[str, Any]] = []
        for row in range(8):
            for col in range(6):
                cell = cell_boxes[row][col]
                if panel_name == "back" and _intersection_area(cell, barcode) > _box_area(cell) * 0.15:
                    eligible[row, col] = False
                if any(_intersection_area(cell, ignored) > _box_area(cell) * 0.25 for ignored in ignore_boxes):
                    eligible[row, col] = False
                if not eligible[row, col]:
                    continue
                x0, y0, x1, y1 = _clip_box(cell, width, height)
                patch = arr[y0:y1, x0:x1]
                if patch.size == 0:
                    eligible[row, col] = False
                    continue
                median = np.median(patch.reshape(-1, 3), axis=0).astype(np.float32)
                colour_distance = np.sqrt(np.sum((patch.astype(np.float32) - median) ** 2, axis=2))
                ink_fraction = float(np.mean(colour_distance > 22.0))
                sx0 = max(0, min(gw - 1, int(x0 * gw / width)))
                sx1 = max(sx0 + 1, min(gw, int(math.ceil(x1 * gw / width))))
                sy0 = max(0, min(gh - 1, int(y0 * gh / height)))
                sy1 = max(sy0 + 1, min(gh, int(math.ceil(y1 * gh / height))))
                edge_density = float(np.mean(gradient[sy0:sy1, sx0:sx1] > 10.0))
                is_dead = ink_fraction < 0.020 and edge_density < 0.015
                dead[row, col] = is_dead
                metrics.append({
                    "cell": [col, row],
                    "ink_fraction": round(ink_fraction, 5),
                    "edge_density": round(edge_density, 5),
                    "dead": is_dead,
                })

        eligible_count = int(eligible.sum())
        dead_count = int((dead & eligible).sum())
        dead_fraction = dead_count / eligible_count if eligible_count else 0.0
        dead_space_pct[panel_name] = round(dead_fraction * 100.0, 3)
        regions: list[dict[str, Any]] = []
        for component in _connected_components(dead & eligible):
            cells = sorted([[col, row] for row, col in component], key=lambda item: (item[1], item[0]))
            region_cells = [cell_boxes[row][col] for row, col in component]
            box = [min(cell[0] for cell in region_cells), min(cell[1] for cell in region_cells),
                   max(cell[2] for cell in region_cells), max(cell[3] for cell in region_cells)]
            region = {
                "cells": cells,
                "box": box,
                "cell_count": len(cells),
                "area_pct": round(100.0 * len(cells) / eligible_count, 3) if eligible_count else 0.0,
                "panel_area_pct": round(100.0 * _box_area(box) / _box_area(panel), 3),
                "position": _position_for_region(box, panel),
            }
            regions.append(region)
            all_boxes.append(box)
            all_suggestions.append({
                "panel": panel_name,
                "region": len(regions),
                "pixel_box": box,
                "position": region["position"],
                "suggestion": "fill with intentional art, texture, ornament, portrait, or enlarged copy",
            })

        largest = max((region["cell_count"] for region in regions), default=0)
        status = "FAIL" if dead_fraction > 0.40 else (
            "WARN" if dead_fraction > dead_threshold or largest >= 6 else "PASS"
        )
        panel_results[panel_name] = {
            "status": status,
            "dead_space_pct": dead_space_pct[panel_name],
            "dead_cells": dead_count,
            "eligible_cells": eligible_count,
            "regions": regions,
            "metrics": metrics,
            "grid": {"cols": 6, "rows": 8},
        }

    statuses = [panel_results[name]["status"] for name in ("back", "front")]
    status = _status_max(*statuses)
    message = (
        f"back {dead_space_pct['back']:.1f}% dead, "
        f"front {dead_space_pct['front']:.1f}% dead; "
        f"threshold {dead_threshold * 100:.1f}%"
    )
    return {
        "id": "WHITESPACE",
        "status": status,
        "message": message,
        "boxes": all_boxes,
        "panels": panel_results,
        "dead_space_pct": dead_space_pct,
        "regions": {name: panel_results[name]["regions"] for name in ("back", "front")},
        "fill_suggestions": all_suggestions,
        "method": "A cell is dead only when both colour deviation from its own median and gradient-edge density are low; safe-margin cells are counted, not silently forgiven.",
    }


def check_resolution(raw: dict[str, Any], dpi: float) -> dict[str, Any]:
    entries = raw.get("placed_art") or []
    if not entries:
        return {
            "id": "RESOLUTION",
            "status": "PASS",
            "message": "not provided",
            "boxes": [],
            "entries": [],
            "skipped": True,
        }
    results: list[dict[str, Any]] = []
    statuses: list[str] = []
    for index, entry in enumerate(entries):
        try:
            art_w, art_h = [float(v) for v in entry["art_px"]]
            placed_w, placed_h = [float(v) for v in entry["placed_px"]]
            if min(art_w, art_h, placed_w, placed_h) <= 0:
                raise ValueError("pixel sizes must be positive")
            ppi_x = art_w / placed_w * dpi
            ppi_y = art_h / placed_h * dpi
            ppi = min(ppi_x, ppi_y)
            status = "FAIL" if ppi < 250 else "WARN" if ppi < 300 else "PASS"
            statuses.append(status)
            results.append({
                "name": entry.get("name", f"art_{index + 1}"),
                "status": status,
                "ppi": round(ppi, 2),
                "ppi_x": round(ppi_x, 2),
                "ppi_y": round(ppi_y, 2),
                "art_px": [art_w, art_h],
                "placed_px": [placed_w, placed_h],
            })
        except (KeyError, TypeError, ValueError) as exc:
            statuses.append("FAIL")
            results.append({
                "name": entry.get("name", f"art_{index + 1}") if isinstance(entry, dict) else f"art_{index + 1}",
                "status": "FAIL",
                "message": f"invalid placed_art entry: {exc}",
            })
    status = _status_max(*statuses)
    return {
        "id": "RESOLUTION",
        "status": status,
        "message": "; ".join(f"{item['name']} {item.get('ppi', 'n/a')} ppi" for item in results),
        "boxes": [],
        "entries": results,
    }


def check_spine_text(raw: dict[str, Any], geom: dict[str, Any]) -> dict[str, Any]:
    dpi = geom["dpi"]
    spine_px = geom["spine_w"]
    spine_w_in = geom["spine_w_in"]
    margin_px = 0.0625 * dpi
    legal_height_px = max(0.0, spine_px - 2.0 * margin_px)
    legal_height_pt = legal_height_px / dpi * 72.0
    max_font_pt = legal_height_pt
    max_cap_pt = max_font_pt * 0.7
    spine_text = raw.get("spine_text")
    details: dict[str, Any] = {
        "spine_w_px": round(spine_px, 3),
        "spine_w_in": round(spine_w_in, 4),
        "legal_text_height_px": round(legal_height_px, 3),
        "legal_text_height_pt": round(legal_height_pt, 3),
        "max_font_size_pt": round(max_font_pt, 3),
        "max_cap_height_pt": round(max_cap_pt, 3),
        "spine_text": None,
    }
    if spine_text is None:
        return {
            "id": "SPINE TEXT",
            "status": "PASS",
            "message": f"not provided; max legal text height {legal_height_pt:.1f}pt ({max_cap_pt:.1f}pt cap height)",
            "boxes": [],
            "details": details,
        }
    try:
        cap_px = float(spine_text["cap_height_px"])
        text_height_px = float(spine_text["text_height_px"])
        cap_pt = cap_px / dpi * 72.0
        text_height_pt = text_height_px / dpi * 72.0
    except (KeyError, TypeError, ValueError) as exc:
        return {
            "id": "SPINE TEXT",
            "status": "FAIL",
            "message": f"invalid spine_text: {exc}",
            "boxes": [geom["panel_boxes"]["spine"]],
            "details": details,
        }
    cap_fail = cap_pt < 6.0
    height_fail = text_height_px > legal_height_px
    details["spine_text"] = {
        "cap_height_px": cap_px,
        "cap_height_pt": round(cap_pt, 3),
        "text_height_px": text_height_px,
        "text_height_pt": round(text_height_pt, 3),
        "cap_height_under_6pt": cap_fail,
        "over_margin_band": height_fail,
    }
    thin = spine_w_in < 0.25
    if thin:
        status = "WARN" if cap_fail or height_fail else "PASS"
        note = "KDP allows spine text only at 79+ pages (informational)"
        message = f"{cap_pt:.1f}pt cap height, {text_height_pt:.1f}pt text height; thin spine, {note}"
    else:
        status = "FAIL" if cap_fail or height_fail else "PASS"
        message = f"{cap_pt:.1f}pt cap height, {text_height_pt:.1f}pt text height; max legal text height {legal_height_pt:.1f}pt"
    return {
        "id": "SPINE TEXT",
        "status": status,
        "message": message,
        "boxes": [geom["panel_boxes"]["spine"]] if status != "PASS" else [],
        "details": details,
    }


def _block_feature_grid(crop: np.ndarray, downsample: int = 4, block_px: int = 24) -> dict[str, Any] | None:
    height, width = crop.shape[:2]
    sw = max(2, int(round(width / downsample)))
    sh = max(2, int(round(height / downsample)))
    small = np.asarray(
        Image.fromarray(crop).resize((sw, sh), RESAMPLE_BOX),
        dtype=np.float32,
    )
    gray = _luminance(small)
    blurred = np.asarray(
        Image.fromarray(np.clip(gray, 0, 255).astype(np.uint8)).filter(
            ImageFilter.GaussianBlur(radius=2.0)
        ),
        dtype=np.float32,
    )
    residual = gray - blurred
    gx = np.zeros_like(gray)
    gy = np.zeros_like(gray)
    gx[:, 1:] = np.abs(gray[:, 1:] - gray[:, :-1])
    gy[1:, :] = np.abs(gray[1:, :] - gray[:-1, :])
    gradient = np.hypot(gx, gy)
    block = max(3, int(round(block_px / downsample)))
    rows = sh // block
    cols = sw // block
    if rows < 8 or cols < 8:
        return None
    rgb_core = small[:rows * block, :cols * block]
    gray_core = gray[:rows * block, :cols * block]
    residual_core = residual[:rows * block, :cols * block]
    gradient_core = gradient[:rows * block, :cols * block]
    rgb_blocks = rgb_core.reshape(rows, block, cols, block, 3).mean(axis=(1, 3))
    gray_blocks = gray_core.reshape(rows, block, cols, block).mean(axis=(1, 3))
    noise = residual_core.reshape(rows, block, cols, block).std(axis=(1, 3))
    edge_density = (gradient_core.reshape(rows, block, cols, block) > 10.0).mean(axis=(1, 3))
    return {
        "rgb": rgb_blocks,
        "luma": gray_blocks,
        "noise": noise,
        "edge_density": edge_density,
        "block_px": block,
        "downsample": downsample,
        "small_size": [sw, sh],
    }


def _persistent_boundary(
    inside_noise: np.ndarray,
    outside_noise: np.ndarray,
    inside_luma: np.ndarray,
    outside_luma: np.ndarray,
    noise_threshold: float,
    luma_threshold: float,
) -> bool:
    dn = (inside_noise - outside_noise).reshape(-1)
    dl = (inside_luma - outside_luma).reshape(-1)
    if len(dn) < 4:
        return False
    n_gate = max(0.7, noise_threshold * 0.45)
    l_gate = max(5.0, luma_threshold * 0.45)
    n_strong = np.abs(dn) > n_gate
    n_ok = bool(np.mean(n_strong) >= 0.60)
    if np.any(n_strong):
        n_values = np.abs(dn[n_strong])
        n_ok = n_ok and bool(np.std(n_values) <= max(2.5, np.mean(n_values) * 1.25))
    l_strong = np.abs(dl) > l_gate
    l_ok = bool(np.mean(l_strong) >= 0.60)
    if np.any(l_strong):
        signed = dl[l_strong]
        sign_consistency = max(np.mean(signed >= 0), np.mean(signed < 0))
        l_ok = l_ok and bool(sign_consistency >= 0.72)
        l_values = np.abs(signed)
        l_ok = l_ok and bool(np.std(l_values) <= max(12.0, np.mean(l_values) * 1.25))
    return n_ok or l_ok


def _seam_candidates(crop: np.ndarray) -> list[dict[str, Any]]:
    features = _block_feature_grid(crop)
    if features is None:
        return []
    noise = features["noise"]
    luma = features["luma"]
    edges = features["edge_density"]
    rows, cols = noise.shape
    noise_median = float(np.median(noise))
    noise_mad = float(np.median(np.abs(noise - noise_median)))
    luma_median = float(np.median(luma))
    luma_mad = float(np.median(np.abs(luma - luma_median)))
    noise_threshold = max(1.0, 3.0 * noise_mad, noise_median * 0.35)
    luma_threshold = max(5.0, 3.0 * luma_mad)
    candidate = (
        (np.abs(noise - noise_median) > noise_threshold) |
        (np.abs(luma - luma_median) > luma_threshold)
    )
    # Text produces dense high-frequency blocks; the pasted-patch interior is
    # deliberately quieter than a line of type.
    candidate &= edges < max(0.48, float(np.percentile(edges, 90)))
    min_blocks = max(5, int(math.ceil(120 / (features["block_px"] * features["downsample"]))))
    boxes: list[dict[str, Any]] = []
    for component in _connected_components(candidate):
        if len(component) < min_blocks * min_blocks * 0.45:
            continue
        ys = [row for row, _ in component]
        xs = [col for _, col in component]
        row0, row1 = min(ys), max(ys) + 1
        col0, col1 = min(xs), max(xs) + 1
        box_height = row1 - row0
        box_width = col1 - col0
        if min(box_height, box_width) < min_blocks:
            continue
        if row0 <= 1 or col0 <= 1 or row1 >= rows - 1 or col1 >= cols - 1:
            continue
        fill = len(component) / max(1, box_height * box_width)
        if fill < 0.58:
            continue
        member_edges = np.array([edges[row, col] for row, col in component])
        if float(np.mean(member_edges)) > 0.30:
            continue
        side_ok: list[bool] = []
        if row0 > 0:
            side_ok.append(_persistent_boundary(
                noise[row0:row0 + 1, col0:col1], noise[row0 - 1:row0, col0:col1],
                luma[row0:row0 + 1, col0:col1], luma[row0 - 1:row0, col0:col1],
                noise_threshold, luma_threshold,
            ))
        if row1 < rows:
            side_ok.append(_persistent_boundary(
                noise[row1 - 1:row1, col0:col1], noise[row1:row1 + 1, col0:col1],
                luma[row1 - 1:row1, col0:col1], luma[row1:row1 + 1, col0:col1],
                noise_threshold, luma_threshold,
            ))
        if col0 > 0:
            side_ok.append(_persistent_boundary(
                noise[row0:row1, col0:col0 + 1], noise[row0:row1, col0 - 1:col0],
                luma[row0:row1, col0:col0 + 1], luma[row0:row1, col0 - 1:col0],
                noise_threshold, luma_threshold,
            ))
        if col1 < cols:
            side_ok.append(_persistent_boundary(
                noise[row0:row1, col1 - 1:col1], noise[row0:row1, col1:col1 + 1],
                luma[row0:row1, col1 - 1:col1], luma[row0:row1, col1:col1 + 1],
                noise_threshold, luma_threshold,
            ))
        if sum(side_ok) < 3:
            continue
        scale = features["block_px"] * features["downsample"]
        box = [col0 * scale, row0 * scale, col1 * scale, row1 * scale]
        boxes.append({
            "box": [int(v) for v in box],
            "fill": round(fill, 3),
            "boundary_sides": int(sum(side_ok)),
            "texture_delta": round(float(np.mean(noise[row0:row1, col0:col1]) - noise_median), 3),
        })
    return boxes


def check_seams(arr: np.ndarray, geom: dict[str, Any]) -> dict[str, Any]:
    height, width = arr.shape[:2]
    found: list[dict[str, Any]] = []
    ignore = geom["ignore_boxes"]
    for panel_name in ("back", "front"):
        panel = geom["panel_boxes"][panel_name]
        x0, y0, x1, y1 = _clip_box(panel, width, height)
        crop = arr[y0:y1, x0:x1]
        for candidate in _seam_candidates(crop):
            local = candidate["box"]
            global_box = [local[0] + x0, local[1] + y0, local[2] + x0, local[3] + y0]
            if any(_intersection_area(global_box, ignored) > _box_area(global_box) * 0.25 for ignored in ignore):
                continue
            item = dict(candidate)
            item["panel"] = panel_name
            item["box"] = global_box
            found.append(item)
    merged = _merge_boxes([item["box"] for item in found], gap=12)
    # Preserve panel/feature detail on the merged result by taking the nearest
    # candidate; the overlay only needs the merged boxes.
    details: list[dict[str, Any]] = []
    for box in merged:
        nearest = min(found, key=lambda item: _intersection_area(box, item["box"]))
        item = dict(nearest)
        item["box"] = box
        details.append(item)
    status = "WARN" if details else "PASS"
    message = f"{len(details)} rectangular texture discontinuity candidate(s)" if details else "no long, persistent rectangular texture discontinuity found"
    return {
        "id": "SEAM DETECTION",
        "status": status,
        "message": message,
        "boxes": [item["box"] for item in details],
        "candidates": details,
        "method": "24px block noise/mean features with four-neighbour regions; each candidate needs at least three persistent, low-variance sides with runs of at least 120px.",
    }


def _safe_band_boxes(geom: dict[str, Any]) -> tuple[list[list[float]], list[list[float]]]:
    safe = geom["safe_margin_in"] * geom["dpi"]
    fold = 0.0625 * geom["dpi"]
    bands: list[list[float]] = []
    outlines: list[list[float]] = []
    for panel_name in ("back", "front"):
        x0, y0, x1, y1 = geom["panel_boxes"][panel_name]
        if panel_name == "back":
            bands.extend([
                [x0, y0, x1, y0 + safe], [x0, y1 - safe, x1, y1],
                [x0, y0, x0 + safe, y1],
            ])
            outlines.append([x0 + safe, y0 + safe, x1 - fold, y1 - safe])
        else:
            bands.extend([
                [x0, y0, x1, y0 + safe], [x0, y1 - safe, x1, y1],
                [x1 - safe, y0, x1, y1],
            ])
            outlines.append([x0 + fold, y0 + safe, x1 - safe, y1 - safe])
    return bands, outlines


def check_barcode_safe(
    arr: np.ndarray,
    geom: dict[str, Any],
    high_pass: np.ndarray,
    gradient: np.ndarray,
) -> dict[str, Any]:
    height, width = arr.shape[:2]
    back_box = _clip_box(geom["panel_boxes"]["back"], width, height)
    bx0, by0, bx1, by1 = _clip_box(geom["barcode_box"], width, height)
    back_patch = arr[back_box[1]:back_box[3], back_box[0]:back_box[2]]
    background = _dominant_colour(back_patch)
    barcode_patch = arr[by0:by1, bx0:bx1]
    if barcode_patch.size:
        distance = np.sqrt(np.sum((barcode_patch.astype(np.float32) - background) ** 2, axis=2))
        barcode_ink_fraction = float(np.mean(distance > 18.0))
    else:
        barcode_ink_fraction = 1.0
    barcode_status = "FAIL" if barcode_ink_fraction > 0.005 else "PASS"

    band_boxes, outline_boxes = _safe_band_boxes(geom)
    sh, sw = high_pass.shape
    stroke = (high_pass > 9.0) & (gradient > 8.0)
    # Convert stroke pixels to ~32px tiles. This rejects a smooth full-bleed
    # colour field while retaining small-scale text-like marks.
    tile = 4
    tile_rows, tile_cols = sh // tile, sw // tile
    if tile_rows and tile_cols:
        core = stroke[:tile_rows * tile, :tile_cols * tile]
        fractions = core.reshape(tile_rows, tile, tile_cols, tile).mean(axis=(1, 3))
        text_tiles = fractions > 0.08
    else:
        fractions = np.zeros((0, 0), dtype=np.float32)
        text_tiles = np.zeros((0, 0), dtype=bool)
    band_mask = np.zeros((tile_rows, tile_cols), dtype=bool)
    for band in band_boxes:
        x0, y0, x1, y1 = band
        tx0 = max(0, min(tile_cols, int(math.floor(x0 * sw / width / tile))))
        tx1 = max(tx0, min(tile_cols, int(math.ceil(x1 * sw / width / tile))))
        ty0 = max(0, min(tile_rows, int(math.floor(y0 * sh / height / tile))))
        ty1 = max(ty0, min(tile_rows, int(math.ceil(y1 * sh / height / tile))))
        band_mask[ty0:ty1, tx0:tx1] = True
    # Never call the barcode itself a safe-zone text intrusion.
    barcode_tx0 = max(0, min(tile_cols, int(math.floor(bx0 * sw / width / tile))))
    barcode_tx1 = max(barcode_tx0, min(tile_cols, int(math.ceil(bx1 * sw / width / tile))))
    barcode_ty0 = max(0, min(tile_rows, int(math.floor(by0 * sh / height / tile))))
    barcode_ty1 = max(barcode_ty0, min(tile_rows, int(math.ceil(by1 * sh / height / tile))))
    band_mask[barcode_ty0:barcode_ty1, barcode_tx0:barcode_tx1] = False
    for ignored in geom["ignore_boxes"]:
        ix0, iy0, ix1, iy1 = ignored
        tx0 = max(0, min(tile_cols, int(math.floor(ix0 * sw / width / tile))))
        tx1 = max(tx0, min(tile_cols, int(math.ceil(ix1 * sw / width / tile))))
        ty0 = max(0, min(tile_rows, int(math.floor(iy0 * sh / height / tile))))
        ty1 = max(ty0, min(tile_rows, int(math.ceil(iy1 * sh / height / tile))))
        band_mask[ty0:ty1, tx0:tx1] = False
    intrusion = text_tiles & band_mask
    intrusion_components = _connected_components(intrusion) if intrusion.size else []
    intrusion_boxes: list[list[int]] = []
    for component in intrusion_components:
        if not component:
            continue
        rows = [row for row, _ in component]
        cols = [col for _, col in component]
        # A one-tile-wide/one-tile-high run is usually a frame edge or rule,
        # not a text-like intrusion. Requiring two dimensions also prevents a
        # smooth full-bleed image edge from becoming a wall of warnings.
        if max(cols) - min(cols) < 1 or max(rows) - min(rows) < 1:
            continue
        intrusion_boxes.append([
            int(min(cols) * tile * width / sw), int(min(rows) * tile * height / sh),
            int(min(sw, (max(cols) + 1) * tile) * width / sw),
            int(min(sh, (max(rows) + 1) * tile) * height / sh),
        ])
    intrusion_boxes = _merge_boxes(intrusion_boxes, gap=8)
    safe_status = "WARN" if intrusion_boxes else "PASS"
    status = _status_max(barcode_status, safe_status)
    if barcode_status == "FAIL":
        message = f"barcode ink {barcode_ink_fraction * 100:.2f}% exceeds 0.50%"
    elif safe_status == "WARN":
        message = f"barcode ink {barcode_ink_fraction * 100:.2f}%; text-like marks intrude into {len(intrusion_boxes)} safe-zone area(s)"
    else:
        message = f"barcode ink {barcode_ink_fraction * 100:.2f}%; no text-like safe-zone intrusion"
    return {
        "id": "BARCODE / SAFE ZONE",
        "status": status,
        "message": message,
        "boxes": intrusion_boxes + ([geom["barcode_box"]] if barcode_status == "FAIL" else []),
        "barcode": {
            "box": geom["barcode_box"],
            "background_rgb": [round(float(value), 2) for value in background],
            "ink_fraction": round(barcode_ink_fraction, 6),
            "threshold": 0.005,
            "status": barcode_status,
        },
        "safe_zone": {
            "status": safe_status,
            "boxes": intrusion_boxes,
            "band_boxes": band_boxes,
            "outline_boxes": outline_boxes,
            "method": "high-pass plus gradient text-like tiles; smooth full-bleed imagery is not counted",
        },
    }


def _otsu_threshold(values: np.ndarray) -> float:
    values = np.clip(values, 0.0, 255.0).astype(np.uint8).reshape(-1)
    if values.size == 0:
        return 127.0
    hist = np.bincount(values, minlength=256).astype(np.float64)
    total = float(values.size)
    probabilities = hist / total
    means = np.arange(256, dtype=np.float64)
    cumulative = np.cumsum(probabilities)
    cumulative_mean = np.cumsum(probabilities * means)
    denominator = cumulative * (1.0 - cumulative)
    numerator = (cumulative_mean[-1] * cumulative - cumulative_mean) ** 2
    scores = np.divide(numerator, denominator, out=np.zeros_like(numerator), where=denominator > 0)
    return float(np.argmax(scores))


def _relative_luminance(rgb: np.ndarray) -> float:
    values = np.asarray(rgb, dtype=np.float64) / 255.0
    linear = np.where(values <= 0.04045, values / 12.92,
                      ((values + 0.055) / 1.055) ** 2.4)
    return float(0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2])


def check_contrast(arr: np.ndarray, raw: dict[str, Any]) -> dict[str, Any]:
    boxes = raw.get("text_boxes") or []
    if not boxes:
        return {
            "id": "CONTRAST",
            "status": "PASS",
            "message": "not provided",
            "boxes": [],
            "entries": [],
            "skipped": True,
        }
    height, width = arr.shape[:2]
    entries: list[dict[str, Any]] = []
    warning_boxes: list[list[int]] = []
    statuses: list[str] = []
    for index, raw_box in enumerate(boxes):
        box = _clip_box(raw_box, width, height)
        patch = arr[box[1]:box[3], box[0]:box[2]]
        if patch.size == 0:
            statuses.append("WARN")
            entries.append({"box": box, "status": "WARN", "message": "empty text box"})
            warning_boxes.append(box)
            continue
        luma = _luminance(patch)
        threshold = _otsu_threshold(luma)
        low = patch[luma <= threshold]
        high = patch[luma > threshold]
        if low.size == 0 or high.size == 0:
            statuses.append("PASS")
            entries.append({"box": box, "status": "PASS", "message": "one dominant luminance cluster"})
            continue
        low_rgb = low.reshape(-1, 3).mean(axis=0)
        high_rgb = high.reshape(-1, 3).mean(axis=0)
        low_l = _relative_luminance(low_rgb)
        high_l = _relative_luminance(high_rgb)
        ratio = (max(low_l, high_l) + 0.05) / (min(low_l, high_l) + 0.05)
        status = "WARN" if ratio < 4.5 else "PASS"
        statuses.append(status)
        if status == "WARN":
            warning_boxes.append(box)
        entries.append({
            "box": box,
            "status": status,
            "contrast_ratio": round(float(ratio), 3),
            "threshold": 4.5,
            "otsu_luminance": round(threshold, 2),
            "low_cluster_rgb": [round(float(v), 2) for v in low_rgb],
            "high_cluster_rgb": [round(float(v), 2) for v in high_rgb],
        })
    status = _status_max(*statuses) if statuses else "PASS"
    message = "; ".join(
        f"box {index + 1} {entry.get('contrast_ratio', 'n/a')}:1"
        for index, entry in enumerate(entries)
    )
    return {
        "id": "CONTRAST",
        "status": status,
        "message": message,
        "boxes": warning_boxes,
        "entries": entries,
    }


def _draw_dashed_rectangle(draw: ImageDraw.ImageDraw, box: list[int], fill: tuple[int, int, int, int], width: int = 2, dash: int = 12) -> None:
    x0, y0, x1, y1 = box
    for x in range(x0, x1, dash * 2):
        draw.line((x, y0, min(x + dash, x1), y0), fill=fill, width=width)
        draw.line((x, y1, min(x + dash, x1), y1), fill=fill, width=width)
    for y in range(y0, y1, dash * 2):
        draw.line((x0, y, x0, min(y + dash, y1)), fill=fill, width=width)
        draw.line((x1, y, x1, min(y + dash, y1)), fill=fill, width=width)


def _scaled_box(box: Iterable[float], scale: float) -> list[int]:
    return [int(round(float(value) * scale)) for value in box]


def make_overlay(
    image: Image.Image,
    geom: dict[str, Any],
    checks: list[dict[str, Any]],
    output: Path,
) -> None:
    width, height = image.size
    scale = min(1.0, 1600.0 / width)
    output_size = (max(1, int(round(width * scale))), max(1, int(round(height * scale))))
    canvas = image.convert("RGB").resize(output_size, RESAMPLE_LANCZOS).convert("RGBA")
    draw = ImageDraw.Draw(canvas, "RGBA")
    font = ImageFont.load_default()

    def box_draw(box: Iterable[float], outline: tuple[int, int, int, int], width_px: int = 2, fill: tuple[int, int, int, int] | None = None) -> None:
        coords = _scaled_box(box, scale)
        draw.rectangle(coords, outline=outline, width=max(1, int(round(width_px * max(scale, 0.6)))), fill=fill)

    # Panel outlines and quiet grid lines.
    for label, panel_name in (("B", "back"), ("F", "front"), ("S", "spine")):
        panel = geom["panel_boxes"][panel_name]
        box_draw(panel, (0, 170, 255, 220), 3)
        p = _scaled_box(panel, scale)
        draw.text((p[0] + 4, p[1] + 3), label, font=font, fill=(0, 120, 220, 235))
    for panel_name in ("back", "front"):
        for row in range(1, 8):
            panel = geom["panel_boxes"][panel_name]
            x0, y0, x1, y1 = panel
            y = int(round((y0 + (y1 - y0) * row / 8) * scale))
            draw.line((int(x0 * scale), y, int(x1 * scale), y), fill=(255, 220, 80, 70), width=1)
        for col in range(1, 6):
            panel = geom["panel_boxes"][panel_name]
            x0, y0, x1, y1 = panel
            x = int(round((x0 + (x1 - x0) * col / 6) * scale))
            draw.line((x, int(y0 * scale), x, int(y1 * scale)), fill=(255, 220, 80, 70), width=1)

    whitespace = next((check for check in checks if check["id"] == "WHITESPACE"), None)
    if whitespace:
        colours = {"back": (255, 225, 0, 80), "front": (255, 165, 0, 90)}
        for panel_name, panel_result in whitespace["panels"].items():
            for region in panel_result["regions"]:
                box_draw(region["box"], colours[panel_name], 1, colours[panel_name])
            if panel_result["regions"]:
                p = _scaled_box(geom["panel_boxes"][panel_name], scale)
                draw.text((p[0] + 17, p[1] + 3), "1", font=font, fill=(255, 180, 0, 245))

    barcode = geom["barcode_box"]
    box_draw(barcode, (0, 110, 255, 255), 3)
    draw.text((_scaled_box(barcode, scale)[0] + 3, _scaled_box(barcode, scale)[1] + 3),
              "5", font=font, fill=(0, 90, 255, 255))

    barcode_safe = next((check for check in checks if check["id"] == "BARCODE / SAFE ZONE"), None)
    if barcode_safe:
        for outline in barcode_safe["safe_zone"]["outline_boxes"]:
            _draw_dashed_rectangle(draw, _scaled_box(outline, scale), (0, 190, 255, 220), width=2, dash=9)
        for box in barcode_safe["safe_zone"]["boxes"]:
            box_draw(box, (255, 140, 0, 245), 3)
        if barcode_safe["safe_zone"]["boxes"]:
            box = barcode_safe["safe_zone"]["boxes"][0]
            p = _scaled_box(box, scale)
            draw.text((p[0] + 3, p[1] + 3), "5", font=font, fill=(255, 120, 0, 255))
        if barcode_safe["barcode"]["status"] == "FAIL":
            box_draw(barcode, (255, 0, 0, 255), 4)

    seam = next((check for check in checks if check["id"] == "SEAM DETECTION"), None)
    if seam:
        for box in seam["boxes"]:
            box_draw(box, (220, 0, 220, 245), 3)
            p = _scaled_box(box, scale)
            draw.text((p[0] + 3, p[1] + 3), "4", font=font, fill=(220, 0, 220, 255))

    for check_number, check_id, colour in (
        (3, "SPINE TEXT", (255, 0, 0, 245)),
        (6, "CONTRAST", (255, 140, 0, 245)),
    ):
        check = next((item for item in checks if item["id"] == check_id), None)
        if not check:
            continue
        for box in check.get("boxes", []):
            box_draw(box, colour, 3)
            p = _scaled_box(box, scale)
            draw.text((p[0] + 3, p[1] + 3), str(check_number), font=font, fill=colour)

    output.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(output, "PNG", optimize=True)


def run_qa(
    wrap_path: Path,
    geometry_path: Path,
    out_json: Path | None = None,
    out_overlay: Path | None = None,
    dead_threshold: float = 0.18,
) -> dict[str, Any]:
    image = Image.open(wrap_path).convert("RGB")
    arr = np.asarray(image, dtype=np.uint8)
    raw = json.loads(geometry_path.read_text())
    if not isinstance(raw, dict):
        raise ValueError("geometry JSON must be an object")
    geom = resolve_geometry(raw, image.size)
    _, high_pass, gradient = _small_luma_and_gradient(arr)
    checks = [
        check_whitespace(arr, geom, dead_threshold, gradient),
        check_resolution(raw, geom["dpi"]),
        check_spine_text(raw, geom),
        check_seams(arr, geom),
        check_barcode_safe(arr, geom, high_pass, gradient),
        check_contrast(arr, raw),
    ]
    summary_counts = {status: sum(check["status"] == status for check in checks)
                      for status in ("PASS", "WARN", "FAIL")}
    overall_status = "FAIL" if summary_counts["FAIL"] else "WARN" if summary_counts["WARN"] else "PASS"
    report: dict[str, Any] = {
        "geometry": raw,
        "resolved_geometry": {
            "dpi": geom["dpi"],
            "image_size": geom["image_size"],
            "panel_boxes": geom["panel_boxes"],
            "barcode_box": geom["barcode_box"],
            "safe_margin_in": geom["safe_margin_in"],
        },
        "checks": checks,
        "overall_status": overall_status,
        "summary_counts": summary_counts,
        "dead_space_pct": checks[0]["dead_space_pct"],
        "regions": checks[0]["regions"],
    }
    if out_json is not None:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(report, indent=2) + "\n")
    if out_overlay is not None:
        make_overlay(image, geom, checks, out_overlay)
    print("Cover QA")
    print(f"{'check':<22} {'status':<6} message")
    print(f"{'-' * 22} {'-' * 6} {'-' * 60}")
    for check in checks:
        print(f"{check['id']:<22} {check['status']:<6} {check['message']}")
    print(f"{'OVERALL':<22} {overall_status:<6} {summary_counts['PASS']} PASS, {summary_counts['WARN']} WARN, {summary_counts['FAIL']} FAIL")
    if out_json is not None:
        print(f"JSON: {out_json}")
    if out_overlay is not None:
        print(f"OVERLAY: {out_overlay}")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="QA a KDP paperback wrap with Pillow and NumPy")
    parser.add_argument("wrap", type=Path, metavar="WRAP.png")
    parser.add_argument("geometry", type=Path, metavar="GEOMETRY.json")
    parser.add_argument("--out-json", type=Path)
    parser.add_argument("--out-overlay", type=Path)
    parser.add_argument("--dead-threshold", type=float, default=0.18)
    args = parser.parse_args()
    if args.dead_threshold < 0 or args.dead_threshold > 1:
        parser.error("--dead-threshold must be between 0 and 1")
    try:
        report = run_qa(args.wrap, args.geometry, args.out_json, args.out_overlay, args.dead_threshold)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        parser.error(str(exc))
    return 1 if report["overall_status"] == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
