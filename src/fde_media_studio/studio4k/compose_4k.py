"""Cinema-grade 4K Studio HTML/CSS/SVG renderer for L00_COMPOSE (Bento Grid + Atomic Widgets).

Renders the exact same recursive `row`/`col` Bento tree and 11 atomic widgets as
`ppt/compose_ppt.py`, using StudioSans / StudioMono, optical shadows, and Light/Dark
theme tokens for crisp 3840x2160 Chromium capture + DOM overflow QA.
"""

import math
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from fde_media_studio.core.charts import render_scientific_chart
from fde_media_studio.core.compose import (
    CONTAINER_TYPES,
    normalize_compose_root,
    resolve_svg_tokens,
    resolve_tone_colors,
)
from fde_media_studio.core.themes import ThemePreset


def _panel_wrap(
    inner_html: str,
    node: Dict[str, Any],
    theme: ThemePreset,
    panel_cap_fn: Callable,
    extra_body_style: str = "",
    force_frame: bool = True,
) -> str:
    panel_title = node.get("panel_title")
    if panel_title:
        cap = panel_cap_fn(panel_title, node.get("panel_icon") or node.get("icon") or "layers", theme)
        return (
            f'<div class="panel" style="flex:1;min-width:0;min-height:0;">'
            f'  {cap}'
            f'  <div class="panel-body" style="padding:16px 18px;gap:12px;min-height:0;{extra_body_style}">{inner_html}</div>'
            f'</div>'
        )
    if force_frame and node.get("framed", True):
        return (
            f'<div class="panel" style="flex:1;min-width:0;min-height:0;padding:16px 18px;gap:12px;{extra_body_style}">'
            f'  {inner_html}'
            f'</div>'
        )
    return f'<div style="flex:1;min-width:0;min-height:0;display:flex;flex-direction:column;{extra_body_style}">{inner_html}</div>'


def _html_card(node: Dict[str, Any], theme: ThemePreset, helpers: Dict[str, Callable]) -> str:
    esc = helpers["esc"]
    inline_icon = helpers["inline_icon"]
    tone = resolve_tone_colors(node.get("tone"), theme)

    icon_html = inline_icon(node["icon"], tone["accent"], 26) if node.get("icon") else ""
    badge_html = (
        f'<span class="pill" style="font-size:15px;padding:4px 14px;background:#{tone["pill_bg"]};color:#{tone["pill_text"]};border:none;flex-shrink:0;">{esc(node["badge"])}</span>'
        if node.get("badge") else ""
    )
    title_html = (
        f'<div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-shrink:0;">'
        f'  <div style="display:flex;align-items:center;gap:10px;min-width:0;">'
        f'    {icon_html}'
        f'    <span style="font-size:23px;font-weight:800;color:#{theme.title_color};line-height:1.25;">{esc(node.get("title",""))}</span>'
        f'  </div>'
        f'  {badge_html}'
        f'</div>'
        if (node.get("title") or node.get("badge") or node.get("icon")) else ""
    )

    body = node.get("body") or node.get("desc") or ""
    body_html = (
        f'<div style="font-size:18.5px;color:#{theme.body_text};line-height:1.52;">{esc(body)}</div>'
        if body else ""
    )
    items = node.get("items") or node.get("bullets") or []
    bullets_html = ""
    if items:
        li_parts = []
        for it in items:
            s = it if isinstance(it, str) else f'<b>{esc(it.get("title",""))}</b>：{esc(it.get("desc",""))}'
            txt = esc(s) if isinstance(it, str) else s
            li_parts.append(
                f'<div style="display:flex;align-items:flex-start;gap:10px;font-size:18px;color:#{theme.body_text};line-height:1.48;">'
                f'  <span style="width:7px;height:7px;border-radius:50%;background:#{tone["accent"]};margin-top:10px;flex-shrink:0;"></span>'
                f'  <span style="min-width:0;">{txt}</span>'
                f'</div>'
            )
        bullets_html = f'<div style="display:flex;flex-direction:column;gap:8px;flex:1;min-height:0;">{"".join(li_parts)}</div>'

    tags = node.get("tags") or []
    tags_html = (
        '<div style="display:flex;flex-wrap:wrap;gap:8px;padding-top:8px;border-top:1px solid #'
        + theme.subcard_border + ';flex-shrink:0;">'
        + "".join(
            f'<span style="font-size:14.5px;font-weight:700;padding:4px 12px;border-radius:8px;'
            f'background:#{tone["pill_bg"]};color:#{tone["pill_text"]};">{esc(tg)}</span>'
            for tg in tags
        )
        + "</div>"
        if tags else ""
    )

    content = f"{title_html}{body_html}{bullets_html}{tags_html}"
    if node.get("panel_title"):
        return _panel_wrap(content, node, theme, helpers["panel_cap"])

    bg = tone["bg"] if node.get("tone") else theme.panel_bg
    border = tone["border"] if node.get("tone") else theme.panel_border
    return (
        f'<div class="panel" style="flex:1;min-width:0;min-height:0;position:relative;'
        f'background:#{bg};border-color:#{border};padding:18px 20px 18px 26px;gap:10px;">'
        f'  <div style="position:absolute;left:0;top:14px;bottom:14px;width:6px;border-radius:0 4px 4px 0;background:#{tone["accent"]};"></div>'
        f'  {content}'
        f'</div>'
    )


def _html_subcard(it: Any, theme: ThemePreset, helpers: Dict[str, Callable]) -> str:
    esc = helpers["esc"]
    inline_icon = helpers["inline_icon"]
    if isinstance(it, str):
        it = {"title": it, "desc": ""}
    tone = resolve_tone_colors(it.get("tone"), theme)
    bg = tone["bg"] if it.get("tone") else theme.subcard_bg
    border = tone["border"] if it.get("tone") else theme.subcard_border
    icon_h = inline_icon(it["icon"], tone["accent"], 22) if it.get("icon") else ""
    badge = it.get("badge") or it.get("tag")
    badge_h = (
        f'<span style="font-size:13.5px;font-weight:700;padding:3px 10px;border-radius:999px;'
        f'background:#{tone["pill_bg"]};color:#{tone["pill_text"]};flex-shrink:0;">{esc(badge)}</span>'
        if badge else ""
    )
    desc = it.get("desc") or it.get("body") or ""
    desc_h = (
        f'<div style="font-size:16.5px;color:#{theme.body_text};line-height:1.45;">{esc(desc)}</div>'
        if desc else ""
    )
    return (
        f'<div style="flex:1;min-width:0;min-height:0;position:relative;background:#{bg};'
        f'border:1.2px solid #{border};border-radius:12px;padding:12px 15px 12px 20px;'
        f'display:flex;flex-direction:column;justify-content:center;gap:6px;">'
        f'  <div style="position:absolute;left:0;top:10px;bottom:10px;width:4.5px;border-radius:0 3px 3px 0;background:#{tone["accent"]};"></div>'
        f'  <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">'
        f'    <div style="display:flex;align-items:center;gap:8px;min-width:0;">'
        f'      {icon_h}'
        f'      <span style="font-size:19px;font-weight:800;color:#{theme.title_color};line-height:1.25;">{esc(it.get("title",""))}</span>'
        f'    </div>'
        f'    {badge_h}'
        f'  </div>'
        f'  {desc_h}'
        f'</div>'
    )


def _html_card_list(node: Dict[str, Any], theme: ThemePreset, helpers: Dict[str, Callable]) -> str:
    items = node.get("items") or []
    direction = node.get("direction", "col")
    cards = "".join(_html_subcard(it, theme, helpers) for it in items)
    if direction == "grid":
        cols = max(1, min(4, int(node.get("cols", 2))))
        inner = f'<div style="flex:1;min-height:0;display:grid;grid-template-columns:repeat({cols},minmax(0,1fr));gap:12px;">{cards}</div>'
    elif direction == "row":
        inner = f'<div style="flex:1;min-height:0;display:flex;flex-direction:row;gap:12px;">{cards}</div>'
    else:
        inner = f'<div style="flex:1;min-height:0;display:flex;flex-direction:column;gap:10px;">{cards}</div>'
    return _panel_wrap(inner, node, theme, helpers["panel_cap"])


def _html_kpi_strip(node: Dict[str, Any], theme: ThemePreset, helpers: Dict[str, Callable]) -> str:
    esc = helpers["esc"]
    items = node.get("items") or []
    direction = node.get("direction", "row")
    cards = []
    for it in items:
        tone = resolve_tone_colors(it.get("tone") or node.get("tone") or "primary", theme)
        delta = it.get("delta") or it.get("desc") or ""
        delta_h = (
            f'<div style="font-size:14.5px;color:#{theme.muted_text};margin-top:2px;">{esc(delta)}</div>'
            if delta else ""
        )
        cards.append(
            f'<div class="panel" style="flex:1;min-width:0;min-height:0;padding:14px 16px;'
            f'border-color:#{tone["border"]};align-items:center;justify-content:center;text-align:center;gap:4px;position:relative;">'
            f'  <div style="position:absolute;top:0;left:16px;right:16px;height:4.5px;border-radius:0 0 4px 4px;background:#{tone["accent"]};"></div>'
            f'  <div style="font-family:\'StudioMono\',\'StudioSans\',sans-serif;font-size:36px;font-weight:900;color:#{tone["accent"]};line-height:1.12;letter-spacing:-0.5px;">{esc(it.get("value",""))}</div>'
            f'  <div style="font-size:17px;font-weight:700;color:#{theme.title_color};line-height:1.25;">{esc(it.get("label",""))}</div>'
            f'  {delta_h}'
            f'</div>'
        )
    flex_dir = "column" if direction == "col" else "row"
    inner = f'<div style="flex:1;min-height:0;display:flex;flex-direction:{flex_dir};gap:14px;">{"".join(cards)}</div>'
    return _panel_wrap(inner, node, theme, helpers["panel_cap"], force_frame=False)


def _html_flow_steps(node: Dict[str, Any], theme: ThemePreset, helpers: Dict[str, Callable]) -> str:
    esc = helpers["esc"]
    inline_icon = helpers["inline_icon"]
    svg_arrow = helpers["svg_arrow"]
    steps = node.get("steps") or node.get("items") or []
    direction = node.get("direction", "row")
    parts = []
    for idx, st in enumerate(steps):
        hl = bool(st.get("highlight"))
        tone = resolve_tone_colors("danger" if hl else st.get("tone"), theme)
        bg = tone["bg"] if (hl or st.get("tone")) else theme.subcard_bg
        border_style = f'2px dashed #{tone["accent"]}' if hl else f'1.3px solid #{theme.subcard_border}'
        num = str(st.get("num") or st.get("badge") or f"{idx + 1:02d}")
        icon_h = inline_icon(st["icon"], tone["accent"], 22) if st.get("icon") else ""
        desc = st.get("desc") or st.get("body") or ""
        desc_h = f'<div style="font-size:16px;color:#{theme.body_text};line-height:1.42;">{esc(desc)}</div>' if desc else ""
        parts.append(
            f'<div style="flex:1;min-width:0;min-height:0;background:#{bg};border:{border_style};border-radius:12px;'
            f'padding:12px 14px;display:flex;flex-direction:column;justify-content:center;gap:6px;">'
            f'  <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">'
            f'    <span style="font-family:\'StudioMono\',sans-serif;font-size:14px;font-weight:800;padding:3px 10px;'
            f'border-radius:999px;background:#{tone["accent"]};color:#fff;">{esc(num)}</span>'
            f'    {icon_h}'
            f'  </div>'
            f'  <div style="font-size:18.5px;font-weight:800;color:#{tone["accent"] if hl else theme.title_color};line-height:1.25;">{esc(st.get("title",""))}</div>'
            f'  {desc_h}'
            f'</div>'
        )
        if idx < len(steps) - 1:
            parts.append(
                f'<div style="display:flex;align-items:center;justify-content:center;flex-shrink:0;">'
                f'{svg_arrow(theme.accent_primary, "down" if direction == "col" else "right", 24)}'
                f'</div>'
            )
    flex_dir = "column" if direction == "col" else "row"
    inner = f'<div style="flex:1;min-height:0;display:flex;flex-direction:{flex_dir};align-items:stretch;gap:8px;">{"".join(parts)}</div>'
    return _panel_wrap(inner, node, theme, helpers["panel_cap"])


def _html_table(node: Dict[str, Any], theme: ThemePreset, helpers: Dict[str, Callable]) -> str:
    esc = helpers["esc"]
    headers = node.get("headers") or []
    rows = node.get("rows") or []
    hl_cols = set(node.get("highlight_cols") or [])
    alt_bg = "132238" if theme.mode == "dark" else "F4F7FC"
    hl_bg = "182D4D" if theme.mode == "dark" else "EAF2FF"

    col_widths = node.get("col_widths")
    w_pcts: List[str] = []
    if isinstance(col_widths, list) and len(col_widths) == len(headers) and sum(col_widths) > 0:
        tot = float(sum(col_widths))
        w_pcts = [f"width:{(float(w)/tot)*100:.1f}%;" for w in col_widths]
    else:
        w_pcts = ["" for _ in headers]

    ths = "".join(
        f'<th style="{w_pcts[i]}background:linear-gradient(100deg,#{theme.header_bg},#{theme.header_bg_end});'
        f'color:#{theme.header_text};padding:11px 12px;font-size:16.5px;font-weight:800;text-align:center;'
        f'border-bottom:1.5px solid #{theme.panel_border};">{esc(h)}</th>'
        for i, h in enumerate(headers)
    )
    trs = []
    for ri, row in enumerate(rows):
        tds = []
        for ci in range(len(headers)):
            val = row[ci] if ci < len(row) else ""
            bg = hl_bg if ci in hl_cols else (alt_bg if ri % 2 == 1 else theme.panel_bg)
            col = theme.accent_primary if ci in hl_cols else (theme.title_color if ci == 0 else theme.body_text)
            fw = "800" if (ci == 0 or ci in hl_cols) else "500"
            ta = "left" if ci == 0 else "center"
            tds.append(
                f'<td style="background:#{bg};color:#{col};font-weight:{fw};text-align:{ta};'
                f'padding:10px 12px;font-size:16px;border-bottom:1px solid #{theme.subcard_border};line-height:1.35;">{esc(val)}</td>'
            )
        trs.append(f"<tr>{''.join(tds)}</tr>")

    cap_h = (
        f'<div style="font-size:14.5px;color:#{theme.muted_text};text-align:center;flex-shrink:0;">{esc(node["caption"])}</div>'
        if node.get("caption") else ""
    )
    table_html = (
        f'<div style="flex:1;min-height:0;overflow:hidden;border-radius:10px;border:1px solid #{theme.subcard_border};display:flex;flex-direction:column;">'
        f'  <table style="width:100%;height:100%;border-collapse:collapse;table-layout:fixed;">'
        f'    <thead><tr>{ths}</tr></thead>'
        f'    <tbody>{"".join(trs)}</tbody>'
        f'  </table>'
        f'</div>{cap_h}'
    )
    return _panel_wrap(table_html, node, theme, helpers["panel_cap"])


def _html_chart(node: Dict[str, Any], theme: ThemePreset, helpers: Dict[str, Callable]) -> str:
    esc = helpers["esc"]
    bytes_data_uri = helpers["bytes_data_uri"]
    chart_spec = node.get("chart") or node
    png = render_scientific_chart(
        chart_spec,
        width_in=float(node.get("chart_w", 5.2)),
        height_in=float(node.get("chart_h", 3.1)),
        accent=theme.accent_primary,
        dark_mode=(theme.mode == "dark"),
    )
    uri = bytes_data_uri(png, "image/png")
    cap_h = (
        f'<div style="font-size:15px;color:#{theme.muted_text};text-align:center;flex-shrink:0;">{esc(node["caption"])}</div>'
        if node.get("caption") else ""
    )
    inner = (
        f'<div style="flex:1;min-height:0;display:flex;align-items:center;justify-content:center;overflow:hidden;">'
        f'  <img src="{uri}" style="max-width:100%;max-height:100%;object-fit:contain;"/>'
        f'</div>{cap_h}'
    )
    return _panel_wrap(inner, node, theme, helpers["panel_cap"])


def _html_layers(node: Dict[str, Any], theme: ThemePreset, helpers: Dict[str, Callable]) -> str:
    esc = helpers["esc"]
    layers = node.get("layers") or node.get("items") or []
    rows = []
    for idx, ly in enumerate(layers):
        tone = resolve_tone_colors(ly.get("tone"), theme)
        bg = tone["bg"] if ly.get("tone") else theme.subcard_bg
        chips = ly.get("chips") or ly.get("items") or []
        if chips:
            right_html = '<div style="flex:1;display:flex;gap:10px;align-items:stretch;min-width:0;">' + "".join(
                f'<div style="flex:1;background:#{theme.panel_bg};border:1px solid #{theme.subcard_border};'
                f'border-radius:10px;padding:8px 12px;display:flex;align-items:center;justify-content:center;'
                f'text-align:center;font-size:16.5px;font-weight:700;color:#{theme.body_text};">'
                f'{esc(c if isinstance(c, str) else c.get("title",""))}</div>'
                for c in chips
            ) + "</div>"
        else:
            right_html = (
                f'<div style="flex:1;display:flex;align-items:center;font-size:17px;color:#{theme.body_text};line-height:1.45;">'
                f'{esc(ly.get("desc") or ly.get("title") or "")}</div>'
            )
        rows.append(
            f'<div style="flex:1;min-height:0;display:flex;align-items:stretch;gap:12px;'
            f'background:#{bg};border:1.2px solid #{tone["border"]};border-radius:12px;padding:10px 12px;">'
            f'  <div style="width:190px;flex-shrink:0;background:#{tone["accent"]};color:#fff;border-radius:9px;'
            f'display:flex;align-items:center;justify-content:center;text-align:center;padding:8px 12px;'
            f'font-size:17.5px;font-weight:800;">{esc(ly.get("badge") or ly.get("title") or f"L{idx+1}")}</div>'
            f'  {right_html}'
            f'</div>'
        )
    inner = f'<div style="flex:1;min-height:0;display:flex;flex-direction:column;gap:10px;">{"".join(rows)}</div>'
    return _panel_wrap(inner, node, theme, helpers["panel_cap"])


def _html_image_slot(node: Dict[str, Any], theme: ThemePreset, base_dir: Optional[Path], helpers: Dict[str, Callable]) -> str:
    esc = helpers["esc"]
    resolve_asset = helpers["resolve_asset"]
    img_data_uri = helpers["img_data_uri"]
    src = resolve_asset(node.get("image_path") or node.get("photo"), base_dir)
    uri = img_data_uri(src)
    caption = node.get("caption")
    frame = node.get("frame", "rounded")

    fit_mode = "contain" if node.get("fit") == "contain" else "cover"
    if uri:
        media = f'<img src="{uri}" style="width:100%;height:100%;object-fit:{fit_mode};border-radius:10px;display:block;"/>'
    else:
        media = (
            f'<div style="width:100%;height:100%;border:2px dashed #{theme.panel_border};border-radius:12px;'
            f'background:#{theme.subcard_bg};display:flex;align-items:center;justify-content:center;'
            f'font-size:18px;font-weight:600;color:#{theme.muted_text};">{esc(caption or "[实景 / 示意图槽位]")}</div>'
        )

    if frame == "laptop":
        media = (
            f'<div style="flex:1;min-height:0;display:flex;flex-direction:column;align-items:center;">'
            f'  <div style="flex:1;width:96%;min-height:0;background:#0F172A;border:2px solid #334155;border-radius:14px 14px 4px 4px;padding:10px;overflow:hidden;">{media}</div>'
            f'  <div style="width:100%;height:12px;border-radius:0 0 10px 10px;background:#{"334155" if theme.mode == "dark" else "CBD5E1"};"></div>'
            f'</div>'
        )
    else:
        media = f'<div style="flex:1;min-height:0;overflow:hidden;border-radius:12px;">{media}</div>'

    cap_h = (
        f'<div style="font-size:15px;font-weight:600;color:#{theme.muted_text};text-align:center;flex-shrink:0;">{esc(caption)}</div>'
        if (caption and uri) else ""
    )
    return _panel_wrap(f"{media}{cap_h}", node, theme, helpers["panel_cap"])


def _html_callout(node: Dict[str, Any], theme: ThemePreset, helpers: Dict[str, Callable]) -> str:
    esc = helpers["esc"]
    inline_icon = helpers["inline_icon"]
    tone = resolve_tone_colors(node.get("tone") or "primary", theme)
    bg = tone["bg"] if node.get("tone") else theme.ribbon_bg
    icon_h = inline_icon(node["icon"], tone["accent"], 28) if node.get("icon") else ""
    title = node.get("title", "")
    text = node.get("text") or node.get("body") or node.get("desc") or ""
    title_h = f'<div style="font-size:20px;font-weight:800;color:#{tone["accent"]};">{esc(title)}</div>' if title else ""
    text_h = f'<div style="font-size:19px;font-weight:600;color:#{theme.title_color};line-height:1.45;">{esc(text)}</div>' if text else ""
    return (
        f'<div style="flex:1;min-width:0;min-height:0;position:relative;background:#{bg};'
        f'border:1.5px solid #{tone["accent"]};border-radius:14px;padding:14px 22px 14px 28px;'
        f'display:flex;align-items:center;gap:14px;">'
        f'  <div style="position:absolute;left:0;top:10px;bottom:10px;width:6px;border-radius:0 4px 4px 0;background:#{tone["accent"]};"></div>'
        f'  {icon_h}'
        f'  <div style="display:flex;flex-direction:column;gap:4px;min-width:0;">{title_h}{text_h}</div>'
        f'</div>'
    )


def _html_diagram(node: Dict[str, Any], theme: ThemePreset, helpers: Dict[str, Callable]) -> str:
    esc = helpers["esc"]
    kind = str(node.get("kind") or "hub_spoke").lower()
    items = node.get("nodes") or node.get("items") or []

    if kind == "matrix_2x2":
        cards = "".join(_html_subcard(it, theme, helpers) for it in items[:4])
        inner = f'<div style="flex:1;min-height:0;display:grid;grid-template-columns:1fr 1fr;grid-template-rows:1fr 1fr;gap:12px;">{cards}</div>'
        return _panel_wrap(inner, node, theme, helpers["panel_cap"])

    if kind == "funnel":
        n = max(1, len(items))
        bars = []
        for idx, it in enumerate(items):
            pct = 100 - (idx / max(1, n)) * 38
            tone = resolve_tone_colors(it.get("tone") if isinstance(it, dict) else None, theme)
            bg = tone["accent"] if idx == 0 else theme.subcard_bg
            fg = "FFFFFF" if idx == 0 else theme.title_color
            title = it.get("title", "") if isinstance(it, dict) else str(it)
            val = it.get("value", "") if isinstance(it, dict) else ""
            bars.append(
                f'<div style="flex:1;width:{pct:.1f}%;margin:0 auto;background:#{bg};border:1.5px solid #{tone["accent"]};'
                f'border-radius:12px;display:flex;align-items:center;justify-content:center;gap:14px;padding:6px 18px;'
                f'color:#{fg};font-size:19px;font-weight:800;">'
                f'<span>{esc(title)}</span>'
                + (f'<span style="font-family:\'StudioMono\',sans-serif;">{esc(val)}</span>' if val else "")
                + '</div>'
            )
        inner = f'<div style="flex:1;min-height:0;display:flex;flex-direction:column;gap:10px;">{"".join(bars)}</div>'
        return _panel_wrap(inner, node, theme, helpers["panel_cap"])

    if kind == "timeline":
        cols = []
        for idx, it in enumerate(items):
            stage = it.get("stage") or it.get("time") or f"T{idx+1}"
            cols.append(
                f'<div style="flex:1;min-width:0;display:flex;flex-direction:column;align-items:center;gap:10px;">'
                f'  <div style="font-family:\'StudioMono\',\'StudioSans\',sans-serif;font-size:16px;font-weight:800;color:#{theme.accent_primary};">{esc(stage)}</div>'
                f'  <div style="width:18px;height:18px;border-radius:50%;background:#{theme.accent_primary};border:3px solid #{theme.panel_bg};box-shadow:0 0 0 2px #{theme.accent_primary};z-index:2;"></div>'
                f'  <div style="flex:1;width:100%;display:flex;">{_html_subcard(it, theme, helpers)}</div>'
                f'</div>'
            )
        inner = (
            f'<div style="flex:1;min-height:0;position:relative;display:flex;gap:12px;">'
            f'  <div style="position:absolute;left:5%;right:5%;top:41px;height:4px;background:#{theme.accent_primary};opacity:0.45;border-radius:2px;"></div>'
            f'  {"".join(cols)}'
            f'</div>'
        )
        return _panel_wrap(inner, node, theme, helpers["panel_cap"])

    # Default: hub_spoke / cycle rendered with clean SVG orbital connectors + positioned cards
    hub_title = str(node.get("center") or node.get("hub") or "核心引擎")
    n = max(1, len(items))
    # Build crisp responsive SVG diagram (1000x520 coordinate space)
    cx, cy = 500, 260
    rx, ry = 335, 178
    svg_lines = []
    node_divs = []
    for idx, it in enumerate(items):
        ang = -math.pi / 2 + (2 * math.pi * idx / n)
        nx = cx + rx * math.cos(ang)
        ny = cy + ry * math.sin(ang)
        svg_lines.append(
            f'<line x1="{cx}" y1="{cy}" x2="{nx:.1f}" y2="{ny:.1f}" stroke="#{theme.accent_primary}" stroke-width="2.5" stroke-dasharray="6 5" opacity="0.55"/>'
        )
        title = it.get("title", "") if isinstance(it, dict) else str(it)
        desc = it.get("desc", "") if isinstance(it, dict) else ""
        left_pct = (nx / 1000.0) * 100.0
        top_pct = (ny / 520.0) * 100.0
        node_divs.append(
            f'<div style="position:absolute;left:{left_pct:.1f}%;top:{top_pct:.1f}%;transform:translate(-50%,-50%);'
            f'width:27%;background:#{theme.subcard_bg};border:1.5px solid #{theme.subcard_border};border-radius:12px;'
            f'padding:10px 14px;text-align:center;box-shadow:0 6px 16px rgba(15,23,42,0.08);">'
            f'  <div style="font-size:17.5px;font-weight:800;color:#{theme.title_color};">{esc(title)}</div>'
            + (f'  <div style="font-size:14.5px;color:#{theme.body_text};margin-top:3px;line-height:1.35;">{esc(desc)}</div>' if desc else "")
            + '</div>'
        )
    inner = (
        f'<div style="flex:1;min-height:0;position:relative;overflow:hidden;">'
        f'  <svg viewBox="0 0 1000 520" preserveAspectRatio="none" style="position:absolute;inset:0;width:100%;height:100%;">{"".join(svg_lines)}</svg>'
        f'  <div style="position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);'
        f'width:148px;height:148px;border-radius:50%;background:linear-gradient(135deg,#{theme.header_bg},#{theme.header_bg_end});'
        f'border:4px solid #{theme.panel_bg};box-shadow:0 10px 26px rgba(13,59,199,0.28);'
        f'display:flex;align-items:center;justify-content:center;text-align:center;padding:12px;'
        f'font-size:19px;font-weight:900;color:#fff;z-index:2;">{esc(hub_title)}</div>'
        f'  {"".join(node_divs)}'
        f'</div>'
    )
    return _panel_wrap(inner, node, theme, helpers["panel_cap"])


def _html_svg_diagram(node: Dict[str, Any], theme: ThemePreset, helpers: Dict[str, Callable]) -> str:
    svg_markup = resolve_svg_tokens(node.get("svg", ""), theme).strip()
    if svg_markup and "<svg" in svg_markup and 'style="' not in svg_markup.split(">", 1)[0]:
        svg_markup = svg_markup.replace("<svg", '<svg style="width:100%;height:100%;display:block;"', 1)
    inner = (
        f'<div style="flex:1;min-height:0;display:flex;align-items:center;justify-content:center;overflow:hidden;">'
        f'{svg_markup}'
        f'</div>'
    )
    return _panel_wrap(inner, node, theme, helpers["panel_cap"])


def _render_node_4k(node: Dict[str, Any], theme: ThemePreset, base_dir: Optional[Path], helpers: Dict[str, Callable], default_gap_px: int = 18) -> str:
    ntype = str(node.get("type", "card"))
    weight = float(node.get("weight", 1.0))

    if ntype in CONTAINER_TYPES:
        children = [c for c in (node.get("children") or []) if isinstance(c, dict)]
        gap_in = node.get("gap")
        gap_px = int(round(float(gap_in) * 115)) if gap_in is not None else default_gap_px
        flex_dir = "row" if ntype == "row" else "column"
        inner = "".join(_render_node_4k(ch, theme, base_dir, helpers, default_gap_px=default_gap_px) for ch in children)
        return (
            f'<div style="flex:{weight} 1 0;min-width:0;min-height:0;'
            f'display:flex;flex-direction:{flex_dir};gap:{gap_px}px;">{inner}</div>'
        )

    if ntype == "card":
        widget_html = _html_card(node, theme, helpers)
    elif ntype == "card_list":
        widget_html = _html_card_list(node, theme, helpers)
    elif ntype == "kpi_strip":
        widget_html = _html_kpi_strip(node, theme, helpers)
    elif ntype == "flow_steps":
        widget_html = _html_flow_steps(node, theme, helpers)
    elif ntype == "table":
        widget_html = _html_table(node, theme, helpers)
    elif ntype == "chart":
        widget_html = _html_chart(node, theme, helpers)
    elif ntype == "layers":
        widget_html = _html_layers(node, theme, helpers)
    elif ntype == "image_slot":
        widget_html = _html_image_slot(node, theme, base_dir, helpers)
    elif ntype == "callout":
        widget_html = _html_callout(node, theme, helpers)
    elif ntype == "diagram":
        widget_html = _html_diagram(node, theme, helpers)
    elif ntype == "svg_diagram":
        widget_html = _html_svg_diagram(node, theme, helpers)
    else:
        widget_html = _html_card(node, theme, helpers)

    return f'<div style="flex:{weight} 1 0;min-width:0;min-height:0;display:flex;flex-direction:column;">{widget_html}</div>'


def render_compose_4k(
    data: Dict[str, Any],
    theme: ThemePreset,
    base_dir: Optional[Path],
    helpers: Dict[str, Callable],
) -> str:
    """Entry point called by studio4k/renderer.py for L00_COMPOSE slides."""
    root = normalize_compose_root(data)
    gap_px = int(round(float(data.get("gap", 0.16)) * 115))
    return _render_node_4k(root, theme, base_dir, helpers, default_gap_px=gap_px)
