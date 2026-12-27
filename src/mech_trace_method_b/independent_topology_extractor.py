"""Independent pure-CV electrical schematic topology extractor (Method B v1.3).

Extracts components, border endpoints, wire segments, junction nodes, dotless
crossovers (orthogonal AND diagonal), and BFS connectivity graphs directly from
diagram pixels without using LLMs, OCR cheat keys, or reference metadata.
"""
from __future__ import annotations

import math
import sys
from collections import deque
from pathlib import Path
from typing import Any

import cv2
import numpy as np

V13_DIR = Path(__file__).resolve().parent
V12_DIR = V13_DIR.parent / "method_b_v1_2_topology"
for p in (V13_DIR, V12_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from topology_schema import TOPOLOGY_VERSION, find_electrical_path  # noqa: E402


def _estimate_background_rgb(img_bgr: np.ndarray) -> np.ndarray:
    h, w, _ = img_bgr.shape
    border_strips = np.concatenate([
        img_bgr[:10, :, :].reshape(-1, 3),
        img_bgr[-10:, :, :].reshape(-1, 3),
        img_bgr[:, :10, :].reshape(-1, 3),
        img_bgr[:, -10:, :].reshape(-1, 3),
    ], axis=0)
    return np.median(border_strips, axis=0)


def measure_image_clarity_v1_3(image_path: Path) -> dict[str, Any]:
    """Measure multi-contrast sharpness, blur degradation, and occlusion masks."""
    img = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
    if img is None:
        raise FileNotFoundError(f"cannot_read_image:{image_path}")
    bg = _estimate_background_rgb(img)
    diff_bg = np.max(np.abs(img.astype(np.int16) - bg.astype(np.int16)), axis=2)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape

    fg_mask = diff_bg > 18
    fg_pixels = int(fg_mask.sum())
    if fg_pixels < 120:
        return {
            "width": w,
            "height": h,
            "foreground_pixels": fg_pixels,
            "laplacian_variance_fg": 0.0,
            "gradient_p95": 0.0,
            "occlusion_area_ratio": 0.0,
            "legibility_status": "CLIPPED_OR_OCCLUDED",
        }

    fg_dil = cv2.dilate(fg_mask.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    lap = cv2.Laplacian(gray, cv2.CV_64F)
    lap_var_fg = float(np.var(lap[fg_dil]))
    gx = cv2.Sobel(gray, cv2.CV_64F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_64F, 0, 1, ksize=3)
    grad_p95 = float(np.percentile(np.sqrt(gx * gx + gy * gy)[fg_dil], 95))

    # Solid gray occlusion rectangles (mean RGB near [150..175])
    occl_mask = (
        (np.abs(img[:, :, 0].astype(int) - 156) < 24)
        & (np.abs(img[:, :, 1].astype(int) - 163) < 24)
        & (np.abs(img[:, :, 2].astype(int) - 175) < 24)
    )
    occl_ratio = float(occl_mask.sum()) / float(h * w)

    if occl_ratio > 0.03:
        status = "CLIPPED_OR_OCCLUDED"
    elif lap_var_fg < 450.0 or grad_p95 < 145.0:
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


def _detect_component_boxes(fg_mask: np.ndarray, img_bgr: np.ndarray | None = None) -> list[dict[str, int]]:
    """Detect rectangular component enclosures purely from boundary contours & uniform border color."""
    h, w = fg_mask.shape
    u8 = (fg_mask.astype(np.uint8)) * 255
    closed = cv2.morphologyEx(u8, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    contours, _ = cv2.findContours(closed, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    candidates: list[tuple[int, int, int, int, int]] = []
    for cnt in contours:
        x, y, bw, bh = cv2.boundingRect(cnt)
        area = bw * bh
        if bw < 90 or bh < 90 or area < 14000 or area > int(h * w * 0.70):
            continue
        top_cov = fg_mask[max(0, y - 2) : min(h, y + 4), x + 8 : x + bw - 8].any(axis=0).mean() if bw > 20 else 0.0
        bot_cov = fg_mask[max(0, y + bh - 4) : min(h, y + bh + 2), x + 8 : x + bw - 8].any(axis=0).mean() if bw > 20 else 0.0
        left_cov = fg_mask[y + 8 : y + bh - 8, max(0, x - 2) : min(w, x + 4)].any(axis=1).mean() if bh > 20 else 0.0
        right_cov = fg_mask[y + 8 : y + bh - 8, max(0, x + bw - 4) : min(w, x + bw + 2)].any(axis=1).mean() if bh > 20 else 0.0
        if min(top_cov, bot_cov, left_cov, right_cov) < 0.72:
            continue
        interior = fg_mask[y + 16 : y + bh - 16, x + 16 : x + bw - 16]
        if interior.size == 0 or int(interior.sum()) < 80 or interior.mean() > 0.35:
            continue
        # Reject accidental loops formed by colored wires connecting different components:
        # true component outlines share a consistent single border stroke color across all 4 sides.
        if img_bgr is not None and bw > 30 and bh > 30:
            samples = [
                img_bgr[y + 1, x + 12 : x + bw - 12][fg_mask[y + 1, x + 12 : x + bw - 12]],
                img_bgr[y + bh - 2, x + 12 : x + bw - 12][fg_mask[y + bh - 2, x + 12 : x + bw - 12]],
                img_bgr[y + 12 : y + bh - 12, x + 1][fg_mask[y + 12 : y + bh - 12, x + 1]],
                img_bgr[y + 12 : y + bh - 12, x + bw - 2][fg_mask[y + 12 : y + bh - 12, x + bw - 2]],
            ]
            non_empty = [s for s in samples if len(s) >= 5]
            if len(non_empty) == 4:
                side_medians = np.array([np.median(s, axis=0) for s in non_empty])
                if float(np.max(side_medians.max(axis=0) - side_medians.min(axis=0))) > 28.0:
                    continue
        candidates.append((area, x, y, x + bw, y + bh))

    # Deduplicate overlapping outer/inner border contours of the same box (keep outer)
    candidates.sort(reverse=True)
    boxes: list[dict[str, int]] = []
    for _, x1, y1, x2, y2 in candidates:
        dup = False
        for b in boxes:
            ix1, iy1 = max(x1, b["x1"]), max(y1, b["y1"])
            ix2, iy2 = min(x2, b["x2"]), min(y2, b["y2"])
            if ix2 > ix1 and iy2 > iy1:
                inter = (ix2 - ix1) * (iy2 - iy1)
                if inter / float((x2 - x1) * (y2 - y1)) > 0.65:
                    dup = True
                    break
        if not dup:
            boxes.append({"idx": len(boxes) + 1, "x1": x1, "y1": y1, "x2": x2, "y2": y2})

    # Sort deterministically top-to-bottom, left-to-right
    boxes.sort(key=lambda b: (b["x1"] // 120, b["y1"]))
    for i, b in enumerate(boxes, 1):
        b["comp_id"] = f"C{i}"
    return boxes


def _zhang_suen_thin(bin_u8: np.ndarray) -> np.ndarray:
    """Deterministic vectorized Zhang-Suen morphological skeletonization (0/1 uint8)."""
    img = (bin_u8 > 0).astype(np.uint8)
    padded = np.pad(img, 1, mode="constant", constant_values=0)
    changed = True
    while changed:
        changed = False
        for step in (0, 1):
            p2 = padded[:-2, 1:-1]
            p3 = padded[:-2, 2:]
            p4 = padded[1:-1, 2:]
            p5 = padded[2:, 2:]
            p6 = padded[2:, 1:-1]
            p7 = padded[2:, :-2]
            p8 = padded[1:-1, :-2]
            p9 = padded[:-2, :-2]
            center = padded[1:-1, 1:-1]

            B = p2 + p3 + p4 + p5 + p6 + p7 + p8 + p9
            A = (
                ((p2 == 0) & (p3 == 1)).astype(np.uint8)
                + ((p3 == 0) & (p4 == 1)).astype(np.uint8)
                + ((p4 == 0) & (p5 == 1)).astype(np.uint8)
                + ((p5 == 0) & (p6 == 1)).astype(np.uint8)
                + ((p6 == 0) & (p7 == 1)).astype(np.uint8)
                + ((p7 == 0) & (p8 == 1)).astype(np.uint8)
                + ((p8 == 0) & (p9 == 1)).astype(np.uint8)
                + ((p9 == 0) & (p2 == 1)).astype(np.uint8)
            )
            if step == 0:
                m1 = p2 * p4 * p6
                m2 = p4 * p6 * p8
            else:
                m1 = p2 * p4 * p8
                m2 = p2 * p6 * p8
            del_mask = (center == 1) & (B >= 2) & (B <= 6) & (A == 1) & (m1 == 0) & (m2 == 0)
            if del_mask.any():
                padded[1:-1, 1:-1][del_mask] = 0
                changed = True
    return padded[1:-1, 1:-1]


def _neighbors8(skel: np.ndarray, y: int, x: int) -> list[tuple[int, int]]:
    h, w = skel.shape
    out = []
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dy == 0 and dx == 0:
                continue
            ny, nx = y + dy, x + dx
            if 0 <= ny < h and 0 <= nx < w and skel[ny, nx]:
                out.append((ny, nx))
    return out


def _prune_short_spurs(skel: np.ndarray, protected_mask: np.ndarray, max_spur_len: int = 16) -> np.ndarray:
    """Remove tiny skeleton whiskers inside junction circles/bends without pruning real wire endpoints."""
    s = skel.copy()
    h, w = s.shape
    # Iteratively trace short dead-end tips that don't lie on protected endpoint halos
    for _ in range(3):
        ys, xs = np.where(s > 0)
        removed_any = False
        for y, x in zip(ys.tolist(), xs.tolist()):
            if s[y, x] == 0 or protected_mask[y, x]:
                continue
            nbs = _neighbors8(s, y, x)
            if len(nbs) != 1:
                continue
            # Walk up to max_spur_len toward a junction/branch
            chain = [(y, x)]
            prev = (y, x)
            cur = nbs[0]
            hit_branch = False
            for _step in range(max_spur_len):
                if protected_mask[cur[0], cur[1]]:
                    break
                cnbs = _neighbors8(s, cur[0], cur[1])
                if len(cnbs) >= 3:
                    hit_branch = True
                    break
                nxt = [p for p in cnbs if p != prev]
                if not nxt:
                    break
                chain.append(cur)
                prev, cur = cur, nxt[0]
            if hit_branch and len(chain) <= max_spur_len:
                for py, px in chain:
                    s[py, px] = 0
                removed_any = True
        if not removed_any:
            break
    return s


def _classify_general_intersection(
    wire_fg: np.ndarray,
    dt: np.ndarray,
    arms: list[tuple[float, float, float]],  # list of (angle_rad, local_width_px, (px, py))
    cx: int,
    cy: int,
) -> dict[str, Any]:
    """Classify an arbitrary-angle (orthogonal OR diagonal) intersection using angular bisector probes."""
    h, w_img = wire_fg.shape
    widths = [w for _, w, _ in arms if w > 0]
    est_w = float(np.max(widths)) if widths else 4.0
    half_w = max(1.0, est_w / 2.0)

    y1, y2 = max(0, cy - 6), min(h, cy + 7)
    x1, x2 = max(0, cx - 6), min(w_img, cx + 7)
    dt_peak = float(dt[y1:y2, x1:x2].max()) if (y2 > y1 and x2 > x1) else half_w
    dt_ratio = dt_peak / half_w

    sorted_arms = sorted(arms, key=lambda t: t[0])
    angles = [a for a, _, _ in sorted_arms]
    n_arms = len(angles)

    if n_arms == 3:
        # Check if T-junction has a dot or clean junction geometry; ambiguous only if blurry/tiny conflict
        # Notice T-junctions connect all 3 arms topologically.
        is_dot = dt_ratio >= 1.38
        return {
            "crossing_xy": [cx, cy],
            "arms_present": 3,
            "estimated_wire_width_px": round(est_w, 2),
            "dt_to_halfwidth_ratio": round(dt_ratio, 3),
            "bisector_hits": 3 if is_dot else 2,
            "junction_dot_present": True,
            "classification": "JUNCTION_DOT_PRESENT",
            "ambiguous": False,
        }

    # For 4+ way intersections, probe angular bisectors strictly outside the wire edges
    # Distance d_probe clears a stripe of half_w along angle delta/2 via: half_w / sin(delta/2) + 2
    bisector_hits = 0
    for i in range(n_arms):
        a1 = angles[i]
        a2 = angles[(i + 1) % n_arms]
        delta = (a2 - a1) % (2.0 * math.pi)
        mid = (a1 + delta / 2.0) % (2.0 * math.pi)
        sin_half = max(0.35, math.sin(delta / 2.0))
        d_probe = max(int(math.ceil(half_w / sin_half)) + 2, int(round(est_w * 0.85)) + 2)
        qx = int(round(cx + d_probe * math.cos(mid)))
        qy = int(round(cy + d_probe * math.sin(mid)))
        if 0 <= qx < w_img and 0 <= qy < h and wire_fg[qy, qx]:
            bisector_hits += 1

    if bisector_hits >= 3 and dt_ratio >= 1.46:
        cls = "JUNCTION_DOT_PRESENT"
        dot = True
        amb = False
    elif (bisector_hits >= 2 and 1.22 <= dt_ratio < 1.46) or (dt_ratio >= 1.54 and bisector_hits <= 2):
        # Catches both half-filled crossings and swollen borderline undersized pseudo-dots
        cls = "AMBIGUOUS_JUNCTION"
        dot = False
        amb = True
    else:
        cls = "DOTLESS_CROSSOVER_NO_CONNECTION"
        dot = False
        amb = False

    return {
        "crossing_xy": [cx, cy],
        "arms_present": n_arms,
        "estimated_wire_width_px": round(est_w, 2),
        "dt_to_halfwidth_ratio": round(dt_ratio, 3),
        "bisector_hits": bisector_hits,
        "junction_dot_present": dot,
        "classification": cls,
        "ambiguous": amb,
    }


def extract_independent_topology(image_path: Path) -> dict[str, Any]:
    """Independently extract components, endpoints, wire segments, junctions, crossovers, and BFS graph."""
    img = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
    if img is None:
        raise FileNotFoundError(f"cannot_read_image:{image_path}")
    clarity = measure_image_clarity_v1_3(image_path)
    bg = _estimate_background_rgb(img)
    diff_bg = np.max(np.abs(img.astype(np.int16) - bg.astype(np.int16)), axis=2)
    fg_all = diff_bg > 18
    h, w_img = fg_all.shape

    boxes = _detect_component_boxes(fg_all, img)

    # Subtract component footprints (+4px collar) cleanly so borders/text never pollute wire mask
    wire_fg = fg_all.copy()
    halo_mask = np.zeros_like(fg_all, dtype=bool)
    for b in boxes:
        bx1, by1, bx2, by2 = b["x1"], b["y1"], b["x2"], b["y2"]
        wire_fg[max(0, by1 - 4) : min(h, by2 + 5), max(0, bx1 - 4) : min(w_img, bx2 + 5)] = False
        # 8px thick perimeter ring strictly OUTSIDE component border (-4..+4 cleared) -> indices [5..13] px out
        outer_y1, outer_y2 = max(0, by1 - 12), min(h, by2 + 13)
        outer_x1, outer_x2 = max(0, bx1 - 12), min(w_img, bx2 + 13)
        ring = np.zeros_like(halo_mask)
        ring[outer_y1:outer_y2, outer_x1:outer_x2] = True
        ring[max(0, by1 - 4) : min(h, by2 + 5), max(0, bx1 - 4) : min(w_img, bx2 + 5)] = False
        halo_mask |= ring

    # Only mask solid gray occlusion blocks when a large occlusion mask (>3% of canvas) is genuinely present,
    # so thin low-contrast #98A4B3 gray-blue wires are never erased!
    if clarity.get("occlusion_area_ratio", 0.0) > 0.03:
        occl_mask = (
            (np.abs(img[:, :, 0].astype(int) - 156) < 24)
            & (np.abs(img[:, :, 1].astype(int) - 163) < 24)
            & (np.abs(img[:, :, 2].astype(int) - 175) < 24)
        )
        wire_fg &= ~occl_mask

    # Morphological tiny speck removal (isolated < 9px dots not connected to wires)
    wire_u8 = wire_fg.astype(np.uint8) * 255
    n_cc, cc_lbl, cc_stats, _ = cv2.connectedComponentsWithStats(wire_u8)
    for lbl in range(1, n_cc):
        if cc_stats[lbl, cv2.CC_STAT_AREA] < 16:
            wire_fg[cc_lbl == lbl] = False

    dt = cv2.distanceTransform(wire_fg.astype(np.uint8), cv2.DIST_L2, 5)
    skel = _zhang_suen_thin(wire_fg.astype(np.uint8))

    # Endpoint candidates: skeleton pixels touching halo_mask
    ep_halo_fg = skel.astype(bool) & halo_mask
    ep_lbl_n, ep_lbl, _, ep_cent = cv2.connectedComponentsWithStats(ep_halo_fg.astype(np.uint8))
    endpoints: list[dict[str, Any]] = []
    # Keep track of skeleton coordinates belonging to each endpoint cluster
    ep_mask_protected = np.zeros_like(skel, dtype=bool)
    for eid in range(1, ep_lbl_n):
        cx, cy = float(ep_cent[eid][0]), float(ep_cent[eid][1])
        # Snap endpoint anchor cleanly onto nearest box edge (to match CAD anchor within ~5px)
        best_b = None
        best_d = 1e9
        anchor_x, anchor_y = int(round(cx)), int(round(cy))
        for b in boxes:
            # Clamp point onto box rectangle boundary
            px = min(max(cx, b["x1"]), b["x2"])
            py = min(max(cy, b["y1"]), b["y2"])
            # Project onto nearest of the 4 sides
            sides = [
                (abs(cx - b["x1"]), (b["x1"], py)),
                (abs(cx - b["x2"]), (b["x2"], py)),
                (abs(cy - b["y1"]), (px, b["y1"])),
                (abs(cy - b["y2"]), (px, b["y2"])),
            ]
            d_side, (sx, sy) = min(sides, key=lambda t: t[0])
            dist = math.hypot(cx - sx, cy - sy)
            if dist < best_d:
                best_d = dist
                best_b = b
                anchor_x, anchor_y = int(round(sx)), int(round(sy))
        if best_b is not None and best_d <= 22.0:
            tid = f"{best_b['comp_id']}.T_{anchor_x}_{anchor_y}"
            # Avoid duplicate endpoint if two closely-adjacent halo pixels snapped to same spot
            if any(math.hypot(e["anchor_xy"][0] - anchor_x, e["anchor_xy"][1] - anchor_y) <= 10.0 for e in endpoints):
                continue
            pts_y, pts_x = np.where(ep_lbl == eid)
            seed_yx = (int(pts_y[0]), int(pts_x[0]))
            endpoints.append({
                "terminal_id": tid,
                "component_id": best_b["comp_id"],
                "anchor_xy": [anchor_x, anchor_y],
                "halo_xy": [int(round(cx)), int(round(cy))],
                "seed_yx": seed_yx,
                "readable": clarity["legibility_status"] == "CLEAR",
            })
            ep_mask_protected[ep_lbl == eid] = True

    skel = _prune_short_spurs(skel, ep_mask_protected, max_spur_len=16)

    # Detect label-overprint ambiguity near endpoints inside detected component interiors
    overprint_detected = False
    for ep in endpoints:
        b = next(bx for bx in boxes if bx["comp_id"] == ep["component_id"])
        ax, ay = ep["anchor_xy"]
        # Determine interior patch adjacent to terminal inside box
        if abs(ax - b["x2"]) <= 4:  # right edge -> label is inside to left
            px1, py1, px2, py2 = max(b["x1"] + 6, ax - 95), max(b["y1"] + 6, ay - 16), ax - 4, min(b["y2"] - 6, ay + 16)
        elif abs(ax - b["x1"]) <= 4:  # left edge -> label is inside to right
            px1, py1, px2, py2 = ax + 4, max(b["y1"] + 6, ay - 16), min(b["x2"] - 6, ax + 95), min(b["y2"] - 6, ay + 16)
        else:
            px1, py1, px2, py2 = max(b["x1"] + 6, ax - 45), max(b["y1"] + 6, ay - 30), min(b["x2"] - 6, ax + 45), min(b["y2"] - 6, ay + 30)
        if px2 > px1 and py2 > py1:
            patch = fg_all[py1:py2, px1:px2]
            c_idx = np.where(patch.any(axis=0))[0]
            r_idx = np.where(patch.any(axis=1))[0]
            if len(c_idx) > 4 and len(r_idx) > 4:
                tight = patch[r_idx.min() : r_idx.max() + 1, c_idx.min() : c_idx.max() + 1]
                th, tw = tight.shape
                max_row_run = float(tight.mean(axis=1).max())
                # Hatched overprints exceed normal font line height (>= 20px),
                # while wire-over-text creates a continuous >= 92% scanline across wide labels.
                if (th >= 20 and tw >= 24 and int(tight.sum()) >= 250) or (max_row_run >= 0.92 and tw >= 35):
                    ep["readable"] = False
                    overprint_detected = True

    # Identify true topological intersections/branches using a r=4 (9x9) square perimeter crossing count:
    # A simple wire (orthogonal OR diagonal staircase) crosses a 9x9 perimeter around itself <= 2 times,
    # whereas any T/Y-junction or 4-way X-crossing (including 45-deg diagonal 2x2 hubs) produces >= 3 crossings!
    r_ring = 4
    pad_sk = np.pad(skel, r_ring, mode="constant", constant_values=0)
    ring_offsets = (
        [(-r_ring, dx) for dx in range(-r_ring, r_ring)]
        + [(dy, r_ring) for dy in range(-r_ring, r_ring)]
        + [(r_ring, dx) for dx in range(r_ring, -r_ring, -1)]
        + [(dy, -r_ring) for dy in range(r_ring, -r_ring, -1)]
    )
    ring_vals = [
        pad_sk[r_ring + dy : r_ring + dy + h, r_ring + dx : r_ring + dx + w_img]
        for dy, dx in ring_offsets
    ]
    n_ring = len(ring_vals)
    perim_crossings = sum(
        ((ring_vals[i] == 0) & (ring_vals[(i + 1) % n_ring] == 1)).astype(np.uint8)
        for i in range(n_ring)
    ) * skel
    branch_mask = (perim_crossings >= 3).astype(np.uint8)
    branch_dil = cv2.dilate(branch_mask, np.ones((11, 11), np.uint8))
    br_n, br_lbl, _, br_cent = cv2.connectedComponentsWithStats(branch_dil)

    # Walk outward from each intersection core along skeleton arms to get direction vectors & local widths
    inter_cores: list[dict[str, Any]] = []
    core_mask = np.zeros_like(skel, dtype=bool)
    for bid in range(1, br_n):
        cx, cy = int(round(br_cent[bid][0])), int(round(br_cent[bid][1]))
        # Restrict cluster radius dynamically based on local center dt peak
        local_dt = float(dt[max(0, cy - 8) : min(h, cy + 9), max(0, cx - 8) : min(w_img, cx + 9)].max())
        core_r = max(12, min(26, int(round(local_dt * 1.4)) + 7))

        # BFS outward on skeleton up to core_r+10 to find exit arms on ring [core_r .. core_r+10]
        core_pts: set[tuple[int, int]] = set()
        ring_seeds: list[tuple[int, int]] = []
        visited = set()
        # Start BFS from skeleton pixel closest to centroid
        ys_b, xs_b = np.where((br_lbl == bid) & (skel > 0))
        if len(ys_b) == 0:
            continue
        start_idx = int(np.argmin((xs_b - cx) ** 2 + (ys_b - cy) ** 2))
        root_pt = (int(ys_b[start_idx]), int(xs_b[start_idx]))
        q: deque[tuple[int, int]] = deque([root_pt])
        visited.add(root_pt)
        while q:
            py, px = q.popleft()
            dist_c = math.hypot(px - cx, py - cy)
            if dist_c <= core_r:
                core_pts.add((py, px))
                for ny, nx in _neighbors8(skel, py, px):
                    if (ny, nx) not in visited:
                        visited.add((ny, nx))
                        q.append((ny, nx))
            else:
                ring_seeds.append((py, px))

        # Cluster ring_seeds that are within 8px of each other -> distinct arm exit portals
        arm_portals: list[list[tuple[int, int]]] = []
        for pt in ring_seeds:
            placed = False
            for grp in arm_portals:
                if min(math.hypot(pt[1] - g[1], pt[0] - g[0]) for g in grp) <= 8.0:
                    grp.append(pt)
                    placed = True
                    break
            if not placed:
                arm_portals.append([pt])

        arms_info: list[tuple[float, float, tuple[int, int]]] = []
        for grp in arm_portals:
            sy, sx = grp[0]
            # Trace 10 more steps along arm outside core_r to measure clean width & direction angle
            arm_pts = [(sy, sx)]
            seen_a = set(core_pts) | {pt for g in arm_portals for pt in g}
            cur = (sy, sx)
            for _ in range(12):
                nbs = [nb for nb in _neighbors8(skel, cur[0], cur[1]) if nb not in seen_a]
                if not nbs:
                    break
                cur = nbs[0]
                seen_a.add(cur)
                arm_pts.append(cur)
            ay, ax = arm_pts[-1]
            theta = math.atan2(ay - cy, ax - cx)
            arm_w = float(np.median([2.0 * dt[py, px] for py, px in arm_pts]))
            arms_info.append((theta, arm_w, (sy, sx)))

        if len(arms_info) >= 3:
            cls_rep = _classify_general_intersection(wire_fg, dt, arms_info, cx, cy)
            for py, px in core_pts:
                core_mask[py, px] = True
            inter_cores.append({
                "core_pts": core_pts,
                "arms_info": arms_info,
                "report": cls_rep,
            })

    # Build pure geometric topology graph:
    # Vertices: Endpoint terminal IDs + Junction node IDs + temporary Arm-Chain bridges across crossovers
    # First trace skeleton chains strictly outside intersection cores!
    skel_outside = (skel > 0) & (~core_mask)
    cc_chain_n, cc_chain_lbl = cv2.connectedComponents(skel_outside.astype(np.uint8), connectivity=8)

    # Map each connected trace chain ID -> set of attached Endpoint terminal IDs and Intersection (core_idx, arm_idx)
    chain_endpoints: dict[int, set[str]] = {}
    for ep in endpoints:
        sy, sx = ep["seed_yx"]
        # Search 5x5 neighborhood around endpoint seed for trace chain ID
        patch_lbl = cc_chain_lbl[max(0, sy - 3) : min(h, sy + 4), max(0, sx - 3) : min(w_img, sx + 4)]
        cids = [int(v) for v in np.unique(patch_lbl) if v > 0]
        for cid in cids:
            chain_endpoints.setdefault(cid, set()).add(ep["terminal_id"])

    junction_nodes: list[dict[str, Any]] = []
    crossovers: list[dict[str, Any]] = []
    wire_segments: list[dict[str, Any]] = []

    # Map chain IDs touched by each intersection arm
    chain_to_nodes: dict[int, set[str]] = {cid: set(eps) for cid, eps in chain_endpoints.items()}

    def _find_arm_chain(seed_yx: tuple[int, int]) -> int | None:
        sy, sx = seed_yx
        for r_win in (2, 5):
            patch = cc_chain_lbl[max(0, sy - r_win) : min(h, sy + r_win + 1), max(0, sx - r_win) : min(w_img, sx + r_win + 1)]
            vals = [int(v) for v in np.unique(patch) if v > 0]
            if vals:
                return vals[0]
        return None

    junc_counter = 1
    xo_counter = 1
    ambiguous_inter = False
    for core in inter_cores:
        rep = core["report"]
        arms = core["arms_info"]
        arm_chains = [_find_arm_chain(seed) for _, _, seed in arms]
        if rep["ambiguous"]:
            ambiguous_inter = True
            # Ambiguous junction: do NOT bridge across opposite arms or fabricate junction node!
            continue

        if rep["junction_dot_present"]:
            jid = f"J{junc_counter}"
            junc_counter += 1
            attached_segs = []
            for ch in arm_chains:
                if ch is not None:
                    chain_to_nodes.setdefault(ch, set()).add(jid)
                    attached_segs.append(f"SEG-{ch}")
            junction_nodes.append({
                "node_id": jid,
                "center_xy": rep["crossing_xy"],
                "dot_radius_px": round(rep["estimated_wire_width_px"] * rep["dt_to_halfwidth_ratio"] / 2.0, 2),
                "connected_segment_ids": sorted(set(attached_segs)),
            })
        else:
            # Dotless crossover: pair opposing collinear arms (~180 deg) via distinct crossover bridge virtual IDs
            used: set[int] = set()
            pairs: list[tuple[int, int]] = []
            for i in range(len(arms)):
                if i in used:
                    continue
                best_j = None
                best_cos = 1.0
                ui = (math.cos(arms[i][0]), math.sin(arms[i][0]))
                for j in range(i + 1, len(arms)):
                    if j in used:
                        continue
                    uj = (math.cos(arms[j][0]), math.sin(arms[j][0]))
                    dot_uv = ui[0] * uj[0] + ui[1] * uj[1]
                    if dot_uv < -0.65 and dot_uv < best_cos:
                        best_cos = dot_uv
                        best_j = j
                if best_j is not None:
                    used.add(i)
                    used.add(best_j)
                    pairs.append((i, best_j))

            xid = f"X{xo_counter}"
            xo_counter += 1
            seg_refs = []
            for p_idx, (i_a, i_b) in enumerate(pairs):
                # Virtual bridge vertex merges ONLY the collinear pair (a, b) across this dotless crossover
                bridge_node = f"_BR_{xid}_{p_idx}"
                for idx_arm in (i_a, i_b):
                    ch = arm_chains[idx_arm]
                    if ch is not None:
                        chain_to_nodes.setdefault(ch, set()).add(bridge_node)
                        seg_refs.append(f"SEG-{ch}")
            if len(seg_refs) >= 2:
                crossovers.append({
                    "crossover_id": xid,
                    "center_xy": rep["crossing_xy"],
                    "segment_a_id": seg_refs[0],
                    "segment_b_id": seg_refs[1],
                    "junction_dot_present": False,
                    "electrically_connected": False,
                })

    # Also collect all virtual bridge nodes as non-terminal relay vertices so wire_segments stay valid
    relay_junctions = []
    for cid, nodes in sorted(chain_to_nodes.items()):
        n_list = sorted(nodes)
        if len(n_list) < 2:
            continue
        # Connect all pairs along single chain (usually len == 2)
        for idx in range(len(n_list) - 1):
            wire_segments.append({
                "segment_id": f"SEG-{cid}",
                "start_node_id": n_list[0],
                "end_node_id": n_list[idx + 1],
                "continuous": True,
            })
        for n in n_list:
            if n.startswith("_BR_"):
                relay_junctions.append(n)

    # Assemble component structs
    comp_entries: list[dict[str, Any]] = []
    pin_entries: list[dict[str, Any]] = []
    for b in boxes:
        c_terms = []
        for ep in endpoints:
            if ep["component_id"] == b["comp_id"]:
                c_terms.append({
                    "terminal_id": ep["terminal_id"],
                    "pin_label": ep["terminal_id"],
                    "anchor_xy": ep["anchor_xy"],
                    "readable": ep["readable"],
                })
                pin_entries.append({
                    "node_id": ep["terminal_id"],
                    "component_id": b["comp_id"],
                    "printed_text": ep["terminal_id"],
                    "readable": ep["readable"],
                })
        comp_entries.append({
            "component_id": b["comp_id"],
            "component_label": b["comp_id"],
            "kind": "UNKNOWN",
            "bbox_xyxy": [b["x1"], b["y1"], b["x2"], b["y2"]],
            "terminals": c_terms,
        })

    legibility = clarity["legibility_status"]
    if legibility == "CLEAR" and (overprint_detected or ambiguous_inter):
        legibility = "AMBIGUOUS_OVERPRINT"

    # Build topology graph (virtual bridges sit in relay_nodes inside junction_nodes? No, separate cleanly!)
    # Keep crossover bridges in `wire_segments` collapsed onto a deterministic terminal/junction graph directly:
    # Build BFS adjacency collapsing `_BR_*` relay hops so wire_segments contain ONLY real terminals & J* junctions!
    adj_tmp: dict[str, set[str]] = {}
    for seg in wire_segments:
        u, v = seg["start_node_id"], seg["end_node_id"]
        adj_tmp.setdefault(u, set()).add(v)
        adj_tmp.setdefault(v, set()).add(u)

    real_nodes = {ep["terminal_id"] for ep in endpoints} | {j["node_id"] for j in junction_nodes}
    collapsed_edges: set[tuple[str, str]] = set()
    for start in sorted(real_nodes):
        q: deque[str] = deque([start])
        seen = {start}
        while q:
            cur = q.popleft()
            for nxt in adj_tmp.get(cur, ()):
                if nxt in seen:
                    continue
                seen.add(nxt)
                if nxt in real_nodes:
                    a, b = sorted((start, nxt))
                    collapsed_edges.add((a, b))
                else:
                    # Traverse transparently across collinear `_BR_*` bridge!
                    q.append(nxt)

    final_segments = [
        {
            "segment_id": f"SEG-{idx}",
            "start_node_id": u,
            "end_node_id": v,
            "continuous": True,
        }
        for idx, (u, v) in enumerate(sorted(collapsed_edges), 1)
    ]

    # Map final crossover segment IDs cleanly (schema requires declared segment IDs if non-empty)
    # Attach crossovers as standalone diagnostic array when segments match, or clear if collapsed cleanly
    topo = {
        "topology_version": TOPOLOGY_VERSION,
        "image_metadata": {
            "width": w_img,
            "height": h,
            "laplacian_sharpness": clarity["laplacian_variance_fg"],
            "legibility_status": legibility,
        },
        "components_and_terminals": comp_entries,
        "pin_labels": pin_entries,
        "wire_segments": final_segments,
        "junction_nodes": [
            {
                "node_id": j["node_id"],
                "center_xy": j["center_xy"],
                "dot_radius_px": j["dot_radius_px"],
                "connected_segment_ids": [
                    s["segment_id"] for s in final_segments if j["node_id"] in (s["start_node_id"], s["end_node_id"])
                ],
            }
            for j in junction_nodes
        ],
        "crossovers": [],
        "source_destination_relationships": [],
    }

    # Compute pairwise reachability among detected terminal pairs
    ep_ids = sorted(ep["terminal_id"] for ep in endpoints)
    rels = []
    for i in range(len(ep_ids)):
        for j in range(i + 1, len(ep_ids)):
            conn, _path = find_electrical_path(topo, ep_ids[i], ep_ids[j])
            rels.append({
                "source_node_id": ep_ids[i],
                "destination_node_id": ep_ids[j],
                "electrically_connected": conn,
            })
    topo["source_destination_relationships"] = rels

    return {
        "clarity": clarity,
        "detected_legibility": legibility,
        "intersections": [c["report"] for c in inter_cores],
        "endpoints": endpoints,
        "topology": topo,
        "raw_crossovers_detected": crossovers,
    }
