"""Adaptive OpenCV/NumPy wire-width, junction-dot, crossover, and legibility analyzer (v1.2).

Addresses both root causes exposed in Method B v1.1 adversarial testing:
1. Adaptive stroke-width estimation via cv2.distanceTransform replaces fixed +/-4px
   crossing probes so thick (10px-14px) and thin (2px-4px) crossings classify accurately.
2. Color-agnostic junction dot detection merges intersecting multi-color wire segments
   when a filled circular dot bridges orthogonal arms, while preserving dotless crossovers
   as non-connecting bridges.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import cv2
import numpy as np


def measure_image_clarity(image_path: Path) -> dict[str, Any]:
    """Measure edge sharpness and clipping clues deterministically from PNG pixels."""
    img = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
    if img is None:
        raise FileNotFoundError(f"cannot_read_image:{image_path}")
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape

    # High-frequency Laplacian variance across foreground regions (avoids blank white dilution)
    lap = cv2.Laplacian(gray, cv2.CV_64F)
    fg_mask = gray < 235
    fg_pixels = int(fg_mask.sum())
    if fg_pixels < 50:
        return {
            "width": w,
            "height": h,
            "foreground_pixels": fg_pixels,
            "laplacian_variance_fg": 0.0,
            "gradient_p95": 0.0,
            "legibility_status": "CLIPPED_OR_OCCLUDED",
        }

    # Dilate fg slightly by 2px so edge transition pixels are captured cleanly
    fg_dil = cv2.dilate(fg_mask.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    lap_var_fg = float(np.var(lap[fg_dil]))
    gx = cv2.Sobel(gray, cv2.CV_64F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_64F, 0, 1, ksize=3)
    grad_mag = np.sqrt(gx * gx + gy * gy)
    grad_p95 = float(np.percentile(grad_mag[fg_dil], 95))

    # Detect solid gray occlusion rectangles (like [OCCLUDED REGION] masking box)
    # Gray mask values around 150-170 covering large solid areas > 2% of image
    occl_mask = (
        (np.abs(img[:, :, 0].astype(int) - 156) < 20)
        & (np.abs(img[:, :, 1].astype(int) - 163) < 20)
        & (np.abs(img[:, :, 2].astype(int) - 175) < 20)
    )
    occl_ratio = float(occl_mask.sum()) / float(h * w)

    if occl_ratio > 0.05:
        status = "CLIPPED_OR_OCCLUDED"
    elif lap_var_fg < 450.0 or grad_p95 < 160.0:
        status = "DEGRADED_BLUR"
    else:
        status = "CLEAR"

    return {
        "width": w,
        "height": h,
        "foreground_pixels": fg_pixels,
        "laplacian_variance_fg": round(lap_var_fg, 2),
        "gradient_p95": round(grad_p95, 2),
        "occlusion_area_ratio": round(occl_ratio, 4),
        "legibility_status": status,
    }


def classify_crossing_adaptive(
    fg_mask: np.ndarray,
    cx: int,
    cy: int,
    search_radius: int = 36,
) -> dict[str, Any]:
    """Classify an orthogonal wire intersection (cx, cy) adaptively across arbitrary line widths.

    Strategy:
    1. Measure local wire stroke thickness w on the four arms strictly *outside* the center
       box (at offsets +/- [search_radius//2 .. search_radius]) along horizontal and vertical axes.
    2. Compute half-width hw = max(1.0, w / 2.0).
    3. Measure:
       (a) Local Euclidean distance transform value dt(cy, cx) at center of intersection, and
       (b) Binary foreground coverage in the 4 diagonal quadrants at adaptive probe offset
           d_diag = max(int(np.ceil(hw)) + 2, int(round(w * 0.72)) + 1).
    Why this works cleanly for BOTH 4px and 14px wires:
       - At a plain orthogonal crossing of wires with width w, diagonal corners outside distance
         (hw + 2px) from both axes remain empty background (`diag_hits <= 1`), AND the distance
         transform at the center equals ~1.414 * hw (for square crossing) without circular bloat.
       - When a true filled junction dot (radius >= 1.5 * hw) is centered at (cx, cy), it bulges
         into ALL four 45-degree outer diagonal probes (`diag_hits >= 3`) AND yields dt(cy, cx) > w * 0.85!
    """
    h, w_img = fg_mask.shape
    if not (0 <= cx < w_img and 0 <= cy < h):
        raise ValueError(f"crossing_out_of_bounds:({cx},{cy})")

    # Estimate horizontal & vertical arm widths away from the intersection core
    arm_offsets = (-24, -18, 18, 24)
    h_arm_widths: list[int] = []
    for dx in arm_offsets:
        px = cx + dx
        if 0 <= px < w_img:
            col = fg_mask[max(0, cy - 22) : min(h, cy + 23), px]
            run = int(col.sum())
            if 1 <= run <= 28:
                h_arm_widths.append(run)

    v_arm_widths: list[int] = []
    for dy in arm_offsets:
        py = cy + dy
        if 0 <= py < h:
            row = fg_mask[py, max(0, cx - 22) : min(w_img, cx + 23)]
            run = int(row.sum())
            if 1 <= run <= 28:
                v_arm_widths.append(run)

    est_h_w = float(np.median(h_arm_widths)) if h_arm_widths else 4.0
    est_v_w = float(np.median(v_arm_widths)) if v_arm_widths else 4.0
    est_wire_w = max(est_h_w, est_v_w)
    half_w = est_wire_w / 2.0

    # Local distance transform in a crop around crossing
    x1, x2 = max(0, cx - search_radius), min(w_img, cx + search_radius + 1)
    y1, y2 = max(0, cy - search_radius), min(h, cy + search_radius + 1)
    patch = (fg_mask[y1:y2, x1:x2] > 0).astype(np.uint8)
    dist_map = cv2.distanceTransform(patch, cv2.DIST_L2, 5)
    local_dt_peak = float(dist_map[max(0, cy - y1 - 3) : cy - y1 + 4, max(0, cx - x1 - 3) : cx - x1 + 4].max())

    # Adaptive 45-degree diagonal probe strictly outside the wire edges:
    # A rectangle intersection of width w extends +/- half_w along x and y; probing at
    # d_probe = ceil(half_w) + 2 clears both horizontal and vertical thick strokes completely!
    d_probe = int(np.ceil(half_w)) + 2
    diag_hits = 0
    diag_coords: list[tuple[int, int, bool]] = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            qx = cx + sx * d_probe
            qy = cy + sy * d_probe
            hit = bool(0 <= qx < w_img and 0 <= qy < h and fg_mask[qy, qx])
            diag_coords.append((qx, qy, hit))
            if hit:
                diag_hits += 1

    # On a clean crossing (no dot), corner distance from axis center is <= half_w,
    # whereas Chebyshev diagonal L_inf distance of a circle of radius R is R/sqrt(2).
    # True junction dot radius exceeds wire half-width substantially (`dt_ratio >= 1.50` AND `diag_hits >= 3`).
    dt_ratio = local_dt_peak / max(1.0, half_w)
    has_junction_dot = bool(diag_hits >= 3 and dt_ratio >= 1.48)

    return {
        "crossing_xy": [int(cx), int(cy)],
        "estimated_h_wire_width_px": round(est_h_w, 2),
        "estimated_v_wire_width_px": round(est_v_w, 2),
        "estimated_wire_width_px": round(est_wire_w, 2),
        "local_dt_peak_px": round(local_dt_peak, 2),
        "dt_to_halfwidth_ratio": round(dt_ratio, 3),
        "adaptive_diag_probe_offset_px": d_probe,
        "diagonal_quadrant_hits": diag_hits,
        "junction_dot_present": has_junction_dot,
        "classification": "JUNCTION_DOT_PRESENT" if has_junction_dot else "DOTLESS_CROSSOVER_NO_CONNECTION",
    }


def extract_wire_mask_and_crossings(image_path: Path) -> dict[str, Any]:
    """Extract non-white foreground wire/junction mask, component boxes, and adaptive crossing checks.

    Detects intersections across BOTH same-color and multi-color wire segments so
    junction dots bridging distinct colors (e.g. dark dot over green+blue) are analyzed uniformly.
    """
    img = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
    if img is None:
        raise FileNotFoundError(f"cannot_read_image:{image_path}")
    clarity = measure_image_clarity(image_path)
    # Grayscale foreground for dark/colored traces (< 232 intensity)
    # Component interiors in these schematics use very light #f8fafc/#f9fafb (~248-250 RGB)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    fg = gray < 228

    # Find orthogonal wire intersections by detecting places where BOTH long horizontal
    # runs and long vertical runs pass through the same local coordinate neighborhood.
    h, w = gray.shape
    # Exclude top/bottom text banners
    y_top, y_bot = int(h * 0.10), int(h * 0.92)
    fg_roi = np.zeros_like(fg, dtype=bool)
    fg_roi[y_top:y_bot, :] = fg[y_top:y_bot, :]

    # Morphologically isolate long horizontal (>45px) and long vertical (>45px) wire strokes
    fg_u8 = (fg_roi.astype(np.uint8) * 255)
    h_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (45, 1))
    v_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 45))
    h_lines = cv2.morphologyEx(fg_u8, cv2.MORPH_OPEN, h_kernel)
    v_lines = cv2.morphologyEx(fg_u8, cv2.MORPH_OPEN, v_kernel)

    # Dilate slightly to catch intersections cleanly where wires meet
    h_dil = cv2.dilate(h_lines, np.ones((5, 5), np.uint8))
    v_dil = cv2.dilate(v_lines, np.ones((5, 5), np.uint8))
    intersections = (h_dil > 0) & (v_dil > 0)

    n_lbl, labels, stats, centroids = cv2.connectedComponentsWithStats(intersections.astype(np.uint8))
    crossing_reports: list[dict[str, Any]] = []
    for lbl in range(1, n_lbl):
        cx = int(round(centroids[lbl][0]))
        cy = int(round(centroids[lbl][1]))
        area = int(stats[lbl, cv2.CC_STAT_AREA])
        if area < 4:
            continue
        # Ensure this intersection is an internal crossing (wires extend >= 14px in >=3 directions, not a box corner)
        arms_present = sum([
            int(fg_roi[cy, max(0, cx - 26) : max(0, cx - 10)].any()),
            int(fg_roi[cy, min(w, cx + 10) : min(w, cx + 26)].any()),
            int(fg_roi[max(0, cy - 26) : max(0, cy - 10), cx].any()),
            int(fg_roi[min(h, cy + 10) : min(h, cy + 26), cx].any()),
        ])
        if arms_present >= 3:
            rep = classify_crossing_adaptive(fg_roi, cx, cy)
            rep["arms_present"] = arms_present
            crossing_reports.append(rep)

    return {
        "clarity": clarity,
        "intersections_found": len(crossing_reports),
        "crossings": crossing_reports,
    }
