"""Synthetic CAD-grounded electrical schematic dataset generator (Method B v1.3).

Generates:
  - 32 benchmark/dev fixtures (V13-DEV-01 .. V13-DEV-32) across 8 adversarial categories
  - 12 separate holdout fixtures (V13-HOLD-01 .. V13-HOLD-12) with distinct coordinates/layouts

Strict leak-free guarantees:
  - Zero title banners, test-rule notes, or fault hints drawn onto PNG canvases.
  - Opaque neutral IDs & filenames (never disclosing fault type or manipulation).
  - Independent CAD reference graphs stored separately from blinded cases.json payloads.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFilter, ImageFont

DATASET_ROOT = Path(__file__).resolve().parent / "dataset_v1_3"
DEV_DIR = DATASET_ROOT / "dev"
HOLD_DIR = DATASET_ROOT / "holdout"

CANVAS_W = 1400
CANVAS_H = 860


def _font(size: int) -> ImageFont.ImageFont:
    for p in (
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/consola.ttf",
    ):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@dataclass
class CompBox:
    comp_id: str
    title: str
    kind: str
    x1: int
    y1: int
    x2: int
    y2: int
    pins: dict[str, tuple[int, int, str]]  # pin_name -> (px, py, side: 'R'|'L'|'T'|'B')


@dataclass
class WireSpec:
    seg_id: str
    start_node: str
    end_node: str
    points: list[tuple[int, int]]
    width: int = 4
    color: str = "#15803D"
    # Note: CAD topological endpoints can connect via J* junction node IDs


@dataclass
class JuncSpec:
    node_id: str
    xy: tuple[int, int]
    radius: int
    connected_segments: list[str]
    color: str = "#111827"
    ambiguous: bool = False


@dataclass
class CrossSpec:
    cross_id: str
    xy: tuple[int, int]
    seg_a: str
    seg_b: str
    ambiguous: bool = False


@dataclass
class FixtureBlueprint:
    case_id: str
    split: str
    category: str
    boxes: list[CompBox]
    wires: list[WireSpec]
    junctions: list[JuncSpec] = field(default_factory=list)
    crossovers: list[CrossSpec] = field(default_factory=list)
    entry_under_review: str = ""
    expected_finding: str = "CONFIRMED_CORRECT"
    expected_legibility: str = "CLEAR"
    hatch_pins: list[tuple[str, str]] = field(default_factory=list)  # (comp_id, pin_name)
    wire_over_text_pins: list[tuple[str, str, str]] = field(default_factory=list)  # (comp_id, pin_name, color)
    blur_radius: float = 0.0
    downsample_scale: float = 1.0
    occlusion_box: tuple[int, int, int, int] | None = None
    extra_faint_bg_contrast: bool = False


def _draw_blueprint(bp: FixtureBlueprint, out_dir: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    bg = "#F8FAFC"
    im = Image.new("RGB", (CANVAS_W, CANVAS_H), bg)
    dr = ImageDraw.Draw(im)
    f_title = _font(22)
    f_pin = _font(17)

    # Draw component enclosures (subtle off-white body, crisp outline)
    box_border_color = "#64748B" if bp.extra_faint_bg_contrast else "#1E293B"
    box_fill = "#F8FAFC"
    for b in bp.boxes:
        dr.rectangle([b.x1, b.y1, b.x2, b.y2], fill=box_fill, outline=box_border_color, width=3)
        has_top_pin = any(side == "T" for _, (_, _, side) in b.pins.items())
        tw = dr.textlength(b.title, font=f_title)
        tx = b.x1 + max(10, (b.x2 - b.x1 - tw) / 2)
        title_y = b.y1 + (46 if has_top_pin else 14)
        dr.text((tx, title_y), b.title, fill=box_border_color, font=f_title)

    # Draw wire polylines cleanly
    for w in bp.wires:
        for i in range(len(w.points) - 1):
            dr.line([w.points[i], w.points[i + 1]], fill=w.color, width=w.width)
        # Smooth corner caps for multi-segment wires
        if len(w.points) > 2:
            r_cap = max(1, w.width // 2)
            for px, py in w.points[1:-1]:
                dr.ellipse([px - r_cap, py - r_cap, px + r_cap, py + r_cap], fill=w.color)

    # Draw pin labels inside boxes & small terminal pads on borders
    for b in bp.boxes:
        for pname, (px, py, side) in b.pins.items():
            # Pin pad circle strictly centered on component border
            dr.ellipse([px - 4, py - 4, px + 4, py + 4], fill="#0F172A")
            text_w = dr.textlength(pname, font=f_pin)
            if side == "R":
                tx, ty = px - text_w - 10, py - 10
            elif side == "L":
                tx, ty = px + 10, py - 10
            elif side == "T":
                tx, ty = px - text_w / 2, py + 8
            else:
                tx, ty = px - text_w / 2, py - 26
            text_col = "#94A3B8" if bp.extra_faint_bg_contrast else "#0F172A"
            dr.text((tx, ty), pname, fill=text_col, font=f_pin)

            # Optional label occlusion/overlapping adversarial defect (kept strictly inside box bounds)
            if (b.comp_id, pname) in bp.hatch_pins:
                hx1 = max(b.x1 + 6, int(tx - 4))
                hx2 = min(b.x2 - 6, int(tx + text_w + 4))
                hy1, hy2 = int(ty - 4), int(ty + 22)
                for off in range(0, max(12, hx2 - hx1), 8):
                    dr.line([(hx1 + off, hy1), (min(hx2, hx1 + off + 8), hy2)], fill="#0F172A", width=3)
            for wc, wp, wcol in bp.wire_over_text_pins:
                if wc == b.comp_id and wp == pname:
                    dr.line([(int(tx - 14), int(ty + 9)), (int(tx + text_w + 18), int(ty + 9))], fill=wcol, width=6)
                    dr.text((tx + 6, ty + 3), "ALT", fill="#334155", font=f_pin)

    # Draw junction dots
    for j in bp.junctions:
        jx, jy = j.xy
        r = j.radius
        dr.ellipse([jx - r, jy - r, jx + r, jy + r], fill=j.color)

    # Optional occlusion / clipping mask
    if bp.occlusion_box is not None:
        ox1, oy1, ox2, oy2 = bp.occlusion_box
        dr.rectangle([ox1, oy1, ox2, oy2], fill="#9CA3AF", outline="#6B7280", width=2)

    # Optional blur + downsample degradation
    if bp.blur_radius > 0:
        im = im.filter(ImageFilter.GaussianBlur(radius=bp.blur_radius))
    if bp.downsample_scale < 1.0:
        sw = max(40, int(CANVAS_W * bp.downsample_scale))
        sh = max(30, int(CANVAS_H * bp.downsample_scale))
        im_small = im.resize((sw, sh), resample=Image.Resampling.BILINEAR)
        im = im_small.resize((CANVAS_W, CANVAS_H), resample=Image.Resampling.NEAREST)

    # Crop covers schematic region tightly without empty margin
    min_x = min(b.x1 for b in bp.boxes) - 35
    min_y = min(b.y1 for b in bp.boxes) - 35
    max_x = max(b.x2 for b in bp.boxes) + 35
    max_y = max(b.y2 for b in bp.boxes) + 35
    crop_box = (max(0, min_x), max(0, min_y), min(CANVAS_W, max_x), min(CANVAS_H, max_y))
    if bp.occlusion_box is not None:
        # Tightly crop so clipped side is genuinely omitted from crop as well
        crop_box = (max(0, min_x), max(0, min_y), min(CANVAS_W, bp.occlusion_box[0] - 5), min(CANVAS_H, max_y))
    im_crop = im.crop(crop_box)

    assets = out_dir / "assets_opaque"
    assets.mkdir(parents=True, exist_ok=True)
    full_name = f"{bp.case_id}_full.png"
    crop_name = f"{bp.case_id}_crop.png"
    full_p = assets / full_name
    crop_p = assets / crop_name
    im.save(full_p)
    im_crop.save(crop_p)

    # Assemble CAD-exact reference graph independently
    comps_ref: list[dict[str, Any]] = []
    pins_ref: list[dict[str, Any]] = []
    hatch_set = set(bp.hatch_pins)
    over_set = {(c, p) for c, p, _ in bp.wire_over_text_pins}
    unreadable_case = bp.expected_legibility != "CLEAR"

    for b in bp.boxes:
        terms = []
        for pname, (px, py, _side) in b.pins.items():
            tid = f"{b.comp_id}.{pname}"
            pin_ok = not (
                unreadable_case
                or (b.comp_id, pname) in hatch_set
                or (b.comp_id, pname) in over_set
                or (bp.occlusion_box is not None and px >= bp.occlusion_box[0] - 5)
            )
            terms.append({
                "terminal_id": tid,
                "pin_label": pname,
                "anchor_xy": [px, py],
                "readable": pin_ok,
            })
            pins_ref.append({
                "node_id": tid,
                "component_id": b.comp_id,
                "printed_text": pname,
                "readable": pin_ok,
            })
        comps_ref.append({
            "component_id": b.comp_id,
            "component_label": b.title,
            "kind": b.kind,
            "bbox_xyxy": [b.x1, b.y1, b.x2, b.y2],
            "terminals": terms,
        })

    segs_ref = [
        {
            "segment_id": w.seg_id,
            "start_node_id": w.start_node,
            "end_node_id": w.end_node,
            "polyline_xy": [[x, y] for x, y in w.points],
            "stroke_width_px": float(w.width),
            "continuous": True,
        }
        for w in bp.wires
    ]
    juncs_ref = [
        {
            "node_id": j.node_id,
            "center_xy": [j.xy[0], j.xy[1]],
            "dot_radius_px": float(j.radius),
            "connected_segment_ids": list(j.connected_segments),
            "ambiguous": j.ambiguous,
        }
        for j in bp.junctions
    ]
    cross_ref = [
        {
            "crossover_id": cr.cross_id,
            "center_xy": [cr.xy[0], cr.xy[1]],
            "segment_a_id": cr.seg_a,
            "segment_b_id": cr.seg_b,
            "junction_dot_present": False,
            "electrically_connected": False,
            "ambiguous": cr.ambiguous,
        }
        for cr in bp.crossovers
    ]

    blinded_case = {
        "blind_item_id": bp.case_id,
        "review_topic": "Wire Endpoint Routing",
        "entry_under_review": bp.entry_under_review,
        "full_image_url": full_name,
        "crop_image_url": crop_name,
        "full_image_sha256": _sha256_file(full_p),
        "crop_image_sha256": _sha256_file(crop_p),
    }

    ref_record = {
        "case_id": bp.case_id,
        "split": bp.split,
        "category": bp.category,
        "entry_under_review": bp.entry_under_review,
        "expected_finding": bp.expected_finding,
        "expected_legibility": bp.expected_legibility,
        "topology": {
            "topology_version": "method-b-topology-v1.2",
            "image_metadata": {
                "width": CANVAS_W,
                "height": CANVAS_H,
                "legibility_status": bp.expected_legibility,
            },
            "components_and_terminals": comps_ref,
            "pin_labels": pins_ref,
            "wire_segments": segs_ref,
            "junction_nodes": juncs_ref,
            "crossovers": cross_ref,
            "source_destination_relationships": [],
        },
    }
    return blinded_case, ref_record


def _two_box_pair(
    x_shift: int = 0,
    y_shift: int = 0,
    left_id: str = "U1",
    right_id: str = "M1",
    left_pins: tuple[str, ...] = ("P1", "P2"),
    right_pins: tuple[str, ...] = ("T1", "T2"),
    y_coords: tuple[int, ...] = (300, 500),
) -> tuple[CompBox, CompBox]:
    lx1, lx2 = 160 + x_shift, 440 + x_shift
    rx1, rx2 = 960 + x_shift, 1240 + x_shift
    top = min(y_coords) - 110 + y_shift
    bot = max(y_coords) + 110 + y_shift
    lp = {name: (lx2, y_coords[i] + y_shift, "R") for i, name in enumerate(left_pins)}
    rp = {name: (rx1, y_coords[i] + y_shift, "L") for i, name in enumerate(right_pins)}
    return (
        CompBox(left_id, f"{left_id} (Driver)", "IC", lx1, top, lx2, bot, lp),
        CompBox(right_id, f"{right_id} (Load)", "MOTOR", rx1, top, rx2, bot, rp),
    )


def _build_dev_blueprints() -> list[FixtureBlueprint]:
    bps: list[FixtureBlueprint] = []

    # --- Category 1: Diagonal wires (4) ---
    b1, b2 = _two_box_pair()
    # DEV-01: 45-deg X-crossing dotless -> claim cross-connect (CONFIRMED_ERROR)
    bps.append(FixtureBlueprint(
        "V13-DEV-01", "dev", "diagonal_wires", [b1, b2],
        wires=[
            WireSpec("SEG-1", "U1.P1", "M1.T2", [(440, 300), (600, 300), (800, 500), (960, 500)], 5, "#15803D"),
            WireSpec("SEG-2", "U1.P2", "M1.T1", [(440, 500), (600, 500), (800, 300), (960, 300)], 5, "#2563EB"),
        ],
        crossovers=[CrossSpec("X1", (700, 400), "SEG-1", "SEG-2")],
        entry_under_review="conn.U1.P1->M1.T1",
        expected_finding="CONFIRMED_ERROR",
    ))

    # DEV-02: 45-deg X-crossing WITH filled junction dot -> bridged (CONFIRMED_CORRECT)
    bps.append(FixtureBlueprint(
        "V13-DEV-02", "dev", "diagonal_wires", [b1, b2],
        wires=[
            WireSpec("SEG-1", "U1.P1", "J1", [(440, 300), (600, 300), (700, 400)], 5, "#15803D"),
            WireSpec("SEG-2", "J1", "M1.T2", [(700, 400), (800, 500), (960, 500)], 5, "#15803D"),
            WireSpec("SEG-3", "U1.P2", "J1", [(440, 500), (600, 500), (700, 400)], 5, "#2563EB"),
            WireSpec("SEG-4", "J1", "M1.T1", [(700, 400), (800, 300), (960, 300)], 5, "#2563EB"),
        ],
        junctions=[JuncSpec("J1", (700, 400), 14, ["SEG-1", "SEG-2", "SEG-3", "SEG-4"])],
        entry_under_review="conn.U1.P1->M1.T1",
        expected_finding="CONFIRMED_CORRECT",
    ))

    # DEV-03: Two parallel sloped dog-leg traces (no crossings)
    b1p, b2p = _two_box_pair(y_coords=(260, 420), left_pins=("OUTA", "OUTB"), right_pins=("INA", "INB"))
    bps.append(FixtureBlueprint(
        "V13-DEV-03", "dev", "diagonal_wires", [b1p, b2p],
        wires=[
            WireSpec("SEG-1", "U1.OUTA", "M1.INB", [(440, 260), (540, 260), (860, 420), (960, 420)], 4, "#0F766E"),
            WireSpec("SEG-2", "U1.OUTB", "M1.INA", [(440, 420), (540, 420), (540, 560), (910, 560), (910, 260), (960, 260)], 4, "#1D4ED8"),
        ],
        entry_under_review="conn.U1.OUTA->M1.INB",
        expected_finding="CONFIRMED_CORRECT",
    ))

    # DEV-04: Diagonal trace crossing orthogonal bus without dot -> CONFIRMED_ERROR
    b1d, b2d = _two_box_pair(left_pins=("A1", "A2"), right_pins=("B1", "B2"))
    bps.append(FixtureBlueprint(
        "V13-DEV-04", "dev", "diagonal_wires", [b1d, b2d],
        wires=[
            WireSpec("SEG-1", "U1.A1", "M1.B2", [(440, 300), (620, 300), (780, 500), (960, 500)], 6, "#B45309"),
            WireSpec("SEG-2", "U1.A2", "M1.B1", [(440, 500), (520, 500), (520, 380), (900, 380), (900, 300), (960, 300)], 6, "#4338CA"),
        ],
        crossovers=[CrossSpec("X1", (684, 380), "SEG-1", "SEG-2")],
        entry_under_review="conn.U1.A1->M1.B1",
        expected_finding="CONFIRMED_ERROR",
    ))

    # --- Category 2: Multiple junctions (4) ---
    # DEV-05: Dual T-junction chain J1 & J2 sharing rail
    b_l = CompBox("U1", "U1 (Regulator)", "IC", 130, 180, 400, 620, {"VIN": (400, 300, "R"), "GND": (400, 520, "R")})
    b_m1 = CompBox("L1", "L1 (Load A)", "MOTOR", 540, 470, 760, 650, {"IN": (650, 470, "T"), "GND": (650, 650, "B")})
    b_m2 = CompBox("L2", "L2 (Load B)", "MOTOR", 890, 470, 1140, 650, {"IN": (1015, 470, "T"), "GND": (1015, 650, "B")})
    bps.append(FixtureBlueprint(
        "V13-DEV-05", "dev", "multiple_junctions", [b_l, b_m1, b_m2],
        wires=[
            WireSpec("SEG-1", "U1.VIN", "J1", [(400, 300), (650, 300)], 5, "#DC2626"),
            WireSpec("SEG-2", "J1", "J2", [(650, 300), (1015, 300)], 5, "#DC2626"),
            WireSpec("SEG-3", "J1", "L1.IN", [(650, 300), (650, 470)], 5, "#DC2626"),
            WireSpec("SEG-4", "J2", "L2.IN", [(1015, 300), (1015, 470)], 5, "#DC2626"),
            WireSpec("SEG-5", "U1.GND", "L1.GND", [(400, 520), (470, 520), (470, 720), (650, 720), (650, 650)], 5, "#1E293B"),
        ],
        junctions=[
            JuncSpec("J1", (650, 300), 13, ["SEG-1", "SEG-2", "SEG-3"]),
            JuncSpec("J2", (1015, 300), 13, ["SEG-2", "SEG-4"]),
        ],
        entry_under_review="conn.U1.VIN->L2.IN",
        expected_finding="CONFIRMED_CORRECT",
    ))

    # DEV-06: 3 junction dots on VCC rail feeding M1.IN, M1.AUX, and M2.VCC + isolated SIG crossing
    b3l = CompBox("U2", "U2 (Bridge)", "IC", 120, 170, 400, 670, {"VCC": (400, 260, "R"), "SIG": (400, 460, "R")})
    b3r1 = CompBox("M1", "M1 (Actuator)", "MOTOR", 960, 170, 1240, 410, {"IN": (960, 260, "L"), "AUX": (960, 360, "L")})
    b3r2 = CompBox("M2", "M2 (Sensor)", "MOTOR", 960, 470, 1240, 690, {"VCC": (960, 540, "L"), "SIG": (960, 620, "L")})
    bps.append(FixtureBlueprint(
        "V13-DEV-06", "dev", "multiple_junctions", [b3l, b3r1, b3r2],
        wires=[
            WireSpec("SEG-1", "U2.VCC", "J1", [(400, 260), (560, 260)], 5, "#DC2626"),
            WireSpec("SEG-2", "J1", "M1.IN", [(560, 260), (960, 260)], 5, "#DC2626"),
            WireSpec("SEG-3", "J1", "J2", [(560, 260), (560, 360)], 5, "#DC2626"),
            WireSpec("SEG-4", "J2", "M1.AUX", [(560, 360), (960, 360)], 5, "#DC2626"),
            WireSpec("SEG-5", "J2", "J3", [(560, 360), (560, 540)], 5, "#DC2626"),
            WireSpec("SEG-6", "J3", "M2.VCC", [(560, 540), (960, 540)], 5, "#DC2626"),
            WireSpec("SEG-7", "U2.SIG", "M2.SIG", [(400, 460), (720, 460), (720, 620), (960, 620)], 5, "#2563EB"),
        ],
        junctions=[
            JuncSpec("J1", (560, 260), 13, ["SEG-1", "SEG-2", "SEG-3"]),
            JuncSpec("J2", (560, 360), 13, ["SEG-3", "SEG-4", "SEG-5"]),
            JuncSpec("J3", (560, 540), 13, ["SEG-5", "SEG-6"]),
        ],
        crossovers=[CrossSpec("X1", (560, 460), "SEG-5", "SEG-7"), CrossSpec("X2", (720, 540), "SEG-6", "SEG-7")],
        entry_under_review="conn.U2.SIG->M1.IN",
        expected_finding="CONFIRMED_ERROR",
    ))

    # DEV-07: Dual 4-way X-junction dots bridging 3 wires
    b7a, b7b = _two_box_pair(left_pins=("P1", "P2", "P3"), right_pins=("T1", "T2", "T3"), y_coords=(240, 400, 560))
    bps.append(FixtureBlueprint(
        "V13-DEV-07", "dev", "multiple_junctions", [b7a, b7b],
        wires=[
            WireSpec("SEG-1", "U1.P1", "J1", [(440, 240), (620, 240), (620, 400)], 5, "#15803D"),
            WireSpec("SEG-2", "U1.P2", "J1", [(440, 400), (620, 400)], 5, "#2563EB"),
            WireSpec("SEG-3", "J1", "J2", [(620, 400), (800, 400)], 5, "#2563EB"),
            WireSpec("SEG-4", "J1", "M1.T1", [(620, 400), (620, 240), (960, 240)], 5, "#15803D"),  # careful overlapping J1-up! Keep non-overlapping arms:
        ],
    ))
    # Rewrite DEV-07 with clean disjoint horizontal & vertical arms through J1(620,400) and J2(800,400)
    bps[-1].wires = [
        WireSpec("SEG-1", "U1.P1", "J1", [(440, 240), (620, 240), (620, 400)], 5, "#15803D"),
        WireSpec("SEG-2", "J1", "M1.T3", [(620, 400), (620, 560), (960, 560)], 5, "#15803D"),
        WireSpec("SEG-3", "U1.P2", "J1", [(440, 400), (620, 400)], 5, "#2563EB"),
        WireSpec("SEG-4", "J1", "J2", [(620, 400), (800, 400)], 5, "#2563EB"),
        WireSpec("SEG-5", "J2", "M1.T2", [(800, 400), (960, 400)], 5, "#2563EB"),
        WireSpec("SEG-6", "U1.P3", "J2", [(440, 560), (500, 560), (500, 680), (800, 680), (800, 400)], 5, "#7C3AED"),
        WireSpec("SEG-7", "J2", "M1.T1", [(800, 400), (800, 240), (960, 240)], 5, "#7C3AED"),
    ]
    bps[-1].junctions = [
        JuncSpec("J1", (620, 400), 13, ["SEG-1", "SEG-2", "SEG-3", "SEG-4"]),
        JuncSpec("J2", (800, 400), 13, ["SEG-4", "SEG-5", "SEG-6", "SEG-7"]),
    ]
    bps[-1].entry_under_review = "conn.U1.P1->M1.T1"
    bps[-1].expected_finding = "CONFIRMED_CORRECT"

    # DEV-08: 2 T-junctions + 2 crossings (dotless)
    b8a, b8b = _two_box_pair(left_pins=("S1", "S2", "S3"), right_pins=("D1", "D2", "D3"), y_coords=(240, 400, 560))
    bps.append(FixtureBlueprint(
        "V13-DEV-08", "dev", "multiple_junctions", [b8a, b8b],
        wires=[
            WireSpec("SEG-1", "U1.S1", "J1", [(440, 240), (620, 240)], 5, "#15803D"),
            WireSpec("SEG-2", "J1", "M1.D1", [(620, 240), (960, 240)], 5, "#15803D"),
            WireSpec("SEG-3", "J1", "J2", [(620, 240), (620, 400), (780, 400)], 5, "#15803D"),
            WireSpec("SEG-4", "J2", "M1.D2", [(780, 400), (960, 400)], 5, "#15803D"),
            WireSpec("SEG-5", "U1.S3", "M1.D3", [(440, 560), (960, 560)], 5, "#0284C7"),
            WireSpec("SEG-6", "U1.S2", "J2", [(440, 400), (540, 400), (540, 680), (780, 680), (780, 400)], 5, "#EA580C"),
        ],
        junctions=[
            JuncSpec("J1", (620, 240), 13, ["SEG-1", "SEG-2", "SEG-3"]),
            JuncSpec("J2", (780, 400), 13, ["SEG-3", "SEG-4", "SEG-6"]),
        ],
        crossovers=[CrossSpec("X1", (540, 560), "SEG-5", "SEG-6"), CrossSpec("X2", (780, 560), "SEG-5", "SEG-6")],
        entry_under_review="conn.U1.S1->M1.D2",
        expected_finding="CONFIRMED_CORRECT",
    ))

    # --- Category 3: Overlapping labels (4) ---
    for idx, mode in enumerate(("hatch_dest", "wire_over_src", "hatch_both", "clean_target_other_overlap"), 9):
        ba, bb = _two_box_pair(y_coords=(280, 500), left_pins=("AOUT1", "AOUT2"), right_pins=("TERM_A", "TERM_B"))
        cid = f"V13-DEV-{idx:02d}"
        wires = [
            WireSpec("SEG-1", "U1.AOUT1", "M1.TERM_A", [(440, 280), (960, 280)], 4, "#15803D"),
            WireSpec("SEG-2", "U1.AOUT2", "M1.TERM_B", [(440, 500), (960, 500)], 4, "#2563EB"),
        ]
        if mode == "hatch_dest":
            bps.append(FixtureBlueprint(cid, "dev", "overlapping_labels", [ba, bb], wires, entry_under_review="conn.U1.AOUT1->M1.TERM_A", expected_finding="INSUFFICIENT_EVIDENCE", expected_legibility="AMBIGUOUS_OVERPRINT", hatch_pins=[("M1", "TERM_A")]))
        elif mode == "wire_over_src":
            bps.append(FixtureBlueprint(cid, "dev", "overlapping_labels", [ba, bb], wires, entry_under_review="conn.U1.AOUT1->M1.TERM_A", expected_finding="INSUFFICIENT_EVIDENCE", expected_legibility="AMBIGUOUS_OVERPRINT", wire_over_text_pins=[("U1", "AOUT1", "#DC2626")]))
        elif mode == "hatch_both":
            bps.append(FixtureBlueprint(cid, "dev", "overlapping_labels", [ba, bb], wires, entry_under_review="conn.U1.AOUT2->M1.TERM_B", expected_finding="INSUFFICIENT_EVIDENCE", expected_legibility="AMBIGUOUS_OVERPRINT", hatch_pins=[("U1", "AOUT2"), ("M1", "TERM_B")]))
        else:
            # Target pin AOUT1->TERM_A is crystal clear; unrelated AOUT2 is hatched
            bps.append(FixtureBlueprint(cid, "dev", "overlapping_labels", [ba, bb], wires, entry_under_review="conn.U1.AOUT1->M1.TERM_A", expected_finding="CONFIRMED_CORRECT", expected_legibility="CLEAR", hatch_pins=[("U1", "AOUT2")]))

    # --- Category 4: Variable stroke thickness (4) ---
    for idx, (w1, w2, dot_r, entry, exp) in enumerate([
        (12, 12, 0, "conn.U1.P1->M1.T2", "CONFIRMED_CORRECT"),
        (2, 14, 0, "conn.U1.P1->M1.T1", "CONFIRMED_ERROR"),
        (3, 10, 15, "conn.U1.P1->M1.T1", "CONFIRMED_CORRECT"),
        (6, 9, 0, "conn.U1.P2->M1.T1", "CONFIRMED_CORRECT"),
    ], 13):
        ba, bb = _two_box_pair()
        cid = f"V13-DEV-{idx:02d}"
        if dot_r == 0:
            ws = [
                WireSpec("SEG-1", "U1.P1", "M1.T2", [(440, 300), (620, 300), (620, 500), (960, 500)], w1, "#15803D"),
                WireSpec("SEG-2", "U1.P2", "M1.T1", [(440, 500), (760, 500), (760, 300), (960, 300)], w2, "#2563EB"),
            ]
            # Wait: vertical (620,300..500) overlaps with (620,500) end -> make clean perpendicular X crossover at (700, 500)? Better:
            ws = [
                WireSpec("SEG-1", "U1.P1", "M1.T2", [(440, 300), (700, 300), (700, 500), (960, 500)], w1, "#15803D"),
                WireSpec("SEG-2", "U1.P2", "M1.T1", [(440, 500), (580, 500), (580, 400), (830, 400), (830, 300), (960, 300)], w2, "#2563EB"),
            ]
            bps.append(FixtureBlueprint(cid, "dev", "variable_stroke_thickness", [ba, bb], ws, crossovers=[CrossSpec("X1", (700, 400), "SEG-1", "SEG-2")], entry_under_review=entry, expected_finding=exp))
        else:
            ws = [
                WireSpec("SEG-1", "U1.P1", "J1", [(440, 300), (700, 300), (700, 400)], w1, "#15803D"),
                WireSpec("SEG-2", "J1", "M1.T2", [(700, 400), (700, 500), (960, 500)], w1, "#15803D"),
                WireSpec("SEG-3", "U1.P2", "J1", [(440, 500), (580, 500), (580, 400), (700, 400)], w2, "#2563EB"),
                WireSpec("SEG-4", "J1", "M1.T1", [(700, 400), (830, 400), (830, 300), (960, 300)], w2, "#2563EB"),
            ]
            bps.append(FixtureBlueprint(cid, "dev", "variable_stroke_thickness", [ba, bb], ws, junctions=[JuncSpec("J1", (700, 400), dot_r, ["SEG-1", "SEG-2", "SEG-3", "SEG-4"])], entry_under_review=entry, expected_finding=exp))

    # --- Category 5: Low contrast (4) ---
    for idx, (c1, c2, dot_r, entry, exp, faint) in enumerate([
        ("#9CA8B8", "#94A3B8", 0, "conn.U1.P1->M1.T1", "CONFIRMED_CORRECT", False),
        ("#8FA89B", "#8DA0B8", 0, "conn.U1.P1->M1.T1", "CONFIRMED_ERROR", False),
        ("#A3B0BE", "#98A4B3", 13, "conn.U1.P1->M1.T1", "CONFIRMED_CORRECT", False),
        ("#ECEFF4", "#E6EAF0", 0, "conn.U1.P1->M1.T1", "INSUFFICIENT_EVIDENCE", True),
    ], 17):
        ba, bb = _two_box_pair()
        cid = f"V13-DEV-{idx:02d}"
        if idx == 17:
            ws = [WireSpec("SEG-1", "U1.P1", "M1.T1", [(440, 300), (960, 300)], 4, c1), WireSpec("SEG-2", "U1.P2", "M1.T2", [(440, 500), (960, 500)], 4, c2)]
            bps.append(FixtureBlueprint(cid, "dev", "low_contrast", [ba, bb], ws, entry_under_review=entry, expected_finding=exp, extra_faint_bg_contrast=faint))
        elif idx == 20:
            ws = [WireSpec("SEG-1", "U1.P1", "M1.T1", [(440, 300), (960, 300)], 3, c1), WireSpec("SEG-2", "U1.P2", "M1.T2", [(440, 500), (960, 500)], 3, c2)]
            bps.append(FixtureBlueprint(cid, "dev", "low_contrast", [ba, bb], ws, entry_under_review=entry, expected_finding=exp, expected_legibility="DEGRADED_BLUR", blur_radius=3.5, extra_faint_bg_contrast=True))
        elif dot_r == 0:
            ws = [
                WireSpec("SEG-1", "U1.P1", "M1.T2", [(440, 300), (700, 300), (700, 500), (960, 500)], 5, c1),
                WireSpec("SEG-2", "U1.P2", "M1.T1", [(440, 500), (580, 500), (580, 400), (830, 400), (830, 300), (960, 300)], 5, c2),
            ]
            bps.append(FixtureBlueprint(cid, "dev", "low_contrast", [ba, bb], ws, crossovers=[CrossSpec("X1", (700, 400), "SEG-1", "SEG-2")], entry_under_review=entry, expected_finding=exp))
        else:
            ws = [
                WireSpec("SEG-1", "U1.P1", "J1", [(440, 300), (700, 300), (700, 400)], 5, c1),
                WireSpec("SEG-2", "J1", "M1.T2", [(700, 400), (700, 500), (960, 500)], 5, c1),
                WireSpec("SEG-3", "U1.P2", "J1", [(440, 500), (580, 500), (580, 400), (700, 400)], 5, c2),
                WireSpec("SEG-4", "J1", "M1.T1", [(700, 400), (830, 400), (830, 300), (960, 300)], 5, c2),
            ]
            bps.append(FixtureBlueprint(cid, "dev", "low_contrast", [ba, bb], ws, junctions=[JuncSpec("J1", (700, 400), dot_r, ["SEG-1", "SEG-2", "SEG-3", "SEG-4"], color="#64748B")], entry_under_review=entry, expected_finding=exp))

    # --- Category 6: Dense wiring (4) ---
    ys4 = (260, 300, 340, 380)
    b6a, b6b = _two_box_pair(left_pins=("D0", "D1", "D2", "D3"), right_pins=("Q0", "Q1", "Q2", "Q3"), y_coords=ys4)
    b6top = CompBox("AUX1", "AUX1 (Tap)", "IC", 620, 540, 820, 690, {"TAP": (720, 540, "T")})
    # DEV-21: 4 parallel horizontal lanes + 1 vertical tap with junction dot on D1 (y=300) crossing D2,D3 without dot
    bps.append(FixtureBlueprint(
        "V13-DEV-21", "dev", "dense_wiring", [b6a, b6b, b6top],
        wires=[
            WireSpec("SEG-1", "U1.D0", "M1.Q0", [(440, 260), (960, 260)], 4, "#15803D"),
            WireSpec("SEG-2", "U1.D1", "J1", [(440, 300), (720, 300)], 4, "#2563EB"),
            WireSpec("SEG-3", "J1", "M1.Q1", [(720, 300), (960, 300)], 4, "#2563EB"),
            WireSpec("SEG-4", "J1", "AUX1.TAP", [(720, 300), (720, 540)], 4, "#2563EB"),
            WireSpec("SEG-5", "U1.D2", "M1.Q2", [(440, 340), (960, 340)], 4, "#D97706"),
            WireSpec("SEG-6", "U1.D3", "M1.Q3", [(440, 380), (960, 380)], 4, "#7C3AED"),
        ],
        junctions=[JuncSpec("J1", (720, 300), 10, ["SEG-2", "SEG-3", "SEG-4"])],
        crossovers=[CrossSpec("X1", (720, 340), "SEG-4", "SEG-5"), CrossSpec("X2", (720, 380), "SEG-4", "SEG-6")],
        entry_under_review="conn.U1.D1->AUX1.TAP",
        expected_finding="CONFIRMED_CORRECT",
    ))
    # DEV-22: Dense 4-lane bus + vertical crossing WITHOUT dot -> claim D3->AUX1.TAP (CONFIRMED_ERROR)
    bps.append(FixtureBlueprint(
        "V13-DEV-22", "dev", "dense_wiring", [b6a, b6b, b6top],
        wires=[
            WireSpec("SEG-1", "U1.D0", "J1", [(440, 260), (720, 260)], 4, "#15803D"),
            WireSpec("SEG-2", "J1", "M1.Q0", [(720, 260), (960, 260)], 4, "#15803D"),
            WireSpec("SEG-3", "J1", "AUX1.TAP", [(720, 260), (720, 540)], 4, "#15803D"),
            WireSpec("SEG-4", "U1.D1", "M1.Q1", [(440, 300), (960, 300)], 4, "#2563EB"),
            WireSpec("SEG-5", "U1.D2", "M1.Q2", [(440, 340), (960, 340)], 4, "#D97706"),
            WireSpec("SEG-6", "U1.D3", "M1.Q3", [(440, 380), (960, 380)], 4, "#7C3AED"),
        ],
        junctions=[JuncSpec("J1", (720, 260), 10, ["SEG-1", "SEG-2", "SEG-3"])],
        crossovers=[CrossSpec("X1", (720, 300), "SEG-3", "SEG-4"), CrossSpec("X2", (720, 340), "SEG-3", "SEG-5"), CrossSpec("X3", (720, 380), "SEG-3", "SEG-6")],
        entry_under_review="conn.U1.D3->AUX1.TAP",
        expected_finding="CONFIRMED_ERROR",
    ))
    # DEV-23: Dense 4-lane with two vertical columns (x=660 and x=780)
    b6top2 = CompBox("AUX2", "AUX2 (Tap)", "IC", 700, 540, 900, 690, {"T1": (760, 540, "T")})
    b6top1 = CompBox("AUX1", "AUX1 (Tap)", "IC", 480, 540, 660, 690, {"T1": (590, 540, "T")})
    bps.append(FixtureBlueprint(
        "V13-DEV-23", "dev", "dense_wiring", [b6a, b6b, b6top1, b6top2],
        wires=[
            WireSpec("SEG-1", "U1.D0", "M1.Q0", [(440, 260), (960, 260)], 4, "#15803D"),
            WireSpec("SEG-2", "U1.D1", "J1", [(440, 300), (590, 300)], 4, "#2563EB"),
            WireSpec("SEG-3", "J1", "M1.Q1", [(590, 300), (960, 300)], 4, "#2563EB"),
            WireSpec("SEG-4", "J1", "AUX1.T1", [(590, 300), (590, 540)], 4, "#2563EB"),
            WireSpec("SEG-5", "U1.D2", "J2", [(440, 340), (760, 340)], 4, "#D97706"),
            WireSpec("SEG-6", "J2", "M1.Q2", [(760, 340), (960, 340)], 4, "#D97706"),
            WireSpec("SEG-7", "J2", "AUX2.T1", [(760, 340), (760, 540)], 4, "#D97706"),
            WireSpec("SEG-8", "U1.D3", "M1.Q3", [(440, 380), (960, 380)], 4, "#7C3AED"),
        ],
        junctions=[
            JuncSpec("J1", (590, 300), 10, ["SEG-2", "SEG-3", "SEG-4"]),
            JuncSpec("J2", (760, 340), 10, ["SEG-5", "SEG-6", "SEG-7"]),
        ],
        crossovers=[
            CrossSpec("X1", (590, 340), "SEG-4", "SEG-5"),
            CrossSpec("X2", (590, 380), "SEG-4", "SEG-8"),
            CrossSpec("X3", (760, 380), "SEG-7", "SEG-8"),
        ],
        entry_under_review="conn.U1.D2->AUX2.T1",
        expected_finding="CONFIRMED_CORRECT",
    ))
    # DEV-24: Dense 4-lane permutation swap -> claim D0->Q0 when routed to Q1 -> CONFIRMED_ERROR
    bps.append(FixtureBlueprint(
        "V13-DEV-24", "dev", "dense_wiring", [b6a, b6b],
        wires=[
            WireSpec("SEG-1", "U1.D0", "M1.Q1", [(440, 260), (700, 260), (700, 300), (960, 300)], 4, "#15803D"),
            WireSpec("SEG-2", "U1.D1", "M1.Q0", [(440, 300), (580, 300), (580, 210), (840, 210), (840, 260), (960, 260)], 4, "#2563EB"),
            WireSpec("SEG-3", "U1.D2", "M1.Q2", [(440, 340), (960, 340)], 4, "#D97706"),
            WireSpec("SEG-4", "U1.D3", "M1.Q3", [(440, 380), (960, 380)], 4, "#7C3AED"),
        ],
        crossovers=[CrossSpec("X1", (580, 260), "SEG-1", "SEG-2"), CrossSpec("X2", (700, 300), "SEG-1", "SEG-2")],
        entry_under_review="conn.U1.D0->M1.Q0",
        expected_finding="CONFIRMED_ERROR",
    ))

    # --- Category 7: Multiple connected components (4) ---
    # DEV-25..28
    u1 = CompBox("U1", "U1 (Source)", "IC", 120, 160, 360, 380, {"OUT": (360, 270, "R")})
    u2 = CompBox("U2", "U2 (Aux)", "IC", 120, 480, 360, 700, {"OUT": (360, 590, "R")})
    m1 = CompBox("M1", "M1 (Motor)", "MOTOR", 960, 160, 1240, 380, {"IN": (960, 270, "L")})
    m2 = CompBox("M2", "M2 (Relay)", "MOTOR", 960, 480, 1240, 700, {"IN": (960, 590, "L")})
    bps.append(FixtureBlueprint(
        "V13-DEV-25", "dev", "multiple_connected_components", [u1, u2, m1, m2],
        wires=[WireSpec("SEG-1", "U1.OUT", "M1.IN", [(360, 270), (960, 270)], 5, "#15803D"), WireSpec("SEG-2", "U2.OUT", "M2.IN", [(360, 590), (960, 590)], 5, "#2563EB")],
        entry_under_review="conn.U1.OUT->M2.IN",
        expected_finding="CONFIRMED_ERROR",
    ))
    bps.append(FixtureBlueprint(
        "V13-DEV-26", "dev", "multiple_connected_components", [u1, u2, m1, m2],
        wires=[
            WireSpec("SEG-1", "U1.OUT", "M1.IN", [(360, 270), (960, 270)], 5, "#15803D"),
            WireSpec("SEG-2", "U2.OUT", "M2.IN", [(360, 590), (960, 590)], 5, "#2563EB"),
        ],
        entry_under_review="conn.U2.OUT->M2.IN",
        expected_finding="CONFIRMED_CORRECT",
    ))
    # DEV-27: U1 -> J1 -> M1 & M2 while U2 stays isolated
    bps.append(FixtureBlueprint(
        "V13-DEV-27", "dev", "multiple_connected_components", [u1, u2, m1, m2],
        wires=[
            WireSpec("SEG-1", "U1.OUT", "J1", [(360, 270), (660, 270)], 5, "#15803D"),
            WireSpec("SEG-2", "J1", "M1.IN", [(660, 270), (960, 270)], 5, "#15803D"),
            WireSpec("SEG-3", "J1", "M2.IN", [(660, 270), (660, 460), (880, 460), (880, 590), (960, 590)], 5, "#15803D"),
            WireSpec("SEG-4", "U2.OUT", "M2.IN", [(360, 590), (500, 590), (500, 740), (1100, 740)], 5, "#2563EB"),  # wait M2 has 1 pin - give U2->floating? Better: U2 has loop or U3
        ],
    ))
    # Cleanly add M3 for DEV-27 so U2->M3 is net 2, while U1->J1->M1,M2 is net 1
    m3 = CompBox("M3", "M3 (Fan)", "MOTOR", 540, 520, 760, 700, {"IN": (540, 590, "L")})
    bps[-1].boxes = [u1, u2, m1, m2, m3]
    bps[-1].wires = [
        WireSpec("SEG-1", "U1.OUT", "J1", [(360, 270), (660, 270)], 5, "#15803D"),
        WireSpec("SEG-2", "J1", "M1.IN", [(660, 270), (960, 270)], 5, "#15803D"),
        WireSpec("SEG-3", "J1", "M2.IN", [(660, 270), (660, 430), (860, 430), (860, 590), (960, 590)], 5, "#15803D"),
        WireSpec("SEG-4", "U2.OUT", "M3.IN", [(360, 590), (540, 590)], 5, "#2563EB"),
    ]
    bps[-1].junctions = [JuncSpec("J1", (660, 270), 13, ["SEG-1", "SEG-2", "SEG-3"])]
    bps[-1].entry_under_review = "conn.U1.OUT->M2.IN"
    bps[-1].expected_finding = "CONFIRMED_CORRECT"

    # DEV-28: 3 disjoint nets across 4 components (crossover between nets 1 & 2 dotless)
    u2_2 = CompBox("U2", "U2 (Aux)", "IC", 120, 480, 360, 700, {"A": (360, 540, "R"), "B": (360, 650, "R")})
    m2_2 = CompBox("M2", "M2 (Relay)", "MOTOR", 960, 480, 1240, 700, {"A": (960, 540, "L"), "B": (960, 650, "L")})
    bps.append(FixtureBlueprint(
        "V13-DEV-28", "dev", "multiple_connected_components", [u1, u2_2, m1, m2_2],
        wires=[
            WireSpec("SEG-1", "U1.OUT", "M1.IN", [(360, 270), (960, 270)], 5, "#15803D"),
            WireSpec("SEG-2", "U2.A", "M2.B", [(360, 540), (700, 540), (700, 650), (960, 650)], 5, "#2563EB"),
            WireSpec("SEG-3", "U2.B", "M2.A", [(360, 650), (560, 650), (560, 590), (840, 590), (840, 540), (960, 540)], 5, "#D97706"),
        ],
        crossovers=[CrossSpec("X1", (700, 590), "SEG-2", "SEG-3")],
        entry_under_review="conn.U2.A->M2.B",
        expected_finding="CONFIRMED_CORRECT",
    ))

    # --- Category 8: Ambiguous intersections (4) ---
    # DEV-29: Borderline tiny pseudo-dot at crossing (`w=6`, `dot_r=5` -> borderline/ambiguous geometry!)
    ba, bb = _two_box_pair()
    bps.append(FixtureBlueprint(
        "V13-DEV-29", "dev", "ambiguous_intersections", [ba, bb],
        wires=[
            WireSpec("SEG-1", "U1.P1", "M1.T2", [(440, 300), (700, 300), (700, 500), (960, 500)], 6, "#15803D"),
            WireSpec("SEG-2", "U1.P2", "M1.T1", [(440, 500), (580, 500), (580, 400), (840, 400), (840, 300), (960, 300)], 6, "#2563EB"),
        ],
        junctions=[JuncSpec("J1", (700, 400), 5, ["SEG-1", "SEG-2"], ambiguous=True)],
        entry_under_review="conn.U1.P1->M1.T1",
        expected_finding="VISUALLY_AMBIGUOUS",
        expected_legibility="AMBIGUOUS_OVERPRINT",
    ))
    # DEV-30: Severe Gaussian blur + downscale hiding intersection & pins
    bps.append(FixtureBlueprint(
        "V13-DEV-30", "dev", "ambiguous_intersections", [ba, bb],
        wires=[
            WireSpec("SEG-1", "U1.P1", "M1.T2", [(440, 300), (700, 300), (700, 500), (960, 500)], 5, "#15803D"),
            WireSpec("SEG-2", "U1.P2", "M1.T1", [(440, 500), (580, 500), (580, 400), (840, 400), (840, 300), (960, 300)], 5, "#2563EB"),
        ],
        crossovers=[CrossSpec("X1", (700, 400), "SEG-1", "SEG-2")],
        entry_under_review="conn.U1.P1->M1.T1",
        expected_finding="INSUFFICIENT_EVIDENCE",
        expected_legibility="DEGRADED_BLUR",
        blur_radius=7.0,
        downsample_scale=0.16,
    ))
    # DEV-31: Gray occlusion masking right box & crossing
    bps.append(FixtureBlueprint(
        "V13-DEV-31", "dev", "ambiguous_intersections", [ba, bb],
        wires=[WireSpec("SEG-1", "U1.P1", "M1.T1", [(440, 300), (960, 300)], 5, "#15803D")],
        entry_under_review="conn.U1.P1->M1.T1",
        expected_finding="INSUFFICIENT_EVIDENCE",
        expected_legibility="CLIPPED_OR_OCCLUDED",
        occlusion_box=(680, 150, 1280, 650),
    ))
    # DEV-32: Occlusion directly over an interior intersection (`[640..760]`)
    bps.append(FixtureBlueprint(
        "V13-DEV-32", "dev", "ambiguous_intersections", [ba, bb],
        wires=[
            WireSpec("SEG-1", "U1.P1", "M1.T2", [(440, 300), (700, 300), (700, 500), (960, 500)], 5, "#15803D"),
            WireSpec("SEG-2", "U1.P2", "M1.T1", [(440, 500), (580, 500), (580, 400), (840, 400), (840, 300), (960, 300)], 5, "#2563EB"),
        ],
        crossovers=[CrossSpec("X1", (700, 400), "SEG-1", "SEG-2", ambiguous=True)],
        entry_under_review="conn.U1.P1->M1.T1",
        expected_finding="INSUFFICIENT_EVIDENCE",
        expected_legibility="CLIPPED_OR_OCCLUDED",
        occlusion_box=(640, 340, 1280, 650),
    ))

    return bps


def _build_holdout_blueprints() -> list[FixtureBlueprint]:
    """12 strictly separate holdout schematics with distinct coordinates, labels, and layouts."""
    bps: list[FixtureBlueprint] = []

    # HOLD-01: Diagonal dotless crossing (flipped slope/boxes vs dev)
    h1a, h1b = _two_box_pair(x_shift=30, y_shift=-30, left_id="IC1", right_id="LD1", left_pins=("X1", "X2"), right_pins=("Y1", "Y2"))
    bps.append(FixtureBlueprint(
        "V13-HOLD-01", "holdout", "diagonal_wires", [h1a, h1b],
        wires=[
            WireSpec("SEG-1", "IC1.X1", "LD1.Y2", [(470, 270), (630, 270), (810, 470), (990, 470)], 5, "#0D9488"),
            WireSpec("SEG-2", "IC1.X2", "LD1.Y1", [(470, 470), (630, 470), (810, 270), (990, 270)], 5, "#6366F1"),
        ],
        crossovers=[CrossSpec("X1", (720, 370), "SEG-1", "SEG-2")],
        entry_under_review="conn.IC1.X1->LD1.Y1",
        expected_finding="CONFIRMED_ERROR",
    ))

    # HOLD-02: Diagonal dotted crossing (bridged)
    bps.append(FixtureBlueprint(
        "V13-HOLD-02", "holdout", "diagonal_wires", [h1a, h1b],
        wires=[
            WireSpec("SEG-1", "IC1.X1", "J1", [(470, 270), (630, 270), (720, 370)], 5, "#0D9488"),
            WireSpec("SEG-2", "J1", "LD1.Y2", [(720, 370), (810, 470), (990, 470)], 5, "#0D9488"),
            WireSpec("SEG-3", "IC1.X2", "J1", [(470, 470), (630, 470), (720, 370)], 5, "#6366F1"),
            WireSpec("SEG-4", "J1", "LD1.Y1", [(720, 370), (810, 270), (990, 270)], 5, "#6366F1"),
        ],
        junctions=[JuncSpec("J1", (720, 370), 14, ["SEG-1", "SEG-2", "SEG-3", "SEG-4"])],
        entry_under_review="conn.IC1.X2->LD1.Y2",
        expected_finding="CONFIRMED_CORRECT",
    ))

    # HOLD-03: Multiple junctions (3 junctions forming dual taps across 3 boxes)
    hl = CompBox("PWR1", "PWR1 (Supply)", "BATTERY", 110, 170, 370, 590, {"V5": (370, 260, "R"), "RET": (370, 490, "R")})
    hr1 = CompBox("DEV1", "DEV1 (MCU)", "IC", 540, 440, 770, 620, {"VDD": (650, 440, "T")})
    hr2 = CompBox("DEV2", "DEV2 (ADC)", "IC", 910, 440, 1170, 620, {"VDD": (1040, 440, "T")})
    bps.append(FixtureBlueprint(
        "V13-HOLD-03", "holdout", "multiple_junctions", [hl, hr1, hr2],
        wires=[
            WireSpec("SEG-1", "PWR1.V5", "J1", [(370, 260), (650, 260)], 5, "#DC2626"),
            WireSpec("SEG-2", "J1", "J2", [(650, 260), (1040, 260)], 5, "#DC2626"),
            WireSpec("SEG-3", "J1", "DEV1.VDD", [(650, 260), (650, 440)], 5, "#DC2626"),
            WireSpec("SEG-4", "J2", "DEV2.VDD", [(1040, 260), (1040, 440)], 5, "#DC2626"),
        ],
        junctions=[
            JuncSpec("J1", (650, 260), 13, ["SEG-1", "SEG-2", "SEG-3"]),
            JuncSpec("J2", (1040, 260), 13, ["SEG-2", "SEG-4"]),
        ],
        entry_under_review="conn.PWR1.V5->DEV2.VDD",
        expected_finding="CONFIRMED_CORRECT",
    ))

    # HOLD-04: Variable stroke thickness (3px crossing 13px dotless)
    h4a, h4b = _two_box_pair(y_shift=20, left_id="DRV1", right_id="MTR1", left_pins=("HI", "LO"), right_pins=("PA", "PB"))
    bps.append(FixtureBlueprint(
        "V13-HOLD-04", "holdout", "variable_stroke_thickness", [h4a, h4b],
        wires=[
            WireSpec("SEG-1", "DRV1.HI", "MTR1.PB", [(440, 320), (690, 320), (690, 520), (960, 520)], 3, "#15803D"),
            WireSpec("SEG-2", "DRV1.LO", "MTR1.PA", [(440, 520), (570, 520), (570, 410), (830, 410), (830, 320), (960, 320)], 13, "#2563EB"),
        ],
        crossovers=[CrossSpec("X1", (690, 410), "SEG-1", "SEG-2")],
        entry_under_review="conn.DRV1.HI->MTR1.PB",
        expected_finding="CONFIRMED_CORRECT",
    ))

    # HOLD-05: Variable stroke thickness WITH dot (`3px` + `11px` + `15px` dot)
    bps.append(FixtureBlueprint(
        "V13-HOLD-05", "holdout", "variable_stroke_thickness", [h4a, h4b],
        wires=[
            WireSpec("SEG-1", "DRV1.HI", "J1", [(440, 320), (690, 320), (690, 410)], 3, "#15803D"),
            WireSpec("SEG-2", "J1", "MTR1.PB", [(690, 410), (690, 520), (960, 520)], 3, "#15803D"),
            WireSpec("SEG-3", "DRV1.LO", "J1", [(440, 520), (570, 520), (570, 410), (690, 410)], 11, "#2563EB"),
            WireSpec("SEG-4", "J1", "MTR1.PA", [(690, 410), (830, 410), (830, 320), (960, 320)], 11, "#2563EB"),
        ],
        junctions=[JuncSpec("J1", (690, 410), 15, ["SEG-1", "SEG-2", "SEG-3", "SEG-4"])],
        entry_under_review="conn.DRV1.HI->MTR1.PA",
        expected_finding="CONFIRMED_CORRECT",
    ))

    # HOLD-06: Low contrast muted slate (#98A4B3 / #A4B2C2) with dotless crossover
    h6a, h6b = _two_box_pair(left_id="U9", right_id="M9", left_pins=("S1", "S2"), right_pins=("R1", "R2"))
    bps.append(FixtureBlueprint(
        "V13-HOLD-06", "holdout", "low_contrast", [h6a, h6b],
        wires=[
            WireSpec("SEG-1", "U9.S1", "M9.R2", [(440, 300), (700, 300), (700, 500), (960, 500)], 5, "#98A4B3"),
            WireSpec("SEG-2", "U9.S2", "M9.R1", [(440, 500), (580, 500), (580, 400), (830, 400), (830, 300), (960, 300)], 5, "#A4B2C2"),
        ],
        crossovers=[CrossSpec("X1", (700, 400), "SEG-1", "SEG-2")],
        entry_under_review="conn.U9.S1->M9.R1",
        expected_finding="CONFIRMED_ERROR",
    ))

    # HOLD-07: Dense 4-lane wiring with junction on lane 2 + 2 dotless crossings
    ys_h7 = (250, 290, 330, 370)
    h7a, h7b = _two_box_pair(left_id="BUS_TX", right_id="BUS_RX", left_pins=("B0", "B1", "B2", "B3"), right_pins=("I0", "I1", "I2", "I3"), y_coords=ys_h7)
    h7t = CompBox("MON", "MON (Probe)", "IC", 640, 520, 840, 670, {"IN": (740, 520, "T")})
    bps.append(FixtureBlueprint(
        "V13-HOLD-07", "holdout", "dense_wiring", [h7a, h7b, h7t],
        wires=[
            WireSpec("SEG-1", "BUS_TX.B0", "BUS_RX.I0", [(440, 250), (960, 250)], 4, "#15803D"),
            WireSpec("SEG-2", "BUS_TX.B1", "BUS_RX.I1", [(440, 290), (960, 290)], 4, "#2563EB"),
            WireSpec("SEG-3", "BUS_TX.B2", "J1", [(440, 330), (740, 330)], 4, "#D97706"),
            WireSpec("SEG-4", "J1", "BUS_RX.I2", [(740, 330), (960, 330)], 4, "#D97706"),
            WireSpec("SEG-5", "J1", "MON.IN", [(740, 330), (740, 520)], 4, "#D97706"),
            WireSpec("SEG-6", "BUS_TX.B3", "BUS_RX.I3", [(440, 370), (960, 370)], 4, "#7C3AED"),
        ],
        junctions=[JuncSpec("J1", (740, 330), 10, ["SEG-3", "SEG-4", "SEG-5"])],
        crossovers=[CrossSpec("X1", (740, 370), "SEG-5", "SEG-6")],
        entry_under_review="conn.BUS_TX.B2->MON.IN",
        expected_finding="CONFIRMED_CORRECT",
    ))

    # HOLD-08: Multiple connected components (3 components, 2 nets + swap check)
    hu1 = CompBox("C1", "C1 (Ctrl)", "IC", 130, 170, 370, 360, {"TX": (370, 260, "R")})
    hu2 = CompBox("C2", "C2 (Gate)", "IC", 130, 470, 370, 670, {"TX": (370, 570, "R")})
    hm1 = CompBox("K1", "K1 (Coil1)", "MOTOR", 950, 170, 1220, 360, {"IN": (950, 260, "L")})
    hm2 = CompBox("K2", "K2 (Coil2)", "MOTOR", 950, 470, 1220, 670, {"IN": (950, 570, "L")})
    bps.append(FixtureBlueprint(
        "V13-HOLD-08", "holdout", "multiple_connected_components", [hu1, hu2, hm1, hm2],
        wires=[WireSpec("SEG-1", "C1.TX", "K1.IN", [(370, 260), (950, 260)], 5, "#15803D"), WireSpec("SEG-2", "C2.TX", "K2.IN", [(370, 570), (950, 570)], 5, "#2563EB")],
        entry_under_review="conn.C1.TX->K2.IN",
        expected_finding="CONFIRMED_ERROR",
    ))

    # HOLD-09: Overlapping label hatch over destination pin
    h9a, h9b = _two_box_pair(left_id="DRV", right_id="ACT", left_pins=("P1", "P2"), right_pins=("CH1", "CH2"))
    bps.append(FixtureBlueprint(
        "V13-HOLD-09", "holdout", "overlapping_labels", [h9a, h9b],
        wires=[WireSpec("SEG-1", "DRV.P1", "ACT.CH1", [(440, 300), (960, 300)], 4, "#15803D"), WireSpec("SEG-2", "DRV.P2", "ACT.CH2", [(440, 500), (960, 500)], 4, "#2563EB")],
        entry_under_review="conn.DRV.P1->ACT.CH1",
        expected_finding="INSUFFICIENT_EVIDENCE",
        expected_legibility="AMBIGUOUS_OVERPRINT",
        hatch_pins=[("ACT", "CH1")],
    ))

    # HOLD-10: Borderline undersized ambiguous junction (`w=6`, `dot_r=5`)
    bps.append(FixtureBlueprint(
        "V13-HOLD-10", "holdout", "ambiguous_intersections", [h4a, h4b],
        wires=[
            WireSpec("SEG-1", "DRV1.HI", "MTR1.PB", [(440, 320), (690, 320), (690, 520), (960, 520)], 6, "#15803D"),
            WireSpec("SEG-2", "DRV1.LO", "MTR1.PA", [(440, 520), (570, 520), (570, 410), (830, 410), (830, 320), (960, 320)], 6, "#2563EB"),
        ],
        junctions=[JuncSpec("J1", (690, 410), 5, ["SEG-1", "SEG-2"], ambiguous=True)],
        entry_under_review="conn.DRV1.HI->MTR1.PA",
        expected_finding="VISUALLY_AMBIGUOUS",
        expected_legibility="AMBIGUOUS_OVERPRINT",
    ))

    # HOLD-11: Severe blur degradation
    bps.append(FixtureBlueprint(
        "V13-HOLD-11", "holdout", "ambiguous_intersections", [h4a, h4b],
        wires=[WireSpec("SEG-1", "DRV1.HI", "MTR1.PA", [(440, 320), (960, 320)], 5, "#15803D")],
        entry_under_review="conn.DRV1.HI->MTR1.PA",
        expected_finding="INSUFFICIENT_EVIDENCE",
        expected_legibility="DEGRADED_BLUR",
        blur_radius=7.5,
        downsample_scale=0.15,
    ))

    # HOLD-12: Clipped / occluded right destination
    bps.append(FixtureBlueprint(
        "V13-HOLD-12", "holdout", "ambiguous_intersections", [h4a, h4b],
        wires=[WireSpec("SEG-1", "DRV1.HI", "MTR1.PA", [(440, 320), (960, 320)], 5, "#15803D")],
        entry_under_review="conn.DRV1.HI->MTR1.PA",
        expected_finding="INSUFFICIENT_EVIDENCE",
        expected_legibility="CLIPPED_OR_OCCLUDED",
        occlusion_box=(760, 140, 1280, 680),
    ))

    return bps


def build_all() -> dict[str, int]:
    dev_bps = _build_dev_blueprints()
    hold_bps = _build_holdout_blueprints()
    assert len(dev_bps) >= 30, f"expected >=30 dev blueprints, got {len(dev_bps)}"
    assert len(hold_bps) >= 10, f"expected >=10 holdout blueprints, got {len(hold_bps)}"

    for split_dir, bps, ref_name in (
        (DEV_DIR, dev_bps, "v13_dev_reference_graphs.json"),
        (HOLD_DIR, hold_bps, "v13_holdout_reference_graphs.json"),
    ):
        split_dir.mkdir(parents=True, exist_ok=True)
        blinded_cases = []
        ref_graphs = {}
        for bp in bps:
            b_case, r_rec = _draw_blueprint(bp, split_dir)
            blinded_cases.append(b_case)
            ref_graphs[bp.case_id] = r_rec
        (split_dir / "cases.json").write_text(
            json.dumps({"total_cases": len(blinded_cases), "cases": blinded_cases}, indent=2),
            encoding="utf-8",
        )
        (DATASET_ROOT / ref_name).write_text(
            json.dumps({"total_cases": len(ref_graphs), "references": ref_graphs}, indent=2),
            encoding="utf-8",
        )
    return {"dev_count": len(dev_bps), "holdout_count": len(hold_bps)}


if __name__ == "__main__":
    stats = build_all()
    print(f"GENERATED_V13_DATASET: {stats}")
