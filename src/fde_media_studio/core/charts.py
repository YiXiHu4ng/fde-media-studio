"""Parametric AI4S scientific chart engine using Matplotlib (300 DPI, supports BOTH Light and Dark themes)."""

import io
from pathlib import Path
from typing import Any, Dict, List, Optional

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Ellipse, Polygon
import numpy as np

_FONT_PROP: Optional[font_manager.FontProperties] = None
_SUB_MAP = str.maketrans({"₀": "0", "₁": "1", "₂": "2", "₃": "3", "₄": "4", "₅": "5", "₆": "6", "₇": "7", "₈": "8", "₉": "9"})


def _fmt_chem(text: str) -> str:
    out: List[str] = []
    for ch in text:
        if ord(ch) in _SUB_MAP:
            out.append(f"$_{{{ch.translate(_SUB_MAP)}}}$")
        else:
            out.append(ch)
    return "".join(out)


def _get_cjk_font() -> font_manager.FontProperties:
    global _FONT_PROP
    if _FONT_PROP is not None:
        return _FONT_PROP
    candidates = [
        Path.home() / "Library/Fonts/Noto Sans SC Medium (TrueType).otf",
        Path.home() / "Library/Fonts/Noto Sans SC Bold (TrueType).otf",
        Path("/System/Library/Fonts/Hiragino Sans GB.ttc"),
        Path("/System/Library/Fonts/STHeiti Medium.ttc"),
        Path("/System/Library/Fonts/PingFang.ttc"),
        Path("C:/Windows/Fonts/msyh.ttc"),
        Path("C:/Windows/Fonts/simhei.ttf"),
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"),
    ]
    for path in candidates:
        if path.exists():
            _FONT_PROP = font_manager.FontProperties(fname=str(path))
            return _FONT_PROP
    _FONT_PROP = font_manager.FontProperties(family="sans-serif")
    return _FONT_PROP


def _style_axis_arrows(ax: plt.Axes, fg: str) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_linewidth(1.4)
    ax.spines["bottom"].set_linewidth(1.4)
    ax.spines["left"].set_color(fg)
    ax.spines["bottom"].set_color(fg)
    ax.plot(1.0, 0.0, ">", color=fg, transform=ax.transAxes, clip_on=False, markersize=5)
    ax.plot(0.0, 1.0, "^", color=fg, transform=ax.transAxes, clip_on=False, markersize=5)


def _render_pareto(spec: Dict[str, Any], w_in: float, h_in: float, accent: str, dark: bool) -> bytes:
    fp = _get_cjk_font()
    fg = "#EEF2F7" if dark else "#1E293B"
    pts_col = "#7BB4D4" if dark else "#93B4F5"
    fig, ax = plt.subplots(figsize=(w_in, h_in), dpi=300)
    fig.patch.set_alpha(0.0)
    ax.patch.set_alpha(0.0)

    front_x = np.array(spec.get("front_x", [0.12, 0.22, 0.36, 0.54, 0.72, 0.90]))
    front_y = np.array(spec.get("front_y", [0.20, 0.54, 0.72, 0.82, 0.88, 0.92]))
    xs_smooth = np.linspace(front_x.min(), front_x.max(), 120)
    poly = np.poly1d(np.polyfit(front_x, front_y, min(3, len(front_x) - 1)))
    ys_smooth = np.clip(poly(xs_smooth), 0.05, 0.97)

    rng = np.random.default_rng(spec.get("seed", 42))
    fx = spec.get("feasible_x")
    fy = spec.get("feasible_y")
    if fx is None or fy is None:
        fx = rng.uniform(0.18, 0.92, 16)
        upper = np.clip(poly(fx), 0.15, 0.95)
        fy = np.clip(upper - rng.uniform(0.10, 0.52, 16), 0.08, 0.88)

    col = f"#{accent.lstrip('#')}"
    ax.scatter(fx, fy, s=34, color=pts_col, alpha=0.80, edgecolors="none", label=spec.get("feasible_label", "可行方案"), zorder=2)
    ax.plot(xs_smooth, ys_smooth, color=col, lw=2.4, label=spec.get("front_label", "权衡边界"), zorder=3)
    ax.scatter(front_x, front_y, s=44, color=col, edgecolors="#07090D" if dark else "#FFFFFF", linewidths=0.9, zorder=4)

    ax.set_xlim(0.0, 1.02)
    ax.set_ylim(0.0, 1.05)
    ax.set_xticks([])
    ax.set_yticks([])
    _style_axis_arrows(ax, fg)

    ax.set_xlabel(_fmt_chem(spec.get("xlabel", "单位成本")), fontproperties=fp, fontsize=10, color=fg, labelpad=5)
    ylabel = spec.get("ylabel", "核心效率")
    if len(ylabel) <= 5 and all(ord(c) > 127 for c in ylabel):
        ax.set_ylabel("\n".join(list(ylabel)), fontproperties=fp, fontsize=10, color=fg, rotation=0, labelpad=14, va="center")
    else:
        ax.set_ylabel(_fmt_chem(ylabel), fontproperties=fp, fontsize=10, color=fg, labelpad=6)

    leg = ax.legend(loc="upper left", frameon=False, prop=font_manager.FontProperties(fname=fp.get_file(), size=8.5) if fp.get_file() else None)
    if leg:
        for t in leg.get_texts():
            t.set_color(fg)

    plt.tight_layout(pad=0.35)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=300, transparent=True)
    plt.close(fig)
    return buf.getvalue()


def _render_ternary(spec: Dict[str, Any], w_in: float, h_in: float, dark: bool) -> bytes:
    fp = _get_cjk_font()
    fg = "#EEF2F7" if dark else "#1E293B"
    fig, ax = plt.subplots(figsize=(w_in, h_in), dpi=300)
    fig.patch.set_alpha(0.0)
    ax.patch.set_alpha(0.0)

    h = np.sqrt(3) / 2.0
    xs = np.linspace(0, 1, 220)
    ys = np.linspace(0, h, 220)
    X, Y = np.meshgrid(xs, ys)
    inside = (Y >= 0) & (Y <= np.sqrt(3) * X) & (Y <= np.sqrt(3) * (1 - X))
    cx = spec.get("peak_x", 0.52)
    cy = spec.get("peak_y", 0.34)
    dx, dy = (X - cx) * 1.15, (Y - cy) * 1.35
    Z = np.exp(-((dx * np.cos(0.4) + dy * np.sin(0.4)) ** 2 / 0.14 + (-dx * np.sin(0.4) + dy * np.cos(0.4)) ** 2 / 0.11))
    Z = np.where(inside, Z, np.nan)

    cf = ax.contourf(X, Y, Z, levels=12, cmap=spec.get("cmap", "viridis" if dark else "turbo"))
    ax.add_patch(Polygon([[0, 0], [1, 0], [0.5, h]], closed=True, fill=False, edgecolor=fg, linewidth=1.3))

    labels = [_fmt_chem(v) for v in spec.get("vertices", ["组分A", "组分B", "组分C"])]
    ax.text(0.5, h + 0.04, labels[0], ha="center", va="bottom", fontproperties=fp, fontsize=9, fontweight="bold", color=fg)
    ax.text(-0.02, -0.05, labels[1], ha="center", va="top", fontproperties=fp, fontsize=9, fontweight="bold", color=fg)
    ax.text(1.02, -0.05, labels[2], ha="center", va="top", fontproperties=fp, fontsize=9, fontweight="bold", color=fg)

    ax.set_xlim(-0.12, 1.12)
    ax.set_ylim(-0.12, h + 0.14)
    ax.set_aspect("equal")
    ax.axis("off")

    cbar = fig.colorbar(cf, ax=ax, fraction=0.06, pad=0.02, shrink=0.82)
    cbar.set_ticks([np.nanmin(Z), np.nanmax(Z)])
    cbar.set_ticklabels(["低", "高"])
    cbar.outline.set_edgecolor(fg)
    for t in cbar.ax.get_yticklabels():
        t.set_fontproperties(fp)
        t.set_fontsize(8)
        t.set_color(fg)
    cbar.ax.set_title(spec.get("cbar_label", "相对响应"), fontproperties=fp, fontsize=8, color=fg, pad=5)

    plt.tight_layout(pad=0.2)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=300, transparent=True)
    plt.close(fig)
    return buf.getvalue()


def _render_process_window(spec: Dict[str, Any], w_in: float, h_in: float, dark: bool) -> bytes:
    fp = _get_cjk_font()
    fg = "#EEF2F7" if dark else "#1E293B"
    fig, ax = plt.subplots(figsize=(w_in, h_in), dpi=300)
    fig.patch.set_alpha(0.0)
    ax.patch.set_alpha(0.0)

    X, Y = np.meshgrid(np.linspace(0, 1, 200), np.linspace(0, 1, 200))
    cx = spec.get("peak_x", 0.72)
    cy = spec.get("peak_y", 0.76)
    Z = np.exp(-(((X - cx) ** 2) / 0.30 + ((Y - cy) ** 2) / 0.35))

    cf = ax.contourf(X, Y, Z, levels=12, cmap=spec.get("cmap", "viridis" if dark else "turbo"))
    narrow = w_in < 2.2
    wx = min(cx, 0.64) if narrow else (cx + 0.04)
    ax.add_patch(Ellipse((wx, cy), width=spec.get("window_w", 0.44 if narrow else 0.34), height=spec.get("window_h", 0.24),
                         fill=False, edgecolor="#FFFFFF", linestyle="--", linewidth=1.4))
    ax.text(wx, cy, spec.get("window_label", "候选区"), ha="center", va="center",
            fontproperties=fp, fontsize=8.0 if narrow else 8.5, fontweight="bold", color="#FFFFFF")

    ax.set_xticks([])
    ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_color(fg)
        sp.set_linewidth(1.1)

    ax.set_xlabel(_fmt_chem(spec.get("xlabel", "温度")), fontproperties=fp, fontsize=9.5, color=fg, labelpad=4)
    ylabel = spec.get("ylabel", "浓度")
    if len(ylabel) <= 4 and all(ord(c) > 127 for c in ylabel):
        ax.set_ylabel("\n".join(list(ylabel)), fontproperties=fp, fontsize=9.5, color=fg, rotation=0, labelpad=12, va="center")
    else:
        ax.set_ylabel(_fmt_chem(ylabel), fontproperties=fp, fontsize=9.5, color=fg, labelpad=5)

    cbar = fig.colorbar(cf, ax=ax, fraction=0.06, pad=0.03, shrink=0.92)
    cbar.set_ticks([Z.min(), Z.max()])
    cbar.set_ticklabels(["低", "高"])
    cbar.outline.set_edgecolor(fg)
    for t in cbar.ax.get_yticklabels():
        t.set_fontproperties(fp)
        t.set_fontsize(8)
        t.set_color(fg)
    cbar.ax.set_title(spec.get("cbar_label", "相对性能"), fontproperties=fp, fontsize=7.8, color=fg, pad=5)

    plt.tight_layout(pad=0.25)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=300, transparent=True)
    plt.close(fig)
    return buf.getvalue()


def _render_distribution(spec: Dict[str, Any], w_in: float, h_in: float, accent: str, dark: bool) -> bytes:
    fp = _get_cjk_font()
    fg = "#EEF2F7" if dark else "#1E293B"
    fig, ax = plt.subplots(figsize=(w_in, h_in), dpi=300)
    fig.patch.set_alpha(0.0)
    ax.patch.set_alpha(0.0)

    x = np.linspace(0.05, 1.0, 240)
    y = np.exp(-0.5 * ((x - spec.get("mu", 0.52)) / spec.get("sigma", 0.14)) ** 2)
    col = f"#{accent.lstrip('#')}"
    ax.plot(x, y, color=col, lw=2.4, label=spec.get("curve_label", "示意曲线"))
    ax.fill_between(x, 0, y, color=col, alpha=0.14 if dark else 0.08)

    ax.set_xlim(0.0, 1.05)
    ax.set_ylim(0.0, 1.22)
    ax.set_xticks([0.2, 0.4, 0.6, 0.8])
    ax.set_xticklabels(["", "", "", ""])
    ax.set_yticks([])
    _style_axis_arrows(ax, fg)

    ax.set_xlabel(_fmt_chem(spec.get("xlabel", "粒径（对数坐标）")), fontproperties=fp, fontsize=9.5, color=fg, labelpad=5)
    ylabel = spec.get("ylabel", "相对体积频率")
    if len(ylabel) <= 6 and all(ord(c) > 127 for c in ylabel):
        ax.set_ylabel("\n".join(list(ylabel)), fontproperties=fp, fontsize=9, color=fg, rotation=0, labelpad=14, va="center")
    else:
        ax.set_ylabel(_fmt_chem(ylabel), fontproperties=fp, fontsize=9, color=fg, labelpad=5)

    leg = ax.legend(loc="upper right", frameon=False, prop=font_manager.FontProperties(fname=fp.get_file(), size=8.5) if fp.get_file() else None)
    if leg:
        for t in leg.get_texts():
            t.set_color(fg)

    plt.tight_layout(pad=0.3)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=300, transparent=True)
    plt.close(fig)
    return buf.getvalue()


def _render_bar(spec: Dict[str, Any], w_in: float, h_in: float, accent: str, dark: bool) -> bytes:
    fp = _get_cjk_font()
    fg = "#EEF2F7" if dark else "#1E293B"
    fig, ax = plt.subplots(figsize=(w_in, h_in), dpi=300)
    fig.patch.set_alpha(0.0)
    ax.patch.set_alpha(0.0)

    cats = spec.get("categories", ["基线", "方案A", "方案B"])
    vals = spec.get("values", [65, 82, 94])
    colors = spec.get("colors", ["#64748B", "#7BB4D4", f"#{accent.lstrip('#')}"])
    if len(colors) < len(cats):
        colors = (colors * ((len(cats) // len(colors)) + 1))[: len(cats)]

    bars = ax.bar(range(len(cats)), vals, color=colors, width=0.52, zorder=3)
    ax.grid(axis="y", linestyle="--", alpha=0.28, color="#94A3B8", zorder=0)
    ax.set_xticks(range(len(cats)))
    ax.set_xticklabels(cats, fontproperties=fp, fontsize=9, color=fg)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(fg)
    ax.spines["bottom"].set_color(fg)
    ax.tick_params(axis="y", labelsize=8, colors=fg)

    unit = spec.get("unit", "")
    for bar, v in zip(bars, vals):
        ax.text(bar.get_x() + bar.get_width() / 2, v + max(vals) * 0.03, f"{v}{unit}",
                ha="center", va="bottom", fontproperties=fp, fontsize=8.5, fontweight="bold", color=fg)
    ax.set_ylim(0, max(vals) * 1.18)
    plt.tight_layout(pad=0.3)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=300, transparent=True)
    plt.close(fig)
    return buf.getvalue()


def _render_line_trend(spec: Dict[str, Any], w_in: float, h_in: float, accent: str, dark: bool) -> bytes:
    fp = _get_cjk_font()
    fg = "#EEF2F7" if dark else "#1E293B"
    fig, ax = plt.subplots(figsize=(w_in, h_in), dpi=300)
    fig.patch.set_alpha(0.0)
    ax.patch.set_alpha(0.0)

    x_labels = spec.get("x_labels", ["Q1", "Q2", "Q3", "Q4"])
    xs = list(range(len(x_labels)))
    series_list = spec.get("series") or [
        {"name": "基线", "values": [42, 48, 53, 58]},
        {"name": "优化后", "values": [45, 64, 79, 93]},
    ]
    palette = [f"#{accent.lstrip('#')}", "#0D9488", "#F97316", "#64748B", "#8B5CF6"]

    all_vals: List[float] = []
    for idx, s in enumerate(series_list):
        vals = s.get("values", [])
        if not vals:
            continue
        all_vals.extend(vals)
        col = s.get("color") or palette[idx % len(palette)]
        if col and not col.startswith("#"):
            col = f"#{col}"
        ax.plot(
            xs[: len(vals)], vals,
            marker="o", linewidth=2.4, markersize=5.5,
            color=col, label=_fmt_chem(s.get("name", f"S{idx+1}")), zorder=3,
        )
        if spec.get("show_values", True):
            for xi, yi in zip(xs[: len(vals)], vals):
                ax.annotate(
                    f"{yi}{spec.get('unit', '')}",
                    (xi, yi), textcoords="offset points", xytext=(0, 6),
                    ha="center", fontproperties=fp, fontsize=7.5, color=fg,
                )

    ax.grid(axis="y", linestyle="--", alpha=0.28, color="#94A3B8", zorder=0)
    ax.set_xticks(xs)
    ax.set_xticklabels([_fmt_chem(str(x)) for x in x_labels], fontproperties=fp, fontsize=8.5, color=fg)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(fg)
    ax.spines["bottom"].set_color(fg)
    ax.tick_params(axis="y", labelsize=8, colors=fg)
    if spec.get("y_label"):
        ax.set_ylabel(_fmt_chem(spec["y_label"]), fontproperties=fp, fontsize=8.5, color=fg)
    if all_vals:
        lo, hi = min(all_vals), max(all_vals)
        pad = max((hi - lo) * 0.22, abs(hi) * 0.12, 1.0)
        ax.set_ylim(max(0, lo - pad * 0.5) if lo >= 0 else lo - pad, hi + pad)
    if len(series_list) > 1:
        leg = ax.legend(frameon=False, prop=fp, fontsize=8, loc="upper left")
        for t in leg.get_texts():
            t.set_color(fg)

    plt.tight_layout(pad=0.35)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=300, transparent=True)
    plt.close(fig)
    return buf.getvalue()


def render_scientific_chart(
    spec: Dict[str, Any],
    width_in: float = 3.6,
    height_in: float = 2.4,
    accent: str = "1543E0",
    dark_mode: bool = False,
) -> bytes:
    kind = spec.get("kind", "pareto_front")
    if kind == "pareto_front":
        return _render_pareto(spec, width_in, height_in, accent, dark_mode)
    if kind == "ternary_heatmap":
        return _render_ternary(spec, width_in, height_in, dark_mode)
    if kind == "process_window_contour":
        return _render_process_window(spec, width_in, height_in, dark_mode)
    if kind == "distribution_curve":
        return _render_distribution(spec, width_in, height_in, accent, dark_mode)
    if kind == "bar_comparison":
        return _render_bar(spec, width_in, height_in, accent, dark_mode)
    if kind == "line_trend":
        return _render_line_trend(spec, width_in, height_in, accent, dark_mode)
    raise ValueError(f"Unsupported scientific chart kind: {kind}")
