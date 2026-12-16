"""Unified 2px linear icon library emitting both crisp anti-aliased PNG and scalable SVG."""

import io
import math
from pathlib import Path
from typing import Any, Dict, List, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Arc, Circle, Ellipse, FancyBboxPatch, Polygon

# Each icon is defined on a 24x24 Lucide-like grid (origin top-left, y downward).
# Primitives:
#   ("line", x1, y1, x2, y2)
#   ("polyline", [(x, y), ...], closed)
#   ("circle", cx, cy, r)
#   ("dot", cx, cy, r)         # filled dot
#   ("ellipse", cx, cy, rx, ry, angle_deg)
#   ("rect", x, y, w, h, rx)
#   ("arc", cx, cy, rx, ry, start_deg, end_deg)  # standard math deg (0=right, 90=down in screen coords handled carefully)

ICON_SPECS: Dict[str, List[Tuple[Any, ...]]] = {
    "database": [
        ("ellipse", 12, 5.5, 7.5, 2.7, 0),
        ("line", 4.5, 5.5, 4.5, 18.5),
        ("line", 19.5, 5.5, 19.5, 18.5),
        ("arc", 12, 12.0, 7.5, 2.7, 0, 180),
        ("arc", 12, 18.5, 7.5, 2.7, 0, 180),
    ],
    "flask": [
        ("line", 9, 3, 15, 3),
        ("line", 10, 3, 10, 9.5),
        ("line", 14, 3, 14, 9.5),
        ("polyline", [(10, 9.5), (4.8, 19.2), (5.6, 20.5), (18.4, 20.5), (19.2, 19.2), (14, 9.5)], False),
        ("line", 7.4, 15.5, 16.6, 15.5),
        ("dot", 10.2, 18.0, 0.7),
        ("dot", 13.8, 17.6, 0.7),
    ],
    "gear": [
        ("circle", 12, 12, 3.3),
        ("circle", 12, 12, 7.0),
        ("line", 12, 2.5, 12, 5.0),
        ("line", 12, 19.0, 12, 21.5),
        ("line", 2.5, 12, 5.0, 12),
        ("line", 19.0, 12, 21.5, 12),
        ("line", 5.3, 5.3, 7.1, 7.1),
        ("line", 16.9, 16.9, 18.7, 18.7),
        ("line", 18.7, 5.3, 16.9, 7.1),
        ("line", 7.1, 16.9, 5.3, 18.7),
    ],
    "target": [
        ("circle", 12, 12, 8.2),
        ("circle", 12, 12, 4.0),
        ("dot", 12, 12, 1.1),
        ("line", 12, 2.2, 12, 5.0),
        ("line", 12, 19.0, 12, 21.8),
        ("line", 2.2, 12, 5.0, 12),
        ("line", 19.0, 12, 21.8, 12),
    ],
    "factory": [
        ("polyline", [(3, 20), (3, 9), (8, 13), (8, 9), (13, 13), (13, 9), (21, 9), (21, 20), (3, 20)], True),
        ("line", 17, 9, 17, 4),
        ("line", 19.5, 9, 19.5, 4),
        ("line", 16.5, 4, 20, 4),
        ("rect", 6.5, 15.5, 2.5, 2.2, 0.3),
        ("rect", 11.2, 15.5, 2.5, 2.2, 0.3),
        ("rect", 16.0, 15.5, 2.5, 2.2, 0.3),
    ],
    "alert": [
        ("polyline", [(12, 3.2), (21, 19.5), (3, 19.5)], True),
        ("line", 12, 9.2, 12, 14.2),
        ("dot", 12, 17.0, 0.9),
    ],
    "molecule": [
        ("circle", 12, 6, 2.5),
        ("circle", 6, 17, 2.5),
        ("circle", 18, 17, 2.5),
        ("line", 10.6, 8.1, 7.3, 14.8),
        ("line", 13.4, 8.1, 16.7, 14.8),
        ("line", 8.5, 17, 15.5, 17),
    ],
    "atom": [
        ("ellipse", 12, 12, 8.5, 3.6, 45),
        ("ellipse", 12, 12, 8.5, 3.6, -45),
        ("dot", 12, 12, 1.5),
    ],
    "chart_up": [
        ("polyline", [(4, 15), (9, 10), (13, 13), (20, 6)], False),
        ("polyline", [(15.5, 6), (20, 6), (20, 10.5)], False),
        ("line", 5, 20, 5, 17),
        ("line", 9.5, 20, 9.5, 14.5),
        ("line", 14, 20, 14, 16.5),
        ("line", 18.5, 20, 18.5, 13.0),
    ],
    "chart_bar": [
        ("polyline", [(4, 4), (4, 20), (20, 20)], False),
        ("line", 8.5, 17, 8.5, 12),
        ("line", 13, 17, 13, 8),
        ("line", 17.5, 17, 17.5, 10.5),
    ],
    "check_square": [
        ("rect", 3.5, 3.5, 17, 17, 3.0),
        ("polyline", [(7.8, 12.2), (10.8, 15.2), (16.5, 8.8)], False),
    ],
    "check_circle": [
        ("circle", 12, 12, 8.8),
        ("polyline", [(8.0, 12.2), (10.8, 15.0), (16.2, 9.0)], False),
    ],
    "document": [
        ("polyline", [(6, 3), (14.5, 3), (18.5, 7), (18.5, 21), (6, 21)], True),
        ("polyline", [(14.5, 3), (14.5, 7), (18.5, 7)], False),
        ("line", 9, 11, 15.5, 11),
        ("line", 9, 14.5, 15.5, 14.5),
        ("line", 9, 18, 13, 18),
    ],
    "book": [
        ("polyline", [(3, 5.5), (10.5, 5.5), (12, 7.2), (13.5, 5.5), (21, 5.5), (21, 19), (13.5, 19), (12, 20.5), (10.5, 19), (3, 19)], True),
        ("line", 12, 7.2, 12, 20.5),
    ],
    "folder": [
        ("polyline", [(3, 6), (9.5, 6), (11.5, 8.5), (21, 8.5), (21, 19), (3, 19)], True),
    ],
    "laptop": [
        ("rect", 4.5, 5, 15, 10.5, 1.5),
        ("line", 2.5, 18.5, 21.5, 18.5),
        ("line", 4.5, 15.5, 2.5, 18.5),
        ("line", 19.5, 15.5, 21.5, 18.5),
    ],
    "layers": [
        ("polyline", [(12, 3.5), (20.5, 8), (12, 12.5), (3.5, 8)], True),
        ("polyline", [(3.5, 12.2), (12, 16.7), (20.5, 12.2)], False),
        ("polyline", [(3.5, 16.0), (12, 20.5), (20.5, 16.0)], False),
    ],
    "sliders": [
        ("line", 4, 6.5, 20, 6.5),
        ("line", 4, 12, 20, 12),
        ("line", 4, 17.5, 20, 17.5),
        ("circle", 9, 6.5, 1.8),
        ("circle", 15, 12, 1.8),
        ("circle", 10, 17.5, 1.8),
    ],
    "search": [
        ("circle", 10.5, 10.5, 6.5),
        ("line", 15.3, 15.3, 20.5, 20.5),
    ],
    "bot": [
        ("rect", 4.5, 7.5, 15, 11.5, 2.5),
        ("line", 12, 3.5, 12, 7.5),
        ("dot", 12, 3.2, 1.0),
        ("dot", 9.2, 12.5, 1.1),
        ("dot", 14.8, 12.5, 1.1),
        ("line", 9.5, 16.0, 14.5, 16.0),
        ("line", 2.5, 12.5, 4.5, 12.5),
        ("line", 19.5, 12.5, 21.5, 12.5),
    ],
    "crystal": [
        ("polyline", [(12, 2.8), (19, 8.2), (16.5, 19.5), (7.5, 19.5), (5, 8.2)], True),
        ("polyline", [(12, 2.8), (9.5, 9.5), (12, 19.5), (14.5, 9.5)], True),
        ("line", 5, 8.2, 19, 8.2),
    ],
    "thermometer": [
        ("rect", 10.2, 3.0, 3.6, 11.5, 1.8),
        ("circle", 12, 17.2, 3.4),
        ("line", 12, 8.5, 12, 16.5),
        ("dot", 12, 17.2, 1.2),
    ],
    "clock": [
        ("circle", 12, 12, 8.8),
        ("polyline", [(12, 6.8), (12, 12), (16.2, 14.2)], False),
    ],
    "cube": [
        ("polyline", [(12, 3), (20, 7.5), (20, 16.5), (12, 21), (4, 16.5), (4, 7.5)], True),
        ("line", 12, 12, 12, 21),
        ("line", 12, 12, 20, 7.5),
        ("line", 12, 12, 4, 7.5),
    ],
    "loop": [
        ("arc", 12, 12, 7.5, 7.5, 25, 165),
        ("arc", 12, 12, 7.5, 7.5, 205, 345),
        ("polyline", [(17.5, 5.2), (19.6, 8.5), (16.0, 9.2)], False),
        ("polyline", [(6.5, 18.8), (4.4, 15.5), (8.0, 14.8)], False),
    ],
    "shield": [
        ("polyline", [(12, 3), (19.5, 6), (19.5, 12.2), (12, 21), (4.5, 12.2), (4.5, 6)], True),
        ("polyline", [(8.8, 12.0), (11.0, 14.3), (15.5, 9.6)], False),
    ],
    "chat": [
        ("polyline", [(4, 5), (20, 5), (20, 16.5), (10, 16.5), (6, 20), (6, 16.5), (4, 16.5)], True),
        ("dot", 8.5, 10.8, 0.9),
        ("dot", 12.0, 10.8, 0.9),
        ("dot", 15.5, 10.8, 0.9),
    ],
    "ore": [
        ("polyline", [(4, 18), (6, 11.5), (10.5, 10.5), (12.5, 14.5), (11.5, 18)], True),
        ("polyline", [(11.5, 18), (13.2, 12.2), (18, 11.2), (20.2, 15.5), (18.5, 18)], True),
        ("polyline", [(8.5, 11.0), (10.5, 6.0), (15.0, 6.2), (16.5, 11.2)], False),
    ],
    "clipboard": [
        ("rect", 5, 5, 14, 16, 2.0),
        ("rect", 8.8, 3, 6.4, 3.6, 1.0),
        ("line", 8.5, 11, 15.5, 11),
        ("line", 8.5, 14.5, 15.5, 14.5),
        ("line", 8.5, 18, 12.8, 18),
    ],
    "info": [
        ("circle", 12, 12, 8.8),
        ("line", 12, 11, 12, 16.5),
        ("dot", 12, 7.8, 0.9),
    ],
    "handshake": [
        ("polyline", [(3, 12), (7.5, 7.5), (11.5, 9.5), (16.5, 7.5), (21, 12)], False),
        ("polyline", [(5.5, 14.5), (10.5, 18.5), (13.5, 18.5), (18.5, 14.5)], False),
        ("line", 8.5, 13.5, 15.5, 13.5),
    ],
}


def list_icons() -> List[str]:
    return sorted(ICON_SPECS.keys())


def _arc_svg_path(cx: float, cy: float, rx: float, ry: float, a1: float, a2: float) -> str:
    r1 = math.radians(a1)
    r2 = math.radians(a2)
    x1, y1 = cx + rx * math.cos(r1), cy + ry * math.sin(r1)
    x2, y2 = cx + rx * math.cos(r2), cy + ry * math.sin(r2)
    large = 1 if abs(a2 - a1) > 180 else 0
    return f"M {x1:.2f} {y1:.2f} A {rx:.2f} {ry:.2f} 0 {large} 1 {x2:.2f} {y2:.2f}"


def icon_to_svg(name: str, color: str = "0D3BC7", stroke_width: float = 2.0) -> str:
    """Emit standards-compliant SVG XML for WPS/PowerPoint svgBlip embedding."""
    spec = ICON_SPECS.get(name, ICON_SPECS["info"])
    col = f"#{color.lstrip('#')}"
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        f'stroke="{col}" stroke-width="{stroke_width:.2f}" stroke-linecap="round" stroke-linejoin="round">'
    ]
    for item in spec:
        kind = item[0]
        if kind == "line":
            _, x1, y1, x2, y2 = item
            parts.append(f'  <line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}"/>')
        elif kind == "polyline":
            _, pts, closed = item
            pts_str = " ".join(f"{x},{y}" for x, y in pts)
            tag = "polygon" if closed else "polyline"
            parts.append(f'  <{tag} points="{pts_str}"/>')
        elif kind == "circle":
            _, cx, cy, r = item
            parts.append(f'  <circle cx="{cx}" cy="{cy}" r="{r}"/>')
        elif kind == "dot":
            _, cx, cy, r = item
            parts.append(f'  <circle cx="{cx}" cy="{cy}" r="{r}" fill="{col}" stroke="none"/>')
        elif kind == "ellipse":
            _, cx, cy, rx, ry, ang = item
            tr = f' transform="rotate({ang} {cx} {cy})"' if ang else ""
            parts.append(f'  <ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}"{tr}/>')
        elif kind == "rect":
            _, x, y, w, h, rx = item
            parts.append(f'  <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}"/>')
        elif kind == "arc":
            _, cx, cy, rx, ry, a1, a2 = item
            d = _arc_svg_path(cx, cy, rx, ry, a1, a2)
            parts.append(f'  <path d="{d}"/>')
    parts.append("</svg>")
    return "\n".join(parts)


def icon_to_png_bytes(name: str, color: str = "0D3BC7", stroke_width: float = 2.0, size_px: int = 256) -> bytes:
    """Render razor-sharp anti-aliased RGBA PNG fallback via matplotlib vector Agg backend."""
    spec = ICON_SPECS.get(name, ICON_SPECS["info"])
    col = f"#{color.lstrip('#')}"

    dpi = 128
    fig_in = size_px / dpi
    fig = plt.figure(figsize=(fig_in, fig_in), dpi=dpi)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 24)
    ax.set_ylim(24, 0)  # y downward like SVG
    ax.set_aspect("equal")
    ax.axis("off")
    fig.patch.set_alpha(0.0)
    ax.patch.set_alpha(0.0)

    # Convert stroke_width in 24-unit canvas to points (fig_in * 72 pt = 24 units -> 1 unit = 3*fig_in pt)
    lw = stroke_width * (fig_in * 72.0 / 24.0)

    for item in spec:
        kind = item[0]
        if kind == "line":
            _, x1, y1, x2, y2 = item
            ax.plot([x1, x2], [y1, y2], color=col, lw=lw, solid_capstyle="round", solid_joinstyle="round")
        elif kind == "polyline":
            _, pts, closed = item
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            if closed:
                poly = Polygon(pts, closed=True, fill=False, edgecolor=col, lw=lw, joinstyle="round")
                ax.add_patch(poly)
            else:
                ax.plot(xs, ys, color=col, lw=lw, solid_capstyle="round", solid_joinstyle="round")
        elif kind == "circle":
            _, cx, cy, r = item
            ax.add_patch(Circle((cx, cy), r, fill=False, edgecolor=col, lw=lw))
        elif kind == "dot":
            _, cx, cy, r = item
            ax.add_patch(Circle((cx, cy), r, facecolor=col, edgecolor="none"))
        elif kind == "ellipse":
            _, cx, cy, rx, ry, ang = item
            # Because y-axis is inverted, negate angle for visual parity with SVG rotate()
            ax.add_patch(Ellipse((cx, cy), rx * 2, ry * 2, angle=ang, fill=False, edgecolor=col, lw=lw))
        elif kind == "rect":
            _, x, y, w, h, rx = item
            patch = FancyBboxPatch(
                (x, y), w, h,
                boxstyle=f"round,pad=0,rounding_size={rx}",
                fill=False, edgecolor=col, lw=lw,
            )
            ax.add_patch(patch)
        elif kind == "arc":
            _, cx, cy, rx, ry, a1, a2 = item
            # Plot dense sampled curve to avoid inverted-axis Arc angle quirks
            n = 48
            ts = [math.radians(a1 + (a2 - a1) * i / n) for i in range(n + 1)]
            xs = [cx + rx * math.cos(t) for t in ts]
            ys = [cy + ry * math.sin(t) for t in ts]
            ax.plot(xs, ys, color=col, lw=lw, solid_capstyle="round")

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi, transparent=True)
    plt.close(fig)
    return buf.getvalue()


def render_icon_pair(name: str, color: str = "0D3BC7", stroke_width: float = 2.0, size_px: int = 256) -> Tuple[bytes, bytes]:
    """Return (png_bytes, svg_bytes) for dual-blip WPS/PowerPoint embedding."""
    png = icon_to_png_bytes(name, color=color, stroke_width=stroke_width, size_px=size_px)
    svg = icon_to_svg(name, color=color, stroke_width=stroke_width).encode("utf-8")
    return png, svg


def export_svg_library(output_dir: Path, color: str = "0D3BC7") -> int:
    output_dir.mkdir(parents=True, exist_ok=True)
    for name in list_icons():
        svg = icon_to_svg(name, color=color)
        (output_dir / f"{name}.svg").write_text(svg, encoding="utf-8")
    return len(ICON_SPECS)
