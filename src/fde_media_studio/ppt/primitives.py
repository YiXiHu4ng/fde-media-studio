"""Low-level native OOXML drawing primitives tuned for WPS Presentation + PowerPoint visual parity."""

import hashlib
import io
from pathlib import Path
from typing import List, Optional, Tuple, Union

from lxml import etree
from PIL import Image, ImageDraw, ImageOps
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.opc.package import Part
from pptx.opc.packuri import PackURI
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

from fde_media_studio.core.icons import render_icon_pair

from fde_media_studio.core.linter import cjk_len
from fde_media_studio.core.themes import ThemePreset, hex_to_rgb

NS_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_ASVG = "http://schemas.microsoft.com/office/drawing/2016/SVG/main"
SVG_EXT_URI = "{96DAC541-7B7A-43D3-8B79-37D633B846F1}"


def rgb(hex_str: str) -> RGBColor:
    r, g, b = hex_to_rgb(hex_str)
    return RGBColor(r, g, b)


def set_slot_id(shape, slot_id: Optional[str]) -> None:
    """Attach invisible semantic slot identifier to <p:cNvPr descr="..."> for bidirectional patching."""
    if not slot_id:
        return
    el = shape._element
    cNvPr = el.find(".//" + qn("p:cNvPr"))
    if cNvPr is not None:
        cNvPr.set("descr", f"fde:{slot_id}")


def set_no_line(shape) -> None:
    shape.line.fill.background()


def set_solid_line(shape, hex_color: str, width_pt: float = 1.0, dash: Optional[str] = None) -> None:
    shape.line.color.rgb = rgb(hex_color)
    shape.line.width = Pt(width_pt)
    if dash:
        ln = shape._element.spPr.find(qn("a:ln"))
        if ln is not None:
            for old in ln.findall(qn("a:prstDash")):
                ln.remove(old)
            d = etree.SubElement(ln, qn("a:prstDash"))
            d.set("val", dash)


def set_linear_gradient(shape, hex_start: str, hex_end: str, angle_deg: float = 0.0) -> None:
    """Write clean two-stop <a:gradFill> directly onto shape spPr."""
    spPr = shape._element.spPr
    for tag in ("a:solidFill", "a:noFill", "a:gradFill", "a:pattFill"):
        old = spPr.find(qn(tag))
        if old is not None:
            spPr.remove(old)

    grad = etree.Element(qn("a:gradFill"))
    gsLst = etree.SubElement(grad, qn("a:gsLst"))

    gs1 = etree.SubElement(gsLst, qn("a:gs"), pos="0")
    etree.SubElement(gs1, qn("a:srgbClr"), val=hex_start.lstrip("#").upper())

    gs2 = etree.SubElement(gsLst, qn("a:gs"), pos="100000")
    etree.SubElement(gs2, qn("a:srgbClr"), val=hex_end.lstrip("#").upper())

    lin = etree.SubElement(grad, qn("a:lin"), ang=str(int(angle_deg * 60000)), scaled="1")
    _ = lin

    # Insert before a:ln if present
    ln = spPr.find(qn("a:ln"))
    if ln is not None:
        spPr.insert(list(spPr).index(ln), grad)
    else:
        spPr.append(grad)


def set_fill_alpha(shape, alpha_pct: int) -> None:
    """Apply alpha transparency (0..100) to a solidFill shape."""
    spPr = shape._element.spPr
    clr = spPr.find(".//" + qn("a:solidFill") + "/" + qn("a:srgbClr"))
    if clr is not None:
        for old in clr.findall(qn("a:alpha")):
            clr.remove(old)
        etree.SubElement(clr, qn("a:alpha"), val=str(int(alpha_pct * 1000)))


def set_corner_radius(shape, ratio: float) -> None:
    """Safely set rounded rectangle adjustment ratio (0.0..0.5)."""
    try:
        if len(shape.adjustments) > 0:
            shape.adjustments[0] = max(0.0, min(0.5, ratio))
    except Exception:
        pass


def _apply_run_font(run, theme: ThemePreset, size_pt: float, color_hex: str, bold: bool = False, mono: bool = False) -> None:
    run.font.size = Pt(size_pt)
    run.font.bold = bold
    run.font.color.rgb = rgb(color_hex)
    cn_font = theme.font_cn_bold if bold else theme.font_cn
    latin_font = theme.font_mono if mono else theme.font_en
    run.font.name = cn_font

    rPr = run._r.get_or_add_rPr()
    for tag in ("a:latin", "a:ea", "a:cs"):
        for old in rPr.findall(qn(tag)):
            rPr.remove(old)
    etree.SubElement(rPr, qn("a:latin"), typeface=latin_font)
    etree.SubElement(rPr, qn("a:ea"), typeface=cn_font)
    etree.SubElement(rPr, qn("a:cs"), typeface=latin_font)


def fit_font_size(text: str, box_w_in: float, box_h_in: float, target_pt: float, min_pt: float = 9.0, line_spacing: float = 1.2) -> float:
    """Deterministic text overflow protection: gently scale font size if text exceeds box capacity."""
    if not text:
        return target_pt
    pt = target_pt
    while pt > min_pt:
        # 1 CJK char width ≈ pt / 72 inches * 1.05
        chars_per_line = max(1.0, (box_w_in * 72.0) / (pt * 1.08))
        lines = 0
        for para in text.split("\n"):
            w = max(1.0, cjk_len(para))
            lines += max(1, int((w - 0.01) // chars_per_line) + 1)
        needed_h = (lines * pt * line_spacing) / 72.0
        if needed_h <= box_h_in * 1.04:
            return pt
        pt = round(pt - 0.5, 1)
    return min_pt


_SUB_DIGITS = {"₀": "0", "₁": "1", "₂": "2", "₃": "3", "₄": "4", "₅": "5", "₆": "6", "₇": "7", "₈": "8", "₉": "9"}


def _add_formatted_runs(p, line: str, theme: ThemePreset, size_pt: float, color_hex: str, bold: bool = False, mono: bool = False) -> None:
    """Split text into normal runs and native OOXML subscript runs (baseline=-25000) for chemical formulas like Na₂O."""
    buf: List[str] = []
    for ch in line:
        if ch in _SUB_DIGITS:
            if buf:
                r = p.add_run()
                r.text = "".join(buf)
                _apply_run_font(r, theme, size_pt, color_hex, bold=bold, mono=mono)
                buf = []
            r_sub = p.add_run()
            r_sub.text = _SUB_DIGITS[ch]
            _apply_run_font(r_sub, theme, size_pt, color_hex, bold=bold, mono=mono)
            r_sub._r.get_or_add_rPr().set("baseline", "-25000")
        else:
            buf.append(ch)
    if buf or not line:
        r = p.add_run()
        r.text = "".join(buf)
        _apply_run_font(r, theme, size_pt, color_hex, bold=bold, mono=mono)


def set_text_frame(
    shape,
    text: str,
    theme: ThemePreset,
    size_pt: float = 11.0,
    color_hex: Optional[str] = None,
    bold: bool = False,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    valign: MSO_ANCHOR = MSO_ANCHOR.MIDDLE,
    margin_lr_in: float = 0.06,
    margin_tb_in: float = 0.03,
    line_spacing: float = 1.18,
    auto_fit: bool = True,
    min_pt: float = 9.0,
    mono: bool = False,
) -> None:
    tf = shape.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(margin_lr_in)
    tf.margin_right = Inches(margin_lr_in)
    tf.margin_top = Inches(margin_tb_in)
    tf.margin_bottom = Inches(margin_tb_in)

    usable_w = max(0.2, shape.width.inches - 2 * margin_lr_in)
    usable_h = max(0.15, shape.height.inches - 2 * margin_tb_in)
    actual_pt = fit_font_size(text, usable_w, usable_h, size_pt, min_pt=min_pt, line_spacing=line_spacing) if auto_fit else size_pt
    col = color_hex or theme.body_text

    paras = text.split("\n")
    for idx, line in enumerate(paras):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        if idx > 0:
            p.space_before = Pt(2)
        _add_formatted_runs(p, line, theme, actual_pt, col, bold=bold, mono=mono)


def add_text_box(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str,
    theme: ThemePreset,
    size_pt: float = 11.0,
    color_hex: Optional[str] = None,
    bold: bool = False,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    valign: MSO_ANCHOR = MSO_ANCHOR.MIDDLE,
    margin_lr_in: float = 0.04,
    margin_tb_in: float = 0.02,
    line_spacing: float = 1.18,
    slot_id: Optional[str] = None,
    auto_fit: bool = True,
    min_pt: float = 9.0,
    mono: bool = False,
):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    set_text_frame(
        tb, text, theme, size_pt=size_pt, color_hex=color_hex, bold=bold,
        align=align, valign=valign, margin_lr_in=margin_lr_in, margin_tb_in=margin_tb_in,
        line_spacing=line_spacing, auto_fit=auto_fit, min_pt=min_pt, mono=mono,
    )
    set_slot_id(tb, slot_id)
    return tb


def add_card(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    bg: str,
    bg_end: Optional[str] = None,
    grad_angle: float = 90.0,
    border: Optional[str] = None,
    border_pt: float = 1.0,
    dash: Optional[str] = None,
    radius: float = 0.06,
    shape_type: MSO_SHAPE = MSO_SHAPE.ROUNDED_RECTANGLE,
    slot_id: Optional[str] = None,
):
    sh = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    if shape_type in (MSO_SHAPE.ROUNDED_RECTANGLE, MSO_SHAPE.ROUND_2_SAME_RECTANGLE):
        set_corner_radius(sh, radius)
    if bg_end and bg_end != bg:
        set_linear_gradient(sh, bg, bg_end, angle_deg=grad_angle)
    else:
        sh.fill.solid()
        sh.fill.fore_color.rgb = rgb(bg)
    if border:
        set_solid_line(sh, border, width_pt=border_pt, dash=dash)
    else:
        set_no_line(sh)
    set_slot_id(sh, slot_id)
    return sh


def add_icon_dual_blip(
    slide,
    icon_name: str,
    x: float,
    y: float,
    size_in: float,
    color_hex: str,
    stroke_width: float = 2.0,
):
    """Embed crisp PNG fallback + WPS/PowerPoint native <asvg:svgBlip> vector SVG."""
    png_bytes, svg_bytes = render_icon_pair(icon_name, color=color_hex, stroke_width=stroke_width, size_px=256)
    pic = slide.shapes.add_picture(io.BytesIO(png_bytes), Inches(x), Inches(y), Inches(size_in), Inches(size_in))

    # Attach SVG part cleanly into OPC package for native vector rendering in PowerPoint & WPS
    try:
        digest = hashlib.md5(svg_bytes).hexdigest()[:10]
        partname = PackURI(f"/ppt/media/fde_icon_{icon_name}_{digest}.svg")
        pkg = slide.part.package
        svg_part = None
        for p in pkg.iter_parts():
            if str(p.partname) == str(partname):
                svg_part = p
                break
        if svg_part is None:
            svg_part = Part(partname, "image/svg+xml", pkg, svg_bytes)
        rId = slide.part.relate_to(svg_part, RT.IMAGE)

        blip = pic._element.find(".//" + qn("a:blip"))
        if blip is not None:
            extLst = blip.find(qn("a:extLst"))
            if extLst is None:
                extLst = etree.SubElement(blip, qn("a:extLst"))
            ext = etree.SubElement(extLst, qn("a:ext"), uri=SVG_EXT_URI)
            svgBlip = etree.SubElement(ext, f"{{{NS_ASVG}}}svgBlip")
            svgBlip.set(f"{{{NS_R}}}embed", rId)
    except Exception:
        # Fallback silently to high-DPI PNG already embedded
        pass
    return pic


def add_header_capped_panel(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    theme: ThemePreset,
    icon_name: Optional[str] = None,
    header_h: float = 0.42,
    slot_prefix: Optional[str] = None,
) -> Tuple[float, float, float, float]:
    """Draw a theme-aware container panel and return its inner content box (ix, iy, iw, ih)."""
    # Compute consistent corner radius in inches (~0.10") relative to shorter edge
    outer_r = min(0.12, 0.10 / max(0.5, min(w, h)))
    add_card(
        slide, x, y, w, h,
        bg=theme.panel_bg, border=theme.panel_border, border_pt=theme.panel_border_pt,
        radius=outer_r,
    )

    if theme.header_style in ("cap_solid", "dark_optical"):
        # Weiqiao / FDE native signature: ROUND_2_SAME_RECTANGLE top blue cap
        cap_r = min(0.32, 0.10 / max(0.25, header_h))
        add_card(
            slide, x, y, w, header_h,
            bg=theme.header_bg, bg_end=theme.header_bg_end, grad_angle=0.0,
            border=None, radius=cap_r, shape_type=MSO_SHAPE.ROUND_2_SAME_RECTANGLE,
        )
        tx = x + 0.14
        if icon_name:
            isz = min(0.24, header_h * 0.58)
            add_icon_dual_blip(slide, icon_name, tx, y + (header_h - isz) / 2, isz, theme.header_text, stroke_width=2.1)
            tx += isz + 0.10
        add_text_box(
            slide, tx, y + 0.03, w - (tx - x) - 0.12, header_h - 0.06,
            title, theme, size_pt=13.0, color_hex=theme.header_text, bold=True,
            slot_id=f"{slot_prefix}:title" if slot_prefix else None,
        )
    elif theme.header_style == "clean_tint":
        # Rongbai signature: gradient pill header centered/left inside airy panel
        pill_h = min(0.34, header_h - 0.06)
        pill_w = min(w - 0.24, max(2.0, cjk_len(title) * 0.21 + 0.65))
        add_card(
            slide, x + 0.12, y + 0.08, pill_w, pill_h,
            bg=theme.header_bg, bg_end=theme.header_bg_end, grad_angle=0.0,
            border=None, radius=0.35,
        )
        tx = x + 0.22
        if icon_name:
            isz = 0.20
            add_icon_dual_blip(slide, icon_name, tx, y + 0.08 + (pill_h - isz) / 2, isz, theme.header_text, stroke_width=2.1)
            tx += isz + 0.08
        add_text_box(
            slide, tx, y + 0.09, pill_w - (tx - (x + 0.12)) - 0.10, pill_h - 0.02,
            title, theme, size_pt=12.0, color_hex=theme.header_text, bold=True,
            slot_id=f"{slot_prefix}:title" if slot_prefix else None,
        )
        header_h = pill_h + 0.16
    else:
        # Engineering slate: clean white header with thin bottom rule + left accent bar
        add_card(slide, x + 0.12, y + 0.11, 0.06, header_h - 0.18, bg=theme.accent_primary, radius=0.2)
        tx = x + 0.26
        if icon_name:
            isz = 0.22
            add_icon_dual_blip(slide, icon_name, tx, y + (header_h - isz) / 2, isz, theme.accent_primary, stroke_width=2.0)
            tx += isz + 0.08
        add_text_box(
            slide, tx, y + 0.04, w - (tx - x) - 0.12, header_h - 0.08,
            title, theme, size_pt=12.5, color_hex=theme.title_color, bold=True,
            slot_id=f"{slot_prefix}:title" if slot_prefix else None,
        )
        # Bottom subtle separator
        add_card(slide, x + 0.12, y + header_h, w - 0.24, 0.012, bg=theme.panel_border, radius=0.0, shape_type=MSO_SHAPE.RECTANGLE)

    pad = 0.12
    return x + pad, y + header_h + 0.10, w - 2 * pad, h - header_h - 0.20


def add_icon_divider_subcard(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    body: str,
    theme: ThemePreset,
    icon_name: Optional[str] = None,
    spotlight: bool = False,
    slot_prefix: Optional[str] = None,
    title_pt: float = 11.5,
    body_pt: float = 9.8,
) -> None:
    """Weiqiao signature subcard: tinted rounded box + left 2px icon + thin vertical divider + bold title + body."""
    bg = theme.spotlight_bg if spotlight else theme.subcard_bg
    bg_end = theme.spotlight_bg if spotlight else theme.subcard_bg_end
    bd = theme.spotlight_border if spotlight else theme.subcard_border
    ic_col = theme.spotlight_border if spotlight else theme.accent_primary
    ttl_col = theme.spotlight_text if spotlight else theme.subcard_title
    div_col = theme.spotlight_border if spotlight else theme.divider_color

    r = min(0.14, 0.09 / max(0.3, min(w, h)))
    add_card(slide, x, y, w, h, bg=bg, bg_end=bg_end, grad_angle=90.0, border=bd, border_pt=0.9, radius=r)

    tx = x + 0.10
    if icon_name:
        compact = (w < 2.25 or h < 0.62)
        isz = min(0.24 if compact else 0.34, h * 0.44, w * 0.14)
        ix = x + (0.09 if compact else 0.14)
        iy = y + (h - isz) / 2
        add_icon_dual_blip(slide, icon_name, ix, iy, isz, ic_col, stroke_width=2.0)
        # Vertical divider line
        div_x = ix + isz + (0.08 if compact else 0.12)
        div_h = max(0.22, h * 0.60)
        add_card(
            slide, div_x, y + (h - div_h) / 2, 0.015, div_h,
            bg=div_col, border=None, shape_type=MSO_SHAPE.RECTANGLE,
        )
        tx = div_x + (0.07 if compact else 0.11)

    tw = max(0.5, x + w - tx - 0.06)
    if body:
        # Title on top ~40%, body below
        title_h = min(0.28, h * 0.42)
        body_h = h - title_h - 0.06
        add_text_box(
            slide, tx, y + 0.03, tw, title_h, title, theme,
            size_pt=title_pt, color_hex=ttl_col, bold=True, valign=MSO_ANCHOR.BOTTOM,
            margin_lr_in=0.01, margin_tb_in=0.0,
            slot_id=f"{slot_prefix}:title" if slot_prefix else None,
            min_pt=8.5,
        )
        add_text_box(
            slide, tx, y + 0.03 + title_h + 0.01, tw, body_h, body, theme,
            size_pt=body_pt, color_hex=theme.body_text, bold=False, valign=MSO_ANCHOR.TOP,
            margin_lr_in=0.01, margin_tb_in=0.0, line_spacing=1.12,
            slot_id=f"{slot_prefix}:body" if slot_prefix else None,
            min_pt=7.8,
        )
    else:
        add_text_box(
            slide, tx, y + 0.04, tw, h - 0.08, title, theme,
            size_pt=title_pt, color_hex=ttl_col, bold=True, valign=MSO_ANCHOR.MIDDLE,
            margin_lr_in=0.02, margin_tb_in=0.0,
            slot_id=f"{slot_prefix}:title" if slot_prefix else None,
        )


def add_pill_tag(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str,
    theme: ThemePreset,
    bg: Optional[str] = None,
    text_color: Optional[str] = None,
    border: Optional[str] = None,
    size_pt: float = 9.5,
    bold: bool = True,
    slot_id: Optional[str] = None,
):
    sh = add_card(
        slide, x, y, w, h,
        bg=bg or theme.pill_blue_bg, border=border, border_pt=0.8,
        radius=0.48, shape_type=MSO_SHAPE.ROUNDED_RECTANGLE,
    )
    set_text_frame(
        sh, text, theme, size_pt=size_pt, color_hex=text_color or theme.pill_blue_text,
        bold=bold, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
        margin_lr_in=0.04, margin_tb_in=0.0, auto_fit=True, min_pt=6.5,
    )
    set_slot_id(sh, slot_id)
    return sh


def add_rounded_photo(
    slide,
    image_source: Union[str, Path, bytes, None],
    x: float,
    y: float,
    w: float,
    h: float,
    theme: ThemePreset,
    caption: Optional[str] = None,
    corner_px: int = 24,
    slot_id: Optional[str] = None,
) -> None:
    """Place a rounded-corner cropped photo cleanly into frame, or a clean editable placeholder if missing."""
    img = None
    if isinstance(image_source, bytes):
        img = Image.open(io.BytesIO(image_source)).convert("RGBA")
    elif image_source:
        p = Path(image_source)
        if p.exists():
            img = Image.open(p).convert("RGBA")

    if img is None:
        # Clean native vector placeholder frame
        ph = add_card(
            slide, x, y, w, h,
            bg=theme.subcard_bg, border=theme.panel_border, border_pt=1.0, dash="dash", radius=0.08,
        )
        set_text_frame(
            ph, caption or "[实景/示意图片槽位]", theme, size_pt=9.5, color_hex=theme.muted_text,
            align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
        )
        set_slot_id(ph, slot_id)
        return

    # Crop to exact frame aspect ratio at ~220 DPI and apply rounded mask
    tw = max(120, int(w * 220))
    th = max(80, int(h * 220))
    fitted = ImageOps.fit(img, (tw, th), method=Image.Resampling.LANCZOS)
    mask = Image.new("L", (tw, th), 0)
    draw = ImageDraw.Draw(mask)
    r = min(corner_px, tw // 6, th // 6)
    draw.rounded_rectangle((0, 0, tw - 1, th - 1), radius=r, fill=255)
    fitted.putalpha(mask)

    buf = io.BytesIO()
    fitted.save(buf, format="PNG")
    slide.shapes.add_picture(io.BytesIO(buf.getvalue()), Inches(x), Inches(y), Inches(w), Inches(h))

    if caption:
        cw = min(w - 0.16, max(1.1, cjk_len(caption) * 0.14 + 0.30))
        ch = 0.24
        cx = x + (w - cw) / 2
        cy = y + h - ch - 0.06
        cap_bg = "0B1624" if theme.mode == "dark" else "FFFFFF"
        cap = add_card(slide, cx, cy, cw, ch, bg=cap_bg, border=theme.panel_border, border_pt=0.6, radius=0.45)
        set_fill_alpha(cap, 90)
        set_text_frame(cap, caption, theme, size_pt=8.5, color_hex=theme.title_color, bold=True, align=PP_ALIGN.CENTER, auto_fit=False)
        set_slot_id(cap, slot_id)


def add_flow_arrow(slide, x: float, y: float, w: float, h: float, color_hex: str, direction: str = "right"):
    mapping = {
        "right": MSO_SHAPE.RIGHT_ARROW,
        "left": MSO_SHAPE.LEFT_ARROW,
        "down": MSO_SHAPE.DOWN_ARROW,
        "up": MSO_SHAPE.UP_ARROW,
    }
    sh = slide.shapes.add_shape(mapping.get(direction, MSO_SHAPE.RIGHT_ARROW), Inches(x), Inches(y), Inches(w), Inches(h))
    sh.fill.solid()
    sh.fill.fore_color.rgb = rgb(color_hex)
    set_no_line(sh)
    return sh


def add_horizontal_bracket(slide, x: float, y: float, w: float, h: float, color_hex: str, pointing: str = "up") -> None:
    """Draw a clean vector horizontal square bracket via native lines."""
    # Top/bottom horizontal span with end ticks + center tip
    lw = 1.6
    mid = x + w / 2
    tip_h = h * 0.45
    bar_y = y + tip_h if pointing == "up" else y + h - tip_h
    end_y = y + h if pointing == "up" else y
    tip_y = y if pointing == "up" else y + h

    # Horizontal bar
    bar = add_card(slide, x, bar_y - 0.01, w, 0.022, bg=color_hex, shape_type=MSO_SHAPE.RECTANGLE)
    _ = bar
    # Left & right vertical end ticks
    tick_h = abs(end_y - bar_y)
    ty = min(bar_y, end_y)
    add_card(slide, x, ty, 0.022, tick_h, bg=color_hex, shape_type=MSO_SHAPE.RECTANGLE)
    add_card(slide, x + w - 0.022, ty, 0.022, tick_h, bg=color_hex, shape_type=MSO_SHAPE.RECTANGLE)
    # Center pointer tick
    cy = min(bar_y, tip_y)
    add_card(slide, mid - 0.011, cy, 0.022, abs(tip_y - bar_y), bg=color_hex, shape_type=MSO_SHAPE.RECTANGLE)


def _master_or_layout_has_chrome(slide) -> Tuple[bool, bool]:
    """Detect if the inherited slide master/layout already carries a top-right logo or bottom copyright footer.

    Prevents duplicate logos or overlapping copyright footers when splicing new slides onto an existing template.
    """
    has_logo = False
    has_copyright = False
    containers = []
    try:
        ly = getattr(slide, "slide_layout", None)
        if ly is not None:
            containers.append(ly)
            sm = getattr(ly, "slide_master", None)
            if sm is not None:
                containers.append(sm)
    except Exception:
        return False, False

    for container in containers:
        for sh in getattr(container, "shapes", []):
            try:
                left_in = sh.left / 914400.0
                top_in = sh.top / 914400.0
                # Top-right brand logo picture on master/layout
                if int(sh.shape_type) == 13 and left_in >= 8.0 and top_in <= 1.2:
                    has_logo = True
                # Bottom copyright text on master/layout
                if sh.has_text_frame and top_in >= 6.4:
                    txt = sh.text_frame.text.lower()
                    if "©" in txt or "copyright" in txt or "rights reserved" in txt:
                        has_copyright = True
            except Exception:
                continue
    return has_logo, has_copyright


def add_slide_chrome(
    slide,
    slide_spec: dict,
    theme: ThemePreset,
    page_num: int,
    copyright_text: Optional[str] = None,
    show_page_number: bool = True,
    logo_file: Optional[Path] = None,
    show_copyright: Optional[bool] = None,
    show_logo: Optional[bool] = None,
) -> Tuple[float, float, float, float]:
    """Render header, brand logo, accent bar, optional top lead & bottom takeaway ribbons.

    Automatically skips drawing duplicate top-right logo or bottom copyright footer when the
    inherited slide master/layout already provides them (unless explicitly overridden).
    Returns the safe body box (bx, by, bw, bh) for the layout renderer.
    """
    sid = slide_spec["id"]
    master_has_logo, master_has_copyright = _master_or_layout_has_chrome(slide)
    # Background
    bg_sh = slide.background
    fill = bg_sh.fill
    fill.solid()
    fill.fore_color.rgb = rgb(theme.canvas_bg)

    # 1. Main Title
    add_text_box(
        slide, 0.37, 0.20, 9.85, 0.48,
        slide_spec["title"], theme,
        size_pt=20.0, color_hex=theme.title_color, bold=True,
        valign=MSO_ANCHOR.MIDDLE, margin_lr_in=0.0, margin_tb_in=0.0,
        slot_id=f"{sid}:title", min_pt=16.0,
    )

    # 2. Brand Logo top-right (auto-skip if master/layout already provides one)
    draw_logo = (not master_has_logo) if show_logo is None else bool(show_logo)
    lp = logo_file
    if draw_logo and lp and lp.exists():
        # Preserve wide wordmark aspect ratio (~10.17:1)
        slide.shapes.add_picture(str(lp), Inches(10.58), Inches(0.32), Inches(2.38), Inches(0.234))

    # 3. Top brand accent bar
    add_card(
        slide, 0.37, 0.74, 12.60, 0.062,
        bg=theme.top_bar_color, bg_end=theme.top_bar_grad_end, grad_angle=0.0,
        border=None, shape_type=MSO_SHAPE.RECTANGLE,
    )

    body_top = 0.90
    body_bottom = 7.02

    # 4. Optional top lead ribbon
    lead = slide_spec.get("lead", "").strip()
    if lead and theme.show_ribbons:
        rib_h = 0.44
        add_card(
            slide, 0.37, body_top, 12.60, rib_h,
            bg=theme.ribbon_bg, bg_end=theme.ribbon_bg_end, grad_angle=0.0,
            border=theme.ribbon_border, border_pt=0.6, radius=0.22,
        )
        add_text_box(
            slide, 0.55, body_top + 0.02, 12.24, rib_h - 0.04,
            lead, theme, size_pt=12.0, color_hex=theme.ribbon_text, bold=True,
            align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
            slot_id=f"{sid}:lead", min_pt=10.0,
        )
        body_top += rib_h + 0.14

    # 5. Optional bottom takeaway ribbon (→ | summary)
    takeaway = slide_spec.get("takeaway", "").strip()
    if takeaway and theme.show_ribbons:
        tak_h = 0.44
        tak_y = 6.62
        add_card(
            slide, 0.37, tak_y, 12.60, tak_h,
            bg=theme.ribbon_bg, bg_end=theme.ribbon_bg_end, grad_angle=0.0,
            border=theme.ribbon_border, border_pt=0.6, radius=0.22,
        )
        add_text_box(
            slide, 0.55, tak_y + 0.02, 12.24, tak_h - 0.04,
            f"→  |   {takeaway}", theme, size_pt=12.0, color_hex=theme.title_color, bold=True,
            align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
            slot_id=f"{sid}:takeaway", min_pt=10.0,
        )
        body_bottom = tak_y - 0.12

    # 6. Footer copyright & page number (auto-skip duplicate copyright when master already has one)
    draw_copyright = (not master_has_copyright) if show_copyright is None else bool(show_copyright)
    resolved_cr = (copyright_text or theme.copyright_text or "").strip()
    if draw_copyright and resolved_cr:
        add_text_box(
            slide, 0.37, 7.15, 5.0, 0.24,
            resolved_cr, theme,
            size_pt=8.0, color_hex=theme.muted_text, bold=False,
            margin_lr_in=0.0, margin_tb_in=0.0, auto_fit=False,
        )
    if show_page_number:
        add_text_box(
            slide, 12.30, 7.13, 0.67, 0.26,
            str(page_num), theme,
            size_pt=10.0, color_hex=theme.body_text, bold=False,
            align=PP_ALIGN.RIGHT, margin_lr_in=0.0, margin_tb_in=0.0, auto_fit=False,
        )

    return 0.37, body_top, 12.60, body_bottom - body_top
