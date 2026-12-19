"""Ten FDE golden layouts fusing Weiqiao AI visual grammar with Rongbai/FDE native PPTX craft."""

import io
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

from fde_media_studio.core.charts import render_scientific_chart
from fde_media_studio.ppt.primitives import (
    add_card,
    add_flow_arrow,
    add_header_capped_panel,
    add_horizontal_bracket,
    add_icon_divider_subcard,
    add_icon_dual_blip,
    add_pill_tag,
    add_rounded_photo,
    add_text_box,
    rgb,
    set_fill_alpha,
    set_no_line,
    set_slot_id,
    set_solid_line,
    set_text_frame,
)
from fde_media_studio.core.brand_pack import BrandContext
from fde_media_studio.core.themes import ThemePreset
from fde_media_studio.ppt.compose_ppt import render_l00_compose


def _resolve_asset(path_str: Optional[str], base_dir: Optional[Path], brand: Optional[BrandContext] = None) -> Optional[Path]:
    if brand is not None:
        return brand.resolve_photo(path_str, base_dir)
    if not path_str: return None
    p = Path(path_str)
    if p.is_absolute(): return p if p.exists() else None
    if base_dir and (base_dir / p).exists(): return (base_dir / p).resolve()
    return p if p.exists() else None


def _add_chart_image(slide, chart_spec: Dict[str, Any], x: float, y: float, w: float, h: float, theme: ThemePreset) -> None:
    png = render_scientific_chart(chart_spec, width_in=w, height_in=h, accent=theme.accent_primary, dark_mode=(theme.mode == "dark"))
    slide.shapes.add_picture(io.BytesIO(png), Inches(x), Inches(y), Inches(w), Inches(h))


# =============================================================================
# L01_COVER: Executive Cover Slide
# =============================================================================
def render_l01_cover(slide, spec: Dict[str, Any], box: Tuple[float, float, float, float], theme: ThemePreset, base_dir: Optional[Path]) -> None:
    sid = spec["id"]
    data = spec.get("data", {})

    # Optional Brand Pack Official Cover mode (configured in external brand.json)
    cover_bg = getattr(theme, "_cover_bg_hex", "")
    cover_art = getattr(theme, "_cover_art_file", None)
    cover_logo = getattr(theme, "_cover_logo_file", None) or getattr(theme, "_logo_file", None)
    cover_fg = getattr(theme, "_cover_text_color", "") or "FFFFFF"

    if cover_bg and cover_art and Path(cover_art).exists() and not data.get("use_default_cover"):
        bg = slide.background
        bg.fill.solid()
        bg.fill.fore_color.rgb = rgb(cover_bg)

        # Right-side official Brand Pack hero artwork
        slide.shapes.add_picture(str(cover_art), Inches(5.93), Inches(0.36), Inches(7.41), Inches(7.11))

        # Top-left brand cover wordmark
        if cover_logo and Path(cover_logo).exists():
            slide.shapes.add_picture(str(cover_logo), Inches(0.46), Inches(0.36), Inches(2.22), Inches(0.31))

        # Left-side official typography block
        if data.get("kicker"):
            add_text_box(
                slide, 0.59, 1.62, 8.16, 0.62, data["kicker"], theme,
                size_pt=24.0, color_hex=cover_fg, bold=False,
                valign=MSO_ANCHOR.MIDDLE, margin_lr_in=0.0, margin_tb_in=0.0,
                slot_id=f"{sid}:kicker", min_pt=18.0,
            )

        add_text_box(
            slide, 0.58, 2.38, 8.95, 1.38, spec["title"], theme,
            size_pt=40.0, color_hex=cover_fg, bold=True,
            valign=MSO_ANCHOR.MIDDLE, margin_lr_in=0.0, margin_tb_in=0.0,
            slot_id=f"{sid}:title", min_pt=28.0,
        )

        meta_lines = [x for x in [data.get("subtitle"), data.get("client"), data.get("presenter"), data.get("date")] if x]
        if meta_lines:
            add_text_box(
                slide, 0.58, 4.02, 6.20, 2.10, "\n".join(meta_lines), theme,
                size_pt=18.0, color_hex=cover_fg, bold=False,
                valign=MSO_ANCHOR.TOP, margin_lr_in=0.0, margin_tb_in=0.0,
                line_spacing=1.42, slot_id=f"{sid}:meta_line", min_pt=13.0,
            )
        return

    # Default clean modern cover with subtle geometric accent blocks on right
    bg = slide.background
    bg.fill.solid()
    bg.fill.fore_color.rgb = rgb(theme.canvas_bg)

    # Right decorative gradient band
    add_card(
        slide, 9.65, 0.0, 3.69, 7.5,
        bg=theme.header_bg, bg_end=theme.header_bg_end, grad_angle=135.0,
        border=None, shape_type=MSO_SHAPE.RECTANGLE,
    )
    # Subtle geometric rings on accent band
    ring1 = add_card(slide, 10.35, 1.0, 2.4, 2.4, bg=theme.panel_bg, border="FFFFFF", border_pt=1.2, shape_type=MSO_SHAPE.OVAL)
    set_fill_alpha(ring1, 10)
    ring2 = add_card(slide, 11.10, 4.3, 1.9, 1.9, bg=theme.panel_bg, border="FFFFFF", border_pt=1.0, shape_type=MSO_SHAPE.OVAL)
    set_fill_alpha(ring2, 12)

    lp = getattr(theme, "_logo_file", None)
    if lp and lp.exists():
        slide.shapes.add_picture(str(lp), Inches(0.65), Inches(0.55), Inches(2.65), Inches(0.26))

    # Accent vertical bar
    add_card(slide, 0.65, 2.05, 0.10, 2.15, bg=theme.accent_primary, bg_end=theme.accent_secondary, grad_angle=90.0, radius=0.4)

    if data.get("kicker"):
        add_pill_tag(
            slide, 0.92, 1.55, 3.6, 0.36, data["kicker"], theme,
            bg=theme.pill_blue_bg, text_color=theme.pill_blue_text, size_pt=11.0,
            slot_id=f"{sid}:kicker",
        )

    add_text_box(
        slide, 0.92, 2.05, 8.35, 1.35, spec["title"], theme,
        size_pt=32.0, color_hex=theme.title_color, bold=True,
        valign=MSO_ANCHOR.MIDDLE, slot_id=f"{sid}:title", min_pt=22.0,
    )
    if data.get("subtitle"):
        add_text_box(
            slide, 0.92, 3.45, 8.20, 0.78, data["subtitle"], theme,
            size_pt=15.0, color_hex=theme.muted_text, bold=False,
            valign=MSO_ANCHOR.TOP, slot_id=f"{sid}:subtitle", min_pt=12.0,
        )

    meta_line = "  |  ".join(x for x in [data.get("client"), data.get("presenter"), data.get("date")] if x)
    if meta_line:
        add_text_box(
            slide, 0.92, 5.45, 8.0, 0.42, meta_line, theme,
            size_pt=12.5, color_hex=theme.subcard_title, bold=True,
            slot_id=f"{sid}:meta_line",
        )

    add_text_box(
        slide, 0.65, 6.95, 6.0, 0.30, theme.copyright_text, theme,
        size_pt=8.5, color_hex=theme.muted_text, auto_fit=False,
    )


# =============================================================================
# L02_PROCESS_SPOTLIGHT: Horizontal Process Chain + Red Spotlights + Pain Points (Weiqiao S07)
# =============================================================================
def render_l02_process_spotlight(slide, spec: Dict[str, Any], box: Tuple[float, float, float, float], theme: ThemePreset, base_dir: Optional[Path]) -> None:
    sid = spec["id"]
    data = spec.get("data", {})
    bx, by, bw, bh = box
    gap = 0.22
    left_w = bw * 0.675
    right_w = bw - left_w - gap

    # Left panel: Process Flow
    lx, ly, lw, lh = add_header_capped_panel(
        slide, bx, by, left_w, bh,
        data.get("left_title", "核心生产流程（重点嵌入环节）"), theme,
        icon_name=data.get("left_icon", "factory"),
        slot_prefix=f"{sid}:left_panel",
    )

    if data.get("disclaimer"):
        add_text_box(
            slide, lx + lw - 2.2, ly - 0.04, 2.2, 0.22,
            data["disclaimer"], theme, size_pt=8.5, color_hex=theme.muted_text,
            align=PP_ALIGN.RIGHT, auto_fit=False,
        )

    steps = data.get("steps", [])
    n_steps = max(1, len(steps))
    arrow_w = 0.16
    step_gap = 0.08
    step_w = (lw - (n_steps - 1) * (arrow_w + 2 * step_gap)) / n_steps
    step_img_h = 0.92
    step_lbl_h = 0.34
    step_y = ly + 1.55

    step_centers: List[Tuple[float, float]] = []
    for idx, st in enumerate(steps):
        sx = lx + idx * (step_w + arrow_w + 2 * step_gap)
        step_centers.append((sx, sx + step_w))
        # Outer subtle card around photo + label
        add_card(
            slide, sx, step_y, step_w, step_img_h + step_lbl_h,
            bg=theme.ribbon_bg, border=theme.subcard_border, border_pt=0.75, radius=0.10,
        )
        photo_p = _resolve_asset(st.get("photo"), base_dir)
        add_rounded_photo(
            slide, photo_p, sx + 0.03, step_y + 0.03, step_w - 0.06, step_img_h - 0.04,
            theme, caption=None if photo_p else st.get("label", ""), corner_px=16,
        )
        add_text_box(
            slide, sx + 0.02, step_y + step_img_h, step_w - 0.04, step_lbl_h,
            st.get("label", ""), theme, size_pt=10.5, color_hex=theme.title_color, bold=True,
            align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
            slot_id=f"{sid}:step_{idx}", min_pt=8.5,
        )
        if idx < n_steps - 1:
            ax = sx + step_w + step_gap
            add_flow_arrow(slide, ax, step_y + step_img_h / 2 - 0.08, arrow_w, 0.16, theme.accent_primary, "right")

    # Top red spotlight callouts over process ranges
    for c_idx, co in enumerate(data.get("callouts", [])):
        s_idx = max(0, min(n_steps - 1, co.get("start_step", 0)))
        e_idx = max(s_idx, min(n_steps - 1, co.get("end_step", s_idx)))
        tier = co.get("tier", 0)  # 0 = lower row, 1 = upper row
        span_x1 = step_centers[s_idx][0] + 0.05
        span_x2 = step_centers[e_idx][1] - 0.05
        span_w = max(1.6, span_x2 - span_x1)
        box_w = max(span_w, 2.25)
        cx = (span_x1 + span_x2) / 2 - box_w / 2
        cx = max(lx, min(lx + lw - box_w, cx))

        box_h = 0.56 if co.get("subtitle") else 0.42
        cy = step_y - 0.72 - tier * 0.72

        add_card(
            slide, cx, cy, box_w, box_h,
            bg=theme.spotlight_bg, border=theme.spotlight_border, border_pt=1.2, radius=0.18,
        )
        txt = co.get("title", "")
        if co.get("subtitle"):
            add_text_box(
                slide, cx + 0.06, cy + 0.03, box_w - 0.12, 0.27, txt, theme,
                size_pt=10.5, color_hex=theme.spotlight_text, bold=True, align=PP_ALIGN.CENTER,
                slot_id=f"{sid}:callout_{c_idx}:title",
            )
            add_text_box(
                slide, cx + 0.06, cy + 0.29, box_w - 0.12, 0.24, co["subtitle"], theme,
                size_pt=9.0, color_hex=theme.body_text, bold=False, align=PP_ALIGN.CENTER,
                slot_id=f"{sid}:callout_{c_idx}:sub",
            )
        else:
            add_text_box(
                slide, cx + 0.06, cy + 0.03, box_w - 0.12, box_h - 0.06, txt, theme,
                size_pt=10.5, color_hex=theme.spotlight_text, bold=True, align=PP_ALIGN.CENTER,
                slot_id=f"{sid}:callout_{c_idx}:title",
            )

        # Bracket connecting callout to process range
        if tier == 0:
            add_horizontal_bracket(slide, span_x1, cy + box_h + 0.03, span_x2 - span_x1, 0.24, theme.spotlight_border, pointing="up")
        else:
            # Route upper callout box slightly right so its pointer drops cleanly beside tier-0 box without crossing text
            ptr_x = min(lx + lw - 0.18, span_x2 - 0.04)
            add_flow_arrow(slide, ptr_x - 0.06, cy + box_h + 0.04, 0.12, step_y - (cy + box_h) - 0.09, theme.spotlight_border, "down")

    # Optional recycle loop label + lower byproduct branch
    loop_txt = data.get("recycle_label")
    branch_y = step_y + step_img_h + step_lbl_h + 0.12
    if loop_txt:
        add_pill_tag(
            slide, lx + 1.25, branch_y, 3.85, 0.28, loop_txt, theme,
            bg=theme.pill_blue_bg, text_color=theme.title_color, border=theme.subcard_border, size_pt=9.0,
            slot_id=f"{sid}:recycle_label",
        )
        branch_y += 0.36

    b_steps = data.get("branch_steps", [])
    if b_steps:
        bw_item = 1.45
        bx_start = lx + 1.50
        bh_img = 0.72
        bh_lbl = 0.30
        for b_idx, bst in enumerate(b_steps):
            sx = bx_start + b_idx * (bw_item + 0.36)
            add_card(
                slide, sx, branch_y, bw_item, bh_img + bh_lbl,
                bg=theme.ribbon_bg, border=theme.subcard_border, border_pt=0.75, radius=0.10,
            )
            photo_p = _resolve_asset(bst.get("photo"), base_dir)
            add_rounded_photo(
                slide, photo_p, sx + 0.03, branch_y + 0.03, bw_item - 0.06, bh_img - 0.04,
                theme, caption=None if photo_p else bst.get("label", ""), corner_px=14,
            )
            add_text_box(
                slide, sx + 0.02, branch_y + bh_img, bw_item - 0.04, bh_lbl,
                bst.get("label", ""), theme, size_pt=10.0, color_hex=theme.title_color, bold=True,
                align=PP_ALIGN.CENTER, slot_id=f"{sid}:bstep_{b_idx}",
            )
            if b_idx < len(b_steps) - 1:
                add_flow_arrow(slide, sx + bw_item + 0.09, branch_y + bh_img / 2 - 0.07, 0.18, 0.14, theme.accent_primary, "right")

        b_callout = data.get("branch_callout")
        if b_callout:
            bc_x = bx_start + len(b_steps) * (bw_item + 0.36) - 0.10
            add_flow_arrow(slide, bc_x - 0.20, branch_y + (bh_img + bh_lbl) / 2 - 0.08, 0.16, 0.16, theme.spotlight_border, "right")
            bc_w = min(2.45, lx + lw - bc_x - 0.05)
            add_card(
                slide, bc_x, branch_y + 0.14, bc_w, 0.74,
                bg=theme.spotlight_bg, border=theme.spotlight_border, border_pt=1.2, radius=0.14,
            )
            add_text_box(
                slide, bc_x + 0.08, branch_y + 0.18, bc_w - 0.16, 0.66,
                b_callout.get("title", ""), theme, size_pt=10.5, color_hex=theme.spotlight_text, bold=True,
                align=PP_ALIGN.CENTER, slot_id=f"{sid}:branch_callout",
            )

    # Right panel: Core Pain Points / Focus Items
    rx, ry, rw, rh = add_header_capped_panel(
        slide, bx + left_w + gap, by, right_w, bh,
        data.get("right_title", "核心问题 / 关注重点"), theme,
        icon_name=data.get("right_icon", "target"),
        slot_prefix=f"{sid}:right_panel",
    )
    items = data.get("pain_points", [])
    n_items = max(1, len(items))
    item_gap = 0.18
    item_h = min(1.30, (rh - (n_items - 1) * item_gap) / n_items)
    total_h = n_items * item_h + (n_items - 1) * item_gap
    start_y = ry + max(0.0, (rh - total_h) / 2)
    for idx, it in enumerate(items):
        iy = start_y + idx * (item_h + item_gap)
        add_icon_divider_subcard(
            slide, rx, iy, rw, item_h,
            it.get("title", ""), it.get("desc", ""), theme,
            icon_name=it.get("icon", "gear"),
            spotlight=it.get("spotlight", False),
            slot_prefix=f"{sid}:pain_{idx}",
            title_pt=11.5, body_pt=10.0,
        )


# =============================================================================
# L03_HUB_AND_UI: 3 Columns with Hub-and-Spoke Knowledge Base & Laptop Mockup (Weiqiao S08)
# =============================================================================
def render_l03_hub_and_ui(slide, spec: Dict[str, Any], box: Tuple[float, float, float, float], theme: ThemePreset, base_dir: Optional[Path]) -> None:
    sid = spec["id"]
    data = spec.get("data", {})
    bx, by, bw, bh = box
    gap = 0.16
    w_left = bw * 0.305
    w_mid = bw * 0.345
    w_right = bw - w_left - w_mid - 2 * gap

    # --- Col 1: Data Sources + Bottom Photo ---
    lx, ly, lw, lh = add_header_capped_panel(
        slide, bx, by, w_left, bh,
        data.get("left_title", "数据来源（多源融合）"), theme,
        icon_name=data.get("left_icon", "database"), slot_prefix=f"{sid}:col1",
    )
    sources = data.get("sources", [])
    photo_spec = data.get("left_photo")
    photo_h = 1.25 if photo_spec else 0.0
    src_area_h = lh - (photo_h + 0.12 if photo_spec else 0.0)
    n_src = max(1, len(sources))
    s_gap = 0.10
    s_h = (src_area_h - (n_src - 1) * s_gap) / n_src
    for idx, sc in enumerate(sources):
        add_icon_divider_subcard(
            slide, lx, ly + idx * (s_h + s_gap), lw, s_h,
            sc.get("title", ""), sc.get("desc", ""), theme,
            icon_name=sc.get("icon", "document"),
            slot_prefix=f"{sid}:src_{idx}", title_pt=11.0, body_pt=9.3,
        )
    if photo_spec:
        add_rounded_photo(
            slide, _resolve_asset(photo_spec.get("path"), base_dir),
            lx, ly + lh - photo_h, lw, photo_h, theme,
            caption=photo_spec.get("caption"), slot_id=f"{sid}:left_photo",
        )

    # --- Col 2: Hub-and-Spoke Knowledge Base ---
    mx, my, mw, mh = add_header_capped_panel(
        slide, bx + w_left + gap, by, w_mid, bh,
        data.get("center_title", "知识底座（结构化沉淀）"), theme,
        icon_name=data.get("center_icon", "molecule"), slot_prefix=f"{sid}:col2",
    )
    cx = mx + mw / 2
    cy = my + mh / 2 + 0.06
    # Soft outer halo circle
    ring_d = min(mw * 0.72, mh * 0.62)
    halo = add_card(
        slide, cx - ring_d / 2, cy - ring_d / 2, ring_d, ring_d,
        bg=theme.ribbon_bg, border=theme.divider_color, border_pt=2.0, shape_type=MSO_SHAPE.OVAL,
    )
    set_fill_alpha(halo, 45)

    # Four quadrant cards
    hub_cards = data.get("hub_cards", [])[:4]
    cw = (mw - 0.24) / 2
    ch = 1.38
    quad_pos = [
        (mx + 0.04, my + 0.32),
        (mx + mw - cw - 0.04, my + 0.32),
        (mx + 0.04, my + mh - ch - 0.16),
        (mx + mw - cw - 0.04, my + mh - ch - 0.16),
    ]
    for idx, hc in enumerate(hub_cards):
        qx, qy = quad_pos[idx]
        add_card(
            slide, qx, qy, cw, ch,
            bg=theme.subcard_bg, bg_end=theme.subcard_bg_end, border=theme.subcard_border, border_pt=0.9, radius=0.14,
        )
        # Small top circle icon badge
        b_sz = 0.44
        add_card(
            slide, qx + (cw - b_sz) / 2, qy - 0.16, b_sz, b_sz,
            bg=theme.panel_bg, border=theme.subcard_border, border_pt=0.9, shape_type=MSO_SHAPE.OVAL,
        )
        add_icon_dual_blip(slide, hc.get("icon", "layers"), qx + (cw - 0.28) / 2, qy - 0.08, 0.28, theme.accent_primary)
        add_text_box(
            slide, qx + 0.06, qy + 0.32, cw - 0.12, 0.30, hc.get("title", ""), theme,
            size_pt=11.0, color_hex=theme.subcard_title, bold=True, align=PP_ALIGN.CENTER,
            slot_id=f"{sid}:hub_{idx}:title",
        )
        add_text_box(
            slide, qx + 0.08, qy + 0.64, cw - 0.16, ch - 0.70, hc.get("desc", ""), theme,
            size_pt=9.2, color_hex=theme.body_text, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.TOP,
            slot_id=f"{sid}:hub_{idx}:body",
        )

    # Center core glowing circle on top
    core_d = min(mw * 0.42, 1.72)
    add_card(
        slide, cx - core_d / 2, cy - core_d / 2, core_d, core_d,
        bg=theme.ribbon_bg, bg_end=theme.ribbon_bg_end, grad_angle=135.0,
        border="FFFFFF", border_pt=2.5, shape_type=MSO_SHAPE.OVAL,
    )
    add_icon_dual_blip(slide, data.get("hub_center_icon", "database"), cx - 0.24, cy - 0.50, 0.48, theme.accent_primary)
    add_text_box(
        slide, cx - core_d * 0.42, cy + 0.02, core_d * 0.84, 0.62,
        data.get("hub_center_title", "专业知识库"), theme,
        size_pt=11.5, color_hex=theme.title_color, bold=True, align=PP_ALIGN.CENTER,
        slot_id=f"{sid}:hub_center",
    )

    # --- Col 3: Minimal Laptop UI Mockup + Smart Applications ---
    rx, ry, rw, rh = add_header_capped_panel(
        slide, bx + w_left + w_mid + 2 * gap, by, w_right, bh,
        data.get("right_title", "智能应用（高效研发与生产支持）"), theme,
        icon_name=data.get("right_icon", "laptop"), slot_prefix=f"{sid}:col3",
    )
    # Minimal native vector laptop mockup
    mock_h = 1.78
    scr_w = rw * 0.76
    scr_h = 1.46
    scr_x = rx + (rw - scr_w) / 2
    scr_y = ry + 0.06
    # Outer dark bezel
    add_card(slide, scr_x, scr_y, scr_w, scr_h, bg="1F2937", border="1F2937", radius=0.06)
    # Inner white screen
    add_card(slide, scr_x + 0.09, scr_y + 0.09, scr_w - 0.18, scr_h - 0.18, bg=theme.panel_bg, border=None, radius=0.03)
    # Left blue sidebar inside screen
    sb_w = (scr_w - 0.18) * 0.24
    add_card(slide, scr_x + 0.09, scr_y + 0.09, sb_w, scr_h - 0.18, bg="7B9DF6", border=None, shape_type=MSO_SHAPE.RECTANGLE)
    for bi in range(4):
        add_card(slide, scr_x + 0.16, scr_y + 0.26 + bi * 0.16, sb_w - 0.14, 0.05, bg="DCE7FF", shape_type=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.5)
    # Chat panel header + mock bubbles
    chat_x = scr_x + 0.09 + sb_w + 0.10
    chat_w = scr_w - 0.18 - sb_w - 0.20
    add_text_box(
        slide, chat_x, scr_y + 0.14, chat_w, 0.24,
        data.get("mockup_title", "智能问答助手"), theme,
        size_pt=9.5, color_hex=theme.title_color, bold=True, align=PP_ALIGN.CENTER,
        slot_id=f"{sid}:mockup_title",
    )
    add_card(slide, chat_x + 0.06, scr_y + 0.44, chat_w * 0.65, 0.18, bg="EEF2F8", radius=0.3)
    add_card(slide, chat_x + chat_w * 0.22, scr_y + 0.70, chat_w * 0.74, 0.26, bg="5B82F2", radius=0.25)
    # Input bar
    add_card(slide, chat_x + 0.04, scr_y + scr_h - 0.34, chat_w - 0.08, 0.20, bg=theme.panel_bg, border=theme.accent_primary, border_pt=0.8, radius=0.45)
    # Laptop base
    add_card(slide, scr_x - 0.24, scr_y + scr_h + 0.02, scr_w + 0.48, 0.11, bg="CBD5E1", border="94A3B8", border_pt=0.6, radius=0.35)

    apps = data.get("apps", [])
    n_app = max(1, len(apps))
    a_gap = 0.09
    a_start_y = ry + mock_h
    a_h = (rh - mock_h - (n_app - 1) * a_gap) / n_app
    for idx, ap in enumerate(apps):
        ay = a_start_y + idx * (a_h + a_gap)
        add_card(
            slide, rx, ay, rw, a_h,
            bg=theme.subcard_bg, bg_end=theme.subcard_bg_end, border=theme.subcard_border, border_pt=0.85, radius=0.16,
        )
        isz = min(0.28, a_h * 0.58)
        add_icon_dual_blip(slide, ap.get("icon", "chat"), rx + 0.12, ay + (a_h - isz) / 2, isz, theme.accent_primary)
        add_card(slide, rx + 0.12 + isz + 0.09, ay + a_h * 0.18, 0.015, a_h * 0.64, bg=theme.divider_color, shape_type=MSO_SHAPE.RECTANGLE)
        tx = rx + 0.12 + isz + 0.18
        # Single-line compact bold title + desc
        full = f"{ap.get('title', '')}   {ap.get('desc', '')}".strip()
        # Use two text boxes side by side or stacked depending on height
        if a_h >= 0.62:
            add_text_box(slide, tx, ay + 0.03, rw - (tx - rx) - 0.08, a_h * 0.46, ap.get("title", ""), theme, size_pt=10.5, color_hex=theme.subcard_title, bold=True, slot_id=f"{sid}:app_{idx}:title")
            add_text_box(slide, tx, ay + a_h * 0.48, rw - (tx - rx) - 0.08, a_h * 0.46, ap.get("desc", ""), theme, size_pt=9.0, color_hex=theme.body_text, slot_id=f"{sid}:app_{idx}:body")
        else:
            add_text_box(slide, tx, ay + 0.02, rw - (tx - rx) - 0.08, a_h - 0.04, full, theme, size_pt=9.8, color_hex=theme.subcard_title, bold=True, slot_id=f"{sid}:app_{idx}:title")


# =============================================================================
# L04_THREE_COL_SCIENCE: 01 Challenges | 02 AI4S Route + Charts | 03 Value + Chart (Weiqiao S09-S12)
# =============================================================================
def render_l04_three_col_science(slide, spec: Dict[str, Any], box: Tuple[float, float, float, float], theme: ThemePreset, base_dir: Optional[Path]) -> None:
    sid = spec["id"]
    data = spec.get("data", {})
    bx, by, bw, bh = box
    gap = 0.15
    w_left = bw * 0.245
    w_mid = bw * 0.475
    w_right = bw - w_left - w_mid - 2 * gap

    # --- Col 1: 01 Challenges + Bottom Photo ---
    lx, ly, lw, lh = add_header_capped_panel(
        slide, bx, by, w_left, bh,
        data.get("left_title", "01 问题与挑战"), theme,
        icon_name=data.get("left_icon", "alert"), slot_prefix=f"{sid}:col1",
    )
    challenges = data.get("challenges", [])
    photo_spec = data.get("left_photo")
    photo_h = 1.25 if photo_spec else 0.0
    c_area_h = lh - (photo_h + 0.10 if photo_spec else 0.0)
    n_ch = max(1, len(challenges))
    c_gap = 0.10
    c_h = (c_area_h - (n_ch - 1) * c_gap) / n_ch
    for idx, ch in enumerate(challenges):
        add_icon_divider_subcard(
            slide, lx, ly + idx * (c_h + c_gap), lw, c_h,
            ch.get("title", ""), ch.get("desc", ""), theme,
            icon_name=ch.get("icon", "alert"),
            spotlight=ch.get("spotlight", False),
            slot_prefix=f"{sid}:ch_{idx}", title_pt=10.8, body_pt=9.2,
        )
    if photo_spec:
        add_rounded_photo(
            slide, _resolve_asset(photo_spec.get("path"), base_dir),
            lx, ly + lh - photo_h, lw, photo_h, theme,
            caption=photo_spec.get("caption"), slot_id=f"{sid}:left_photo",
        )

    # --- Col 2: 02 AI4S Technical Route ---
    mx, my, mw, mh = add_header_capped_panel(
        slide, bx + w_left + gap, by, w_mid, bh,
        data.get("center_title", "02 AI4S技术路线"), theme,
        icon_name=data.get("center_icon", "molecule"), slot_prefix=f"{sid}:col2",
    )
    # Top 3-pill fusion strip (A + B + C)
    methods = data.get("methods", [])
    top_h = 0.78
    if methods:
        n_m = len(methods)
        plus_w = 0.22
        m_w = (mw - (n_m - 1) * plus_w) / n_m
        for idx, mt in enumerate(methods):
            px = mx + idx * (m_w + plus_w)
            is_sp = mt.get("spotlight", False)
            add_icon_divider_subcard(
                slide, px, my, m_w, top_h,
                mt.get("title", ""), mt.get("desc", ""), theme,
                icon_name=mt.get("icon", "atom"), spotlight=is_sp,
                slot_prefix=f"{sid}:method_{idx}", title_pt=10.2, body_pt=8.6,
            )
            if idx < n_m - 1:
                add_text_box(
                    slide, px + m_w, my + 0.15, plus_w, top_h - 0.30, "+", theme,
                    size_pt=15.0, color_hex=theme.accent_primary, bold=True, align=PP_ALIGN.CENTER, auto_fit=False,
                )

    center_mode = data.get("center_mode", "io_model")
    mid_y = my + top_h + 0.10
    rem_h = mh - top_h - 0.10

    if center_mode == "io_model":
        # Downward bracket into I/O -> Red Core Model -> Output + Bottom 2 charts
        add_horizontal_bracket(slide, mx + 0.65, mid_y, mw - 1.30, 0.22, theme.accent_primary, pointing="down")
        io_y = mid_y + 0.26
        has_charts = bool(data.get("bottom_charts"))
        io_h = 1.56 if has_charts else rem_h - 0.34
        in_w = mw * 0.31
        out_w = mw * 0.31
        core_w = mw - in_w - out_w - 0.52

        # Left inputs
        inputs = data.get("inputs", [])
        if inputs:
            ig = 0.06
            ih = (io_h - (len(inputs) - 1) * ig) / len(inputs)
            for idx, inp in enumerate(inputs):
                add_icon_divider_subcard(
                    slide, mx, io_y + idx * (ih + ig), in_w, ih,
                    inp.get("title", ""), inp.get("desc", ""), theme,
                    icon_name=inp.get("icon", "sliders"),
                    slot_prefix=f"{sid}:in_{idx}", title_pt=9.6, body_pt=8.4,
                )
        add_flow_arrow(slide, mx + in_w + 0.05, io_y + io_h / 2 - 0.08, 0.16, 0.16, theme.accent_primary, "right")

        # Center red spotlight model card
        core = data.get("core_model", {"title": "协同优化核心模型", "icon": "molecule"})
        cx = mx + in_w + 0.26
        add_card(
            slide, cx, io_y + 0.10, core_w, io_h - 0.20,
            bg=theme.spotlight_bg, border=theme.spotlight_border, border_pt=1.3, radius=0.12,
        )
        add_icon_dual_blip(slide, core.get("icon", "molecule"), cx + (core_w - 0.38) / 2, io_y + 0.24, 0.38, theme.spotlight_border)
        add_text_box(
            slide, cx + 0.08, io_y + 0.68, core_w - 0.16, io_h - 0.90,
            core.get("title", ""), theme, size_pt=11.0, color_hex=theme.spotlight_text, bold=True,
            align=PP_ALIGN.CENTER, slot_id=f"{sid}:core_model",
        )
        add_flow_arrow(slide, cx + core_w + 0.05, io_y + io_h / 2 - 0.08, 0.16, 0.16, theme.accent_primary, "right")

        # Right outputs
        outputs = data.get("outputs", [])
        ox = cx + core_w + 0.26
        if outputs:
            og = 0.06
            oh = (io_h - (len(outputs) - 1) * og) / len(outputs)
            for idx, outp in enumerate(outputs):
                add_icon_divider_subcard(
                    slide, ox, io_y + idx * (oh + og), out_w, oh,
                    outp.get("title", ""), outp.get("desc", ""), theme,
                    icon_name=outp.get("icon", "chart_up"),
                    slot_prefix=f"{sid}:out_{idx}", title_pt=9.6, body_pt=8.4,
                )

        # Bottom scientific charts container (1, 2, or 3 charts/illustrations side-by-side)
        b_charts = data.get("bottom_charts", [])
        if b_charts:
            chy = io_y + io_h + 0.10
            chh = max(1.35, my + mh - chy)
            add_card(slide, mx, chy, mw, chh, bg=theme.panel_bg, border=theme.subcard_border, border_pt=0.85, radius=0.07)
            nc = len(b_charts)
            cw = (mw - 0.16 - (nc - 1) * 0.10) / nc
            for cidx, chs in enumerate(b_charts):
                chx = mx + 0.08 + cidx * (cw + 0.10)
                if chs.get("title"):
                    add_pill_tag(
                        slide, chx + 0.06, chy + 0.06, cw - 0.12, 0.26, chs["title"], theme,
                        bg=theme.pill_blue_bg, text_color=theme.title_color, size_pt=8.4,
                        slot_id=f"{sid}:bchart_{cidx}:title",
                    )
                if chs.get("kind") == "image":
                    add_rounded_photo(
                        slide, _resolve_asset(chs.get("path"), base_dir),
                        chx + 0.04, chy + 0.36, cw - 0.08, chh - 0.42, theme,
                        caption=chs.get("caption"), corner_px=12,
                    )
                else:
                    _add_chart_image(slide, chs, chx, chy + 0.34, cw, chh - 0.38, theme)

    elif center_mode == "visual_funnel":
        # Weiqiao S10 pattern: 2 clean microscopic visuals + 3-step vertical funnel + bottom output ribbon
        out_h = 0.44 if data.get("bottom_output_bar") else 0.0
        main_h = rem_h - (out_h + 0.12 if out_h else 0.0)
        vis_list = data.get("visual_panels", [])
        funnel = data.get("funnel_steps", [])
        vis_w = mw * 0.68
        fun_w = mw - vis_w - 0.14
        if vis_list:
            vw = (vis_w - (len(vis_list) - 1) * 0.10) / len(vis_list)
            for vidx, vp in enumerate(vis_list):
                vx = mx + vidx * (vw + 0.10)
                add_card(slide, vx, mid_y, vw, main_h, bg=theme.panel_bg, border=theme.subcard_border, border_pt=0.85, radius=0.08)
                add_rounded_photo(
                    slide, _resolve_asset(vp.get("path"), base_dir),
                    vx + 0.05, mid_y + 0.05, vw - 0.10, main_h - 0.42, theme,
                    caption=None, corner_px=14,
                )
                add_text_box(
                    slide, vx + 0.04, mid_y + main_h - 0.34, vw - 0.08, 0.30,
                    vp.get("caption", ""), theme, size_pt=9.2, color_hex=theme.title_color, bold=True, align=PP_ALIGN.CENTER,
                    slot_id=f"{sid}:vis_{vidx}:cap",
                )
        if funnel:
            fx = mx + vis_w + 0.14
            nf = len(funnel)
            arr_gap = 0.24
            fh = (main_h - (nf - 1) * arr_gap) / nf
            for fidx, fst in enumerate(funnel):
                fy = mid_y + fidx * (fh + arr_gap)
                is_sp = fst.get("spotlight", False)
                add_card(
                    slide, fx, fy, fun_w, fh,
                    bg=theme.spotlight_bg if is_sp else theme.subcard_bg,
                    border=theme.spotlight_border if is_sp else theme.subcard_border, border_pt=1.0, radius=0.14,
                )
                add_text_box(
                    slide, fx + 0.06, fy + 0.06, fun_w - 0.12, fh * 0.46,
                    fst.get("title", ""), theme, size_pt=11.0,
                    color_hex=theme.spotlight_text if is_sp else theme.title_color, bold=True, align=PP_ALIGN.CENTER,
                    slot_id=f"{sid}:fun_{fidx}:title",
                )
                add_text_box(
                    slide, fx + 0.06, fy + fh * 0.50, fun_w - 0.12, fh * 0.44,
                    fst.get("desc", ""), theme, size_pt=9.0, color_hex=theme.body_text, align=PP_ALIGN.CENTER,
                    slot_id=f"{sid}:fun_{fidx}:desc",
                )
                if fidx < nf - 1:
                    add_flow_arrow(slide, fx + fun_w / 2 - 0.07, fy + fh + 0.04, 0.14, 0.16, theme.accent_primary, "down")
        if data.get("bottom_output_bar"):
            add_pill_tag(
                slide, mx, mid_y + main_h + 0.12, mw, out_h, data["bottom_output_bar"], theme,
                bg=theme.ribbon_bg, text_color=theme.title_color, border=theme.subcard_border, size_pt=9.8,
                slot_id=f"{sid}:bottom_output_bar",
            )

    elif center_mode == "charts_only":
        # Weiqiao S12 pattern: 3 top method cards + large multi-chart scientific showcase below
        b_charts = data.get("bottom_charts", [])
        if b_charts:
            chy = mid_y + 0.04
            chh = rem_h - 0.04
            add_card(slide, mx, chy, mw, chh, bg=theme.panel_bg, border=theme.subcard_border, border_pt=0.85, radius=0.08)
            nc = len(b_charts)
            cw = (mw - 0.18 - (nc - 1) * 0.10) / nc
            for cidx, chs in enumerate(b_charts):
                chx = mx + 0.09 + cidx * (cw + 0.10)
                if chs.get("title"):
                    add_pill_tag(
                        slide, chx + 0.04, chy + 0.08, cw - 0.08, 0.42, chs["title"], theme,
                        bg=theme.pill_blue_bg, text_color=theme.title_color, size_pt=8.8,
                        slot_id=f"{sid}:bchart_{cidx}:title",
                    )
                if chs.get("kind") == "image":
                    add_rounded_photo(
                        slide, _resolve_asset(chs.get("path"), base_dir),
                        chx + 0.04, chy + 0.56, cw - 0.08, chh - 0.64, theme,
                        caption=None, corner_px=12,
                    )
                else:
                    _add_chart_image(slide, chs, chx, chy + 0.54, cw, chh - 0.60, theme)

    elif center_mode == "evolution_metrics":
        # Weiqiao S11 pattern: Middle-left 3-stage visual + Middle-right key metrics checklist + Bottom input->output bar
        top_box_h = rem_h * 0.63
        bot_box_h = rem_h - top_box_h - 0.12
        left_sub_w = mw * 0.62
        right_sub_w = mw - left_sub_w - 0.12

        # Left stage evolution box
        evo = data.get("evolution", {})
        add_card(slide, mx, mid_y, left_sub_w, top_box_h, bg=theme.panel_bg, border=theme.subcard_border, border_pt=0.9, radius=0.08)
        if evo.get("title"):
            add_text_box(
                slide, mx + 0.10, mid_y + 0.06, left_sub_w - 0.20, 0.26, evo["title"], theme,
                size_pt=9.5, color_hex=theme.muted_text, bold=True, slot_id=f"{sid}:evo:title",
            )
        stages = evo.get("stages", [])
        if stages:
            ns = len(stages)
            sw = (left_sub_w - 0.24 - (ns - 1) * 0.24) / ns
            for sidx, stg in enumerate(stages):
                sx = mx + 0.12 + sidx * (sw + 0.24)
                # Stylized native circle cluster graphic representing micro-evolution
                gy = mid_y + 0.42
                gh = top_box_h - 0.96
                circ_d = min(sw * 0.72, gh * 0.85)
                c_bg = add_card(
                    slide, sx + (sw - circ_d) / 2, gy + (gh - circ_d) / 2, circ_d, circ_d,
                    bg=theme.ribbon_bg, bg_end="C9DCFF", grad_angle=135.0, border=theme.subcard_border, border_pt=0.8,
                    shape_type=MSO_SHAPE.OVAL,
                )
                _ = c_bg
                add_icon_dual_blip(
                    slide, stg.get("icon", "crystal"),
                    sx + (sw - 0.38) / 2, gy + (gh - 0.38) / 2, 0.38, theme.accent_primary,
                )
                add_pill_tag(
                    slide, sx + 0.04, mid_y + top_box_h - 0.38, sw - 0.08, 0.28,
                    stg.get("label", ""), theme, bg=theme.pill_blue_bg, text_color=theme.title_color, size_pt=9.5,
                    slot_id=f"{sid}:evo_stage_{sidx}",
                )
                if sidx < ns - 1:
                    add_flow_arrow(slide, sx + sw + 0.04, gy + gh / 2 - 0.07, 0.16, 0.14, theme.accent_primary, "right")

        # Right metrics checklist box
        m_box = data.get("metrics_box", {})
        rx2 = mx + left_sub_w + 0.12
        add_card(slide, rx2, mid_y, right_sub_w, top_box_h, bg=theme.subcard_bg, border=theme.subcard_border, border_pt=0.9, radius=0.08)
        add_pill_tag(
            slide, rx2 + 0.08, mid_y + 0.08, right_sub_w - 0.16, 0.30,
            m_box.get("title", "预测关键指标"), theme, bg=theme.header_bg, text_color="FFFFFF", size_pt=9.8,
            slot_id=f"{sid}:metrics_title",
        )
        m_items = m_box.get("items", [])
        if m_items:
            mh_item = (top_box_h - 0.48) / len(m_items)
            for midx, mi in enumerate(m_items):
                iy = mid_y + 0.44 + midx * mh_item
                add_icon_dual_blip(slide, "check_square", rx2 + 0.10, iy + (mh_item - 0.20) / 2, 0.20, theme.accent_primary)
                add_text_box(
                    slide, rx2 + 0.35, iy, right_sub_w - 0.42, mh_item, mi, theme,
                    size_pt=9.5, color_hex=theme.body_text, bold=False, slot_id=f"{sid}:metric_{midx}",
                )

        # Bottom Input -> Output strip
        by2 = mid_y + top_box_h + 0.12
        in_strip = data.get("bottom_input", {})
        out_strip = data.get("bottom_output", {})
        iw2 = mw * 0.47
        ow2 = mw - iw2 - 0.30
        add_card(slide, mx, by2, iw2, bot_box_h, bg=theme.subcard_bg, border=theme.subcard_border, border_pt=0.9, radius=0.10)
        add_pill_tag(slide, mx + 0.24, by2 + 0.08, iw2 - 0.48, 0.26, in_strip.get("title", "输入（工艺参数）"), theme, bg=theme.header_bg, text_color="FFFFFF", size_pt=9.2)
        in_tags = in_strip.get("items", [])
        if in_tags:
            tw_tag = (iw2 - 0.20 - (len(in_tags) - 1) * 0.06) / len(in_tags)
            for tidx, tg in enumerate(in_tags):
                tx = mx + 0.10 + tidx * (tw_tag + 0.06)
                ty = by2 + 0.40
                th = bot_box_h - 0.48
                add_card(slide, tx, ty, tw_tag, th, bg=theme.panel_bg, border=theme.subcard_border, border_pt=0.7, radius=0.12)
                if isinstance(tg, dict):
                    add_icon_dual_blip(slide, tg.get("icon", "sliders"), tx + (tw_tag - 0.24) / 2, ty + 0.06, 0.24, theme.accent_primary)
                    add_text_box(slide, tx + 0.02, ty + th - 0.28, tw_tag - 0.04, 0.25, tg.get("label", ""), theme, size_pt=9.0, color_hex=theme.title_color, bold=True, align=PP_ALIGN.CENTER, slot_id=f"{sid}:bin_{tidx}")
                else:
                    add_text_box(slide, tx + 0.02, ty + 0.04, tw_tag - 0.04, th - 0.08, str(tg), theme, size_pt=9.0, color_hex=theme.title_color, bold=True, align=PP_ALIGN.CENTER, slot_id=f"{sid}:bin_{tidx}")

        add_flow_arrow(slide, mx + iw2 + 0.07, by2 + bot_box_h / 2 - 0.08, 0.16, 0.16, theme.accent_primary, "right")

        ox2 = mx + iw2 + 0.30
        add_card(slide, ox2, by2, ow2, bot_box_h, bg=theme.subcard_bg, border=theme.subcard_border, border_pt=0.9, radius=0.10)
        add_pill_tag(slide, ox2 + 0.20, by2 + 0.08, ow2 - 0.40, 0.26, out_strip.get("title", "输出（指标预测与优化建议）"), theme, bg=theme.header_bg, text_color="FFFFFF", size_pt=9.2)
        add_icon_divider_subcard(
            slide, ox2 + 0.10, by2 + 0.40, ow2 - 0.20, bot_box_h - 0.48,
            out_strip.get("headline", ""), out_strip.get("desc", ""), theme,
            icon_name=out_strip.get("icon", "clipboard"),
            slot_prefix=f"{sid}:bout", title_pt=9.6, body_pt=8.6,
        )

    else:
        # Generic pipeline_cards + optional bottom chart
        cards = data.get("pipeline_cards", [])
        b_chart = data.get("bottom_chart")
        ch_h = 1.65 if b_chart else 0.0
        card_area_h = rem_h - (ch_h + 0.10 if b_chart else 0.0)
        nc = max(1, len(cards))
        cg = 0.09
        ch = (card_area_h - (nc - 1) * cg) / nc
        for idx, pc in enumerate(cards):
            add_icon_divider_subcard(
                slide, mx, mid_y + idx * (ch + cg), mw, ch,
                pc.get("title", ""), pc.get("desc", ""), theme,
                icon_name=pc.get("icon", "layers"), spotlight=pc.get("spotlight", False),
                slot_prefix=f"{sid}:pipe_{idx}", title_pt=10.5, body_pt=9.2,
            )
        if b_chart:
            _add_chart_image(slide, b_chart, mx + 0.10, mid_y + card_area_h + 0.10, mw - 0.20, ch_h, theme)

    # --- Col 3: 03 Application Value + Scientific Chart / Compare Photos ---
    rx, ry, rw, rh = add_header_capped_panel(
        slide, bx + w_left + w_mid + 2 * gap, by, w_right, bh,
        data.get("right_title", "03 应用价值（示意）"), theme,
        icon_name=data.get("right_icon", "chart_bar"), slot_prefix=f"{sid}:col3",
    )
    r_chart = data.get("right_chart")
    r_photos = data.get("right_compare_photos")
    values = data.get("values", [])
    r_groups = data.get("right_groups", [])
    val_h = 0.48
    val_gap = 0.09
    vals_total_h = len(values) * val_h + max(0, len(values) - 1) * val_gap

    if r_groups:
        # Weiqiao S12 pattern: 2 grouped checklist cards + optional bottom compare photos
        cmp_h = 1.48 if r_photos else 0.0
        grp_area_h = rh - (cmp_h + 0.12 if r_photos else 0.0)
        ng = len(r_groups)
        gg = 0.12
        gh = (grp_area_h - (ng - 1) * gg) / ng
        for gidx, grp in enumerate(r_groups):
            gy = ry + gidx * (gh + gg)
            is_sp = grp.get("spotlight", False)
            add_card(
                slide, rx, gy, rw, gh,
                bg=theme.spotlight_bg if is_sp else theme.subcard_bg,
                border=theme.spotlight_border if is_sp else theme.subcard_border, border_pt=0.95, radius=0.10,
            )
            ic_c = theme.spotlight_border if is_sp else theme.accent_primary
            add_icon_dual_blip(slide, grp.get("icon", "target"), rx + 0.14, gy + 0.10, 0.24, ic_c)
            add_text_box(
                slide, rx + 0.44, gy + 0.08, rw - 0.54, 0.28, grp.get("title", ""), theme,
                size_pt=11.0, color_hex=theme.spotlight_text if is_sp else theme.title_color, bold=True,
                slot_id=f"{sid}:rgrp_{gidx}:title",
            )
            g_items = grp.get("items", [])
            if g_items:
                ih_g = (gh - 0.44) / len(g_items)
                for iidx, gi in enumerate(g_items):
                    iy = gy + 0.40 + iidx * ih_g
                    add_icon_dual_blip(slide, "check_square", rx + 0.16, iy + (ih_g - 0.18) / 2, 0.18, theme.accent_primary)
                    add_text_box(
                        slide, rx + 0.40, iy, rw - 0.48, ih_g, gi, theme,
                        size_pt=9.2, color_hex=theme.body_text, slot_id=f"{sid}:rgrp_{gidx}_it_{iidx}",
                    )
        val_start_y = ry + grp_area_h + 0.12
    elif r_chart:
        ch_card_h = max(1.6, rh - vals_total_h - 0.14)
        add_card(slide, rx, ry, rw, ch_card_h, bg=theme.panel_bg, border=theme.subcard_border, border_pt=0.9, radius=0.08)
        if r_chart.get("title"):
            add_pill_tag(
                slide, rx + 0.18, ry + 0.08, rw - 0.36, 0.28, r_chart["title"], theme,
                bg=theme.pill_blue_bg, text_color=theme.title_color, size_pt=9.5,
                slot_id=f"{sid}:rchart:title",
            )
        _add_chart_image(slide, r_chart, rx + 0.06, ry + 0.38, rw - 0.12, ch_card_h - 0.44, theme)
        val_start_y = ry + ch_card_h + 0.12
    else:
        val_start_y = ry

    for idx, val in enumerate(values):
        vy = val_start_y + idx * (val_h + val_gap)
        add_card(
            slide, rx, vy, rw, val_h,
            bg=theme.subcard_bg, bg_end=theme.subcard_bg_end, border=theme.subcard_border, border_pt=0.9, radius=0.18,
        )
        ic = val.get("icon", "check_square") if isinstance(val, dict) else "check_square"
        txt = val.get("title", "") if isinstance(val, dict) else str(val)
        add_icon_dual_blip(slide, ic, rx + 0.16, vy + (val_h - 0.24) / 2, 0.24, theme.accent_primary)
        add_text_box(
            slide, rx + 0.50, vy + 0.03, rw - 0.58, val_h - 0.06, txt, theme,
            size_pt=11.5, color_hex=theme.title_color, bold=True,
            slot_id=f"{sid}:val_{idx}",
        )

    if r_photos:
        py = ry + rh - 1.46
        ph_img = 1.06
        pw = (rw - 0.26) / 2
        for pidx, rp in enumerate(r_photos[:2]):
            px = rx + pidx * (pw + 0.26)
            add_rounded_photo(
                slide, _resolve_asset(rp.get("path"), base_dir),
                px, py, pw, ph_img, theme, caption=None, corner_px=14,
            )
            add_pill_tag(
                slide, px, py + ph_img + 0.06, pw, 0.26, rp.get("caption", ""), theme,
                bg=theme.pill_blue_bg, text_color=theme.title_color, size_pt=8.5,
                slot_id=f"{sid}:rcmp_{pidx}",
            )
        add_flow_arrow(slide, rx + pw + 0.05, py + ph_img / 2 - 0.07, 0.16, 0.14, theme.accent_primary, "right")


# =============================================================================
# L05_LAYERED_CLOSED_LOOP: Dry/Wet Closed-Loop Layered Architecture (FDE S03 & Rongbai S02)
# =============================================================================
def render_l05_layered_closed_loop(slide, spec: Dict[str, Any], box: Tuple[float, float, float, float], theme: ThemePreset, base_dir: Optional[Path]) -> None:
    sid = spec["id"]
    data = spec.get("data", {})
    bx, by, bw, bh = box
    gap = 0.24
    side_w = bw * 0.23
    mid_w = bw - 2 * side_w - 2 * gap

    # Top & bottom loop banners
    loop_top = data.get("loop_label", "干湿闭环")
    banner_h = 0.32
    add_pill_tag(slide, bx + bw / 2 - 1.0, by, 2.0, banner_h, loop_top, theme, bg=theme.header_bg, text_color="FFFFFF", size_pt=10.5)
    body_y = by + banner_h + 0.12
    body_h = bh - banner_h - 0.12

    # Left dry-lab panel
    lx, ly, lw, lh = add_header_capped_panel(
        slide, bx, body_y, side_w, body_h,
        data.get("left_title", "干实验：理论计算/模拟"), theme,
        icon_name=data.get("left_icon", "atom"), slot_prefix=f"{sid}:left",
    )
    l_items = data.get("left_items", [])
    if l_items:
        ig = 0.10
        ih = (lh - (len(l_items) - 1) * ig) / len(l_items)
        for idx, it in enumerate(l_items):
            add_icon_divider_subcard(
                slide, lx, ly + idx * (ih + ig), lw, ih,
                it.get("title", ""), it.get("desc", ""), theme,
                icon_name=it.get("icon", "layers"), slot_prefix=f"{sid}:litem_{idx}", title_pt=10.0, body_pt=8.8,
            )

    # Center stacked layers (graduated blue -> teal -> green -> deep navy)
    layer_palette = ["0D3BC7", "1954D9", "1B79C9", "1B9A9E", "338B5A", "4E8B45", "12418A"]
    layers = data.get("layers", [])
    mx = bx + side_w + gap
    if layers:
        nl = len(layers)
        lg = 0.08
        l_h = (body_h - (nl - 1) * lg) / nl
        for idx, ly_item in enumerate(layers):
            yy = body_y + idx * (l_h + lg)
            col = ly_item.get("color") or layer_palette[idx % len(layer_palette)]
            add_card(slide, mx, yy, mid_w, l_h, bg=col, border=None, radius=0.14)
            # Number badge
            num_d = min(0.32, l_h * 0.56)
            nb = add_card(slide, mx + 0.14, yy + (l_h - num_d) / 2, num_d, num_d, bg=col, border="FFFFFF", border_pt=1.0, shape_type=MSO_SHAPE.OVAL)
            set_text_frame(nb, str(ly_item.get("num", nl - idx)), theme, size_pt=9.5, color_hex="FFFFFF", bold=True, align=PP_ALIGN.CENTER, auto_fit=False)
            # Icon
            isz = min(0.30, l_h * 0.55)
            add_icon_dual_blip(slide, ly_item.get("icon", "layers"), mx + 0.56, yy + (l_h - isz) / 2, isz, "FFFFFF")
            # Layer name
            add_text_box(
                slide, mx + 0.96, yy + 0.04, 1.55, l_h - 0.08, ly_item.get("title", ""), theme,
                size_pt=12.0, color_hex="FFFFFF", bold=True, slot_id=f"{sid}:layer_{idx}:title",
            )
            # Layer details
            add_text_box(
                slide, mx + 2.55, yy + 0.04, mid_w - 2.68, l_h - 0.08, ly_item.get("desc", ""), theme,
                size_pt=9.8, color_hex="F1F5FF", bold=False, slot_id=f"{sid}:layer_{idx}:desc",
            )

    # Right wet-lab panel (mint/green tint border accent)
    rx, ry, rw, rh = add_header_capped_panel(
        slide, bx + side_w + mid_w + 2 * gap, body_y, side_w, body_h,
        data.get("right_title", "湿实验：实验验证/表征"), theme,
        icon_name=data.get("right_icon", "flask"), slot_prefix=f"{sid}:right",
    )
    r_items = data.get("right_items", [])
    if r_items:
        ig = 0.10
        ih = (rh - (len(r_items) - 1) * ig) / len(r_items)
        for idx, it in enumerate(r_items):
            add_icon_divider_subcard(
                slide, rx, ry + idx * (ih + ig), rw, ih,
                it.get("title", ""), it.get("desc", ""), theme,
                icon_name=it.get("icon", "flask"), slot_prefix=f"{sid}:ritem_{idx}", title_pt=10.0, body_pt=8.8,
            )


# =============================================================================
# L06_CARD_MATRIX: Optional Flow Strip + 2x2 / 1x4 / 2x3 Numbered Card Matrix (FDE S11 & Alumina S04)
# =============================================================================
def render_l06_card_matrix(slide, spec: Dict[str, Any], box: Tuple[float, float, float, float], theme: ThemePreset, base_dir: Optional[Path]) -> None:
    sid = spec["id"]
    data = spec.get("data", {})
    bx, by, bw, bh = box
    cur_y = by

    # Optional horizontal top flow bar (Alumina S04 signature)
    flow = data.get("flow_steps", [])
    if flow:
        fh = 1.05
        add_card(slide, bx, cur_y, bw, fh, bg=theme.panel_bg, border=theme.panel_border, border_pt=0.9, radius=0.08)
        nf = len(flow)
        ag = 0.22
        fw = (bw - 0.30 - (nf - 1) * ag) / nf
        for idx, fs in enumerate(flow):
            fx = bx + 0.15 + idx * (fw + ag)
            add_card(slide, fx, cur_y + 0.14, fw, fh - 0.28, bg=theme.subcard_bg, border=theme.subcard_border, border_pt=0.8, radius=0.10)
            add_text_box(slide, fx + 0.10, cur_y + 0.18, fw - 0.20, 0.26, fs.get("title", ""), theme, size_pt=10.5, color_hex=theme.accent_primary, bold=True, slot_id=f"{sid}:flow_{idx}:title")
            add_text_box(slide, fx + 0.10, cur_y + 0.44, fw - 0.20, fh - 0.62, fs.get("desc", ""), theme, size_pt=9.0, color_hex=theme.body_text, slot_id=f"{sid}:flow_{idx}:desc")
            if idx < nf - 1:
                add_flow_arrow(slide, fx + fw + 0.04, cur_y + fh / 2 - 0.06, 0.14, 0.12, theme.accent_primary, "right")
        cur_y += fh + 0.18

    cards = data.get("cards", [])
    cols = data.get("columns", 2 if len(cards) <= 4 else 3)
    rows = max(1, (len(cards) + cols - 1) // cols)
    rem_h = (by + bh) - cur_y
    gx, gy = 0.18, 0.18
    cw = (bw - (cols - 1) * gx) / cols
    ch = (rem_h - (rows - 1) * gy) / rows

    for idx, card in enumerate(cards):
        r = idx // cols
        c = idx % cols
        cx = bx + c * (cw + gx)
        cy = cur_y + r * (ch + gy)
        is_sp = card.get("spotlight", False)
        add_card(
            slide, cx, cy, cw, ch,
            bg=theme.spotlight_bg if is_sp else theme.subcard_bg,
            bg_end=theme.spotlight_bg if is_sp else theme.subcard_bg_end,
            border=theme.spotlight_border if is_sp else theme.subcard_border,
            border_pt=1.0, radius=0.07,
        )
        # FDE S11 numbered badge (01..06)
        badge_bg = theme.spotlight_border if is_sp else theme.accent_primary
        b_sh = add_card(slide, cx + 0.16, cy + 0.16, 0.36, 0.28, bg=badge_bg, radius=0.25)
        set_text_frame(b_sh, card.get("badge", f"{idx + 1:02d}"), theme, size_pt=9.5, color_hex="FFFFFF", bold=True, align=PP_ALIGN.CENTER, auto_fit=False)

        add_text_box(
            slide, cx + 0.60, cy + 0.14, cw - 0.76, 0.34, card.get("title", ""), theme,
            size_pt=12.5, color_hex=theme.spotlight_text if is_sp else theme.title_color, bold=True,
            slot_id=f"{sid}:card_{idx}:title",
        )
        add_text_box(
            slide, cx + 0.16, cy + 0.56, cw - 0.32, ch - 0.96, card.get("desc", ""), theme,
            size_pt=10.2, color_hex=theme.body_text, valign=MSO_ANCHOR.TOP, line_spacing=1.22,
            slot_id=f"{sid}:card_{idx}:body",
        )
        # Optional bottom tags (Rongbai / Alumina signature)
        tags = card.get("tags", [])
        if tags:
            tx = cx + 0.16
            for tidx, tg in enumerate(tags[:4]):
                tw = min(1.45, max(0.72, len(tg) * 0.13 + 0.24))
                if tx + tw > cx + cw - 0.12:
                    break
                add_pill_tag(
                    slide, tx, cy + ch - 0.34, tw, 0.24, tg, theme,
                    bg=theme.pill_mint_bg if tidx % 2 else theme.pill_blue_bg,
                    text_color=theme.pill_mint_text if tidx % 2 else theme.pill_blue_text,
                    size_pt=8.5,
                )
                tx += tw + 0.08


# =============================================================================
# L07_CASE_STUDY: FDE Native Standard Case Study (Background + Capabilities + Chevron + Orange KPIs)
# =============================================================================
def render_l07_case_study(slide, spec: Dict[str, Any], box: Tuple[float, float, float, float], theme: ThemePreset, base_dir: Optional[Path]) -> None:
    sid = spec["id"]
    data = spec.get("data", {})
    bx, by, bw, bh = box
    kpi_h = 0.72
    chev_h = 0.72
    top_h = bh - kpi_h - chev_h - 0.32

    gap = 0.16
    w1 = bw * 0.26
    w2 = bw * 0.48
    w3 = bw - w1 - w2 - 2 * gap

    # Panel 1: Project Background
    x1, y1, iw1, ih1 = add_header_capped_panel(
        slide, bx, by, w1, top_h,
        data.get("bg_title", "项目背景与目标"), theme, icon_name="target", slot_prefix=f"{sid}:bg",
    )
    add_text_box(
        slide, x1, y1, iw1, ih1, data.get("background", ""), theme,
        size_pt=10.5, color_hex=theme.body_text, valign=MSO_ANCHOR.TOP, line_spacing=1.25,
        slot_id=f"{sid}:bg_body",
    )

    # Panel 2: 2x2 Core Capabilities (FDE S11 exact craft)
    x2, y2, iw2, ih2 = add_header_capped_panel(
        slide, bx + w1 + gap, by, w2, top_h,
        data.get("cap_title", "核心落地能力"), theme, icon_name="layers", slot_prefix=f"{sid}:cap",
    )
    caps = data.get("capabilities", [])[:4]
    if caps:
        cw = (iw2 - 0.12) / 2
        ch = (ih2 - 0.12) / 2
        for idx, cp in enumerate(caps):
            cx = x2 + (idx % 2) * (cw + 0.12)
            cy = y2 + (idx // 2) * (ch + 0.12)
            add_card(slide, cx, cy, cw, ch, bg=theme.subcard_bg, border=theme.subcard_border, border_pt=0.8, radius=0.08)
            b = add_card(slide, cx + 0.10, cy + 0.10, 0.30, 0.22, bg=theme.accent_primary, radius=0.25)
            set_text_frame(b, f"{idx + 1:02d}", theme, size_pt=8.5, color_hex="FFFFFF", bold=True, align=PP_ALIGN.CENTER, auto_fit=False)
            add_text_box(slide, cx + 0.46, cy + 0.08, cw - 0.54, 0.26, cp.get("title", ""), theme, size_pt=10.5, color_hex=theme.title_color, bold=True, slot_id=f"{sid}:cap_{idx}:title")
            add_text_box(slide, cx + 0.10, cy + 0.38, cw - 0.20, ch - 0.44, cp.get("desc", ""), theme, size_pt=9.0, color_hex=theme.body_text, valign=MSO_ANCHOR.TOP, slot_id=f"{sid}:cap_{idx}:desc")

    # Panel 3: Client Deliverables / Photo
    x3, y3, iw3, ih3 = add_header_capped_panel(
        slide, bx + w1 + w2 + 2 * gap, by, w3, top_h,
        data.get("outcome_title", "客户最终获得"), theme, icon_name="check_circle", slot_prefix=f"{sid}:out",
    )
    outcomes = data.get("outcomes", [])
    if outcomes:
        oh = (ih3 - (len(outcomes) - 1) * 0.10) / len(outcomes)
        for idx, oc in enumerate(outcomes):
            add_icon_divider_subcard(
                slide, x3, y3 + idx * (oh + 0.10), iw3, oh,
                oc.get("title", ""), oc.get("desc", ""), theme,
                icon_name=oc.get("icon", "check_square"), slot_prefix=f"{sid}:out_{idx}", title_pt=10.2, body_pt=8.8,
            )

    # Middle Chevron landing path (FDE S10-13 signature)
    chev_y = by + top_h + 0.14
    steps = data.get("chevron_steps", [])
    if steps:
        ns = len(steps)
        sw = (bw - (ns - 1) * 0.04) / ns
        for idx, st in enumerate(steps):
            sx = bx + idx * (sw + 0.04)
            sh = add_card(slide, sx, chev_y, sw, chev_h, bg=theme.kpi_bg, border=theme.subcard_border, border_pt=0.6, shape_type=MSO_SHAPE.CHEVRON)
            _ = sh
            lbl = st.get("title", "") if isinstance(st, dict) else str(st)
            sub = st.get("desc", "") if isinstance(st, dict) else ""
            txt = f"{lbl}\n{sub}".strip()
            add_text_box(
                slide, sx + 0.16, chev_y + 0.04, sw - 0.30, chev_h - 0.08, txt, theme,
                size_pt=9.2, color_hex=theme.title_color, bold=True, align=PP_ALIGN.CENTER,
                slot_id=f"{sid}:chev_{idx}",
            )

    # Bottom Orange KPI highlight bar (FDE native signature)
    kpi_y = chev_y + chev_h + 0.14
    kpis = data.get("kpis", [])
    if kpis:
        nk = len(kpis)
        kw = (bw - (nk - 1) * 0.16) / nk
        for idx, kp in enumerate(kpis):
            kx = bx + idx * (kw + 0.16)
            add_card(slide, kx, kpi_y, kw, kpi_h, bg=theme.kpi_bg, border=None, radius=0.14)
            add_text_box(
                slide, kx + 0.12, kpi_y + 0.04, kw - 0.24, 0.38,
                kp.get("value", ""), theme, size_pt=18.0, color_hex=theme.kpi_value, bold=True, align=PP_ALIGN.CENTER,
                slot_id=f"{sid}:kpi_{idx}:val",
            )
            add_text_box(
                slide, kx + 0.12, kpi_y + 0.40, kw - 0.24, 0.28,
                kp.get("label", ""), theme, size_pt=10.0, color_hex=theme.title_color, bold=True, align=PP_ALIGN.CENTER,
                slot_id=f"{sid}:kpi_{idx}:lbl",
            )


# =============================================================================
# L08_ROADMAP_DELIVERABLES: Pilot Suggestions + 4-Stage Path + Coop + Deliverables (Weiqiao S13)
# =============================================================================
def render_l08_roadmap_deliverables(slide, spec: Dict[str, Any], box: Tuple[float, float, float, float], theme: ThemePreset, base_dir: Optional[Path]) -> None:
    sid = spec["id"]
    data = spec.get("data", {})
    bx, by, bw, bh = box
    gap = 0.20
    left_w = bw * 0.42
    right_w = bw - left_w - gap

    # --- Left Panel: Initial Pilot Suggestions ---
    lx, ly, lw, lh = add_header_capped_panel(
        slide, bx, by, left_w, bh,
        data.get("left_title", "首期试点建议"), theme,
        icon_name=data.get("left_icon", "factory"), slot_prefix=f"{sid}:left",
    )
    pilots = data.get("pilots", [])
    note = data.get("left_note")
    note_h = 0.32 if note else 0.0
    p_area_h = lh - (note_h + 0.08 if note else 0.0)
    np_cnt = max(1, len(pilots))
    pg = 0.12
    ph = (p_area_h - (np_cnt - 1) * pg) / np_cnt
    for idx, pl in enumerate(pilots):
        py = ly + idx * (ph + pg)
        is_sp = pl.get("spotlight", False)
        bd = theme.spotlight_border if is_sp else theme.subcard_border
        ic_col = theme.spotlight_border if is_sp else theme.accent_primary
        add_card(slide, lx, py, lw, ph, bg=theme.subcard_bg, bg_end=theme.subcard_bg_end, border=bd, border_pt=0.95, radius=0.10)
        # Left large icon + divider
        add_icon_dual_blip(slide, pl.get("icon", "database"), lx + 0.18, py + (ph - 0.42) / 2, 0.42, ic_col)
        add_card(slide, lx + 0.74, py + 0.14, 0.015, ph - 0.28, bg=theme.divider_color, shape_type=MSO_SHAPE.RECTANGLE)
        tx = lx + 0.88
        tw = lw - 0.98
        add_text_box(slide, tx, py + 0.06, tw, 0.30, pl.get("title", ""), theme, size_pt=12.0, color_hex=theme.title_color, bold=True, slot_id=f"{sid}:pilot_{idx}:title")
        add_text_box(slide, tx, py + 0.36, tw, ph - 0.74, pl.get("desc", ""), theme, size_pt=9.6, color_hex=theme.body_text, valign=MSO_ANCHOR.TOP, slot_id=f"{sid}:pilot_{idx}:desc")
        if pl.get("goal"):
            add_pill_tag(
                slide, tx, py + ph - 0.34, tw, 0.26, f"✓  {pl['goal']}", theme,
                bg=theme.pill_blue_bg, text_color=theme.title_color, size_pt=9.0, bold=False,
                slot_id=f"{sid}:pilot_{idx}:goal",
            )
    if note:
        add_text_box(slide, lx + 0.06, ly + lh - note_h, lw - 0.12, note_h, f"ⓘ  {note}", theme, size_pt=9.2, color_hex=theme.muted_text, slot_id=f"{sid}:left_note")

    # --- Right Panel: 4-Stage Path + Coop Modes + Deliverables ---
    rx, ry, rw, rh = add_header_capped_panel(
        slide, bx + left_w + gap, by, right_w, bh,
        data.get("right_title", "实施路径建议"), theme,
        icon_name=data.get("right_icon", "target"), slot_prefix=f"{sid}:right",
    )
    # 1) 4-stage cards row
    stages = data.get("stages", [])
    st_h = rh * 0.36
    if stages:
        ns = len(stages)
        ag = 0.22
        sw = (rw - (ns - 1) * ag) / ns
        for idx, st in enumerate(stages):
            sx = rx + idx * (sw + ag)
            is_sp = st.get("spotlight", False)
            add_card(
                slide, sx, ry, sw, st_h,
                bg=theme.spotlight_bg if is_sp else theme.subcard_bg,
                border=theme.spotlight_border if is_sp else theme.subcard_border, border_pt=0.95, radius=0.10,
            )
            add_pill_tag(
                slide, sx + 0.14, ry + 0.10, sw - 0.28, 0.26, st.get("phase", f"阶段{idx + 1}"), theme,
                bg=theme.accent_secondary, text_color="FFFFFF", size_pt=9.5,
                slot_id=f"{sid}:stage_{idx}:phase",
            )
            add_icon_dual_blip(
                slide, st.get("icon", "layers"),
                sx + (sw - 0.34) / 2, ry + 0.44, 0.34,
                theme.spotlight_border if is_sp else theme.accent_primary,
            )
            add_text_box(
                slide, sx + 0.06, ry + 0.84, sw - 0.12, st_h - 0.90, st.get("title", ""), theme,
                size_pt=10.5, color_hex=theme.spotlight_text if is_sp else theme.title_color, bold=True, align=PP_ALIGN.CENTER,
                slot_id=f"{sid}:stage_{idx}:title",
            )
            if idx < ns - 1:
                add_flow_arrow(slide, sx + sw + 0.04, ry + st_h / 2 - 0.07, 0.14, 0.14, theme.accent_primary, "right")

    # 2) Cooperation Modes sub-panel
    coop_y = ry + st_h + 0.16
    coop_h = rh * 0.27
    cx2, cy2, cw2, ch2 = add_header_capped_panel(
        slide, rx, coop_y, rw, coop_h,
        data.get("coop_title", "合作方式"), theme, icon_name="handshake", header_h=0.34, slot_prefix=f"{sid}:coop",
    )
    coops = data.get("coop_modes", [])
    if coops:
        nc = len(coops)
        item_w = (cw2 - (nc - 1) * 0.12) / nc
        for idx, cp in enumerate(coops):
            ix = cx2 + idx * (item_w + 0.12)
            add_card(slide, ix, cy2, item_w, ch2, bg=theme.subcard_bg, border=theme.subcard_border, border_pt=0.85, radius=0.14)
            add_icon_dual_blip(slide, cp.get("icon", "cube"), ix + 0.14, cy2 + (ch2 - 0.26) / 2, 0.26, theme.accent_primary)
            add_text_box(slide, ix + 0.46, cy2 + 0.02, item_w - 0.52, ch2 - 0.04, cp.get("title", ""), theme, size_pt=10.5, color_hex=theme.title_color, bold=True, slot_id=f"{sid}:coop_{idx}")

    # 3) Deliverables sub-panel
    del_y = coop_y + coop_h + 0.16
    del_h = rh - st_h - coop_h - 0.52
    dx2, dy2, dw2, dh2 = add_header_capped_panel(
        slide, rx, del_y, rw, del_h,
        data.get("deliverables_title", "建议交付物"), theme, icon_name="document", header_h=0.34, slot_prefix=f"{sid}:deliv",
    )
    delivs = data.get("deliverables", [])
    if delivs:
        nd = len(delivs)
        item_w = (dw2 - (nd - 1) * 0.10) / nd
        for idx, dv in enumerate(delivs):
            ix = dx2 + idx * (item_w + 0.10)
            add_card(slide, ix, dy2, item_w, dh2, bg=theme.subcard_bg, border=theme.subcard_border, border_pt=0.85, radius=0.14)
            add_icon_dual_blip(slide, dv.get("icon", "clipboard"), ix + 0.10, dy2 + (dh2 - 0.24) / 2, 0.24, theme.accent_primary)
            add_text_box(slide, ix + 0.38, dy2 + 0.02, item_w - 0.44, dh2 - 0.04, dv.get("title", ""), theme, size_pt=9.6, color_hex=theme.title_color, bold=True, slot_id=f"{sid}:deliv_{idx}")

    if data.get("right_note"):
        add_text_box(slide, rx, ry + rh - 0.22, rw, 0.22, data["right_note"], theme, size_pt=8.8, color_hex=theme.muted_text, align=PP_ALIGN.CENTER, auto_fit=False)


# =============================================================================
# L09_NATIVE_TABLE: True Native Editable PPTX Table (Solves GCL & Kerun 0-table gap)
# =============================================================================
def render_l09_native_table(slide, spec: Dict[str, Any], box: Tuple[float, float, float, float], theme: ThemePreset, base_dir: Optional[Path]) -> None:
    sid = spec["id"]
    data = spec.get("data", {})
    bx, by, bw, bh = box
    cur_y = by

    # Optional KPI / Summary pills strip above table
    pills = data.get("summary_pills", [])
    if pills:
        pw = min(2.8, (bw - (len(pills) - 1) * 0.14) / len(pills))
        for idx, pl in enumerate(pills):
            add_pill_tag(
                slide, bx + idx * (pw + 0.14), cur_y, pw, 0.34, pl, theme,
                bg=theme.pill_mint_bg if idx % 2 else theme.pill_blue_bg,
                text_color=theme.pill_mint_text if idx % 2 else theme.pill_blue_text,
                size_pt=10.0, slot_id=f"{sid}:pill_{idx}",
            )
        cur_y += 0.46

    headers = data.get("headers", ["模块", "目标", "交付内容", "周期"])
    rows = data.get("rows", [])
    n_rows = 1 + len(rows)
    n_cols = len(headers)
    tbl_h = (by + bh) - cur_y
    tbl_shape = slide.shapes.add_table(n_rows, n_cols, Inches(bx), Inches(cur_y), Inches(bw), Inches(tbl_h))
    set_slot_id(tbl_shape, f"{sid}:table")
    table = tbl_shape.table

    # Optional relative column widths
    col_weights = data.get("col_weights")
    if col_weights and len(col_weights) == n_cols:
        total_w = sum(col_weights)
        for ci, wt in enumerate(col_weights):
            table.columns[ci].width = Inches(bw * wt / total_w)

    # Header row
    for ci, h_txt in enumerate(headers):
        cell = table.cell(0, ci)
        cell.fill.solid()
        cell.fill.fore_color.rgb = rgb(theme.header_bg)
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        tf = cell.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = str(h_txt)
        r.font.size = Pt(11.0)
        r.font.bold = True
        r.font.color.rgb = rgb("FFFFFF")
        r.font.name = theme.font_cn_bold

    # Body rows with crisp zebra striping
    for ri, row in enumerate(rows):
        bg_hex = theme.subcard_bg if ri % 2 == 1 else (theme.panel_bg if theme.mode == "dark" else "FFFFFF")
        for ci in range(n_cols):
            val = str(row[ci]) if ci < len(row) else ""
            cell = table.cell(ri + 1, ci)
            cell.fill.solid()
            cell.fill.fore_color.rgb = rgb(bg_hex)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if ci > 0 else PP_ALIGN.CENTER
            r = p.add_run()
            r.text = val
            r.font.size = Pt(10.0)
            r.font.bold = (ci == 0)
            r.font.color.rgb = rgb(theme.title_color if ci == 0 else theme.body_text)
            r.font.name = theme.font_cn_bold if ci == 0 else theme.font_cn


# =============================================================================
# L10_TWO_COL_COMPARE: Two-Column Contrast / SaaS vs Private / Single vs Multi-Obj (Alumina S04 & Rongbai S08)
# =============================================================================
def render_l10_two_col_compare(slide, spec: Dict[str, Any], box: Tuple[float, float, float, float], theme: ThemePreset, base_dir: Optional[Path]) -> None:
    sid = spec["id"]
    data = spec.get("data", {})
    bx, by, bw, bh = box
    gap = 0.24
    cw = (bw - gap) / 2

    for cidx, key in enumerate(["left", "right"]):
        col = data.get(key, {})
        cx = bx + cidx * (cw + gap)
        ix, iy, iw, ih = add_header_capped_panel(
            slide, cx, by, cw, bh,
            col.get("title", f"方案 {cidx + 1}"), theme,
            icon_name=col.get("icon", "layers"), slot_prefix=f"{sid}:{key}",
        )
        items = col.get("items", [])
        tags = col.get("footer_tags", [])
        tag_h = 0.34 if tags else 0.0
        list_h = ih - (tag_h + 0.10 if tags else 0.0)
        if items:
            ig = 0.12
            item_h = (list_h - (len(items) - 1) * ig) / len(items)
            for idx, it in enumerate(items):
                yy = iy + idx * (item_h + ig)
                add_card(slide, ix, yy, iw, item_h, bg=theme.subcard_bg, border=theme.subcard_border, border_pt=0.85, radius=0.09)
                # Alumina signature 3px left semantic stripe
                stripe_col = theme.accent_primary if cidx == 1 else theme.title_color
                add_card(slide, ix + 0.02, yy + 0.08, 0.055, item_h - 0.16, bg=stripe_col, radius=0.3)
                add_text_box(slide, ix + 0.16, yy + 0.06, iw - 1.55, 0.30, it.get("title", ""), theme, size_pt=11.2, color_hex=theme.title_color, bold=True, slot_id=f"{sid}:{key}_{idx}:title")
                if it.get("badge"):
                    add_pill_tag(slide, ix + iw - 1.38, yy + 0.08, 1.26, 0.24, it["badge"], theme, bg=theme.pill_blue_bg, text_color=theme.pill_blue_text, size_pt=8.5)
                add_text_box(slide, ix + 0.16, yy + 0.36, iw - 0.26, item_h - 0.42, it.get("desc", ""), theme, size_pt=9.6, color_hex=theme.body_text, valign=MSO_ANCHOR.TOP, slot_id=f"{sid}:{key}_{idx}:desc")
        if tags:
            tx = ix
            for tg in tags:
                tw = min(1.35, max(0.75, len(tg) * 0.12 + 0.22))
                if tx + tw > ix + iw:
                    break
                add_pill_tag(slide, tx, iy + ih - tag_h, tw, 0.26, tg, theme, bg=theme.pill_blue_bg, text_color=theme.pill_blue_text, size_pt=8.5)
                tx += tw + 0.08


LAYOUT_RENDERERS: Dict[str, Callable] = {
    "L00_COMPOSE": render_l00_compose,
    "L01_COVER": render_l01_cover,
    "L02_PROCESS_SPOTLIGHT": render_l02_process_spotlight,
    "L03_HUB_AND_UI": render_l03_hub_and_ui,
    "L04_THREE_COL_SCIENCE": render_l04_three_col_science,
    "L05_LAYERED_CLOSED_LOOP": render_l05_layered_closed_loop,
    "L06_CARD_MATRIX": render_l06_card_matrix,
    "L07_CASE_STUDY": render_l07_case_study,
    "L08_ROADMAP_DELIVERABLES": render_l08_roadmap_deliverables,
    "L09_NATIVE_TABLE": render_l09_native_table,
    "L10_TWO_COL_COMPARE": render_l10_two_col_compare,
}


def render_layout(slide, slide_spec: Dict[str, Any], box: Tuple[float, float, float, float], theme: ThemePreset, base_dir: Optional[Path] = None) -> None:
    layout_name = slide_spec["layout"]
    fn = LAYOUT_RENDERERS.get(layout_name)
    if fn is None:
        raise ValueError(f"Unsupported layout '{layout_name}'. Available: {list(LAYOUT_RENDERERS.keys())}")
    fn(slide, slide_spec, box, theme, base_dir)
