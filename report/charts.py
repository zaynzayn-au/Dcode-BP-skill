"""Pure-SVG chart generators for the BP investment analysis report.

Only depends on the ``math`` standard library module.  Each public function
returns a self-contained SVG string (no external CSS, no ``var()`` references).
"""

from __future__ import annotations

import math

# ────────────────────────────────────────────────
# Shared helpers
# ────────────────────────────────────────────────

_SEGMENT_VALUE = {"强": 5, "中强": 4, "中": 3, "中弱": 2, "弱": 1}

_FIVE_COLORS = ["#1a7a3a", "#1a5fb4", "#5c636a", "#d56a00", "#c42b1c"]

_PMF_LEVEL_COLORS = ["#c42b1c", "#d56a00", "#b88a00", "#1a5fb4", "#1a7a3a"]

_GAUGE_COLORS = ["#c42b1c", "#d56a00", "#b88a00", "#1a5fb4", "#1a7a3a"]
_GAUGE_LABELS = ["弱", "中弱", "中", "中强", "强"]


def _pentagon_point(cx: float, cy: float, radius: float, index: int) -> tuple[float, float]:
    """Return the (x, y) of the *index*-th vertex of a regular pentagon.

    Vertex 0 is at the top (12-o'clock), vertices go clockwise.
    """
    angle = -math.pi / 2 + 2 * math.pi * index / 5
    return cx + radius * math.cos(angle), cy + radius * math.sin(angle)


def _polygon_points_str(cx: float, cy: float, radius: float) -> str:
    pts = [_pentagon_point(cx, cy, radius, i) for i in range(5)]
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)


def _arc_path(cx: float, cy: float, r: float, start_deg: float, end_deg: float) -> str:
    """Return an SVG path ``d`` string for an arc from *start_deg* to *end_deg*.

    Angles in degrees, 0 = 3-o'clock, counter-clockwise positive in math
    but we convert to SVG convention (clockwise positive).
    """
    start_rad = math.radians(start_deg)
    end_rad = math.radians(end_deg)
    x1 = cx + r * math.cos(start_rad)
    y1 = cy - r * math.sin(start_rad)
    x2 = cx + r * math.cos(end_rad)
    y2 = cy - r * math.sin(end_rad)
    # Determine sweep: we go from start to end in the clockwise SVG direction.
    # If the arc spans > 180 degrees, large-arc-flag = 1.
    diff = start_deg - end_deg
    large = 1 if abs(diff) > 180 else 0
    # sweep-flag=1 means clockwise in SVG coords
    return f"M {x1:.2f} {y1:.2f} A {r:.2f} {r:.2f} 0 {large} 1 {x2:.2f} {y2:.2f}"


# ────────────────────────────────────────────────
# 1. Radar chart
# ────────────────────────────────────────────────

# Short labels for the five dimensions (keep <=4 chars where possible)
_RADAR_SHORT_LABELS = {
    "团队与Founder Fit": "团队",
    "产品与技术验证": "产品",
    "市场与时机验证": "市场",
    "商业模式、PMF与单元经济学": "商业",
    "财务与融资对标": "财务",
}


def radar_chart(dimensions: list[dict]) -> str:
    """Five-axis radar chart as a pure SVG string.

    *dimensions*: list of dicts with ``name`` and ``segment`` keys.
    ``segment`` is one of 强/中强/中/中弱/弱.
    """
    cx, cy = 150, 150
    max_r = 120
    n = 5

    lines: list[str] = []
    lines.append('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 300" width="280" height="280">')

    # 1. Concentric pentagon grid lines (5 layers, innermost first)
    for layer in range(1, 6):
        r = max_r * layer / 5
        pts = _polygon_points_str(cx, cy, r)
        lines.append(
            f'  <polygon points="{pts}" fill="none" stroke="#e9ecef" stroke-width="1"/>'
        )

    # 2. Axis lines from centre to outermost vertex
    for i in range(n):
        vx, vy = _pentagon_point(cx, cy, max_r, i)
        lines.append(
            f'  <line x1="{cx}" y1="{cy}" x2="{vx:.1f}" y2="{vy:.1f}" stroke="#dee2e6" stroke-width="1"/>'
        )

    # 3. Data polygon
    values: list[int] = []
    for dim in dimensions[:n]:
        seg = dim.get("segment", "中")
        values.append(_SEGMENT_VALUE.get(seg, 3))

    data_pts: list[tuple[float, float]] = []
    for i, v in enumerate(values):
        r = max_r * v / 5
        data_pts.append(_pentagon_point(cx, cy, r, i))

    pts_str = " ".join(f"{x:.1f},{y:.1f}" for x, y in data_pts)
    lines.append(
        f'  <polygon points="{pts_str}" fill="rgba(26, 95, 180, 0.2)" '
        f'stroke="#1a5fb4" stroke-width="2" stroke-linejoin="round"/>'
    )

    # 4. Data point circles
    for x, y in data_pts:
        lines.append(f'  <circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="#1a5fb4"/>')

    # 5. Axis labels
    label_offset = 16  # extra pixels beyond max_r
    for i, dim in enumerate(dimensions[:n]):
        name = dim.get("name", "")
        short = _RADAR_SHORT_LABELS.get(name, name[:2])
        lx, ly = _pentagon_point(cx, cy, max_r + label_offset, i)
        # Adjust text-anchor based on position
        angle_deg = -90 + 360 * i / 5
        if -45 < angle_deg < 45 or angle_deg > 315:
            anchor = "middle"
        elif 45 <= angle_deg <= 135:
            anchor = "start"
        elif 135 < angle_deg <= 225:
            anchor = "middle"
        else:
            anchor = "end"
        # Normalise to [0, 360)
        norm_angle = angle_deg % 360
        if norm_angle < 45 or norm_angle > 315:
            anchor = "middle"
            ly -= 2  # push up a bit for the top vertex
        elif 45 <= norm_angle < 135:
            anchor = "start"
        elif 135 <= norm_angle <= 225:
            anchor = "middle"
            ly += 8  # push down for bottom
        else:
            anchor = "end"

        lines.append(
            f'  <text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anchor}" '
            f'font-size="10" fill="#495057" font-family="PingFang SC, Noto Sans SC, sans-serif">{short}</text>'
        )

    lines.append("</svg>")
    return "\n".join(lines)


# ────────────────────────────────────────────────
# 2. Weight donut chart
# ────────────────────────────────────────────────

def weight_donut(dimensions: list[dict]) -> str:
    """Donut / ring chart showing dimension weights.

    *dimensions*: list of dicts with ``name`` and ``weight`` (0-1 float).
    """
    cx, cy = 100, 95
    outer_r = 80
    inner_r = 50
    mid_r = (outer_r + inner_r) / 2
    half_width = (outer_r - inner_r) / 2

    lines: list[str] = []
    lines.append('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 220" width="200" height="220">')

    # Build arcs — start from top (90 degrees in our math convention = 12 o'clock)
    start_deg = 90.0
    names: list[str] = []
    for idx, dim in enumerate(dimensions[:5]):
        w = dim.get("weight", 0.2)
        name = dim.get("name", "")
        short = _RADAR_SHORT_LABELS.get(name, name[:4])
        names.append(short)
        span = w * 360.0
        end_deg = start_deg - span

        color = _FIVE_COLORS[idx % len(_FIVE_COLORS)]

        # Draw arc using stroke on a circle at mid_r
        arc_d = _arc_path(cx, cy, mid_r, start_deg, end_deg)
        lines.append(
            f'  <path d="{arc_d}" fill="none" stroke="{color}" '
            f'stroke-width="{outer_r - inner_r}" stroke-linecap="butt"/>'
        )

        start_deg = end_deg

    # Centre text
    lines.append(
        f'  <text x="{cx}" y="{cy + 4}" text-anchor="middle" '
        f'font-size="12" fill="#6c757d" font-family="PingFang SC, Noto Sans SC, sans-serif">权重</text>'
    )

    # Legend at bottom (y=190..220)
    legend_y = 195
    total_legend_width = 5 * 36  # rough width per item
    start_x = (200 - total_legend_width) / 2
    for idx, dim in enumerate(dimensions[:5]):
        name = dim.get("name", "")
        short = _RADAR_SHORT_LABELS.get(name, name[:4])
        w = dim.get("weight", 0.2)
        color = _FIVE_COLORS[idx % len(_FIVE_COLORS)]
        lx = start_x + idx * 40
        lines.append(
            f'  <rect x="{lx:.1f}" y="{legend_y}" width="8" height="8" fill="{color}" rx="1"/>'
        )
        lines.append(
            f'  <text x="{lx + 11:.1f}" y="{legend_y + 7}" font-size="8" fill="#495057" '
            f'font-family="PingFang SC, Noto Sans SC, sans-serif">{short} {w:.0%}</text>'
        )

    lines.append("</svg>")
    return "\n".join(lines)


# ────────────────────────────────────────────────
# 3. Segment gauge (half-circle)
# ────────────────────────────────────────────────

def segment_gauge(segment: str) -> str:
    """Semi-circle gauge indicating the overall segment rating.

    *segment*: one of 强/中强/中/中弱/弱.
    """
    cx, cy = 110, 105
    r = 85
    n_segments = 5
    seg_span = 180.0 / n_segments  # 36 degrees each

    active_idx = _GAUGE_LABELS.index(segment) if segment in _GAUGE_LABELS else 2

    lines: list[str] = []
    lines.append('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 220 130" width="160" height="95">')

    # Draw 5 arcs from 180 (left) to 0 (right)
    for i in range(n_segments):
        start_deg = 180.0 - i * seg_span
        end_deg = start_deg - seg_span
        color = _GAUGE_COLORS[i]
        sw = 18 if i == active_idx else 14

        arc_d = _arc_path(cx, cy, r, start_deg, end_deg)
        lines.append(
            f'  <path d="{arc_d}" fill="none" stroke="{color}" '
            f'stroke-width="{sw}" stroke-linecap="butt"/>'
        )

    # Label text centred below the arc
    label_color = _GAUGE_COLORS[active_idx]
    lines.append(
        f'  <text x="{cx}" y="{cy + 2}" text-anchor="middle" '
        f'font-size="16" font-weight="bold" fill="{label_color}" '
        f'font-family="PingFang SC, Noto Sans SC, sans-serif">{segment}</text>'
    )

    lines.append("</svg>")
    return "\n".join(lines)


# ────────────────────────────────────────────────
# 4. PMF spectrum bar
# ────────────────────────────────────────────────

def pmf_spectrum(current_level: str, pmf_levels: list[str]) -> str:
    """Gradient spectrum bar with a triangle indicator for the current PMF level.

    *current_level*: the current PMF level string.
    *pmf_levels*: ordered list of level names (typically 5).
    """
    bar_x, bar_y = 10, 10
    bar_w, bar_h = 480, 20
    rx = 10

    lines: list[str] = []
    lines.append('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 500 65" width="500" height="65">')

    # Linear gradient definition
    grad_id = "pmfGrad"
    lines.append("  <defs>")
    lines.append(f'    <linearGradient id="{grad_id}" x1="0%" y1="0%" x2="100%" y2="0%">')
    stops = [
        (0, "#c42b1c"),
        (25, "#d56a00"),
        (50, "#b88a00"),
        (75, "#1a5fb4"),
        (100, "#1a7a3a"),
    ]
    for offset, color in stops:
        lines.append(f'      <stop offset="{offset}%" stop-color="{color}"/>')
    lines.append("    </linearGradient>")
    lines.append("  </defs>")

    # Gradient bar
    lines.append(
        f'  <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="{rx}" '
        f'fill="url(#{grad_id})"/>'
    )

    # Determine current index
    n = len(pmf_levels)
    try:
        cur_idx = pmf_levels.index(current_level)
    except ValueError:
        cur_idx = n // 2

    # Position of each level marker
    for i in range(n):
        frac = i / (n - 1) if n > 1 else 0.5
        lx = bar_x + frac * bar_w
        color = _PMF_LEVEL_COLORS[i] if i < len(_PMF_LEVEL_COLORS) else "#5c636a"
        is_current = i == cur_idx

        # Triangle indicator above bar for current level
        if is_current:
            tri_y = bar_y - 2
            tri = (
                f'  <polygon points="{lx - 6:.1f},{tri_y - 8} {lx + 6:.1f},{tri_y - 8} '
                f'{lx:.1f},{tri_y}" fill="{color}"/>'
            )
            lines.append(tri)

        # Label below bar
        label_y = bar_y + bar_h + 20
        fw = ' font-weight="bold"' if is_current else ""
        label = pmf_levels[i]
        lines.append(
            f'  <text x="{lx:.1f}" y="{label_y}" text-anchor="middle" '
            f'font-size="10" fill="#495057"{fw} '
            f'font-family="PingFang SC, Noto Sans SC, sans-serif">{label}</text>'
        )

    lines.append("</svg>")
    return "\n".join(lines)


# ────────────────────────────────────────────────
# Shared: XML escape helper
# ────────────────────────────────────────────────

_FONT_FAMILY = "PingFang SC, Noto Sans SC, sans-serif"


def _svg_escape(text: str) -> str:
    """Escape characters that are special in SVG/XML text content."""
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


# ────────────────────────────────────────────────
# 5. Competition map (scatter / bubble)
# ────────────────────────────────────────────────

_CATEGORY_COLORS = {
    "直接竞品": "#c42b1c",
    "间接竞品": "#d56a00",
    "海外对标": "#1a7a3a",
    "海外参考": "#5c636a",
    "潜在进入者": "#7c3aed",
}

_CATEGORY_COLOR_LIST = ["#c42b1c", "#d56a00", "#1a7a3a", "#5c636a", "#7c3aed", "#b88a00"]

_TARGET_COLOR = "#1a5fb4"


def competition_map(market_map: dict) -> str:
    """Scatter / bubble chart showing competitors on a 2-D coordinate system.

    *market_map*: dict with ``x_axis``, ``y_axis`` labels and a ``players`` list.
    Each player has ``name``, ``x`` (0-1), ``y`` (0-1), ``size`` (bubble),
    ``is_target`` (bool), and ``category`` (str).
    """
    if not market_map or not isinstance(market_map, dict):
        return ""
    players = market_map.get("players")
    if not players or not isinstance(players, list):
        return ""

    x_label = market_map.get("x_axis", "X")
    y_label = market_map.get("y_axis", "Y")

    vb_w, vb_h = 520, 380
    margin_l, margin_r = 52, 20
    margin_t, margin_b = 20, 56
    plot_x, plot_y = margin_l, margin_t
    plot_w = vb_w - margin_l - margin_r
    plot_h = vb_h - margin_t - margin_b

    lines: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {vb_w} {vb_h}" width="{vb_w}" height="{vb_h}">'
    ]

    tick_fracs = [0.0, 0.25, 0.5, 0.75, 1.0]
    tick_labels = ["0%", "25%", "50%", "75%", "100%"]

    for frac, lbl in zip(tick_fracs, tick_labels):
        gy = plot_y + plot_h - frac * plot_h
        lines.append(f'  <line x1="{plot_x}" y1="{gy:.1f}" x2="{plot_x + plot_w}" y2="{gy:.1f}" stroke="#e9ecef" stroke-width="1"/>')
        lines.append(f'  <text x="{plot_x - 6}" y="{gy + 3:.1f}" text-anchor="end" font-size="8" fill="#6c757d" font-family="{_FONT_FAMILY}">{lbl}</text>')
        gx = plot_x + frac * plot_w
        lines.append(f'  <line x1="{gx:.1f}" y1="{plot_y}" x2="{gx:.1f}" y2="{plot_y + plot_h}" stroke="#e9ecef" stroke-width="1"/>')
        lines.append(f'  <text x="{gx:.1f}" y="{plot_y + plot_h + 14}" text-anchor="middle" font-size="8" fill="#6c757d" font-family="{_FONT_FAMILY}">{lbl}</text>')

    lines.append(f'  <line x1="{plot_x}" y1="{plot_y + plot_h}" x2="{plot_x + plot_w}" y2="{plot_y + plot_h}" stroke="#adb5bd" stroke-width="1.5"/>')
    lines.append(f'  <line x1="{plot_x}" y1="{plot_y}" x2="{plot_x}" y2="{plot_y + plot_h}" stroke="#adb5bd" stroke-width="1.5"/>')

    lines.append(f'  <text x="{plot_x + plot_w / 2:.1f}" y="{plot_y + plot_h + 34:.1f}" text-anchor="middle" font-size="10" fill="#495057" font-family="{_FONT_FAMILY}">{x_label}</text>')
    yl_x, yl_y = 14, plot_y + plot_h / 2
    lines.append(f'  <text x="{yl_x}" y="{yl_y:.1f}" text-anchor="middle" font-size="10" fill="#495057" font-family="{_FONT_FAMILY}" transform="rotate(-90, {yl_x}, {yl_y:.1f})">{y_label}</text>')

    sizes = [max(float(p.get("size", 1)), 0.01) for p in players]
    max_size = max(sizes) if sizes else 1
    min_r, max_r = 12.0, 45.0

    def _bubble_r(size: float) -> float:
        if max_size <= 0:
            return min_r
        return min_r + math.sqrt(size / max_size) * (max_r - min_r)

    seen_cats: dict[str, str] = {}
    color_idx = 0
    for p in players:
        cat = p.get("category", "其他")
        if p.get("is_target"):
            continue
        if cat not in seen_cats:
            seen_cats[cat] = _CATEGORY_COLORS.get(cat, _CATEGORY_COLOR_LIST[color_idx % len(_CATEGORY_COLOR_LIST)])
            color_idx += 1

    sorted_players = sorted(players, key=lambda p: (1 if p.get("is_target") else 0))

    for p in sorted_players:
        px = max(0.0, min(1.0, float(p.get("x", 0.5))))
        py = max(0.0, min(1.0, float(p.get("y", 0.5))))
        psize = max(float(p.get("size", 1)), 0.01)
        name = p.get("name", "")[:8]
        is_target = bool(p.get("is_target"))
        cat = p.get("category", "其他")
        cx = plot_x + px * plot_w
        cy = plot_y + plot_h - py * plot_h
        r = _bubble_r(psize)

        if is_target:
            fill, stroke, text_fill, sw = _TARGET_COLOR, "#0d3b7a", "#ffffff", 2
        else:
            fill = seen_cats.get(cat, "#5c636a")
            stroke, text_fill, sw = fill, "#ffffff", 1

        lines.append(f'  <circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{fill}" fill-opacity="0.75" stroke="{stroke}" stroke-width="{sw}"/>')

        if is_target:
            lines.append(f'  <text x="{cx:.1f}" y="{cy + 3:.1f}" text-anchor="middle" font-size="9" font-weight="bold" fill="{text_fill}" font-family="{_FONT_FAMILY}">{name}</text>')
        else:
            label_x = cx + r + 4
            anchor = "start"
            if label_x + 40 > plot_x + plot_w:
                label_x = cx - r - 4
                anchor = "end"
            lines.append(f'  <text x="{label_x:.1f}" y="{cy + 3:.1f}" text-anchor="{anchor}" font-size="9" fill="#343a40" font-family="{_FONT_FAMILY}">{name}</text>')

    has_target = any(p.get("is_target") for p in players)
    legend_items: list[tuple[str, str]] = []
    if has_target:
        legend_items.append(("标的公司", _TARGET_COLOR))
    for cat, color in seen_cats.items():
        legend_items.append((cat, color))

    if legend_items:
        leg_x = plot_x
        leg_y = vb_h - 10
        for idx, (cat_name, color) in enumerate(legend_items):
            lx = leg_x + idx * 78
            lines.append(f'  <rect x="{lx:.1f}" y="{leg_y - 7}" width="8" height="8" fill="{color}" rx="1"/>')
            lines.append(f'  <text x="{lx + 11:.1f}" y="{leg_y}" font-size="8" fill="#495057" font-family="{_FONT_FAMILY}">{cat_name}</text>')

    ann_x = plot_x + plot_w - 4
    ann_y = plot_y + 12
    lines.append(f'  <circle cx="{ann_x - 30}" cy="{ann_y}" r="5" fill="none" stroke="#adb5bd" stroke-width="1"/>')
    lines.append(f'  <circle cx="{ann_x - 18}" cy="{ann_y}" r="8" fill="none" stroke="#adb5bd" stroke-width="1"/>')
    lines.append(f'  <text x="{ann_x}" y="{ann_y + 3}" text-anchor="end" font-size="7" fill="#6c757d" font-family="{_FONT_FAMILY}">= 市场规模</text>')

    lines.append("</svg>")
    return "\n".join(lines)


# ────────────────────────────────────────────────
# 6. Value chain / industry chain position chart
# ────────────────────────────────────────────────

_VC_TARGET_BG = "#1a5fb4"
_VC_TARGET_TEXT = "#ffffff"
_VC_PLAYER_BG = "#f1f3f5"
_VC_PLAYER_TEXT = "#343a40"
_VC_ARROW_COLOR = "#adb5bd"
_VC_HEADER_BG = "#e9ecef"
_VC_LAYER_BORDER = "#dee2e6"


def value_chain_chart(value_chain: dict) -> str:
    """Horizontal value-chain position chart as a pure SVG string.

    *value_chain*: dict with ``layers`` list. Each layer has ``name``,
    ``subtitle`` (optional), and ``players`` list (each with ``name``
    and ``is_target`` bool).
    """
    layers = value_chain.get("layers", [])
    if not layers:
        return ""
    layers = layers[:5]
    n_layers = len(layers)

    col_w, col_gap = 130, 28
    pad_x, pad_y = 12, 12
    header_h, pill_h, pill_gap, pill_rx = 42, 22, 6, 11
    max_visible = 5

    max_rows = 0
    for layer in layers:
        n_p = len(layer.get("players", []))
        rows = min(n_p, max_visible) + (1 if n_p > max_visible else 0)
        max_rows = max(max_rows, max(rows, 1))

    body_h = max_rows * (pill_h + pill_gap) - pill_gap + 12
    col_h = header_h + body_h
    total_w = pad_x * 2 + n_layers * col_w + (n_layers - 1) * col_gap
    total_h = pad_y * 2 + col_h

    lines: list[str] = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total_w} {total_h}" width="{total_w}" height="{total_h}">']

    lines.append("  <defs>")
    lines.append(f'    <marker id="vcArrow" markerWidth="8" markerHeight="6" refX="8" refY="3" orient="auto" markerUnits="strokeWidth">')
    lines.append(f'      <polygon points="0,0 8,3 0,6" fill="{_VC_ARROW_COLOR}"/>')
    lines.append("    </marker>")
    lines.append("  </defs>")

    for idx, layer in enumerate(layers):
        lx = pad_x + idx * (col_w + col_gap)
        ly = pad_y

        lines.append(f'  <rect x="{lx}" y="{ly}" width="{col_w}" height="{col_h}" rx="6" fill="#ffffff" stroke="{_VC_LAYER_BORDER}" stroke-width="1"/>')
        lines.append(f'  <rect x="{lx}" y="{ly}" width="{col_w}" height="{header_h}" rx="6" fill="{_VC_HEADER_BG}"/>')
        lines.append(f'  <rect x="{lx}" y="{ly + header_h - 6}" width="{col_w}" height="6" fill="{_VC_HEADER_BG}"/>')

        layer_name = layer.get("name", "")
        name_y = ly + 18
        lines.append(f'  <text x="{lx + col_w / 2:.1f}" y="{name_y}" text-anchor="middle" font-size="12" font-weight="bold" fill="#212529" font-family="{_FONT_FAMILY}">{layer_name}</text>')

        subtitle = layer.get("subtitle", "")
        if subtitle:
            if len(subtitle) > 14:
                subtitle = subtitle[:13] + ".."
            lines.append(f'  <text x="{lx + col_w / 2:.1f}" y="{name_y + 16}" text-anchor="middle" font-size="9" fill="#868e96" font-family="{_FONT_FAMILY}">{subtitle}</text>')

        players_list = layer.get("players", [])
        n_p = len(players_list)
        visible_p = players_list[:max_visible]
        has_overflow = n_p > max_visible

        pill_start_y = ly + header_h + 6
        pill_mx = 8
        pill_w = col_w - pill_mx * 2

        for pi, player in enumerate(visible_p):
            px = lx + pill_mx
            py_pos = pill_start_y + pi * (pill_h + pill_gap)
            is_target = player.get("is_target", False)
            bg = _VC_TARGET_BG if is_target else _VC_PLAYER_BG
            fg = _VC_TARGET_TEXT if is_target else _VC_PLAYER_TEXT
            fs = "10" if is_target else "9"
            fw = ' font-weight="600"' if is_target else ""
            lines.append(f'  <rect x="{px}" y="{py_pos}" width="{pill_w}" height="{pill_h}" rx="{pill_rx}" fill="{bg}"/>')
            pname = player.get("name", "")
            if len(pname) > 12:
                pname = pname[:11] + ".."
            text_y = py_pos + pill_h / 2 + 3.5
            lines.append(f'  <text x="{px + pill_w / 2:.1f}" y="{text_y:.1f}" text-anchor="middle" font-size="{fs}"{fw} fill="{fg}" font-family="{_FONT_FAMILY}">{pname}</text>')

        if has_overflow:
            oc = n_p - max_visible
            oi = len(visible_p)
            oy = pill_start_y + oi * (pill_h + pill_gap) + pill_h / 2
            lines.append(f'  <text x="{lx + col_w / 2:.1f}" y="{oy:.1f}" text-anchor="middle" font-size="8" fill="#868e96" font-family="{_FONT_FAMILY}">\u7B49{oc}\u5BB6</text>')

        if idx < n_layers - 1:
            ax1 = lx + col_w + 3
            ax2 = lx + col_w + col_gap - 3
            ay = ly + col_h / 2
            lines.append(f'  <line x1="{ax1:.1f}" y1="{ay:.1f}" x2="{ax2:.1f}" y2="{ay:.1f}" stroke="{_VC_ARROW_COLOR}" stroke-width="2" marker-end="url(#vcArrow)"/>')

    lines.append("</svg>")
    return "\n".join(lines)
