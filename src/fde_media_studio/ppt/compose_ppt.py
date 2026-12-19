"""Native editable PPTX compiler for L00_COMPOSE (Bento Grid + Atomic Component Engine).

Compiles any nested `row`/`col` Bento tree of atomic widgets into 100% natively
editable PowerPoint / WPS shapes with deterministic `fde:{sid}:{path}:*` slot IDs.
"""

import io
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

from fde_media_studio.core.brand_pack import BrandContext
from fde_media_studio.core.charts import render_scientific_chart
from fde_media_studio.core.compose import (
    normalize_compose_root,
    resolve_svg_tokens,
    resolve_tone_colors,
    solve_bento_tree,
)
from fde_media_studio.core.themes import ThemePreset
from fde_media_studio.ppt.primitives import (
    add_card,
    add_flow_arrow,
    add_header_capped_panel,
    add_icon_divider_subcard,
    add_icon_dual_blip,
    add_pill_tag,
    add_rounded_photo,
    add_text_box,
    rgb,
    set_no_line,
    set_slot_id,
    set_solid_line,
    set_text_frame,
)


def _resolve_asset(path_str: Optional[str], base_dir: Optional[Path], brand: Optional[BrandContext] = None) -> Optional[Path]:
    if brand is not None:
        return brand.resolve_photo(path_str, base_dir)
    if not path_str:
        return None
    p = Path(path_str)
    if p.is_absolute():
        return p if p.exists() else None
    if base_dir and (base_dir / p).exists():
        return (base_dir / p).resolve()
    return p if p.exists() else None


def _open_panel_if_titled(
    slide,
    node: Dict[str, Any],
    box: Tuple[float, float, float, float],
    theme: ThemePreset,
    slot_prefix: str,
) -> Tuple[float, float, float, float]:
    """Wrap a widget in a theme-consistent panel if `panel_title` (or `title` on container-like blocks) is set."""
    x, y, w, h = box
    panel_title = node.get("panel_title")
    if panel_title:
        header_h = min(0.40, max(0.32, h * 0.16))
        return add_header_capped_panel(
            slide, x, y, w, h, panel_title, theme,
            icon_name=node.get("panel_icon") or node.get("icon"),
            header_h=header_h,
            slot_prefix=slot_prefix,
        )
    if node.get("framed", True) and node.get("type") not in ("callout", "kpi_strip"):
        outer_r = min(0.10, 0.08 / max(0.4, min(w, h)))
        add_card(
            slide, x, y, w, h,
            bg=theme.panel_bg, border=theme.panel_border, border_pt=theme.panel_border_pt,
            radius=outer_r,
        )
        pad = 0.12
        return x + pad, y + pad, max(0.2, w - 2 * pad), max(0.2, h - 2 * pad)
    return x, y, w, h


def _cjk_units(text: str) -> float:
    return sum(1.0 if ord(ch) > 127 else 0.58 for ch in str(text or ""))


def _pill_width(text: str, size_pt: float) -> float:
    # Conservative width estimate for PowerPoint / WPS single-line pill rendering
    return max(0.46, _cjk_units(text) * (size_pt / 72.0) * 1.32 + 0.24)


def _render_card(slide, node: Dict[str, Any], box: Tuple[float, float, float, float], theme: ThemePreset, sp: str) -> None:
    x, y, w, h = box
    tone = resolve_tone_colors(node.get("tone"), theme)
    panel_title = node.get("panel_title")
    if panel_title:
        ix, iy, iw, ih = _open_panel_if_titled(slide, node, box, theme, sp)
    else:
        outer_r = min(0.10, 0.08 / max(0.4, min(w, h)))
        add_card(
            slide, x, y, w, h,
            bg=tone["bg"] if node.get("tone") else theme.panel_bg,
            border=tone["border"] if node.get("tone") else theme.panel_border,
            border_pt=theme.panel_border_pt,
            radius=outer_r,
        )
        # Left accent bar
        add_card(slide, x + 0.02, y + 0.12, 0.055, max(0.2, h - 0.24), bg=tone["accent"], radius=0.3)
        ix, iy, iw, ih = x + 0.16, y + 0.12, max(0.2, w - 0.28), max(0.2, h - 0.24)

    cy = iy
    # Header row: icon / badge / title (auto-stack badge above title if card is narrow or badge is wide)
    title = node.get("title", "")
    badge = node.get("badge", "")
    icon = node.get("icon")
    if title or badge or icon:
        badge_pt = 7.8
        need_bw = _pill_width(str(badge), badge_pt) if badge else 0.0
        stack_badge = bool(badge) and (need_bw > iw * 0.38 or iw < 3.1)

        if stack_badge:
            pbw = min(iw, need_bw)
            add_pill_tag(
                slide, ix, cy, pbw, 0.23, str(badge), theme,
                bg=tone["pill_bg"], text_color=tone["pill_text"], size_pt=badge_pt,
                slot_id=f"{sp}:badge",
            )
            cy += 0.27

        hdr_h = min(0.34, max(0.24, ih * 0.20))
        tx = ix
        if icon:
            isz = min(0.20, hdr_h * 0.72)
            add_icon_dual_blip(slide, icon, tx, cy + (hdr_h - isz) / 2, isz, tone["accent"])
            tx += isz + 0.07
        bw = 0.0
        if badge and not stack_badge:
            bw = min(iw * 0.42, need_bw)
            add_pill_tag(
                slide, ix + iw - bw, cy + (hdr_h - 0.23) / 2, bw, 0.23, str(badge), theme,
                bg=tone["pill_bg"], text_color=tone["pill_text"], size_pt=badge_pt,
                slot_id=f"{sp}:badge",
            )
            bw += 0.08
        if title:
            add_text_box(
                slide, tx, cy, max(0.4, ix + iw - bw - tx), hdr_h,
                title, theme, size_pt=12.0, color_hex=theme.title_color, bold=True,
                valign=MSO_ANCHOR.MIDDLE, slot_id=f"{sp}:title", min_pt=9.5,
            )
        cy += hdr_h + 0.06

    # Optional footer tags reserved at bottom
    tags = node.get("tags") or []
    foot_h = 0.28 if tags else 0.0
    rem_h = max(0.2, iy + ih - cy - foot_h)

    body = node.get("body") or node.get("desc") or ""
    items = node.get("items") or node.get("bullets") or []
    lines: List[str] = []
    if body:
        lines.append(str(body))
    for it in items:
        s = it if isinstance(it, str) else f"{it.get('title', '')}：{it.get('desc', '')}".strip("：")
        if s:
            lines.append(f"• {s}")

    if lines:
        add_text_box(
            slide, ix, cy, iw, rem_h,
            "\n".join(lines), theme, size_pt=9.8, color_hex=theme.body_text,
            valign=MSO_ANCHOR.TOP, line_spacing=1.24, slot_id=f"{sp}:body", min_pt=8.0,
        )

    if tags:
        ty = iy + ih - 0.24
        tx = ix
        for tidx, tg in enumerate(tags[:5]):
            tw = min(iw * 0.42, _pill_width(str(tg), 7.8))
            if tx + tw > ix + iw + 0.02:
                break
            add_pill_tag(
                slide, tx, ty, tw, 0.22, str(tg), theme,
                bg=tone["pill_bg"], text_color=tone["pill_text"], size_pt=7.8,
                slot_id=f"{sp}:tag_{tidx}",
            )
            tx += tw + 0.07


def _render_card_list(slide, node: Dict[str, Any], box: Tuple[float, float, float, float], theme: ThemePreset, sp: str) -> None:
    ix, iy, iw, ih = _open_panel_if_titled(slide, node, box, theme, sp)
    items = node.get("items") or []
    if not items:
        return
    direction = node.get("direction", "col")
    gap = 0.10

    if direction == "grid":
        cols = int(node.get("cols", 2))
        cols = max(1, min(4, cols))
        rows = math.ceil(len(items) / cols)
        cw = (iw - gap * (cols - 1)) / cols
        ch = (ih - gap * (rows - 1)) / rows
        for idx, it in enumerate(items):
            r, c = divmod(idx, cols)
            cx = ix + c * (cw + gap)
            cy = iy + r * (ch + gap)
            _draw_subcard(slide, it, cx, cy, cw, ch, theme, f"{sp}:item_{idx}")
    elif direction == "row":
        cw = (iw - gap * (len(items) - 1)) / len(items)
        for idx, it in enumerate(items):
            _draw_subcard(slide, it, ix + idx * (cw + gap), iy, cw, ih, theme, f"{sp}:item_{idx}")
    else:
        ch = (ih - gap * (len(items) - 1)) / len(items)
        for idx, it in enumerate(items):
            _draw_subcard(slide, it, ix, iy + idx * (ch + gap), iw, ch, theme, f"{sp}:item_{idx}")


def _draw_subcard(slide, it: Any, x: float, y: float, w: float, h: float, theme: ThemePreset, sp: str) -> None:
    if isinstance(it, str):
        it = {"title": it, "desc": ""}
    tone = resolve_tone_colors(it.get("tone"), theme)
    r = min(0.10, 0.06 / max(0.3, min(w, h)))
    add_card(
        slide, x, y, w, h,
        bg=tone["bg"] if it.get("tone") else theme.subcard_bg,
        border=tone["border"] if it.get("tone") else theme.subcard_border,
        border_pt=0.9, radius=r,
    )
    add_card(slide, x + 0.02, y + 0.08, 0.045, max(0.15, h - 0.16), bg=tone["accent"], radius=0.3)
    tx = x + 0.13
    tw = max(0.3, w - 0.22)
    title = it.get("title", "")
    desc = it.get("desc") or it.get("body") or ""
    badge = it.get("badge") or it.get("tag")
    icon = it.get("icon")

    cy = y + 0.07
    badge_pt = 7.6
    need_bw = _pill_width(str(badge), badge_pt) if badge else 0.0
    # Stack badge on its own top row whenever card is narrow or badge would squeeze the title
    stack_badge = bool(badge) and (need_bw > tw * 0.36 or w < 3.4)

    if stack_badge:
        pbw = min(tw, need_bw)
        add_pill_tag(
            slide, tx, cy, pbw, 0.22, str(badge), theme,
            bg=tone["pill_bg"], text_color=tone["pill_text"], size_pt=badge_pt,
            slot_id=f"{sp}:badge",
        )
        cy += 0.26

    avail_after_badge = max(0.28, (y + h - 0.06) - cy)
    title_h = min(0.30, avail_after_badge * (0.36 if desc else 0.90))
    bw = 0.0
    if badge and not stack_badge:
        bw = min(tw * 0.40, need_bw)
        add_pill_tag(
            slide, x + w - bw - 0.08, cy + max(0.0, (title_h - 0.21) / 2), bw, 0.21, str(badge), theme,
            bg=tone["pill_bg"], text_color=tone["pill_text"], size_pt=badge_pt,
            slot_id=f"{sp}:badge",
        )
        bw += 0.06

    ttx = tx
    if icon and w >= 1.8:
        isz = min(0.18, title_h * 0.72)
        add_icon_dual_blip(slide, icon, ttx, cy + max(0.0, (title_h - isz) / 2), isz, tone["accent"])
        ttx += isz + 0.06

    if title:
        add_text_box(
            slide, ttx, cy, max(0.3, (tx + tw - bw) - ttx), title_h,
            title, theme, size_pt=10.4, color_hex=theme.title_color, bold=True,
            valign=MSO_ANCHOR.MIDDLE if not desc else MSO_ANCHOR.TOP,
            slot_id=f"{sp}:title", min_pt=8.4,
        )
    if desc:
        desc_y = cy + title_h + 0.03
        add_text_box(
            slide, tx, desc_y, tw, max(0.18, (y + h - 0.06) - desc_y),
            desc, theme, size_pt=8.8, color_hex=theme.body_text,
            valign=MSO_ANCHOR.TOP, line_spacing=1.20,
            slot_id=f"{sp}:desc", min_pt=7.4,
        )


def _render_kpi_strip(slide, node: Dict[str, Any], box: Tuple[float, float, float, float], theme: ThemePreset, sp: str) -> None:
    x, y, w, h = box
    if node.get("panel_title"):
        ix, iy, iw, ih = _open_panel_if_titled(slide, node, box, theme, sp)
    else:
        ix, iy, iw, ih = x, y, w, h
    items = node.get("items") or []
    if not items:
        return
    direction = node.get("direction", "row" if iw >= ih else "col")
    gap = 0.12
    n = len(items)
    for idx, it in enumerate(items):
        if direction == "col":
            ch = (ih - gap * (n - 1)) / n
            cx, cy, cw = ix, iy + idx * (ch + gap), iw
        else:
            cw = (iw - gap * (n - 1)) / n
            cx, cy, ch = ix + idx * (cw + gap), iy, ih

        tone = resolve_tone_colors(it.get("tone") or node.get("tone") or "primary", theme)
        r = min(0.12, 0.08 / max(0.3, min(cw, ch)))
        add_card(
            slide, cx, cy, cw, ch,
            bg=theme.panel_bg, border=tone["border"], border_pt=1.0, radius=r,
        )
        # Top accent stripe
        add_card(slide, cx + 0.12, cy + 0.04, max(0.3, cw - 0.24), 0.045, bg=tone["accent"], radius=0.4)

        val = str(it.get("value", ""))
        label = str(it.get("label", ""))
        delta = str(it.get("delta") or it.get("desc") or "")

        val_h = ch * (0.46 if delta else 0.56)
        add_text_box(
            slide, cx + 0.08, cy + 0.09, cw - 0.16, val_h,
            val, theme, size_pt=20.0, color_hex=tone["accent"], bold=True, mono=True,
            align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
            slot_id=f"{sp}:kpi_{idx}_val", min_pt=12.5,
        )
        add_text_box(
            slide, cx + 0.08, cy + 0.08 + val_h, cw - 0.16, ch * 0.26,
            label, theme, size_pt=9.8, color_hex=theme.title_color, bold=True,
            align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
            slot_id=f"{sp}:kpi_{idx}_label", min_pt=8.0,
        )
        if delta:
            add_text_box(
                slide, cx + 0.08, cy + 0.08 + val_h + ch * 0.25, cw - 0.16, max(0.18, ch * 0.20),
                delta, theme, size_pt=8.0, color_hex=theme.muted_text,
                align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.TOP,
                slot_id=f"{sp}:kpi_{idx}_delta", min_pt=7.0,
            )


def _render_flow_steps(slide, node: Dict[str, Any], box: Tuple[float, float, float, float], theme: ThemePreset, sp: str) -> None:
    ix, iy, iw, ih = _open_panel_if_titled(slide, node, box, theme, sp)
    steps = node.get("steps") or node.get("items") or []
    if not steps:
        return
    direction = node.get("direction", "row" if iw >= ih * 1.15 else "col")
    n = len(steps)
    arrow_sz = 0.22 if n <= 5 else 0.16
    gap = 0.05

    if direction == "row":
        total_arrows = (arrow_sz + gap * 2) * (n - 1)
        sw = max(0.5, (iw - total_arrows) / n)
        for idx, st in enumerate(steps):
            sx = ix + idx * (sw + arrow_sz + gap * 2)
            _draw_step_card(slide, st, idx, sx, iy, sw, ih, theme, f"{sp}:step_{idx}")
            if idx < n - 1:
                add_flow_arrow(
                    slide, sx + sw + gap, iy + ih / 2 - 0.10, arrow_sz, 0.20,
                    theme.accent_primary, direction="right",
                )
    else:
        total_arrows = (arrow_sz + gap * 2) * (n - 1)
        sh = max(0.42, (ih - total_arrows) / n)
        for idx, st in enumerate(steps):
            sy = iy + idx * (sh + arrow_sz + gap * 2)
            _draw_step_card(slide, st, idx, ix, sy, iw, sh, theme, f"{sp}:step_{idx}")
            if idx < n - 1:
                add_flow_arrow(
                    slide, ix + iw / 2 - 0.10, sy + sh + gap, 0.20, arrow_sz,
                    theme.accent_primary, direction="down",
                )


def _draw_step_card(slide, st: Dict[str, Any], idx: int, x: float, y: float, w: float, h: float, theme: ThemePreset, sp: str) -> None:
    hl = bool(st.get("highlight"))
    tone = resolve_tone_colors("danger" if hl else st.get("tone"), theme)
    r = min(0.10, 0.07 / max(0.3, min(w, h)))
    add_card(
        slide, x, y, w, h,
        bg=tone["bg"] if (hl or st.get("tone")) else theme.subcard_bg,
        border=tone["accent"] if hl else theme.subcard_border,
        border_pt=1.5 if hl else 0.9,
        dash="dash" if hl else None,
        radius=r,
    )
    num = str(st.get("num") or st.get("badge") or f"{idx + 1:02d}")
    compact = w < 1.35
    bpt = 7.2 if compact else 7.8
    bh_pill = 0.19 if compact else 0.21
    badge_w = min(w * 0.52, _pill_width(num, bpt))
    add_pill_tag(
        slide, x + 0.06, y + 0.07, badge_w, bh_pill, num, theme,
        bg=tone["accent"], text_color="FFFFFF", size_pt=bpt,
        slot_id=f"{sp}:num",
    )
    has_icon = bool(st.get("icon") and (w - badge_w - 0.14) >= 0.18)
    isz = (0.15 if compact else 0.18) if has_icon else 0.0
    if has_icon:
        add_icon_dual_blip(slide, st["icon"], x + w - isz - 0.06, y + 0.08, isz, tone["accent"])

    title = st.get("title", "")
    desc = st.get("desc") or st.get("body") or ""
    if h < 0.72:
        # Compact horizontal row inside flow: reserve right margin when an icon sits on the right edge
        tx = x + badge_w + 0.12
        right_pad = (isz + 0.12) if has_icon else 0.08
        text_w = max(0.4, (x + w - right_pad) - tx)
        add_text_box(
            slide, tx, y + 0.05, text_w, h - 0.10,
            f"{title} — {desc}" if desc else title, theme,
            size_pt=9.5, color_hex=theme.title_color, bold=not desc,
            valign=MSO_ANCHOR.MIDDLE, slot_id=f"{sp}:title", min_pt=8.0,
        )
    else:
        ty = y + bh_pill + 0.11
        th = min(0.32, (h - bh_pill - 0.16) * (0.44 if desc else 0.9))
        add_text_box(
            slide, x + 0.06, ty, w - 0.12, th,
            title, theme, size_pt=9.6 if compact else 10.2, color_hex=tone["accent"] if hl else theme.title_color, bold=True,
            valign=MSO_ANCHOR.TOP, slot_id=f"{sp}:title", min_pt=7.8,
        )
        if desc:
            add_text_box(
                slide, x + 0.06, ty + th + 0.02, w - 0.12, max(0.18, y + h - ty - th - 0.06),
                desc, theme, size_pt=8.0 if compact else 8.4, color_hex=theme.body_text,
                valign=MSO_ANCHOR.TOP, line_spacing=1.18,
                slot_id=f"{sp}:desc", min_pt=7.0,
            )


def _render_table(slide, node: Dict[str, Any], box: Tuple[float, float, float, float], theme: ThemePreset, sp: str) -> None:
    ix, iy, iw, ih = _open_panel_if_titled(slide, node, box, theme, sp)
    headers = node.get("headers") or []
    rows = node.get("rows") or []
    if not headers:
        return

    cap_h = 0.26 if node.get("caption") else 0.0
    th = max(0.6, ih - cap_h)
    nrows = len(rows) + 1
    ncols = len(headers)

    tbl_shape = slide.shapes.add_table(nrows, ncols, Inches(ix), Inches(iy), Inches(iw), Inches(th))
    set_slot_id(tbl_shape, f"{sp}:table")
    tbl = tbl_shape.table

    raw_widths = node.get("col_widths")
    if isinstance(raw_widths, list) and len(raw_widths) == ncols and sum(raw_widths) > 0:
        s = float(sum(raw_widths))
        for ci, cw in enumerate(raw_widths):
            tbl.columns[ci].width = Inches(iw * (float(cw) / s))
    else:
        for ci in range(ncols):
            tbl.columns[ci].width = Inches(iw / ncols)

    hl_cols = set(node.get("highlight_cols") or [])
    alt_bg = "132238" if theme.mode == "dark" else "F4F7FC"
    hl_bg = "182D4D" if theme.mode == "dark" else "EAF2FF"

    for ci, htext in enumerate(headers):
        cell = tbl.cell(0, ci)
        cell.fill.solid()
        cell.fill.fore_color.rgb = rgb(theme.header_bg)
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        tf = cell.text_frame
        tf.word_wrap = True
        tf.margin_left = Inches(0.05)
        tf.margin_right = Inches(0.05)
        tf.margin_top = Inches(0.03)
        tf.margin_bottom = Inches(0.03)
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = str(htext)
        r.font.size = Pt(10.0)
        r.font.bold = True
        r.font.color.rgb = rgb(theme.header_text)
        r.font.name = theme.font_cn_bold

    for ri, row in enumerate(rows):
        for ci in range(ncols):
            val = str(row[ci]) if ci < len(row) else ""
            cell = tbl.cell(ri + 1, ci)
            cell.fill.solid()
            if ci in hl_cols:
                cell.fill.fore_color.rgb = rgb(hl_bg)
            else:
                cell.fill.fore_color.rgb = rgb(alt_bg if ri % 2 == 1 else theme.panel_bg)
            is_first = ci == 0
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = cell.text_frame
            tf.word_wrap = True
            tf.margin_left = Inches(0.05)
            tf.margin_right = Inches(0.05)
            tf.margin_top = Inches(0.02)
            tf.margin_bottom = Inches(0.02)
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if is_first else PP_ALIGN.CENTER
            r = p.add_run()
            r.text = val
            r.font.size = Pt(8.8)
            r.font.bold = is_first or (ci in hl_cols)
            r.font.color.rgb = rgb(theme.accent_primary if ci in hl_cols else (theme.title_color if is_first else theme.body_text))
            r.font.name = theme.font_cn_bold if (is_first or ci in hl_cols) else theme.font_cn

    if node.get("caption"):
        add_text_box(
            slide, ix, iy + th + 0.04, iw, 0.22,
            str(node["caption"]), theme, size_pt=8.8, color_hex=theme.muted_text,
            slot_id=f"{sp}:caption", min_pt=7.5,
        )


def _render_chart(slide, node: Dict[str, Any], box: Tuple[float, float, float, float], theme: ThemePreset, sp: str) -> None:
    ix, iy, iw, ih = _open_panel_if_titled(slide, node, box, theme, sp)
    chart_spec = node.get("chart") or node
    caption = node.get("caption")
    cap_h = 0.28 if caption else 0.0
    ch = max(0.8, ih - cap_h)

    png = render_scientific_chart(
        chart_spec, width_in=max(1.8, iw), height_in=max(1.2, ch),
        accent=theme.accent_primary, dark_mode=(theme.mode == "dark"),
    )
    slide.shapes.add_picture(io.BytesIO(png), Inches(ix), Inches(iy), Inches(iw), Inches(ch))
    if caption:
        add_text_box(
            slide, ix, iy + ch + 0.03, iw, 0.24,
            str(caption), theme, size_pt=9.0, color_hex=theme.muted_text,
            align=PP_ALIGN.CENTER, slot_id=f"{sp}:caption", min_pt=7.5,
        )


def _render_layers(slide, node: Dict[str, Any], box: Tuple[float, float, float, float], theme: ThemePreset, sp: str) -> None:
    ix, iy, iw, ih = _open_panel_if_titled(slide, node, box, theme, sp)
    layers = node.get("layers") or node.get("items") or []
    if not layers:
        return
    gap = 0.10
    lh = max(0.45, (ih - gap * (len(layers) - 1)) / len(layers))
    for idx, ly in enumerate(layers):
        cy = iy + idx * (lh + gap)
        tone = resolve_tone_colors(ly.get("tone"), theme)
        r = min(0.10, 0.06 / max(0.3, lh))
        add_card(
            slide, ix, cy, iw, lh,
            bg=tone["bg"] if ly.get("tone") else theme.subcard_bg,
            border=tone["border"], border_pt=1.0, radius=r,
        )
        # Left badge column
        bw = min(1.55, iw * 0.26)
        add_card(
            slide, ix, cy, bw, lh,
            bg=tone["accent"], border=None, radius=r,
        )
        add_text_box(
            slide, ix + 0.06, cy + 0.04, bw - 0.12, lh - 0.08,
            str(ly.get("badge") or ly.get("title") or f"L{idx+1}"), theme,
            size_pt=9.4, color_hex="FFFFFF", bold=True,
            align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
            slot_id=f"{sp}:layer_{idx}_badge", min_pt=7.8,
        )
        # Right content: chips or desc
        rx = ix + bw + 0.12
        rw = max(0.4, iw - bw - 0.20)
        chips = ly.get("chips") or ly.get("items") or []
        if chips:
            nc = len(chips)
            cgap = 0.08
            cw = (rw - cgap * (nc - 1)) / nc
            for cidx, ch_item in enumerate(chips):
                label = ch_item if isinstance(ch_item, str) else ch_item.get("title", "")
                add_card(
                    slide, rx + cidx * (cw + cgap), cy + 0.08, cw, max(0.24, lh - 0.16),
                    bg=theme.panel_bg, border=theme.subcard_border, border_pt=0.8, radius=0.08,
                )
                add_text_box(
                    slide, rx + cidx * (cw + cgap) + 0.05, cy + 0.10, cw - 0.10, max(0.20, lh - 0.20),
                    str(label), theme, size_pt=8.6, color_hex=theme.body_text, bold=True,
                    align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
                    slot_id=f"{sp}:layer_{idx}_chip_{cidx}", min_pt=7.2,
                )
        else:
            body_text = ly.get("desc") or ly.get("title") or ""
            add_text_box(
                slide, rx, cy + 0.06, rw, lh - 0.12,
                str(body_text), theme, size_pt=9.2, color_hex=theme.body_text,
                valign=MSO_ANCHOR.MIDDLE, slot_id=f"{sp}:layer_{idx}_desc", min_pt=7.6,
            )


def _render_image_slot(
    slide,
    node: Dict[str, Any],
    box: Tuple[float, float, float, float],
    theme: ThemePreset,
    sp: str,
    base_dir: Optional[Path],
    brand: Optional[BrandContext],
) -> None:
    ix, iy, iw, ih = _open_panel_if_titled(slide, node, box, theme, sp)
    src = _resolve_asset(node.get("image_path") or node.get("photo"), base_dir, brand)
    caption = node.get("caption")
    frame = node.get("frame", "rounded")

    if frame == "laptop":
        # Draw clean minimalist laptop bezel around screenshot
        bezel_h = ih * 0.88
        add_card(slide, ix + 0.06, iy, iw - 0.12, bezel_h, bg="0F172A", border="334155", border_pt=1.2, radius=0.05)
        add_rounded_photo(
            slide, src, ix + 0.14, iy + 0.08, iw - 0.28, max(0.4, bezel_h - 0.16),
            theme, caption=caption, corner_px=12, slot_id=f"{sp}:image",
        )
        add_card(slide, ix, iy + bezel_h + 0.02, iw, max(0.08, ih - bezel_h - 0.02), bg="CBD5E1" if theme.mode != "dark" else "334155", radius=0.3)
    elif node.get("fit") == "contain" and src and src.exists():
        from PIL import Image
        im = Image.open(src)
        im_w, im_h = im.size
        cap_h = 0.24 if caption else 0.0
        avail_h = max(0.3, ih - cap_h)
        scale = min(iw / max(1, im_w), avail_h / max(1, im_h))
        dw, dh = im_w * scale, im_h * scale
        dx, dy = ix + (iw - dw) / 2, iy + (avail_h - dh) / 2
        slide.shapes.add_picture(str(src), Inches(dx), Inches(dy), Inches(dw), Inches(dh))
        if caption:
            add_text_box(
                slide, ix, iy + avail_h + 0.02, iw, 0.22,
                str(caption), theme, size_pt=8.4, color_hex=theme.muted_text,
                align=PP_ALIGN.CENTER, slot_id=f"{sp}:caption", min_pt=7.2,
            )
    else:
        add_rounded_photo(slide, src, ix, iy, iw, ih, theme, caption=caption, slot_id=f"{sp}:image")


def _render_callout(slide, node: Dict[str, Any], box: Tuple[float, float, float, float], theme: ThemePreset, sp: str) -> None:
    x, y, w, h = box
    tone = resolve_tone_colors(node.get("tone") or "primary", theme)
    r = min(0.14, 0.08 / max(0.3, min(w, h)))
    bg_col = tone["bg"] if node.get("tone") else theme.ribbon_bg
    add_card(slide, x, y, w, h, bg=bg_col, border=tone["accent"], border_pt=1.3, radius=r)
    add_card(slide, x + 0.02, y + 0.08, 0.06, max(0.16, h - 0.16), bg=tone["accent"], radius=0.3)

    tx = x + 0.18
    if node.get("icon"):
        isz = min(0.28, h * 0.55)
        add_icon_dual_blip(slide, node["icon"], tx, y + (h - isz) / 2, isz, tone["accent"])
        tx += isz + 0.10

    title = node.get("title", "")
    text = node.get("text") or node.get("body") or node.get("desc") or ""
    full = f"{title}：{text}" if (title and text and h < 0.75) else text
    if title and text and h >= 0.75:
        add_text_box(
            slide, tx, y + 0.08, x + w - tx - 0.14, min(0.32, h * 0.36),
            title, theme, size_pt=12.0, color_hex=tone["accent"], bold=True,
            valign=MSO_ANCHOR.MIDDLE, slot_id=f"{sp}:title", min_pt=9.5,
        )
        add_text_box(
            slide, tx, y + 0.10 + min(0.32, h * 0.36), x + w - tx - 0.14, max(0.22, h - min(0.32, h * 0.36) - 0.16),
            text, theme, size_pt=10.8, color_hex=theme.title_color,
            valign=MSO_ANCHOR.TOP, slot_id=f"{sp}:text", min_pt=8.8,
        )
    else:
        add_text_box(
            slide, tx, y + 0.06, x + w - tx - 0.14, h - 0.12,
            full or title, theme, size_pt=11.5, color_hex=theme.title_color, bold=True,
            valign=MSO_ANCHOR.MIDDLE, slot_id=f"{sp}:text", min_pt=9.0,
        )


def _render_diagram(slide, node: Dict[str, Any], box: Tuple[float, float, float, float], theme: ThemePreset, sp: str) -> None:
    """Native editable structured diagrams: hub_spoke, matrix_2x2, funnel, cycle, timeline."""
    ix, iy, iw, ih = _open_panel_if_titled(slide, node, box, theme, sp)
    kind = str(node.get("kind") or "hub_spoke").lower()
    items = node.get("nodes") or node.get("items") or []

    if kind == "matrix_2x2":
        gap = 0.12
        cw = (iw - gap) / 2
        ch = (ih - gap) / 2
        for idx, it in enumerate(items[:4]):
            r, c = divmod(idx, 2)
            _draw_subcard(slide, it, ix + c * (cw + gap), iy + r * (ch + gap), cw, ch, theme, f"{sp}:q_{idx}")
        return

    if kind == "funnel":
        n = max(1, len(items))
        gap = 0.08
        sh = (ih - gap * (n - 1)) / n
        for idx, it in enumerate(items):
            ratio = 1.0 - (idx / max(1, n)) * 0.42
            fw = iw * ratio
            fx = ix + (iw - fw) / 2
            fy = iy + idx * (sh + gap)
            tone = resolve_tone_colors(it.get("tone"), theme)
            add_card(slide, fx, fy, fw, sh, bg=tone["accent"] if idx == 0 else theme.subcard_bg,
                     border=tone["accent"], border_pt=1.2, radius=0.14)
            txt_col = "FFFFFF" if idx == 0 else theme.title_color
            title = it.get("title", "") if isinstance(it, dict) else str(it)
            val = it.get("value", "") if isinstance(it, dict) else ""
            label = f"{title}   {val}".strip()
            add_text_box(
                slide, fx + 0.10, fy + 0.04, fw - 0.20, sh - 0.08,
                label, theme, size_pt=11.0, color_hex=txt_col, bold=True,
                align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
                slot_id=f"{sp}:funnel_{idx}", min_pt=8.5,
            )
        return

    if kind == "timeline":
        n = max(1, len(items))
        line_y = iy + ih * 0.28
        add_card(slide, ix + 0.20, line_y, max(0.4, iw - 0.40), 0.04, bg=theme.accent_primary, radius=0.4)
        cw = iw / n
        for idx, it in enumerate(items):
            cx = ix + idx * cw + cw / 2
            add_card(slide, cx - 0.13, line_y - 0.11, 0.26, 0.26, bg=theme.accent_primary, border="FFFFFF", border_pt=1.5, shape_type=MSO_SHAPE.OVAL)
            stage = it.get("stage") or it.get("time") or f"T{idx+1}"
            add_text_box(
                slide, ix + idx * cw + 0.04, iy, cw - 0.08, line_y - iy - 0.12,
                str(stage), theme, size_pt=10.0, color_hex=theme.accent_primary, bold=True,
                align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.BOTTOM, slot_id=f"{sp}:t_{idx}_stage", min_pt=8.0,
            )
            _draw_subcard(slide, it, ix + idx * cw + 0.06, line_y + 0.22, cw - 0.12, max(0.4, iy + ih - line_y - 0.24), theme, f"{sp}:t_{idx}")
        return

    # Default: hub_spoke / cycle
    cx = ix + iw / 2
    cy = iy + ih / 2
    hub_r = min(iw, ih) * 0.19
    hub_title = str(node.get("center") or node.get("hub") or "核心引擎")
    n = max(1, len(items))
    orbit_rx = max(hub_r + 0.55, iw * 0.34)
    orbit_ry = max(hub_r + 0.35, ih * 0.33)
    node_w = min(iw * 0.30, max(1.15, iw / max(2.6, n * 0.85)))
    node_h = min(ih * 0.28, 0.72)

    # Spokes first (behind cards)
    for idx in range(n):
        ang = -math.pi / 2 + (2 * math.pi * idx / n)
        nx = cx + orbit_rx * math.cos(ang)
        ny = cy + orbit_ry * math.sin(ang)
        # Connector midpoint dot
        mx, my = (cx + nx) / 2, (cy + ny) / 2
        add_card(slide, mx - 0.04, my - 0.04, 0.08, 0.08, bg=theme.accent_primary, shape_type=MSO_SHAPE.OVAL)

    # Center hub
    add_card(
        slide, cx - hub_r, cy - hub_r, hub_r * 2, hub_r * 2,
        bg=theme.header_bg, bg_end=theme.header_bg_end, grad_angle=135.0,
        border="FFFFFF", border_pt=2.0, shape_type=MSO_SHAPE.OVAL,
    )
    add_text_box(
        slide, cx - hub_r + 0.08, cy - hub_r + 0.08, hub_r * 2 - 0.16, hub_r * 2 - 0.16,
        hub_title, theme, size_pt=11.0, color_hex="FFFFFF", bold=True,
        align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, slot_id=f"{sp}:hub", min_pt=8.5,
    )

    # Satellite nodes
    for idx, it in enumerate(items):
        ang = -math.pi / 2 + (2 * math.pi * idx / n)
        nx = cx + orbit_rx * math.cos(ang)
        ny = cy + orbit_ry * math.sin(ang)
        bx = max(ix, min(ix + iw - node_w, nx - node_w / 2))
        by = max(iy, min(iy + ih - node_h, ny - node_h / 2))
        _draw_subcard(slide, it, bx, by, node_w, node_h, theme, f"{sp}:node_{idx}")


def _clean_hex(col: Optional[str], fallback: str) -> Optional[str]:
    if not col or col.lower() in ("none", "transparent"):
        return None
    m = re.match(r"^#?([0-9a-fA-F]{6})$", col.strip())
    if m:
        return m.group(1).upper()
    return fallback


def _render_svg_diagram(slide, node: Dict[str, Any], box: Tuple[float, float, float, float], theme: ThemePreset, sp: str) -> None:
    """Parse AI-authored inline SVG (<rect>, <circle>, <ellipse>, <text>) into native editable PPTX shapes."""
    ix, iy, iw, ih = _open_panel_if_titled(slide, node, box, theme, sp)
    svg_raw = resolve_svg_tokens(node.get("svg", ""), theme)
    if not svg_raw.strip():
        return
    try:
        root = ET.fromstring(svg_raw)
    except Exception:
        add_text_box(slide, ix, iy, iw, ih, node.get("fallback_text", "[自定义矢量图]"), theme, size_pt=10.5, color_hex=theme.muted_text, align=PP_ALIGN.CENTER)
        return

    vb = root.attrib.get("viewBox", "0 0 800 400").replace(",", " ").split()
    vx, vy, vw, vh = (float(vb[0]), float(vb[1]), float(vb[2]), float(vb[3])) if len(vb) == 4 else (0.0, 0.0, 800.0, 400.0)
    scale = min(iw / max(1.0, vw), ih / max(1.0, vh))
    ox = ix + (iw - vw * scale) / 2
    oy = iy + (ih - vh * scale) / 2

    def sx(val: float) -> float:
        return ox + (val - vx) * scale

    def sy(val: float) -> float:
        return oy + (val - vy) * scale

    tidx = 0
    for elem in root.iter():
        tag = elem.tag.split("}")[-1].lower()
        fill = _clean_hex(elem.attrib.get("fill"), theme.subcard_bg)
        stroke = _clean_hex(elem.attrib.get("stroke"), theme.panel_border) if elem.attrib.get("stroke") else None
        sw = float(elem.attrib.get("stroke-width", "1.2") or 1.2)
        if tag == "rect":
            rx = float(elem.attrib.get("x", 0))
            ry = float(elem.attrib.get("y", 0))
            rw = float(elem.attrib.get("width", 0))
            rh = float(elem.attrib.get("height", 0))
            if rw > 0 and rh > 0:
                rad = float(elem.attrib.get("rx", 0))
                ratio = min(0.35, rad / max(1.0, min(rw, rh))) if rad else 0.0
                add_card(
                    slide, sx(rx), sy(ry), rw * scale, rh * scale,
                    bg=fill or theme.subcard_bg, border=stroke, border_pt=sw * 0.75,
                    radius=ratio, shape_type=MSO_SHAPE.ROUNDED_RECTANGLE if ratio > 0 else MSO_SHAPE.RECTANGLE,
                )
        elif tag == "circle":
            cx = float(elem.attrib.get("cx", 0))
            cy = float(elem.attrib.get("cy", 0))
            cr = float(elem.attrib.get("r", 0))
            if cr > 0:
                add_card(
                    slide, sx(cx - cr), sy(cy - cr), cr * 2 * scale, cr * 2 * scale,
                    bg=fill or theme.accent_primary, border=stroke, border_pt=sw * 0.75,
                    shape_type=MSO_SHAPE.OVAL,
                )
        elif tag == "ellipse":
            cx = float(elem.attrib.get("cx", 0))
            cy = float(elem.attrib.get("cy", 0))
            erx = float(elem.attrib.get("rx", 0))
            ery = float(elem.attrib.get("ry", 0))
            if erx > 0 and ery > 0:
                add_card(
                    slide, sx(cx - erx), sy(cy - ery), erx * 2 * scale, ery * 2 * scale,
                    bg=fill or theme.subcard_bg, border=stroke, border_pt=sw * 0.75,
                    shape_type=MSO_SHAPE.OVAL,
                )
        elif tag == "line":
            x1, y1 = float(elem.attrib.get("x1", 0)), float(elem.attrib.get("y1", 0))
            x2, y2 = float(elem.attrib.get("x2", 0)), float(elem.attrib.get("y2", 0))
            dx, dy = abs(x2 - x1) * scale, abs(y2 - y1) * scale
            lx, ly = sx(min(x1, x2)), sy(min(y1, y2))
            if dx >= dy:
                add_card(slide, lx, sy((y1 + y2) / 2) - 0.012, max(0.05, dx), 0.024, bg=stroke or theme.accent_primary, radius=0.0, shape_type=MSO_SHAPE.RECTANGLE)
            else:
                add_card(slide, sx((x1 + x2) / 2) - 0.012, ly, 0.024, max(0.05, dy), bg=stroke or theme.accent_primary, radius=0.0, shape_type=MSO_SHAPE.RECTANGLE)
        elif tag == "text":
            txt = "".join(elem.itertext()).strip()
            if not txt:
                continue
            tx = float(elem.attrib.get("x", 0))
            ty = float(elem.attrib.get("y", 0))
            fs = float(re.sub(r"[^0-9.]", "", elem.attrib.get("font-size", "16")) or 16)
            pt = max(6.8, min(14.5, fs * scale * 40.0))
            anchor = elem.attrib.get("text-anchor", "start")
            bw = max(0.45, min(iw * 0.44, _cjk_units(txt) * (pt / 72.0) * 1.18 + 0.16))
            bh = max(0.16, (pt / 72.0) * 1.42)
            px = sx(tx) - (bw / 2 if anchor == "middle" else (bw if anchor == "end" else 0.0))
            py = sy(ty) - bh * 0.60
            align = PP_ALIGN.CENTER if anchor == "middle" else (PP_ALIGN.RIGHT if anchor == "end" else PP_ALIGN.LEFT)
            add_text_box(
                slide, px, py, bw, bh, txt, theme,
                size_pt=pt, color_hex=fill or theme.title_color,
                bold=("bold" in elem.attrib.get("font-weight", "").lower() or elem.attrib.get("font-weight", "") in ("600", "700", "800")),
                align=align, valign=MSO_ANCHOR.MIDDLE, margin_lr_in=0.02, margin_tb_in=0.0,
                slot_id=f"{sp}:svg_t_{tidx}", min_pt=6.5,
            )
            tidx += 1


def render_l00_compose(
    slide,
    spec: Dict[str, Any],
    box: Tuple[float, float, float, float],
    theme: ThemePreset,
    base_dir: Optional[Path] = None,
    brand: Optional[BrandContext] = None,
) -> None:
    """Render any arbitrary nested Bento Grid + Atomic Component slide natively in PPTX."""
    sid = spec["id"]
    data = spec.get("data", {})
    root = normalize_compose_root(data)
    default_gap = float(data.get("gap", 0.16))
    leaves = solve_bento_tree(root, box, default_gap=default_gap)

    for leaf in leaves:
        ntype = str(leaf.node.get("type", "card"))
        sp = f"{sid}:{leaf.path}"
        if ntype == "card":
            _render_card(slide, leaf.node, leaf.box, theme, sp)
        elif ntype == "card_list":
            _render_card_list(slide, leaf.node, leaf.box, theme, sp)
        elif ntype == "kpi_strip":
            _render_kpi_strip(slide, leaf.node, leaf.box, theme, sp)
        elif ntype == "flow_steps":
            _render_flow_steps(slide, leaf.node, leaf.box, theme, sp)
        elif ntype == "table":
            _render_table(slide, leaf.node, leaf.box, theme, sp)
        elif ntype == "chart":
            _render_chart(slide, leaf.node, leaf.box, theme, sp)
        elif ntype == "layers":
            _render_layers(slide, leaf.node, leaf.box, theme, sp)
        elif ntype == "image_slot":
            _render_image_slot(slide, leaf.node, leaf.box, theme, sp, base_dir, brand)
        elif ntype == "callout":
            _render_callout(slide, leaf.node, leaf.box, theme, sp)
        elif ntype == "diagram":
            _render_diagram(slide, leaf.node, leaf.box, theme, sp)
        elif ntype == "svg_diagram":
            _render_svg_diagram(slide, leaf.node, leaf.box, theme, sp)
        else:
            _render_card(slide, leaf.node, leaf.box, theme, sp)
