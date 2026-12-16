"""Zero-dependency HTML/CSS preview renderer reading the ACTUAL compiled .pptx shapes/media 1:1."""

import base64
import html
from pathlib import Path
from typing import List, Optional

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.oxml.ns import qn


def _emu_to_pct_x(emu: int, slide_w: int) -> float:
    return (emu / slide_w) * 100.0


def _emu_to_pct_y(emu: int, slide_h: int) -> float:
    return (emu / slide_h) * 100.0


def _extract_fill_css(spPr) -> str:
    if spPr is None:
        return "transparent"
    gf = spPr.find(qn("a:gradFill"))
    if gf is not None:
        clrs = [c.get("val", "FFFFFF") for c in gf.findall(".//" + qn("a:srgbClr"))]
        lin = gf.find(qn("a:lin"))
        ang = int(lin.get("ang", "0")) / 60000.0 if lin is not None else 0.0
        css_ang = (ang + 90.0) % 360.0
        if len(clrs) >= 2:
            return f"linear-gradient({css_ang:.0f}deg, #{clrs[0]}, #{clrs[-1]})"
    sf = spPr.find(qn("a:solidFill"))
    if sf is not None:
        clr = sf.find(qn("a:srgbClr"))
        if clr is not None:
            val = clr.get("val", "FFFFFF")
            alpha_el = clr.find(qn("a:alpha"))
            if alpha_el is not None:
                a = int(alpha_el.get("val", "100000")) / 100000.0
                r, g, b = int(val[0:2], 16), int(val[2:4], 16), int(val[4:6], 16)
                return f"rgba({r},{g},{b},{a:.2f})"
            return f"#{val}"
    return "transparent"


def _extract_border_css(spPr) -> str:
    if spPr is None:
        return "none"
    ln = spPr.find(qn("a:ln"))
    if ln is None or ln.find(qn("a:noFill")) is not None:
        return "none"
    sf = ln.find(qn("a:solidFill"))
    if sf is None:
        return "none"
    clr = sf.find(qn("a:srgbClr"))
    if clr is None:
        return "none"
    w_pt = int(ln.get("w", "12700")) / 12700.0
    dash = ln.find(qn("a:prstDash"))
    style = "dashed" if (dash is not None and dash.get("val") != "solid") else "solid"
    return f"{max(0.75, w_pt):.2f}px {style} #{clr.get('val', 'CBD5E1')}"


def _extract_radius_css(spPr, w_px: float, h_px: float) -> str:
    if spPr is None:
        return "0px"
    pg = spPr.find(qn("a:prstGeom"))
    if pg is None:
        return "0px"
    prst = pg.get("prst", "rect")
    if prst == "ellipse":
        return "50%"
    if prst == "roundRect":
        gd = pg.find(".//" + qn("a:gd"))
        adj = 0.08
        if gd is not None and "val " in gd.get("fmla", ""):
            try:
                adj = int(gd.get("fmla").split("val ")[1]) / 100000.0
            except Exception:
                pass
        r = min(w_px, h_px) * adj
        return f"{r:.1f}px"
    if prst == "round2SameRect":
        gd = pg.find(".//" + qn("a:gd"))
        adj = 0.22
        if gd is not None and "val " in gd.get("fmla", ""):
            try:
                adj = int(gd.get("fmla").split("val ")[1]) / 100000.0
            except Exception:
                pass
        r = min(w_px, h_px) * adj
        return f"{r:.1f}px {r:.1f}px 0 0"
    return "0px"


def _render_text_html(shape, scale: float) -> str:
    if not shape.has_text_frame:
        return ""
    tf = shape.text_frame
    align_map = {1: "left", 2: "center", 3: "right", 4: "justify"}
    paras_html: List[str] = []
    for p in tf.paragraphs:
        al = align_map.get(int(p.alignment) if p.alignment else 1, "left")
        ls = p.line_spacing if isinstance(p.line_spacing, (int, float)) else 1.18
        runs_html: List[str] = []
        for r in p.runs:
            txt = html.escape(r.text).replace("\n", "<br/>")
            pt = r.font.size.pt if r.font.size else 11.0
            px = pt * scale
            bold = "700" if r.font.bold else "400"
            color = "#1F2937"
            try:
                if r.font.color and r.font.color.rgb:
                    color = f"#{r.font.color.rgb}"
            except Exception:
                pass
            runs_html.append(f'<span style="font-size:{px:.1f}px;font-weight:{bold};color:{color};">{txt}</span>')
        paras_html.append(f'<div style="text-align:{al};line-height:{ls:.2f};margin:0;">{"".join(runs_html)}</div>')
    return "".join(paras_html)


def render_pptx_to_html(pptx_path: Path, output_html: Optional[Path] = None, canvas_w_px: int = 1280) -> Path:
    """Render an exact visual HTML preview directly from the compiled .pptx file."""
    pptx_path = Path(pptx_path)
    out = Path(output_html) if output_html else pptx_path.with_suffix(".preview.html")
    prs = Presentation(str(pptx_path))

    sw = int(prs.slide_width)
    sh = int(prs.slide_height)
    canvas_h_px = int(round(canvas_w_px * (sh / sw)))
    # Scale factor from pt (1/72 in) to px on canvas
    pt_to_px = (canvas_w_px / (sw / 914400.0)) / 72.0

    slides_html: List[str] = []
    for s_idx, slide in enumerate(prs.slides, start=1):
        els: List[str] = []
        for shape in slide.shapes:
            x_px = (int(shape.left) / sw) * canvas_w_px
            y_px = (int(shape.top) / sh) * canvas_h_px
            w_px = (int(shape.width) / sw) * canvas_w_px
            h_px = (int(shape.height) / sh) * canvas_h_px

            cNvPr = shape._element.find(".//" + qn("p:cNvPr"))
            slot_attr = f' data-slot="{html.escape(cNvPr.get("descr", ""))}"' if (cNvPr is not None and cNvPr.get("descr")) else ""

            if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                try:
                    blob = shape.image.blob
                    ctype = shape.image.content_type
                    b64 = base64.b64encode(blob).decode("ascii")
                    els.append(
                        f'<img src="data:{ctype};base64,{b64}"{slot_attr} '
                        f'style="position:absolute;left:{x_px:.1f}px;top:{y_px:.1f}px;width:{w_px:.1f}px;height:{h_px:.1f}px;object-fit:fill;"/>'
                    )
                except Exception:
                    pass
                continue

            if shape.has_table:
                tbl = shape.table
                rows_h: List[str] = []
                for r_idx, row in enumerate(tbl.rows):
                    cells_h: List[str] = []
                    for c_idx, cell in enumerate(row.cells):
                        bg_c = "#0D3BC7" if r_idx == 0 else ("#F7FAFF" if r_idx % 2 == 0 else "#FFFFFF")
                        fg_c = "#FFFFFF" if r_idx == 0 else "#1F2937"
                        fw = "700" if (r_idx == 0 or c_idx == 0) else "400"
                        al = "center" if (r_idx == 0 or c_idx == 0) else "left"
                        cells_h.append(
                            f'<td style="background:{bg_c};color:{fg_c};font-weight:{fw};text-align:{al};'
                            f'padding:6px 8px;border:1px solid #CBD5E1;font-size:{10.0 * pt_to_px:.1f}px;">'
                            f'{html.escape(cell.text)}</td>'
                        )
                    rows_h.append(f"<tr>{''.join(cells_h)}</tr>")
                els.append(
                    f'<table{slot_attr} style="position:absolute;left:{x_px:.1f}px;top:{y_px:.1f}px;'
                    f'width:{w_px:.1f}px;height:{h_px:.1f}px;border-collapse:collapse;">{"".join(rows_h)}</table>'
                )
                continue

            spPr = shape._element.find(qn("p:spPr"))
            bg_css = _extract_fill_css(spPr)
            bd_css = _extract_border_css(spPr)
            rad_css = _extract_radius_css(spPr, w_px, h_px)

            pg = spPr.find(qn("a:prstGeom")) if spPr is not None else None
            prst = pg.get("prst", "rect") if pg is not None else "rect"
            clip_css = ""
            if prst == "rightArrow":
                clip_css = "clip-path:polygon(0 22%, 58% 22%, 58% 0, 100% 50%, 58% 100%, 58% 78%, 0 78%);"
            elif prst == "downArrow":
                clip_css = "clip-path:polygon(22% 0, 78% 0, 78% 58%, 100% 58%, 50% 100%, 0 58%, 22% 58%);"
            elif prst == "chevron":
                clip_css = "clip-path:polygon(0 0, 86% 0, 100% 50%, 86% 100%, 0 100%, 14% 50%);"

            # Vertical alignment
            valign_css = "center"
            if shape.has_text_frame and shape.text_frame.vertical_anchor is not None:
                va = int(shape.text_frame.vertical_anchor)
                if va == 1:
                    valign_css = "flex-start"
                elif va == 4:
                    valign_css = "flex-end"

            txt_html = _render_text_html(shape, pt_to_px)
            els.append(
                f'<div{slot_attr} style="position:absolute;box-sizing:border-box;'
                f'left:{x_px:.1f}px;top:{y_px:.1f}px;width:{w_px:.1f}px;height:{h_px:.1f}px;'
                f'background:{bg_css};border:{bd_css};border-radius:{rad_css};{clip_css}'
                f'display:flex;flex-direction:column;justify-content:{valign_css};padding:2px 5px;overflow:hidden;">'
                f'{txt_html}</div>'
            )

        slides_html.append(
            f'<section class="slide-wrap">'
            f'<div class="slide-meta">Slide {s_idx:02d}</div>'
            f'<div class="slide" style="width:{canvas_w_px}px;height:{canvas_h_px}px;">{"".join(els)}</div>'
            f'</section>'
        )

    doc = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"/>
<title>{html.escape(pptx_path.name)} — FDE PPT Preview</title>
<style>
  body {{
    margin: 0; padding: 28px;
    background: #0F172A;
    font-family: "Alibaba PuHuiTi 3.0", "Noto Sans SC", "PingFang SC", "Microsoft YaHei", Arial, sans-serif;
    display: flex; flex-direction: column; align-items: center; gap: 28px;
  }}
  .slide-wrap {{ display: flex; flex-direction: column; gap: 6px; }}
  .slide-meta {{ color: #94A3B8; font-size: 13px; font-weight: 600; letter-spacing: 0.5px; }}
  .slide {{
    position: relative; background: #FFFFFF; overflow: hidden;
    box-shadow: 0 20px 50px rgba(0,0,0,0.45); border-radius: 4px;
  }}
</style>
</head>
<body>
{"".join(slides_html)}
</body>
</html>
"""
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding="utf-8")
    return out
