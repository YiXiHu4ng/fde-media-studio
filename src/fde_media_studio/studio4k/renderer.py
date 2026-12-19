"""Cinema-grade HTML/CSS/SVG slide builder consuming deck_spec.json for 4K Chromium rendering.

Combines cinema-promo-studio's deterministic Web/Chromium/Built-in-Font pipeline with
the distilled FDE visual grammar (Weiqiao + Rongbai + Engineering Slate).
"""

import base64
import html
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from fde_media_studio.core.charts import render_scientific_chart
from fde_media_studio.core.icons import icon_to_svg
from fde_media_studio.core.brand_pack import BrandContext, fonts_dir, load_brand_context
from fde_media_studio.core.themes import ThemePreset
from fde_media_studio.studio4k.compose_4k import render_compose_4k

STUDIO_FONTS_DIR = fonts_dir()

_SUB_MAP = {"₀": "0", "₁": "1", "₂": "2", "₃": "3", "₄": "4", "₅": "5", "₆": "6", "₇": "7", "₈": "8", "₉": "9"}


def esc(text: str) -> str:
    """Escape HTML and convert Unicode chemical subscripts (e.g. Na₂O) to crisp <sub> tags."""
    s = html.escape(str(text or ""))
    out = []
    for ch in s:
        if ch in _SUB_MAP:
            out.append(f"<sub>{_SUB_MAP[ch]}</sub>")
        elif ch == "\n":
            out.append("<br/>")
        else:
            out.append(ch)
    return "".join(out)


def img_data_uri(path: Optional[Path]) -> str:
    if not path or not path.exists():
        return ""
    ext = path.suffix.lower().lstrip(".")
    mime = "image/jpeg" if ext in ("jpg", "jpeg") else f"image/{ext or 'png'}"
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def bytes_data_uri(data: bytes, mime: str = "image/png") -> str:
    return f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"


_ACTIVE_BRAND: Optional[BrandContext] = None

def resolve_asset(path_str: Optional[str], base_dir: Optional[Path]) -> Optional[Path]:
    if _ACTIVE_BRAND is not None:
        return _ACTIVE_BRAND.resolve_photo(path_str, base_dir)
    if not path_str: return None
    p = Path(path_str)
    if p.is_absolute(): return p if p.exists() else None
    if base_dir and (base_dir / p).exists(): return (base_dir / p).resolve()
    return p if p.exists() else None


def inline_icon(name: str, color: str, size: int = 28, stroke: float = 2.0) -> str:
    svg = icon_to_svg(name or "info", color=color, stroke_width=stroke)
    return svg.replace("<svg ", f'<svg width="{size}" height="{size}" style="flex-shrink:0;display:block;" ', 1)


def font_face_css() -> str:
    parts = []
    fdir = fonts_dir()
    noto = fdir / "NotoSansSC-VF.woff2"
    mono = fdir / "JetBrainsMono-VF.woff2"
    if noto.exists():
        parts.append(
            f'@font-face {{ font-family: "StudioSans"; src: url("{noto.as_uri()}") format("woff2"); '
            f'font-weight: 100 900; font-style: normal; font-display: block; }}'
        )
    if mono.exists():
        parts.append(
            f'@font-face {{ font-family: "StudioMono"; src: url("{mono.as_uri()}") format("woff2"); '
            f'font-weight: 100 800; font-style: normal; font-display: block; }}'
        )
    return "\n".join(parts)


def base_css(theme: ThemePreset) -> str:
    is_rongbai = theme.header_style == "clean_tint"
    is_slate = theme.header_style == "slate_stripe"

    cap_css = (
        f"background: linear-gradient(100deg, #{theme.header_bg} 0%, #{theme.header_bg_end} 100%); color: #fff;"
        if not is_slate else
        f"background: #FFFFFF; color: #{theme.title_color}; border-bottom: 1.5px solid #{theme.panel_border};"
    )
    if theme.header_style == "dark_optical":
        cap_css = f"background: linear-gradient(95deg, #{theme.header_bg} 0%, #{theme.header_bg_end} 100%); color: #{theme.header_text}; border-top: 1.5px solid #{theme.top_bar_color}; border-bottom: 1px solid #{theme.panel_border};"
    if is_rongbai:
        cap_css = (
            f"background: linear-gradient(95deg, #{theme.header_bg} 0%, #{theme.header_bg_end} 100%); "
            f"color: #fff; border-radius: 999px; margin: 12px 16px 4px 16px; width: fit-content; padding: 8px 22px;"
        )

    return f"""
{font_face_css()}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{
  width: 1920px; height: 1080px; overflow: hidden;
  background: #{theme.canvas_bg};
  font-family: "StudioSans", "Alibaba PuHuiTi 3.0", "Noto Sans SC", "PingFang SC", sans-serif;
  color: #{theme.body_text};
  -webkit-font-smoothing: antialiased;
  text-rendering: geometricPrecision;
}}
.canvas {{
  position: relative; width: 1920px; height: 1080px;
  background:
    radial-gradient(1100px 520px at 88% -8%, rgba(21, 67, 224, 0.045), transparent 65%),
    radial-gradient(900px 420px at 8% 106%, rgba(55, 100, 213, 0.04), transparent 65%),
    #{theme.canvas_bg};
  padding: 26px 52px 20px 52px;
  display: flex; flex-direction: column; gap: 14px;
}}
/* Top Header */
.top-header {{
  display: flex; align-items: center; justify-content: space-between;
  height: 62px; flex-shrink: 0;
}}
.slide-title {{
  font-size: 38px; font-weight: 800; letter-spacing: -0.4px;
  color: #{theme.title_color}; line-height: 1.15;
}}
.dp-logo {{ height: 34px; width: auto; object-fit: contain; {"filter: brightness(0) invert(1) opacity(0.92);" if theme.mode == "dark" else ""} }}
.brand-bar {{
  height: 7px; border-radius: 4px; flex-shrink: 0;
  background: linear-gradient(90deg, #{theme.top_bar_color} 0%, #{theme.top_bar_grad_end} 100%);
  box-shadow: 0 2px 8px rgba(21, 67, 224, 0.22);
}}
/* Top Lead & Bottom Takeaway Ribbons */
.ribbon {{
  flex-shrink: 0; height: 60px; border-radius: 14px;
  background: linear-gradient(90deg, #{theme.ribbon_bg} 0%, #{theme.ribbon_bg_end} 50%, #{theme.ribbon_bg} 100%);
  border: 1px solid #{theme.ribbon_border};
  box-shadow: inset 0 1px 0 rgba(255,255,255,0.85), 0 3px 10px rgba(13, 59, 199, 0.05);
  display: flex; align-items: center; justify-content: center;
  padding: 0 28px;
  font-size: 24px; font-weight: 700; color: #{theme.ribbon_text};
  letter-spacing: 0.1px;
}}
.takeaway {{
  height: 60px; gap: 14px;
  color: #{theme.title_color};
}}
.takeaway-arrow {{
  display: inline-flex; align-items: center; gap: 12px;
  color: #{theme.accent_primary}; font-weight: 800; font-size: 26px;
}}
.takeaway-sep {{ width: 2.5px; height: 24px; background: #{theme.accent_primary}; opacity: 0.75; border-radius: 2px; }}

/* Main Content Area */
.main-body {{
  flex: 1; min-height: 0; display: flex; gap: 20px;
}}
/* Footer */
.footer {{
  height: 24px; flex-shrink: 0;
  display: flex; align-items: center; justify-content: space-between;
  font-size: 14px; color: #{theme.muted_text};
}}
.page-num {{ font-family: "StudioMono", monospace; font-size: 17px; font-weight: 600; color: #{theme.body_text}; }}

/* Header-Capped Studio Panel */
.panel {{
  background: #{theme.panel_bg};
  border: 1.5px solid #{theme.panel_border};
  border-radius: 18px;
  box-shadow: 0 10px 28px -10px rgba(13, 59, 199, 0.11), 0 2px 6px rgba(15, 23, 42, 0.04);
  display: flex; flex-direction: column; overflow: hidden;
  min-width: 0;
}}
.panel-cap {{
  {cap_css}
  min-height: 58px; padding: 0 22px;
  display: flex; align-items: center; gap: 12px;
  font-size: 25px; font-weight: 800; letter-spacing: 0.3px;
  box-shadow: inset 0 1px 0 rgba(255,255,255,0.22);
  flex-shrink: 0;
}}
.panel-body {{
  flex: 1; min-height: 0; padding: 16px;
  display: flex; flex-direction: column; gap: 12px;
  position: relative;
}}

/* Signature Icon + Divider Subcard */
.subcard {{
  background: linear-gradient(180deg, #{theme.subcard_bg} 0%, #{theme.subcard_bg_end} 100%);
  border: 1.25px solid #{theme.subcard_border};
  border-radius: 14px;
  padding: 14px 18px;
  display: flex; align-items: center; gap: 16px;
  box-shadow: inset 0 1px 0 rgba(255,255,255,0.9), 0 2px 8px rgba(13, 59, 199, 0.04);
  min-height: 0;
}}
.subcard.compact {{ padding: 10px 14px; gap: 11px; border-radius: 12px; }}
.subcard.spotlight {{
  background: linear-gradient(180deg, #{theme.spotlight_bg} 0%, #{theme.spotlight_bg} 100%);
  border: 1.5px solid #{theme.spotlight_border};
  box-shadow: 0 4px 14px rgba(224, 58, 50, 0.10);
}}
.subcard .vdiv {{
  width: 2px; align-self: stretch; min-height: 32px; border-radius: 2px;
  background: linear-gradient(180deg, transparent 0%, #{theme.divider_color} 18%, #{theme.divider_color} 82%, transparent 100%);
  flex-shrink: 0;
}}
.subcard.spotlight .vdiv {{
  background: linear-gradient(180deg, transparent 0%, #{theme.spotlight_border} 18%, #{theme.spotlight_border} 82%, transparent 100%);
}}
.subcard .txt {{ flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 5px; }}
.subcard .stitle {{ font-size: 24px; font-weight: 800; color: #{theme.subcard_title}; line-height: 1.25; }}
.subcard.spotlight .stitle {{ color: #{theme.spotlight_text}; }}
.subcard .sdesc {{ font-size: 19.5px; font-weight: 480; color: #{theme.body_text}; line-height: 1.42; }}
.subcard.compact .stitle {{ font-size: 19.5px; }}
.subcard.compact .sdesc {{ font-size: 16px; line-height: 1.32; }}
.subcard.tight {{ padding: 8px 11px; gap: 9px; border-radius: 11px; }}
.subcard.tight .stitle {{ font-size: 17.5px; }}
.subcard.tight .sdesc {{ font-size: 14.5px; line-height: 1.26; }}

/* Pills & Photos */
.pill {{
  display: inline-flex; align-items: center; justify-content: center;
  padding: 6px 16px; border-radius: 999px;
  background: #{theme.pill_blue_bg}; color: #{theme.title_color};
  font-size: 17px; font-weight: 700;
  border: 1px solid rgba(198, 216, 250, 0.8);
}}
.pill.solid {{
  background: linear-gradient(90deg, #{theme.header_bg}, #{theme.header_bg_end});
  color: #fff; border: none;
}}
.photo-box {{
  position: relative; border-radius: 14px; overflow: hidden;
  border: 1.2px solid #{theme.subcard_border};
  box-shadow: 0 4px 12px rgba(15, 23, 42, 0.08);
  flex-shrink: 0;
}}
.photo-box img {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
.photo-cap {{
  position: absolute; bottom: 8px; left: 50%; transform: translateX(-50%);
  background: {"rgba(10, 19, 32, 0.88)" if theme.mode == "dark" else "rgba(255, 255, 255, 0.92)"}; backdrop-filter: blur(8px);
  border: 1px solid {"rgba(67, 96, 132, 0.95)" if theme.mode == "dark" else "rgba(184, 204, 245, 0.9)"};
  padding: 4px 16px; border-radius: 999px;
  font-size: 15px; font-weight: 700; color: #{theme.title_color};
  white-space: nowrap;
  box-shadow: 0 2px 6px rgba(15, 23, 42, 0.12);
}}

/* Red Spotlight Callout */
.callout {{
  background: #{theme.spotlight_bg};
  border: 1.8px solid #{theme.spotlight_border};
  border-radius: 12px; padding: 10px 18px; text-align: center;
  box-shadow: 0 5px 14px rgba(224, 58, 50, 0.12);
  display: flex; flex-direction: column; align-items: center; justify-content: center;
}}
.stack-fill {{ display: flex; flex-direction: column; gap: 11px; flex: 1; min-height: 0; }}
.stack-fill > .subcard {{ flex: 1; }}
.callout-title {{ font-size: 20.5px; font-weight: 800; color: #{theme.spotlight_text}; line-height: 1.25; }}
.callout-sub {{ font-size: 15.5px; font-weight: 500; color: #{theme.body_text}; margin-top: 3px; }}

/* Chart Card */
.chart-card {{
  background: #{theme.panel_bg}; border: 1.25px solid #{theme.subcard_border};
  border-radius: 14px; padding: 10px 12px;
  display: flex; flex-direction: column; align-items: center; gap: 6px;
  box-shadow: 0 3px 10px rgba(13, 59, 199, 0.04);
  min-height: 0;
}}
.chart-card img {{ width: 100%; flex: 1; min-height: 0; object-fit: contain; display: block; }}
.value-row {{
  background: linear-gradient(180deg, #{theme.subcard_bg} 0%, #{theme.subcard_bg_end} 100%);
  border: 1.2px solid #{theme.subcard_border}; border-radius: 12px;
  padding: 12px 18px; display: flex; align-items: center; gap: 14px;
  font-size: 22px; font-weight: 800; color: #{theme.title_color};
}}
sub {{ font-size: 0.72em; vertical-align: sub; }}
"""


def _svg_brace_h(width: int, height: int, color: str, pointing: str = "up") -> str:
    """Smooth cubic Bezier horizontal curly brace (like Weiqiao S07 & S09)."""
    mid = width / 2.0
    if pointing == "up":
        # Ends at bottom (y=height-2), peak tip at top (y=2)
        d = (
            f"M 3 {height-2} C 3 {height*0.42:.1f}, 18 {height*0.42:.1f}, 28 {height*0.42:.1f} "
            f"L {mid-16:.1f} {height*0.42:.1f} C {mid-5:.1f} {height*0.42:.1f}, {mid:.1f} {height*0.20:.1f}, {mid:.1f} 2 "
            f"C {mid:.1f} {height*0.20:.1f}, {mid+5:.1f} {height*0.42:.1f}, {mid+16:.1f} {height*0.42:.1f} "
            f"L {width-28:.1f} {height*0.42:.1f} C {width-18:.1f} {height*0.42:.1f}, {width-3:.1f} {height*0.42:.1f}, {width-3:.1f} {height-2}"
        )
    else:
        # Ends at top (y=2), peak tip at bottom (y=height-2)
        d = (
            f"M 3 2 C 3 {height*0.58:.1f}, 18 {height*0.58:.1f}, 28 {height*0.58:.1f} "
            f"L {mid-16:.1f} {height*0.58:.1f} C {mid-5:.1f} {height*0.58:.1f}, {mid:.1f} {height*0.80:.1f}, {mid:.1f} {height-2} "
            f"C {mid:.1f} {height*0.80:.1f}, {mid+5:.1f} {height*0.58:.1f}, {mid+16:.1f} {height*0.58:.1f} "
            f"L {width-28:.1f} {height*0.58:.1f} C {width-18:.1f} {height*0.58:.1f}, {width-3:.1f} {height*0.58:.1f}, {width-3:.1f} 2"
        )
    return (
        f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" fill="none" style="display:block;">'
        f'<path d="{d}" stroke="#{color}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    )


def _svg_arrow(color: str, direction: str = "right", size: int = 22) -> str:
    if direction == "down":
        return (
            f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" style="flex-shrink:0;display:block;">'
            f'<path d="M12 4v15m0 0l-5.5-5.5M12 19l5.5-5.5" stroke="#{color}" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"/></svg>'
        )
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" style="flex-shrink:0;display:block;">'
        f'<path d="M4 12h15m0 0l-5.5-5.5M19 12l-5.5 5.5" stroke="#{color}" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    )


def _render_subcard(it: Dict[str, Any], theme: ThemePreset, compact: bool = False, tight: bool = False) -> str:
    sp = bool(it.get("spotlight"))
    ic_col = theme.spotlight_border if sp else theme.accent_primary
    cls = "subcard" + (" tight" if tight else (" compact" if compact else "")) + (" spotlight" if sp else "")
    ic_sz = 26 if tight else (32 if compact else 44)
    ic_html = inline_icon(it.get("icon", "gear"), ic_col, size=ic_sz, stroke=2.0) if it.get("icon") else ""
    div = '<div class="vdiv"></div>' if ic_html else ""
    desc = f'<div class="sdesc">{esc(it.get("desc", ""))}</div>' if it.get("desc") else ""
    return f'<div class="{cls}">{ic_html}{div}<div class="txt"><div class="stitle">{esc(it.get("title", ""))}</div>{desc}</div></div>'


def _panel_cap(title: str, icon: Optional[str], theme: ThemePreset) -> str:
    ic_col = theme.accent_primary if theme.name == "engineering_slate" else "FFFFFF"
    ic_html = inline_icon(icon, ic_col, size=24, stroke=2.2) if icon else ""
    return f'<div class="panel-cap">{ic_html}<span>{esc(title)}</span></div>'


# ---- Layout Renderers (Studio 4K HTML/CSS/SVG) ----

def _body_l02(data: Dict[str, Any], theme: ThemePreset, base_dir: Optional[Path]) -> str:
    steps = data.get("steps", [])
    n = max(1, len(steps))
    dark = theme.mode == "dark"
    step_bg = (
        f"linear-gradient(180deg,#{theme.subcard_bg},#{theme.subcard_bg_end})"
        if dark else "linear-gradient(180deg,#F4F8FF,#E5F0FF)"
    )
    step_fallback_bg = (
        f"radial-gradient(circle at 50% 45%,#{theme.panel_bg},#{theme.subcard_bg})"
        if dark else "radial-gradient(circle at 50% 45%,#FFFFFF,#DCEAFF)"
    )
    step_cards = []
    for idx, st in enumerate(steps):
        uri = img_data_uri(resolve_asset(st.get("photo"), base_dir))
        if uri:
            visual_top = f'<div style="height:126px;overflow:hidden;"><img src="{uri}" style="width:100%;height:100%;object-fit:cover;display:block;"/></div>'
        else:
            visual_top = (
                f'<div style="height:126px;display:flex;align-items:center;justify-content:center;'
                f'background:{step_fallback_bg};">'
                f'{inline_icon(st.get("icon","gear"), theme.accent_primary, size=50, stroke=1.9)}</div>'
            )
        step_cards.append(
            f'<div style="flex:1;min-width:0;background:{step_bg};'
            f'border:1.3px solid #{theme.subcard_border};border-radius:14px;overflow:hidden;'
            f'box-shadow:0 4px 12px rgba(13,59,199,0.08);display:flex;flex-direction:column;">'
            f'  {visual_top}'
            f'  <div style="height:46px;display:flex;align-items:center;justify-content:center;font-size:19.5px;font-weight:800;color:#{theme.title_color};">{esc(st.get("label",""))}</div>'
            f'</div>'
        )
        if idx < len(steps) - 1:
            step_cards.append(f'<div style="display:flex;align-items:center;flex-shrink:0;">{_svg_arrow(theme.accent_primary, "right", 20)}</div>')

    # Data-driven spotlight callouts, positioned approximately over their step ranges.
    callout_area = ""
    if data.get("callouts"):
        callout_html = []
        for co in data.get("callouts", []):
            s_idx = max(0, min(n - 1, int(co.get("start_step", 0))))
            e_idx = max(s_idx, min(n - 1, int(co.get("end_step", s_idx))))
            center = ((s_idx + e_idx + 1) / 2.0) / n * 100.0
            span_pct = (e_idx - s_idx + 1) / n * 100.0
            width_pct = min(50.0, max(26.0, span_pct - 2.0))
            left_pct = max(0.4, min(99.6 - width_pct, center - width_pct / 2.0))
            tier = int(co.get("tier", 0))
            top_px = 4 if tier else 92
            sub_html = (
                f'<div class="callout-sub">{esc(co.get("subtitle",""))}</div>'
                if co.get("subtitle") else ""
            )
            callout_html.append(
                f'<div style="position:absolute;left:{left_pct:.2f}%;top:{top_px}px;width:{width_pct:.2f}%;'
                f'display:flex;flex-direction:column;align-items:center;">'
                f'  <div class="callout" style="width:100%;padding:8px 10px;">'
                f'    <div class="callout-title">{esc(co.get("title",""))}</div>'
                f'    {sub_html}'
                f'  </div>'
                f'  <svg width="100%" height="20" viewBox="0 0 100 20" preserveAspectRatio="none" fill="none" style="display:block;">'
                f'    <path d="M2 1V8H98V1M50 8V18" stroke="#{theme.spotlight_border}" stroke-width="1.4" vector-effect="non-scaling-stroke" stroke-linecap="round"/>'
                f'  </svg>'
                f'</div>'
            )
        callout_area = (
            '<div style="position:relative;height:196px;width:100%;flex-shrink:0;">'
            + "".join(callout_html)
            + "</div>"
        )

    # Lower branch row (e.g. data feedback / asset accumulation), data-driven.
    b_steps = data.get("branch_steps", [])
    b_html = []
    for idx, bs in enumerate(b_steps):
        uri = img_data_uri(resolve_asset(bs.get("photo"), base_dir))
        if uri:
            visual = f'<div style="height:88px;overflow:hidden;"><img src="{uri}" style="width:100%;height:100%;object-fit:cover;display:block;"/></div>'
        else:
            visual = (
                f'<div style="height:88px;display:flex;align-items:center;justify-content:center;'
                f'background:{step_fallback_bg};">{inline_icon(bs.get("icon","gear"), theme.accent_primary, size=38, stroke=1.9)}</div>'
            )
        b_html.append(
            f'<div style="width:196px;background:{step_bg};'
            f'border:1.3px solid #{theme.subcard_border};border-radius:13px;overflow:hidden;box-shadow:0 4px 10px rgba(13,59,199,0.07);">'
            f'  {visual}'
            f'  <div style="height:40px;display:flex;align-items:center;justify-content:center;font-size:19px;font-weight:800;color:#{theme.title_color};">{esc(bs.get("label",""))}</div>'
            f'</div>'
        )
        if idx < len(b_steps) - 1:
            b_html.append(_svg_arrow(theme.accent_primary, "right", 22))

    branch_callout = data.get("branch_callout") or {}
    branch_row = ""
    if b_steps:
        branch_callout_html = ""
        if branch_callout.get("title"):
            branch_callout_html = (
                '<svg width="38" height="114" viewBox="0 0 38 114" fill="none" style="flex-shrink:0;">'
                f'<path d="M 4 6 C 18 6, 18 16, 18 26 L 18 44 C 18 52, 26 57, 34 57 C 26 57, 18 62, 18 70 L 18 88 C 18 98, 18 108, 4 108" stroke="#{theme.spotlight_border}" stroke-width="2.6" stroke-linecap="round"/>'
                '</svg>'
                f'<div class="callout" style="width:248px;padding:16px 18px;">'
                f'  <div class="callout-title" style="font-size:19px;">{esc(branch_callout.get("title",""))}</div>'
                '</div>'
            )
        branch_row = (
            '<div style="display:flex;align-items:center;justify-content:center;gap:16px;padding-bottom:4px;">'
            + "".join(b_html)
            + branch_callout_html
            + "</div>"
        )

    # Data reflow / recycle label.
    recycle_label = data.get("recycle_label", "")
    recycle_row = ""
    if recycle_label:
        font_size = 14.5 if len(str(recycle_label)) <= 18 else 12.8
        recycle_row = (
            '<div style="display:flex;align-items:center;justify-content:center;gap:14px;padding:2px 0;flex-shrink:0;">'
            '<svg width="520" height="36" viewBox="0 0 520 36" fill="none">'
            f'  <path d="M 465 2 L 465 18 Q 465 24 457 24 L 68 24 Q 60 24 60 18 L 60 6" stroke="#{theme.accent_primary}" stroke-width="2.2" fill="none"/>'
            f'  <path d="M 54 12 L 60 4 L 66 12" stroke="#{theme.accent_primary}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>'
            f'  <rect x="118" y="6" width="286" height="28" rx="14" fill="#{theme.pill_blue_bg}" stroke="#{theme.subcard_border}" stroke-width="1.2"/>'
            f'  <text x="261" y="25" text-anchor="middle" fill="#{theme.title_color}" font-size="{font_size}" font-weight="700" font-family="StudioSans">{esc(recycle_label)}</text>'
            '</svg>'
            '</div>'
        )

    pains = "\n".join(_render_subcard(p, theme) for p in data.get("pain_points", []))
    disc = (
        f'<div style="position:absolute;top:12px;right:20px;font-size:14px;color:#{theme.muted_text};">{esc(data.get("disclaimer",""))}</div>'
        if data.get("disclaimer") else ""
    )

    return f"""
<div class="panel" style="flex: 67.5;">
  {_panel_cap(data.get("left_title", ""), data.get("left_icon", "factory"), theme)}
  <div class="panel-body" style="padding:16px 20px 12px 20px;justify-content:space-between;gap:8px;">
    {disc}
    {callout_area}
    <div style="display:flex;align-items:center;gap:6px;width:100%;">
      {''.join(step_cards)}
    </div>
    {recycle_row}
    {branch_row}
  </div>
</div>

<div class="panel" style="flex: 32.5;">
  {_panel_cap(data.get("right_title", ""), data.get("right_icon", "target"), theme)}
  <div class="panel-body" style="padding:20px;">
    <div class="stack-fill" style="gap:14px;">{pains}</div>
  </div>
</div>
"""


def _body_l03(data: Dict[str, Any], theme: ThemePreset, base_dir: Optional[Path]) -> str:
    # Col 1: Sources + Photo
    srcs = "\n".join(_render_subcard(s, theme, compact=True) for s in data.get("sources", []))
    l_photo = data.get("left_photo")
    lp_html = ""
    if l_photo:
        uri = img_data_uri(resolve_asset(l_photo.get("path") or l_photo.get("photo"), base_dir))
        if uri:
            lp_html = f'<div class="photo-box" style="height:172px;"><img src="{uri}"/><div class="photo-cap">{esc(l_photo.get("caption",""))}</div></div>'
        elif l_photo.get("photo_prompt"):
            lp_html = f'<div class="photo-box" style="height:140px;display:flex;align-items:center;justify-content:center;background:#{theme.subcard_bg};border:1.5px dashed #{theme.divider_color};color:#{theme.muted_text};font-size:15px;padding:12px;text-align:center;">[待生成无字配图：{esc(l_photo.get("caption") or l_photo.get("photo_prompt","")[:28])}]</div>'

    # Col 2: Hub-and-Spoke Knowledge Base
    dark = theme.mode == "dark"
    badge_bg = theme.panel_bg if dark else "fff"
    halos = ("rgba(72,118,170,0.16)", "rgba(96,154,204,0.16)") if dark else ("rgba(219,234,254,0.30)", "rgba(219,234,254,0.35)")
    core_bg = ("radial-gradient(circle at 35% 30%, #1A3552 0%, #0D1D30 68%, #091522 100%)" if dark else "radial-gradient(circle at 35% 30%, #FFFFFF 0%, #E0ECFF 68%, #C9DEFF 100%)")
    core_border = theme.panel_border if dark else "FFFFFF"
    screen_bg = theme.panel_bg if dark else "FFFFFF"
    bubble_bg = theme.subcard_bg if dark else "EEF2F8"
    base_top = "#41556B" if dark else "#CBD5E1"
    base_bottom = "#1E2D3E" if dark else "#94A3B8"
    hub_cards = data.get("hub_cards", [])[:4]
    positions = [
        "top:28px;left:12px;",
        "top:28px;right:12px;",
        "bottom:20px;left:12px;",
        "bottom:20px;right:12px;",
    ]
    quads = []
    for idx, hc in enumerate(hub_cards):
        quads.append(
            f'<div style="position:absolute;{positions[idx]}width:254px;height:196px;'
            f'background:linear-gradient(180deg,#{theme.subcard_bg},#{theme.subcard_bg_end});'
            f'border:1.3px solid #{theme.subcard_border};border-radius:18px;'
            f'box-shadow:0 6px 18px rgba(13,59,199,0.07);'
            f'display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;padding:18px 14px;text-align:center;">'
            f'  <div style="width:52px;height:52px;border-radius:50%;background:#{badge_bg};border:1.3px solid #{theme.subcard_border};'
            f'  display:flex;align-items:center;justify-content:center;box-shadow:0 3px 8px rgba(13,59,199,0.08);margin-bottom:2px;">'
            f'    {inline_icon(hc.get("icon","layers"), theme.accent_primary, size=28, stroke=2.0)}'
            f'  </div>'
            f'  <div style="font-size:22.5px;font-weight:800;color:#{theme.title_color};">{esc(hc.get("title",""))}</div>'
            f'  <div style="font-size:17.5px;color:#{theme.body_text};line-height:1.38;">{esc(hc.get("desc",""))}</div>'
            f'</div>'
        )

    # Col 3: Sleek Laptop Mockup + Compact Apps
    apps = []
    for ap in data.get("apps", []):
        apps.append(
            f'<div class="subcard compact" style="padding:11px 14px;">'
            f'  {inline_icon(ap.get("icon","chat"), theme.accent_primary, size=26)}'
            f'  <div class="vdiv"></div>'
            f'  <div style="display:flex;align-items:baseline;gap:10px;min-width:0;flex:1;">'
            f'    <span style="font-size:19px;font-weight:800;color:#{theme.subcard_title};white-space:nowrap;">{esc(ap.get("title",""))}</span>'
            f'    <span style="font-size:16px;color:#{theme.body_text};white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{esc(ap.get("desc",""))}</span>'
            f'  </div>'
            f'</div>'
        )

    return f"""
<div class="panel" style="flex: 31;">
  {_panel_cap(data.get("left_title",""), data.get("left_icon","database"), theme)}
  <div class="panel-body" style="justify-content:space-between;">
    <div class="stack-fill">{srcs}</div>
    {lp_html}
  </div>
</div>

<div class="panel" style="flex: 36;">
  {_panel_cap(data.get("center_title",""), data.get("center_icon","molecule"), theme)}
  <div class="panel-body" style="position:relative;">
    <!-- Concentric Halo SVG -->
    <svg width="100%" height="100%" viewBox="0 0 600 620" style="position:absolute;inset:0;pointer-events:none;">
      <circle cx="300" cy="316" r="196" fill="{halos[0]}" stroke="#{theme.divider_color}" stroke-width="2.5"/>
      <circle cx="300" cy="316" r="152" fill="{halos[1]}" stroke="#{theme.accent_primary}" stroke-opacity=".55" stroke-width="1.5" stroke-dasharray="6 5"/>
    </svg>
    {''.join(quads)}
    <!-- Center Core Circle -->
    <div style="position:absolute;left:50%;top:51%;transform:translate(-50%,-50%);width:222px;height:222px;border-radius:50%;
      background:{core_bg};
      border:5px solid #{core_border}; box-shadow:0 14px 32px rgba(13,59,199,0.18), 0 0 0 1.5px #{theme.subcard_border};
      display:flex;flex-direction:column;align-items:center;justify-content:center;gap:8px;text-align:center;">
      {inline_icon(data.get("hub_center_icon","database"), theme.accent_primary, size=52, stroke=2.0)}
      <div style="font-size:24px;font-weight:800;color:#{theme.title_color};line-height:1.25;">{esc(data.get("hub_center_title",""))}</div>
    </div>
  </div>
</div>

<div class="panel" style="flex: 33;">
  {_panel_cap(data.get("right_title",""), data.get("right_icon","laptop"), theme)}
  <div class="panel-body" style="justify-content:space-between;">
    <!-- Sleek Vector Laptop Mockup -->
    <div style="display:flex;flex-direction:column;align-items:center;padding:8px 0 4px 0;">
      <div style="width:420px;height:236px;background:#1E293B;border-radius:14px 14px 4px 4px;padding:11px;
        box-shadow:0 12px 26px rgba(15,23,42,0.18);display:flex;">
        <div style="flex:1;background:#{screen_bg};border-radius:6px;display:flex;overflow:hidden;">
          <div style="width:94px;background:linear-gradient(180deg,#648CF5,#4D74E8);padding:18px 12px;display:flex;flex-direction:column;gap:11px;">
            <div style="height:8px;border-radius:4px;background:rgba(255,255,255,0.82);width:85%;"></div>
            <div style="height:8px;border-radius:4px;background:rgba(255,255,255,0.58);width:72%;"></div>
            <div style="height:8px;border-radius:4px;background:rgba(255,255,255,0.58);width:90%;"></div>
            <div style="height:8px;border-radius:4px;background:rgba(255,255,255,0.45);width:64%;"></div>
          </div>
          <div style="flex:1;padding:14px 16px;display:flex;flex-direction:column;justify-content:space-between;">
            <div style="display:flex;align-items:center;justify-content:center;gap:6px;font-size:15px;font-weight:800;color:#{theme.title_color};">
              {inline_icon("chat", theme.accent_primary, size=18)}
              <span>{esc(data.get("mockup_title","智能问答"))}</span>
            </div>
            <div style="display:flex;flex-direction:column;gap:10px;">
              <div style="align-self:flex-start;width:66%;height:26px;border-radius:10px;background:#{bubble_bg};"></div>
              <div style="align-self:flex-end;width:74%;height:38px;border-radius:10px;background:linear-gradient(90deg,#5C85F2,#3B66E5);padding:8px 12px;display:flex;flex-direction:column;gap:6px;">
                <div style="height:4px;border-radius:2px;background:rgba(255,255,255,0.85);width:92%;"></div>
                <div style="height:4px;border-radius:2px;background:rgba(255,255,255,0.65);width:68%;"></div>
              </div>
            </div>
            <div style="height:30px;border-radius:999px;border:1.5px solid #{theme.accent_primary};display:flex;align-items:center;justify-content:flex-end;padding-right:10px;">
              <div style="width:14px;height:14px;border-radius:50%;background:#{theme.accent_primary};opacity:0.85;"></div>
            </div>
          </div>
        </div>
      </div>
      <div style="width:486px;height:14px;background:linear-gradient(180deg,{base_top},{base_bottom});border-radius:2px 2px 10px 10px;"></div>
    </div>

    <div style="display:flex;flex-direction:column;gap:11px;">
      {''.join(apps)}
    </div>
  </div>
</div>
"""


def _render_chart_widget(cspec: Dict[str, Any], theme: ThemePreset, base_dir: Optional[Path], w_in: float = 3.5, h_in: float = 2.2) -> str:
    title = f'<div class="pill" style="font-size:14px;padding:4px 12px;">{esc(cspec.get("title",""))}</div>' if cspec.get("title") else ""
    if cspec.get("kind") == "image":
        uri = img_data_uri(resolve_asset(cspec.get("path"), base_dir))
    else:
        png = render_scientific_chart(cspec, width_in=w_in, height_in=h_in, accent=theme.accent_primary, dark_mode=(theme.mode == "dark"))
        uri = bytes_data_uri(png)
    return f'<div class="chart-card" style="flex:1;min-width:0;">{title}<img src="{uri}"/></div>'


def _body_l04(data: Dict[str, Any], theme: ThemePreset, base_dir: Optional[Path]) -> str:
    # Col 1: Challenges + Photo
    chals = "\n".join(_render_subcard(c, theme, compact=True) for c in data.get("challenges", []))
    lp = data.get("left_photo")
    lp_html = ""
    if lp:
        uri = img_data_uri(resolve_asset(lp.get("path") or lp.get("photo"), base_dir))
        if uri:
            lp_html = f'<div class="photo-box" style="height:178px;"><img src="{uri}"/><div class="photo-cap">{esc(lp.get("caption",""))}</div></div>'
        elif lp.get("photo_prompt"):
            lp_html = f'<div class="photo-box" style="height:140px;display:flex;align-items:center;justify-content:center;background:#{theme.subcard_bg};border:1.5px dashed #{theme.divider_color};color:#{theme.muted_text};font-size:15px;padding:12px;text-align:center;">[待生成无字配图：{esc(lp.get("caption") or lp.get("photo_prompt","")[:28])}]</div>'

    # Col 2: Top 3 fusion methods
    m_parts = []
    methods = data.get("methods", [])
    for idx, mt in enumerate(methods):
        m_parts.append(f'<div style="flex:1;min-width:0;">{_render_subcard(mt, theme, tight=True)}</div>')
        if idx < len(methods) - 1:
            m_parts.append(f'<div style="font-size:24px;font-weight:900;color:#{theme.accent_primary};flex-shrink:0;">+</div>')

    mode = data.get("center_mode", "io_model")
    mid_html = ""
    if mode == "io_model":
        ins = "\n".join(_render_subcard(i, theme, tight=True) for i in data.get("inputs", []))
        outs = "\n".join(_render_subcard(o, theme, tight=True) for o in data.get("outputs", []))
        core = data.get("core_model", {})
        bcharts = "".join(_render_chart_widget(bc, theme, base_dir, w_in=3.6, h_in=2.1) for bc in data.get("bottom_charts", []))
        mid_html = f"""
        <div style="display:flex;justify-content:center;">{_svg_brace_h(560, 26, theme.accent_primary, "down")}</div>
        <div style="display:flex;align-items:center;gap:12px;">
          <div style="flex:33;display:flex;flex-direction:column;gap:8px;min-width:0;">{ins}</div>
          {_svg_arrow(theme.accent_primary, "right", 22)}
          <div class="callout" style="flex:28;height:186px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:10px;border-radius:16px;">
            {inline_icon(core.get("icon","molecule"), theme.spotlight_border, size=50, stroke=2.0)}
            <div class="callout-title" style="font-size:22px;">{esc(core.get("title",""))}</div>
          </div>
          {_svg_arrow(theme.accent_primary, "right", 22)}
          <div style="flex:33;display:flex;flex-direction:column;gap:8px;min-width:0;">{outs}</div>
        </div>
        <div style="flex:1;min-height:0;display:flex;gap:12px;">{bcharts}</div>
        """
    elif mode == "visual_funnel":
        v_cards = []
        for vp in data.get("visual_panels", []):
            uri = img_data_uri(resolve_asset(vp.get("path"), base_dir))
            v_cards.append(
                f'<div style="flex:1;background:#{theme.panel_bg if theme.mode == "dark" else "fff"};border:1.25px solid #{theme.subcard_border};border-radius:14px;padding:8px;display:flex;flex-direction:column;gap:8px;min-width:0;">'
                f'  <div style="flex:1;border-radius:10px;overflow:hidden;min-height:0;"><img src="{uri}" style="width:100%;height:100%;object-fit:cover;display:block;"/></div>'
                f'  <div style="text-align:center;font-size:15px;font-weight:700;color:#{theme.title_color};">{esc(vp.get("caption",""))}</div>'
                f'</div>'
            )
        f_cards = []
        fsteps = data.get("funnel_steps", [])
        for idx, fs in enumerate(fsteps):
            sp = bool(fs.get("spotlight"))
            cls = "callout" if sp else "subcard"
            st_col = theme.spotlight_text if sp else theme.title_color
            f_cards.append(
                f'<div class="{cls}" style="flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:4px;padding:10px 12px;text-align:center;">'
                f'  <div style="font-size:18px;font-weight:800;color:#{st_col};">{esc(fs.get("title",""))}</div>'
                f'  <div style="font-size:14px;color:#{theme.body_text};">{esc(fs.get("desc",""))}</div>'
                f'</div>'
            )
            if idx < len(fsteps) - 1:
                f_cards.append(f'<div style="display:flex;justify-content:center;">{_svg_arrow(theme.accent_primary, "down", 20)}</div>')
        bar = f'<div class="pill" style="width:100%;height:48px;border-radius:12px;font-size:16.5px;">{esc(data.get("bottom_output_bar",""))}</div>' if data.get("bottom_output_bar") else ""
        mid_html = f"""
        <div style="flex:1;min-height:0;display:flex;gap:14px;">
          <div style="flex:69;display:flex;gap:12px;min-width:0;">{''.join(v_cards)}</div>
          <div style="flex:31;display:flex;flex-direction:column;gap:8px;min-width:0;">{''.join(f_cards)}</div>
        </div>
        {bar}
        """
    elif mode == "evolution_metrics":
        evo = data.get("evolution", {})
        estages = []
        stages = evo.get("stages", [])
        for idx, stg in enumerate(stages):
            estages.append(
                f'<div style="flex:1;display:flex;flex-direction:column;align-items:center;gap:12px;">'
                f'  <div style="width:118px;height:118px;border-radius:50%;background:{"radial-gradient(circle at 35% 30%,#1A3552,#0D1D30 75%,#091522)" if theme.mode == "dark" else "radial-gradient(circle at 35% 30%,#fff,#DCEAFF 75%,#C4DBFF)"};'
                f'  border:1.5px solid #{theme.subcard_border};box-shadow:0 8px 18px rgba(13,59,199,0.10);display:flex;align-items:center;justify-content:center;">'
                f'    {inline_icon(stg.get("icon","crystal"), theme.accent_primary, size=48)}'
                f'  </div>'
                f'  <div class="pill" style="min-width:110px;">{esc(stg.get("label",""))}</div>'
                f'</div>'
            )
            if idx < len(stages) - 1:
                estages.append(f'<div style="margin-top:-32px;">{_svg_arrow(theme.accent_primary, "right", 22)}</div>')
        mbox = data.get("metrics_box", {})
        mitems = "".join(
            f'<div style="display:flex;align-items:center;gap:10px;padding:8px 6px;border-bottom:1px solid rgba(198,216,250,0.5);font-size:18px;font-weight:700;color:#{theme.body_text};">'
            f'{inline_icon("check_square", theme.accent_primary, size=22)}<span>{esc(mi)}</span></div>'
            for mi in mbox.get("items", [])
        )
        binp = data.get("bottom_input", {})
        intags = "".join(
            f'<div style="flex:1;background:#{theme.subcard_bg if theme.mode == "dark" else "fff"};border:1.1px solid #{theme.subcard_border};border-radius:10px;padding:8px 4px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;">'
            f'{inline_icon(tg.get("icon","sliders"), theme.accent_primary, size=32)}'
            f'<span style="font-size:17px;font-weight:800;color:#{theme.title_color};">{esc(tg.get("label",""))}</span></div>'
            for tg in binp.get("items", [])
        )
        bout = data.get("bottom_output", {})
        mid_html = f"""
        <div style="flex:62;min-height:0;display:flex;gap:14px;">
          <div class="chart-card" style="flex:62;align-items:stretch;justify-content:space-between;padding:14px 18px;">
            <div style="font-size:15px;font-weight:700;color:#{theme.muted_text};">{esc(evo.get("title",""))}</div>
            <div style="display:flex;align-items:center;justify-content:space-around;flex:1;">{''.join(estages)}</div>
          </div>
          <div style="flex:38;background:#{theme.subcard_bg};border:1.25px solid #{theme.subcard_border};border-radius:14px;padding:12px;display:flex;flex-direction:column;gap:8px;">
            <div class="pill solid" style="width:100%;height:38px;">{esc(mbox.get("title","预测关键指标"))}</div>
            <div style="display:flex;flex-direction:column;flex:1;justify-content:space-around;">{mitems}</div>
          </div>
        </div>
        <div style="flex:36;min-height:0;display:flex;align-items:center;gap:12px;">
          <div style="flex:48;height:100%;background:#{theme.subcard_bg};border:1.2px solid #{theme.subcard_border};border-radius:14px;padding:10px 14px;display:flex;flex-direction:column;gap:10px;">
            <div class="pill solid" style="align-self:center;padding:4px 20px;font-size:14.5px;">{esc(binp.get("title",""))}</div>
            <div style="display:flex;gap:8px;flex:1;align-items:stretch;">{intags}</div>
          </div>
          {_svg_arrow(theme.accent_primary, "right", 24)}
          <div style="flex:48;height:100%;background:#{theme.subcard_bg};border:1.2px solid #{theme.subcard_border};border-radius:14px;padding:10px 14px;display:flex;flex-direction:column;gap:10px;">
            <div class="pill solid" style="align-self:center;padding:4px 20px;font-size:14.5px;">{esc(bout.get("title",""))}</div>
            <div style="flex:1;display:flex;align-items:center;">{_render_subcard({"icon": bout.get("icon","clipboard"), "title": bout.get("headline",""), "desc": bout.get("desc","")}, theme, compact=True)}</div>
          </div>
        </div>
        """
    elif mode == "charts_only":
        bcharts = "".join(_render_chart_widget(bc, theme, base_dir, w_in=2.7, h_in=3.4) for bc in data.get("bottom_charts", []))
        mid_html = f'<div style="flex:1;min-height:0;display:flex;gap:12px;">{bcharts}</div>'

    # Col 3: Right Chart / Groups / Values / Compare Photos
    r_blocks = []
    if data.get("right_chart"):
        r_blocks.append(_render_chart_widget(data["right_chart"], theme, base_dir, w_in=3.8, h_in=2.9))
    for grp in data.get("right_groups", []):
        sp = bool(grp.get("spotlight"))
        cls = "callout" if sp else "subcard"
        ic_c = theme.spotlight_border if sp else theme.accent_primary
        t_c = theme.spotlight_text if sp else theme.title_color
        g_its = "".join(
            f'<div style="display:flex;align-items:flex-start;gap:9px;font-size:17px;color:#{theme.body_text};line-height:1.42;text-align:left;">'
            f'{inline_icon("check_square", theme.accent_primary, size=20)}<span>{esc(gi)}</span></div>'
            for gi in grp.get("items", [])
        )
        r_blocks.append(
            f'<div class="{cls}" style="flex-direction:column;align-items:stretch;gap:10px;padding:14px 16px;">'
            f'  <div style="display:flex;align-items:center;gap:9px;font-size:21px;font-weight:800;color:#{t_c};">{inline_icon(grp.get("icon","target"), ic_c, size=25)}<span>{esc(grp.get("title",""))}</span></div>'
            f'  {g_its}'
            f'</div>'
        )
    for val in data.get("values", []):
        ic = val.get("icon", "check_square") if isinstance(val, dict) else "check_square"
        txt = val.get("title", "") if isinstance(val, dict) else str(val)
        r_blocks.append(f'<div class="value-row">{inline_icon(ic, theme.accent_primary, size=24)}<span>{esc(txt)}</span></div>')
    if data.get("right_compare_photos"):
        rp = data["right_compare_photos"]
        u0 = img_data_uri(resolve_asset(rp[0].get("path"), base_dir))
        u1 = img_data_uri(resolve_asset(rp[1].get("path"), base_dir))
        r_blocks.append(
            f'<div style="display:flex;align-items:center;gap:8px;margin-top:auto;">'
            f'  <div style="flex:1;display:flex;flex-direction:column;gap:6px;">'
            f'    <div class="photo-box" style="height:142px;"><img src="{u0}"/></div>'
            f'    <div class="pill" style="font-size:13.5px;padding:3px 8px;">{esc(rp[0].get("caption",""))}</div>'
            f'  </div>'
            f'  {_svg_arrow(theme.accent_primary, "right", 20)}'
            f'  <div style="flex:1;display:flex;flex-direction:column;gap:6px;">'
            f'    <div class="photo-box" style="height:142px;"><img src="{u1}"/></div>'
            f'    <div class="pill" style="font-size:13.5px;padding:3px 8px;">{esc(rp[1].get("caption",""))}</div>'
            f'  </div>'
            f'</div>'
        )

    return f"""
<div class="panel" style="flex: 25;">
  {_panel_cap(data.get("left_title","01 问题与挑战"), data.get("left_icon","alert"), theme)}
  <div class="panel-body" style="justify-content:space-between;">
    <div class="stack-fill">{chals}</div>
    {lp_html}
  </div>
</div>

<div class="panel" style="flex: 48.5;">
  {_panel_cap(data.get("center_title","02 AI4S技术路线"), data.get("center_icon","molecule"), theme)}
  <div class="panel-body" style="gap:10px;">
    <div style="display:flex;align-items:center;gap:8px;flex-shrink:0;">{''.join(m_parts)}</div>
    {mid_html}
  </div>
</div>

<div class="panel" style="flex: 26.5;">
  {_panel_cap(data.get("right_title","03 应用价值（示意）"), data.get("right_icon","chart_bar"), theme)}
  <div class="panel-body" style="justify-content:space-between;gap:10px;">
    {''.join(r_blocks)}
  </div>
</div>
"""


def _body_l08(data: Dict[str, Any], theme: ThemePreset, base_dir: Optional[Path]) -> str:
    pilots = []
    for pl in data.get("pilots", []):
        sp = bool(pl.get("spotlight"))
        ic_c = theme.spotlight_border if sp else theme.accent_primary
        cls = "subcard spotlight" if sp else "subcard"
        goal = f'<div class="pill" style="margin-top:6px;justify-content:flex-start;padding:6px 14px;font-size:16px;font-weight:600;border-radius:10px;">✓&nbsp;&nbsp;{esc(pl["goal"])}</div>' if pl.get("goal") else ""
        pilots.append(
            f'<div class="{cls}" style="flex:1;padding:16px 20px;">'
            f'  {inline_icon(pl.get("icon","database"), ic_c, size=52, stroke=1.9)}'
            f'  <div class="vdiv"></div>'
            f'  <div class="txt" style="gap:6px;">'
            f'    <div class="stitle" style="font-size:24px;">{esc(pl.get("title",""))}</div>'
            f'    <div class="sdesc" style="font-size:18.5px;">{esc(pl.get("desc",""))}</div>'
            f'    {goal}'
            f'  </div>'
            f'</div>'
        )
    lnote = f'<div style="display:flex;align-items:center;gap:8px;font-size:14.5px;color:#{theme.muted_text};padding-top:2px;">{inline_icon("info", theme.accent_primary, size=18)}<span>{esc(data["left_note"])}</span></div>' if data.get("left_note") else ""

    stages_html = []
    stgs = data.get("stages", [])
    for idx, st in enumerate(stgs):
        sp = bool(st.get("spotlight"))
        cls = "callout" if sp else "subcard"
        ic_c = theme.spotlight_border if sp else theme.accent_primary
        tc = theme.spotlight_text if sp else theme.title_color
        stages_html.append(
            f'<div class="{cls}" style="flex:1;height:100%;flex-direction:column;justify-content:center;align-items:center;gap:12px;padding:14px 10px;text-align:center;">'
            f'  <div class="pill solid" style="width:84%;padding:5px 0;font-size:17px;">{esc(st.get("phase",""))}</div>'
            f'  {inline_icon(st.get("icon","layers"), ic_c, size=48, stroke=1.9)}'
            f'  <div style="font-size:21px;font-weight:800;color:#{tc};line-height:1.3;">{esc(st.get("title",""))}</div>'
            f'</div>'
        )
        if idx < len(stgs) - 1:
            stages_html.append(_svg_arrow(theme.accent_primary, "right", 22))

    coops = "".join(
        f'<div class="subcard compact" style="flex:1;justify-content:center;padding:16px 12px;">'
        f'{inline_icon(cp.get("icon","cube"), theme.accent_primary, size=32)}'
        f'<span style="font-size:20.5px;font-weight:800;color:#{theme.title_color};">{esc(cp.get("title",""))}</span></div>'
        for cp in data.get("coop_modes", [])
    )
    delivs = "".join(
        f'<div class="subcard compact" style="flex:1;justify-content:center;padding:16px 10px;">'
        f'{inline_icon(dv.get("icon","clipboard"), theme.accent_primary, size=28)}'
        f'<span style="font-size:18px;font-weight:800;color:#{theme.title_color};">{esc(dv.get("title",""))}</span></div>'
        for dv in data.get("deliverables", [])
    )
    rnote = f'<div style="text-align:center;font-size:14px;color:#{theme.muted_text};">{esc(data["right_note"])}</div>' if data.get("right_note") else ""

    return f"""
<div class="panel" style="flex: 42.5;">
  {_panel_cap(data.get("left_title","首期试点建议"), data.get("left_icon","factory"), theme)}
  <div class="panel-body" style="justify-content:space-between;gap:14px;">
    {''.join(pilots)}
    {lnote}
  </div>
</div>

<div class="panel" style="flex: 57.5;">
  {_panel_cap(data.get("right_title","实施路径建议"), data.get("right_icon","target"), theme)}
  <div class="panel-body" style="justify-content:space-between;gap:16px;">
    <div style="flex:40;display:flex;align-items:center;gap:10px;min-height:0;">{''.join(stages_html)}</div>
    <div class="panel" style="flex:26;box-shadow:none;border-radius:14px;">
      <div class="panel-cap" style="min-height:42px;font-size:18px;">{inline_icon("handshake", "FFFFFF", size=20)}<span>{esc(data.get("coop_title","合作方式"))}</span></div>
      <div class="panel-body" style="flex-direction:row;align-items:center;padding:12px;">{coops}</div>
    </div>
    <div class="panel" style="flex:26;box-shadow:none;border-radius:14px;">
      <div class="panel-cap" style="min-height:42px;font-size:18px;">{inline_icon("document", "FFFFFF", size=20)}<span>{esc(data.get("deliverables_title","建议交付物"))}</span></div>
      <div class="panel-body" style="flex-direction:row;align-items:center;padding:12px;">{delivs}</div>
    </div>
    {rnote}
  </div>
</div>
"""


def _body_l01_cover(spec: Dict[str, Any], theme: ThemePreset, base_dir: Optional[Path]) -> str:
    data = spec.get("data", {})

    # Optional Brand Pack Official Cover mode (1:1 visual parity with native PPTX cover)
    if (
        _ACTIVE_BRAND
        and _ACTIVE_BRAND.cover_bg_hex
        and _ACTIVE_BRAND.cover_art_path
        and _ACTIVE_BRAND.cover_art_path.exists()
        and not data.get("use_default_cover")
    ):
        bg_hex = _ACTIVE_BRAND.cover_bg_hex
        fg_hex = _ACTIVE_BRAND.cover_text_color or "FFFFFF"
        art_uri = img_data_uri(_ACTIVE_BRAND.cover_art_path)
        clogo_uri = img_data_uri(_ACTIVE_BRAND.cover_logo_path or _ACTIVE_BRAND.logo_path)
        logo_html = (
            f'<img src="{clogo_uri}" style="position:absolute;left:66px;top:52px;width:320px;height:45px;object-fit:contain;object-position:left center;z-index:4;"/>'
            if clogo_uri else ""
        )
        art_html = (
            f'<img src="{art_uri}" style="position:absolute;right:0;top:0;width:1068px;height:1080px;object-fit:cover;object-position:right center;z-index:1;"/>'
            if art_uri else ""
        )
        kicker_html = (
            f'<div style="font-size:34px;font-weight:400;color:#{fg_hex};opacity:0.95;margin-bottom:26px;letter-spacing:0.3px;">{esc(data["kicker"])}</div>'
            if data.get("kicker") else ""
        )
        meta_lines = [x for x in [data.get("subtitle"), data.get("client"), data.get("presenter"), data.get("date")] if x]
        meta_block = (
            '<div style="margin-top:46px;display:flex;flex-direction:column;gap:14px;">'
            + "".join(
                f'<div style="font-size:26px;font-weight:400;color:#{fg_hex};opacity:0.92;line-height:1.45;">{esc(line)}</div>'
                for line in meta_lines
            )
            + "</div>"
            if meta_lines else ""
        )
        return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"/>
<title>{esc(spec["title"])}</title>
<style>{base_css(theme)}</style>
</head>
<body>
<div style="position:relative;width:1920px;height:1080px;overflow:hidden;background:#{bg_hex};">
  {art_html}
  {logo_html}
  <div style="position:absolute;left:84px;top:234px;width:1280px;z-index:3;display:flex;flex-direction:column;">
    {kicker_html}
    <h1 style="font-size:62px;font-weight:750;color:#{fg_hex};line-height:1.22;letter-spacing:-0.5px;">{esc(spec["title"])}</h1>
    {meta_block}
  </div>
</div>
</body>
</html>"""

    logo_uri = img_data_uri(_ACTIVE_BRAND.logo_path if _ACTIVE_BRAND else None)
    logo_filter = "filter:brightness(0) invert(1) opacity(0.92);" if theme.mode == "dark" else ""
    logo_tag = f'<img src="{logo_uri}" style="height:44px;width:auto;object-fit:contain;{logo_filter}"/>' if logo_uri else ""
    kicker = (
        f'<div class="pill" style="font-size:18px;padding:7px 22px;letter-spacing:0.6px;margin-bottom:24px;">{esc(data["kicker"])}</div>'
        if data.get("kicker") else ""
    )
    subtitle = (
        f'<div style="font-size:25px;font-weight:450;color:#{theme.muted_text};line-height:1.5;margin-top:22px;max-width:1120px;">{esc(data["subtitle"])}</div>'
        if data.get("subtitle") else ""
    )
    meta_items = [x for x in [data.get("client"), data.get("presenter"), data.get("date")] if x]
    meta_html = (
        '<div style="display:flex;align-items:center;gap:18px;margin-top:auto;padding-bottom:36px;">'
        + '<span style="color:#CBD5E1;font-size:20px;">|</span>'.join(
            f'<span style="font-size:21px;font-weight:700;color:#{theme.subcard_title};">{esc(m)}</span>'
            for m in meta_items
        )
        + "</div>"
        if meta_items else ""
    )
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"/>
<title>{esc(spec["title"])}</title>
<style>{base_css(theme)}</style>
</head>
<body>
<div style="position:relative;width:1920px;height:1080px;overflow:hidden;background:
  radial-gradient(960px 620px at 22% 18%, rgba(21,67,224,0.055), transparent 65%),
  radial-gradient(840px 560px at 64% 92%, rgba(113,70,236,0.05), transparent 65%),
  #{theme.canvas_bg};display:flex;">

  <!-- Left Executive Content Column -->
  <div style="flex:1;padding:76px 84px 52px 96px;display:flex;flex-direction:column;position:relative;z-index:2;">
    <div style="margin-bottom:130px;">{logo_tag}</div>
    <div style="display:flex;align-items:stretch;gap:28px;">
      <div style="width:10px;border-radius:6px;background:linear-gradient(180deg,#{theme.accent_primary} 0%,#{theme.accent_secondary} 100%);flex-shrink:0;"></div>
      <div style="display:flex;flex-direction:column;align-items:flex-start;">
        {kicker}
        <h1 style="font-size:58px;font-weight:850;color:#{theme.title_color};line-height:1.18;letter-spacing:-0.8px;max-width:1060px;">{esc(spec["title"])}</h1>
        {subtitle}
      </div>
    </div>
    {meta_html}
    <div style="font-size:14px;color:#{theme.muted_text};">{esc(data.get("copyright") or theme.copyright_text)}</div>
  </div>

  <!-- Right Studio Optical Geometric Visual Band -->
  <div style="width:548px;height:1080px;position:relative;overflow:hidden;
    background:linear-gradient(148deg, #{theme.header_bg} 0%, #{theme.header_bg_end} 54%, #4F46E5 100%);
    box-shadow:-18px 0 48px rgba(13,59,199,0.16);flex-shrink:0;">
    <svg width="548" height="1080" viewBox="0 0 548 1080" fill="none" style="position:absolute;inset:0;">
      <!-- Subtle orbital precision rings -->
      <circle cx="340" cy="340" r="260" stroke="rgba(255,255,255,0.14)" stroke-width="1.5"/>
      <circle cx="340" cy="340" r="185" stroke="rgba(255,255,255,0.22)" stroke-width="1.5" stroke-dasharray="7 7"/>
      <circle cx="340" cy="340" r="105" fill="rgba(255,255,255,0.07)" stroke="rgba(255,255,255,0.26)" stroke-width="1.5"/>
      <circle cx="195" cy="790" r="220" stroke="rgba(255,255,255,0.12)" stroke-width="1.5"/>
      <circle cx="195" cy="790" r="130" fill="rgba(255,255,255,0.05)" stroke="rgba(255,255,255,0.18)" stroke-width="1.2"/>
      <!-- Precision scientific molecular lattice -->
      <g stroke="rgba(255,255,255,0.45)" stroke-width="2">
        <line x1="255" y1="295" x2="340" y2="340"/>
        <line x1="340" y1="340" x2="430" y2="275"/>
        <line x1="340" y1="340" x2="385" y2="442"/>
        <line x1="340" y1="340" x2="245" y2="418"/>
        <line x1="245" y1="418" x2="195" y2="540"/>
        <line x1="385" y1="442" x2="455" y2="535"/>
      </g>
      <circle cx="340" cy="340" r="14" fill="#FFFFFF"/>
      <circle cx="255" cy="295" r="9" fill="#93C5FD"/>
      <circle cx="430" cy="275" r="10" fill="#69CDE8"/>
      <circle cx="385" cy="442" r="11" fill="#C4B5FD"/>
      <circle cx="245" cy="418" r="8" fill="#FFFFFF" fill-opacity="0.85"/>
      <circle cx="195" cy="540" r="7" fill="#93C5FD"/>
      <circle cx="455" cy="535" r="7" fill="#69CDE8"/>
      <!-- Fine grid lines -->
      <line x1="0" y1="680" x2="548" y2="680" stroke="rgba(255,255,255,0.10)" stroke-width="1"/>
      <line x1="90" y1="0" x2="90" y2="1080" stroke="rgba(255,255,255,0.08)" stroke-width="1"/>
    </svg>
    <div style="position:absolute;bottom:64px;left:56px;right:56px;padding:24px 26px;border-radius:16px;
      background:rgba(255,255,255,0.12);backdrop-filter:blur(12px);border:1px solid rgba(255,255,255,0.22);color:#fff;">
      <div style="font-family:'StudioMono',monospace;font-size:13px;letter-spacing:1.8px;opacity:0.82;margin-bottom:8px;">AI FOR SCIENCE · FDE PLATFORM</div>
      <div style="font-size:21px;font-weight:700;line-height:1.4;">读 · 算 · 做 · 智<br/><span style="font-size:15.5px;font-weight:450;opacity:0.9;">全链条可编辑智能化研发方案</span></div>
    </div>
  </div>
</div>
</body>
</html>
"""


def _body_l05(data: Dict[str, Any], theme: ThemePreset, base_dir: Optional[Path]) -> str:
    # FDE S03 / Rongbai S02: Dry-Lab Left | Graduated 5-7 Center Layers | Wet-Lab Right + Closed-Loop Top/Bottom Arcs
    l_items = "".join(_render_subcard(it, theme, compact=True) for it in data.get("left_items", []))
    wet_bg = f"#{theme.success_bg}" if theme.mode == "dark" else "linear-gradient(180deg,#F3FDF9,#E6F8F1)"
    wet_bd = theme.success_border if theme.mode == "dark" else "A7E3CE"
    wet_ic = theme.success_text if theme.mode == "dark" else "0D7A5F"
    wet_tt = theme.success_text if theme.mode == "dark" else "065F46"
    r_items = "".join(
        f'<div class="subcard compact" style="background:{wet_bg};border-color:#{wet_bd};">'
        f'  {inline_icon(it.get("icon","flask"), wet_ic, size=28)}'
        f'  <div class="vdiv" style="background:linear-gradient(180deg,transparent,#{wet_bd},transparent);"></div>'
        f'  <div class="txt"><div class="stitle" style="color:#{wet_tt};">{esc(it.get("title",""))}</div>'
        f'  <div class="sdesc">{esc(it.get("desc",""))}</div></div>'
        f'</div>'
        for it in data.get("right_items", [])
    )

    palette = [
        ("0D3BC7", "1A50DE"),
        ("1759D6", "1E73D8"),
        ("1378C8", "1894BA"),
        ("14929A", "24A17E"),
        ("2F8B57", "469A4A"),
        ("4B8B42", "5A9742"),
        ("123F8A", "1D52A6"),
    ]
    layers = data.get("layers", [])
    nl = len(layers)
    layer_rows = []
    for idx, ly in enumerate(layers):
        c1, c2 = palette[idx % len(palette)]
        num = ly.get("num", nl - idx)
        layer_rows.append(
            f'<div style="flex:1;border-radius:14px;background:linear-gradient(95deg,#{c1} 0%,#{c2} 100%);'
            f'box-shadow:0 5px 14px rgba(15,23,42,0.10), inset 0 1px 0 rgba(255,255,255,0.22);'
            f'display:flex;align-items:center;padding:0 24px;gap:18px;color:#FFFFFF;min-height:0;">'
            f'  <div style="width:38px;height:38px;border-radius:50%;border:2px solid rgba(255,255,255,0.85);'
            f'  display:flex;align-items:center;justify-content:center;font-family:\'StudioMono\',monospace;font-size:17px;font-weight:800;flex-shrink:0;">{num}</div>'
            f'  {inline_icon(ly.get("icon","layers"), "FFFFFF", size=34, stroke=2.0)}'
            f'  <div style="width:165px;font-size:25px;font-weight:800;letter-spacing:0.4px;flex-shrink:0;">{esc(ly.get("title",""))}</div>'
            f'  <div style="width:1.5px;height:48%;background:rgba(255,255,255,0.32);flex-shrink:0;"></div>'
            f'  <div style="flex:1;font-size:20px;font-weight:550;color:rgba(255,255,255,0.96);line-height:1.4;">{esc(ly.get("desc",""))}</div>'
            f'</div>'
        )

    loop_lbl = esc(data.get("loop_label", "干湿闭环"))
    return f"""
<div style="flex:1;display:flex;flex-direction:column;gap:8px;min-width:0;">
  <!-- Top Closed-Loop Curved Arc SVG -->
  <div style="position:relative;height:46px;flex-shrink:0;display:flex;align-items:center;justify-content:center;">
    <svg width="1520" height="46" viewBox="0 0 1520 46" fill="none" style="position:absolute;inset:0;margin:auto;">
      <defs>
        <linearGradient id="loopGradTop" x1="0" y1="0" x2="1520" y2="0" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#0D3BC7"/>
          <stop offset="50%" stop-color="#1484B8"/>
          <stop offset="100%" stop-color="#0D8A62"/>
        </linearGradient>
      </defs>
      <path d="M 110 40 Q 760 -4 1410 40" stroke="url(#loopGradTop)" stroke-width="5" stroke-linecap="round" fill="none"/>
      <polygon points="96,42 122,30 118,46" fill="#0D3BC7"/>
      <polygon points="1424,42 1398,30 1402,46" fill="#0D8A62"/>
    </svg>
    <div class="pill solid" style="position:relative;z-index:2;padding:5px 28px;font-size:17px;box-shadow:0 4px 12px rgba(13,59,199,0.22);">{loop_lbl}</div>
  </div>

  <!-- Three-column Dry / Layered Stack / Wet Body -->
  <div style="flex:1;min-height:0;display:flex;gap:22px;">
    <div class="panel" style="flex:24;">
      {_panel_cap(data.get("left_title","干实验：理论计算/模拟"), data.get("left_icon","atom"), theme)}
      <div class="panel-body"><div class="stack-fill">{l_items}</div></div>
    </div>

    <div style="flex:52;display:flex;flex-direction:column;gap:11px;min-width:0;">
      {''.join(layer_rows)}
    </div>

    <div class="panel" style="flex:24;border-color:#{wet_bd};">
      <div class="panel-cap" style="background:linear-gradient(100deg,#086D4E 0%,#0E966C 100%);color:#fff;">
        {inline_icon(data.get("right_icon","flask"), "FFFFFF", size=24, stroke=2.2)}
        <span>{esc(data.get("right_title","湿实验：实验验证/表征"))}</span>
      </div>
      <div class="panel-body"><div class="stack-fill">{r_items}</div></div>
    </div>
  </div>

  <!-- Bottom Closed-Loop Curved Arc SVG -->
  <div style="position:relative;height:44px;flex-shrink:0;display:flex;align-items:center;justify-content:center;">
    <svg width="1520" height="44" viewBox="0 0 1520 44" fill="none" style="position:absolute;inset:0;margin:auto;">
      <defs>
        <linearGradient id="loopGradBot" x1="0" y1="0" x2="1520" y2="0" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#0D3BC7"/>
          <stop offset="50%" stop-color="#1484B8"/>
          <stop offset="100%" stop-color="#0D8A62"/>
        </linearGradient>
      </defs>
      <path d="M 110 4 Q 760 48 1410 4" stroke="url(#loopGradBot)" stroke-width="5" stroke-linecap="round" fill="none"/>
      <polygon points="96,2 122,14 118,-2" fill="#0D3BC7"/>
      <polygon points="1424,2 1398,14 1402,-2" fill="#0D8A62"/>
    </svg>
    <div class="pill solid" style="position:relative;z-index:2;padding:5px 28px;font-size:17px;">{loop_lbl}</div>
  </div>
</div>
"""


def _body_l06(data: Dict[str, Any], theme: ThemePreset, base_dir: Optional[Path]) -> str:
    # Top flow bar + 2x2 / 2x3 Numbered Card Matrix (FDE S11 + Alumina S04)
    flow = data.get("flow_steps", [])
    flow_html = ""
    if flow:
        fparts = []
        for idx, fs in enumerate(flow):
            fparts.append(
                f'<div style="flex:1;background:linear-gradient(180deg,#{theme.subcard_bg},#{theme.subcard_bg_end});'
                f'border:1.2px solid #{theme.subcard_border};border-radius:12px;padding:12px 16px;display:flex;flex-direction:column;gap:4px;">'
                f'  <div style="font-size:20px;font-weight:800;color:#{theme.accent_primary};">{esc(fs.get("title",""))}</div>'
                f'  <div style="font-size:16.5px;color:#{theme.body_text};line-height:1.38;">{esc(fs.get("desc",""))}</div>'
                f'</div>'
            )
            if idx < len(flow) - 1:
                fparts.append(_svg_arrow(theme.accent_primary, "right", 20))
        flow_html = (
            f'<div class="panel" style="flex-shrink:0;padding:14px 18px;flex-direction:row;align-items:center;gap:12px;">'
            f'{"".join(fparts)}</div>'
        )

    cards = data.get("cards", [])
    cols = int(data.get("columns", 2 if len(cards) <= 4 else 3))
    c_html = []
    for idx, c in enumerate(cards):
        sp = bool(c.get("spotlight"))
        bg = f"#{theme.spotlight_bg}" if sp else f"linear-gradient(180deg,#{theme.panel_bg},#{theme.subcard_bg})"
        bd = theme.spotlight_border if sp else theme.subcard_border
        badge_bg = theme.spotlight_border if sp else theme.accent_primary
        t_col = theme.spotlight_text if sp else theme.title_color
        tags = "".join(
            f'<span class="pill" style="font-size:16px;padding:6px 16px;'
            f'background:#{theme.pill_mint_bg if ti % 2 else theme.pill_blue_bg};'
            f'color:#{theme.pill_mint_text if ti % 2 else theme.pill_blue_text};border:none;">{esc(tg)}</span>'
            for ti, tg in enumerate(c.get("tags", []))
        )
        tags_bar = f'<div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:auto;padding-top:10px;">{tags}</div>' if tags else ""
        bullets = "".join(
            f'<div style="display:flex;align-items:center;gap:10px;font-size:19px;color:#{theme.body_text};line-height:1.48;">'
            f'<span style="width:7px;height:7px;border-radius:50%;background:#{badge_bg};flex-shrink:0;"></span><span>{esc(b)}</span></div>'
            for b in c.get("bullets", [])
        )
        bullets_html = f'<div style="display:flex;flex-direction:column;gap:8px;margin-top:4px;">{bullets}</div>' if bullets else ""
        wm_icon = inline_icon(c.get("icon", "layers"), badge_bg, size=46, stroke=1.8)
        c_html.append(
            f'<div style="background:{bg};border:1.5px solid #{bd};border-radius:16px;padding:24px 28px 22px 30px;'
            f'box-shadow:0 8px 22px -10px rgba(13,59,199,0.10);display:flex;flex-direction:column;gap:12px;position:relative;overflow:hidden;">'
            f'  <div style="position:absolute;left:0;top:18px;bottom:18px;width:6px;border-radius:0 4px 4px 0;background:#{badge_bg};"></div>'
            f'  <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;">'
            f'    <div style="display:flex;align-items:center;gap:14px;">'
            f'      <span style="min-width:48px;height:36px;padding:0 12px;border-radius:9px;background:#{badge_bg};color:#fff;'
            f'      font-family:\'StudioMono\',monospace;font-size:18px;font-weight:800;display:inline-flex;align-items:center;justify-content:center;">{esc(c.get("badge", f"{idx+1:02d}"))}</span>'
            f'      <span style="font-size:27px;font-weight:800;color:#{t_col};">{esc(c.get("title",""))}</span>'
            f'    </div>'
            f'    <div style="opacity:0.88;">{wm_icon}</div>'
            f'  </div>'
            f'  <div style="font-size:20.5px;font-weight:500;color:#{theme.body_text};line-height:1.52;">{esc(c.get("desc",""))}</div>'
            f'  {bullets_html}'
            f'  {tags_bar}'
            f'</div>'
        )

    return f"""
<div style="flex:1;display:flex;flex-direction:column;gap:18px;min-width:0;">
  {flow_html}
  <div style="flex:1;min-height:0;display:grid;grid-template-columns:repeat({cols}, minmax(0, 1fr));gap:18px;">
    {''.join(c_html)}
  </div>
</div>
"""


def _body_l07(data: Dict[str, Any], theme: ThemePreset, base_dir: Optional[Path]) -> str:
    # FDE Native Standard Case Study: 3 Top Panels + Chevron 5-Step Strip + Orange KPI Strip
    caps = []
    for idx, cp in enumerate(data.get("capabilities", [])[:4]):
        caps.append(
            f'<div style="background:linear-gradient(180deg,#{theme.subcard_bg},#{theme.subcard_bg_end});'
            f'border:1.2px solid #{theme.subcard_border};border-radius:14px;padding:18px 20px;display:flex;flex-direction:column;justify-content:center;gap:10px;">'
            f'  <div style="display:flex;align-items:center;gap:12px;">'
            f'    <span style="width:38px;height:28px;border-radius:7px;background:#{theme.accent_primary};color:#fff;'
            f'    font-family:\'StudioMono\',monospace;font-size:15px;font-weight:800;display:inline-flex;align-items:center;justify-content:center;">{idx+1:02d}</span>'
            f'    <span style="font-size:22px;font-weight:800;color:#{theme.title_color};">{esc(cp.get("title",""))}</span>'
            f'  </div>'
            f'  <div style="font-size:17.5px;color:#{theme.body_text};line-height:1.48;">{esc(cp.get("desc",""))}</div>'
            f'</div>'
        )

    outcomes = "".join(_render_subcard(oc, theme, compact=True) for oc in data.get("outcomes", []))

    chevs = []
    steps = data.get("chevron_steps", [])
    for idx, st in enumerate(steps):
        lbl = st.get("title", "") if isinstance(st, dict) else str(st)
        sub = st.get("desc", "") if isinstance(st, dict) else ""
        clip = (
            "polygon(0 0, 91% 0, 100% 50%, 91% 100%, 0 100%)"
            if idx == 0 else
            "polygon(0 0, 91% 0, 100% 50%, 91% 100%, 0 100%, 9% 50%)"
        )
        bg = f"#{theme.kpi_bg}" if idx % 2 else f"#{theme.subcard_bg}"
        chevs.append(
            f'<div style="flex:1;height:82px;background:{bg};clip-path:{clip};'
            f'display:flex;flex-direction:column;align-items:center;justify-content:center;padding:0 22px 0 28px;text-align:center;">'
            f'  <div style="font-size:20px;font-weight:800;color:#{theme.title_color};">{esc(lbl)}</div>'
            f'  <div style="font-size:15.5px;color:#{theme.body_text};margin-top:3px;">{esc(sub)}</div>'
            f'</div>'
        )

    kpis = []
    for kp in data.get("kpis", []):
        kpis.append(
            f'<div style="flex:1;background:#{theme.kpi_bg};'
            f'border:1.3px solid #{theme.subcard_border};border-radius:14px;padding:10px 18px;'
            f'display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;box-shadow:0 4px 12px rgba(44,42,207,0.06);">'
            f'  <div style="font-family:\'StudioMono\',sans-serif;font-size:40px;font-weight:900;color:#{theme.kpi_value};line-height:1.05;">{esc(kp.get("value",""))}</div>'
            f'  <div style="font-size:18.5px;font-weight:700;color:#{theme.title_color};">{esc(kp.get("label",""))}</div>'
            f'</div>'
        )

    return f"""
<div style="flex:1;display:flex;flex-direction:column;gap:14px;min-width:0;">
  <!-- Top 3-column Case Content -->
  <div style="flex:1;min-height:0;display:flex;gap:18px;">
    <div class="panel" style="flex:26;">
      {_panel_cap(data.get("bg_title","项目背景与目标"), "target", theme)}
      <div class="panel-body" style="padding:20px 22px;justify-content:center;">
        <div style="font-size:19.5px;color:#{theme.body_text};line-height:1.68;">{esc(data.get("background",""))}</div>
      </div>
    </div>

    <div class="panel" style="flex:48;">
      {_panel_cap(data.get("cap_title","核心落地能力"), "layers", theme)}
      <div class="panel-body" style="display:grid;grid-template-columns:1fr 1fr;grid-template-rows:1fr 1fr;gap:12px;">
        {''.join(caps)}
      </div>
    </div>

    <div class="panel" style="flex:26;">
      {_panel_cap(data.get("outcome_title","客户最终获得"), "check_circle", theme)}
      <div class="panel-body"><div class="stack-fill">{outcomes}</div></div>
    </div>
  </div>

  <!-- Middle FDE Chevron Landing Path -->
  <div style="display:flex;gap:4px;flex-shrink:0;">{''.join(chevs)}</div>

  <!-- Bottom Orange KPI Strip -->
  <div style="display:flex;gap:18px;height:96px;flex-shrink:0;">{''.join(kpis)}</div>
</div>
"""


def _body_l09(data: Dict[str, Any], theme: ThemePreset, base_dir: Optional[Path]) -> str:
    # Publication-grade structured schedule / alignment table
    pills = "".join(
        f'<div class="pill" style="padding:9px 24px;font-size:19px;'
        f'background:#{theme.pill_mint_bg if idx % 2 else theme.pill_blue_bg};'
        f'color:#{theme.pill_mint_text if idx % 2 else theme.pill_blue_text};border:none;">{esc(p)}</div>'
        for idx, p in enumerate(data.get("summary_pills", []))
    )
    pill_bar = f'<div style="display:flex;gap:14px;flex-shrink:0;">{pills}</div>' if pills else ""

    headers = data.get("headers", [])
    rows = data.get("rows", [])
    weights = data.get("col_weights") or [1] * len(headers)
    tot = sum(weights) or 1
    ths = "".join(
        f'<th style="width:{weights[i]/tot*100:.1f}%;padding:18px 22px;text-align:{"center" if i in (0, len(headers)-1) else "left"};'
        f'font-size:22px;font-weight:800;color:#fff;letter-spacing:0.3px;">{esc(h)}</th>'
        for i, h in enumerate(headers)
    )
    trs = []
    for ri, row in enumerate(rows):
        bg = f"#{theme.subcard_bg}" if ri % 2 == 1 else f"#{theme.panel_bg}"
        tds = []
        for ci, val in enumerate(row):
            if ci == 0:
                tds.append(
                    f'<td style="padding:20px 18px;text-align:center;border-top:1px solid #{theme.subcard_border};">'
                    f'<span class="pill" style="font-size:19px;padding:8px 20px;">{esc(val)}</span></td>'
                )
            elif ci == len(headers) - 1:
                tds.append(
                    f'<td style="padding:20px 18px;text-align:center;font-family:\'StudioMono\',\'StudioSans\',sans-serif;'
                    f'font-size:20px;font-weight:800;color:#{theme.accent_primary};border-top:1px solid #{theme.subcard_border};">{esc(val)}</td>'
                )
            else:
                tds.append(
                    f'<td style="padding:20px 22px;font-size:21px;font-weight:500;color:#{theme.body_text};line-height:1.52;border-top:1px solid #{theme.subcard_border};">{esc(val)}</td>'
                )
        trs.append(f'<tr style="background:{bg};">{"".join(tds)}</tr>')

    return f"""
<div style="flex:1;display:flex;flex-direction:column;gap:16px;min-width:0;">
  {pill_bar}
  <div class="panel" style="flex:1;overflow:hidden;">
    <table style="width:100%;height:100%;border-collapse:collapse;table-layout:fixed;">
      <thead>
        <tr style="background:linear-gradient(95deg,#{theme.header_bg} 0%,#{theme.header_bg_end} 100%);height:64px;">
          {ths}
        </tr>
      </thead>
      <tbody>
        {''.join(trs)}
      </tbody>
    </table>
  </div>
</div>
"""


def _body_l10(data: Dict[str, Any], theme: ThemePreset, base_dir: Optional[Path]) -> str:
    # Two-Column Comparison (Alumina S04 / Rongbai S08-09)
    panels = []
    for cidx, key in enumerate(["left", "right"]):
        col = data.get(key, {})
        stripe_col = theme.accent_primary if cidx == 1 else theme.title_color
        cards = []
        for it in col.get("items", []):
            badge = (
                f'<span class="pill" style="font-size:16.5px;padding:6px 16px;flex-shrink:0;'
                f'background:#{theme.pill_mint_bg if cidx == 1 else theme.pill_blue_bg};'
                f'color:#{theme.pill_mint_text if cidx == 1 else theme.pill_blue_text};border:none;">{esc(it["badge"])}</span>'
                if it.get("badge") else ""
            )
            cards.append(
                f'<div style="flex:1;background:linear-gradient(180deg,#{theme.panel_bg},#{theme.subcard_bg});'
                f'border:1.3px solid #{theme.subcard_border};border-radius:14px;padding:22px 26px 22px 30px;'
                f'position:relative;display:flex;flex-direction:column;justify-content:center;gap:12px;'
                f'box-shadow:0 4px 14px rgba(13,59,199,0.05);">'
                f'  <div style="position:absolute;left:0;top:16px;bottom:16px;width:6px;border-radius:0 4px 4px 0;background:#{stripe_col};"></div>'
                f'  <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;">'
                f'    <span style="font-size:26px;font-weight:800;color:#{theme.title_color};">{esc(it.get("title",""))}</span>'
                f'    {badge}'
                f'  </div>'
                f'  <div style="font-size:20px;font-weight:480;color:#{theme.body_text};line-height:1.55;">{esc(it.get("desc",""))}</div>'
                f'</div>'
            )
        tags = "".join(
            f'<span style="font-family:\'StudioMono\',\'StudioSans\',sans-serif;font-size:17px;font-weight:700;'
            f'padding:7px 18px;border-radius:9px;background:#{theme.pill_blue_bg};color:#{theme.pill_blue_text};">{esc(tg)}</span>'
            for tg in col.get("footer_tags", [])
        )
        foot = (
            f'<div style="display:flex;align-items:center;gap:12px;padding-top:12px;border-top:1px solid #{theme.subcard_border};flex-shrink:0;">'
            f'<span style="font-size:16px;font-weight:700;color:#{theme.muted_text};margin-right:4px;">关键特性</span>{tags}</div>'
            if tags else ""
        )
        panels.append(
            f'<div class="panel" style="flex:1;">'
            f'  {_panel_cap(col.get("title", f"方案 {cidx+1}"), col.get("icon","layers"), theme)}'
            f'  <div class="panel-body" style="padding:20px;gap:16px;">'
            f'    <div style="flex:1;display:flex;flex-direction:column;gap:16px;min-height:0;">{"".join(cards)}</div>'
            f'    {foot}'
            f'  </div>'
            f'</div>'
        )
    return "".join(panels)


def build_slide_html(slide_spec: Dict[str, Any], meta: Dict[str, Any], page_num: int, base_dir: Optional[Path] = None, brand: Optional[BrandContext] = None) -> str:
    global _ACTIVE_BRAND
    _ACTIVE_BRAND = brand or load_brand_context(meta_override=meta)
    theme_name = slide_spec.get("theme_override") or meta.get("theme") or _ACTIVE_BRAND.default_theme
    theme = _ACTIVE_BRAND.resolve_theme(theme_name)
    layout = slide_spec["layout"]
    data = slide_spec.get("data", {})

    if layout == "L00_COMPOSE":
        body = render_compose_4k(
            data, theme, base_dir,
            helpers={
                "esc": esc,
                "inline_icon": inline_icon,
                "panel_cap": _panel_cap,
                "svg_arrow": _svg_arrow,
                "resolve_asset": resolve_asset,
                "img_data_uri": img_data_uri,
                "bytes_data_uri": bytes_data_uri,
            },
        )
    elif layout == "L01_COVER":
        return _body_l01_cover(slide_spec, theme, base_dir)
    elif layout == "L02_PROCESS_SPOTLIGHT":
        body = _body_l02(data, theme, base_dir)
    elif layout == "L03_HUB_AND_UI":
        body = _body_l03(data, theme, base_dir)
    elif layout == "L04_THREE_COL_SCIENCE":
        body = _body_l04(data, theme, base_dir)
    elif layout == "L05_LAYERED_CLOSED_LOOP":
        body = _body_l05(data, theme, base_dir)
    elif layout == "L06_CARD_MATRIX":
        body = _body_l06(data, theme, base_dir)
    elif layout == "L07_CASE_STUDY":
        body = _body_l07(data, theme, base_dir)
    elif layout == "L08_ROADMAP_DELIVERABLES":
        body = _body_l08(data, theme, base_dir)
    elif layout == "L09_NATIVE_TABLE":
        body = _body_l09(data, theme, base_dir)
    elif layout == "L10_TWO_COL_COMPARE":
        body = _body_l10(data, theme, base_dir)
    else:
        raise ValueError(f"Unsupported layout '{layout}'")

    logo_uri = img_data_uri(_ACTIVE_BRAND.logo_path if _ACTIVE_BRAND else None)
    logo_tag = f'<img class="dp-logo" src="{logo_uri}"/>' if logo_uri else ""
    lead_html = f'<div class="ribbon">{esc(slide_spec["lead"])}</div>' if slide_spec.get("lead") else ""
    take_html = (
        f'<div class="ribbon takeaway">'
        f'  <span class="takeaway-arrow">{_svg_arrow(theme.accent_primary, "right", 26)}<span class="takeaway-sep"></span></span>'
        f'  <span>{esc(slide_spec["takeaway"])}</span>'
        f'</div>'
        if slide_spec.get("takeaway") else ""
    )

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"/>
<title>{esc(slide_spec["title"])}</title>
<style>{base_css(theme)}</style>
</head>
<body>
<div class="canvas">
  <header class="top-header">
    <h1 class="slide-title">{esc(slide_spec["title"])}</h1>
    {logo_tag}
  </header>
  <div class="brand-bar"></div>
  {lead_html}
  <main class="main-body">{body}</main>
  {take_html}
  <footer class="footer">
    <span>{esc(meta.get("copyright") or theme.copyright_text)}</span>
    <span class="page-num">{page_num}</span>
  </footer>
</div>
</body>
</html>
"""


