"""Reference Style Extractor: extracts a complete ThemePreset JSON from ANY reference .pptx or .png/.jpg image."""

import colorsys
import json
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image

from fde_media_studio.core.themes import BUILTIN_THEMES, ThemePreset


def _rgb_to_hex(rgb_tuple: Tuple[int, int, int]) -> str:
    return f"{int(rgb_tuple[0]):02X}{int(rgb_tuple[1]):02X}{int(rgb_tuple[2]):02X}"


def _hex_to_rgb(h: str) -> Tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _luminance(rgb_tuple: Tuple[int, int, int]) -> float:
    r, g, b = rgb_tuple
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255.0


def _hsv(rgb_tuple: Tuple[int, int, int]) -> Tuple[float, float, float]:
    return colorsys.rgb_to_hsv(rgb_tuple[0] / 255.0, rgb_tuple[1] / 255.0, rgb_tuple[2] / 255.0)


def _blend(c1: str, c2: str, t: float) -> str:
    r1, g1, b1 = _hex_to_rgb(c1)
    r2, g2, b2 = _hex_to_rgb(c2)
    return _rgb_to_hex((
        int(round(r1 + (r2 - r1) * t)),
        int(round(g1 + (g2 - g1) * t)),
        int(round(b1 + (b2 - b1) * t)),
    ))


def _build_theme_from_palette(
    name: str,
    is_dark: bool,
    primary: str,
    secondary: str,
    accent_warm: Optional[str],
    tint_bg: Optional[str],
    canvas_bg: Optional[str],
    font_cn: Optional[str],
    source_label: str,
) -> ThemePreset:
    base = BUILTIN_THEMES["obsidian_gold" if is_dark else "cobalt_tech"]
    p = primary.lstrip("#").upper()
    s = secondary.lstrip("#").upper()
    warm = (accent_warm or ("D19266" if is_dark else "E03A32")).lstrip("#").upper()

    if is_dark:
        bg = (canvas_bg or "080B12").lstrip("#").upper()
        panel = _blend(bg, "FFFFFF", 0.05)
        sub = _blend(bg, p, 0.10)
        border = _blend(bg, "FFFFFF", 0.16)
        overrides = {
            "name": name,
            "label": f"从参考提取 · {name} ({source_label})",
            "mode": "dark",
            "canvas_bg": bg,
            "title_color": _blend(p, "FFFFFF", 0.65),
            "top_bar_color": p,
            "top_bar_grad_end": s,
            "ribbon_bg": panel,
            "ribbon_bg_end": sub,
            "ribbon_border": border,
            "ribbon_text": "EEF2F7",
            "panel_bg": panel,
            "panel_border": border,
            "header_bg": _blend(bg, p, 0.35),
            "header_bg_end": _blend(bg, s, 0.45),
            "header_text": "FFFFFF",
            "subcard_bg": sub,
            "subcard_bg_end": panel,
            "subcard_border": border,
            "subcard_title": _blend(p, "FFFFFF", 0.55),
            "body_text": "D2D8E2",
            "muted_text": "8B97AA",
            "divider_color": _blend(bg, p, 0.38),
            "accent_primary": p,
            "accent_secondary": s,
            "spotlight_bg": _blend(bg, warm, 0.16),
            "spotlight_border": warm,
            "spotlight_text": _blend(warm, "FFFFFF", 0.45),
            "kpi_bg": sub,
            "kpi_value": warm,
            "pill_blue_bg": _blend(bg, p, 0.22),
            "pill_blue_text": _blend(p, "FFFFFF", 0.65),
            "header_style": "dark_optical",
        }
    else:
        bg = (canvas_bg or "FFFFFF").lstrip("#").upper()
        sub = (tint_bg or _blend("FFFFFF", p, 0.055)).lstrip("#").upper()
        sub_end = _blend("FFFFFF", p, 0.095)
        rib = _blend("FFFFFF", p, 0.085)
        bd = _blend("FFFFFF", p, 0.28)
        dark_title = _blend(p, "000000", 0.42)
        overrides = {
            "name": name,
            "label": f"从参考提取 · {name} ({source_label})",
            "mode": "light",
            "canvas_bg": bg,
            "title_color": dark_title,
            "top_bar_color": p,
            "top_bar_grad_end": s,
            "ribbon_bg": rib,
            "ribbon_bg_end": _blend("FFFFFF", p, 0.13),
            "ribbon_border": bd,
            "ribbon_text": dark_title,
            "panel_bg": "FFFFFF",
            "panel_border": bd,
            "header_bg": p,
            "header_bg_end": s,
            "header_text": "FFFFFF",
            "subcard_bg": sub,
            "subcard_bg_end": sub_end,
            "subcard_border": bd,
            "subcard_title": dark_title,
            "body_text": "263248",
            "muted_text": "5A667E",
            "divider_color": _blend("FFFFFF", p, 0.36),
            "accent_primary": p,
            "accent_secondary": s,
            "spotlight_bg": _blend("FFFFFF", warm, 0.07),
            "spotlight_border": warm,
            "spotlight_text": _blend(warm, "000000", 0.15),
            "kpi_bg": _blend("FFFFFF", p, 0.09),
            "kpi_value": warm,
            "pill_blue_bg": _blend("FFFFFF", p, 0.10),
            "pill_blue_text": p,
            "header_style": "cap_solid",
        }
    if font_cn:
        overrides["font_cn"] = font_cn
    return ThemePreset.from_dict(overrides, base=base)


def extract_style_from_pptx(pptx_path: Path, theme_name: Optional[str] = None) -> Dict[str, Any]:
    """Extract palette, light/dark polarity, and dominant font directly from a reference .pptx OOXML."""
    pptx_path = Path(pptx_path)
    ns = {
        "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
        "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    }
    fill_colors: Counter = Counter()
    bg_colors: Counter = Counter()
    fonts: Counter = Counter()

    with zipfile.ZipFile(pptx_path) as z:
        slide_files = [f for f in z.namelist() if f.startswith("ppt/slides/slide") and f.endswith(".xml")]
        for sf in slide_files:
            root = ET.fromstring(z.read(sf))
            bg = root.find(".//p:bg//a:srgbClr", ns)
            if bg is not None and bg.get("val"):
                bg_colors[bg.get("val").upper()] += 1
            for clr in root.findall(".//p:spPr//a:srgbClr", ns):
                val = clr.get("val", "").upper()
                if len(val) == 6:
                    fill_colors[val] += 1
            for ea in root.findall(".//a:ea", ns):
                tf = ea.get("typeface", "")
                if tf and not tf.startswith("+"):
                    fonts[tf] += 1

    # Decide light vs dark
    bg_hex = bg_colors.most_common(1)[0][0] if bg_colors else "FFFFFF"
    is_dark = _luminance(_hex_to_rgb(bg_hex)) < 0.35

    # Partition extracted colors into saturated accents vs subtle tints
    saturated: List[Tuple[str, int, float]] = []
    tints: List[Tuple[str, int]] = []
    warm_accents: List[Tuple[str, int]] = []

    for hx, cnt in fill_colors.most_common(80):
        rgb = _hex_to_rgb(hx)
        h, s, v = _hsv(rgb)
        lum = _luminance(rgb)
        if s >= 0.35 and 0.18 <= v <= 0.95:
            # Red/orange hue band for semantic spotlight
            if (h <= 0.11 or h >= 0.92) and s >= 0.50:
                warm_accents.append((hx, cnt))
            else:
                saturated.append((hx, cnt, h))
        elif 0.85 <= lum < 0.99 and s >= 0.03:
            tints.append((hx, cnt))

    primary = saturated[0][0] if saturated else ("DEC086" if is_dark else "1543E0")
    secondary = primary
    p_hue = saturated[0][2] if saturated else 0.62
    for hx, cnt, hue in saturated[1:]:
        if abs(hue - p_hue) > 0.05:
            secondary = hx
            break
    if secondary == primary:
        secondary = _blend(primary, "FFFFFF" if is_dark else "000000", 0.18)

    warm = warm_accents[0][0] if warm_accents else None
    tint = tints[0][0] if tints else None
    top_font = fonts.most_common(1)[0][0] if fonts else None

    name = theme_name or f"ref_{pptx_path.stem[:20].replace(' ', '_')}"
    preset = _build_theme_from_palette(
        name=name, is_dark=is_dark, primary=primary, secondary=secondary,
        accent_warm=warm, tint_bg=tint, canvas_bg=bg_hex if is_dark else "FFFFFF",
        font_cn=top_font, source_label=pptx_path.name,
    )
    return {
        "source": str(pptx_path),
        "source_type": "pptx",
        "detected_mode": "dark" if is_dark else "light",
        "detected_primary": f"#{primary}",
        "detected_secondary": f"#{secondary}",
        "detected_warm": f"#{warm}" if warm else None,
        "detected_font": top_font,
        "theme": preset.to_dict(),
    }


def extract_style_from_image(image_path: Path, theme_name: Optional[str] = None) -> Dict[str, Any]:
    """Extract palette & light/dark polarity from ANY reference slide screenshot (.png/.jpg)."""
    image_path = Path(image_path)
    im = Image.open(image_path).convert("RGB")
    im.thumbnail((240, 135))
    arr = np.array(im).reshape(-1, 3)

    # Quantize RGB into 16-level buckets for fast, deterministic palette discovery (zero sklearn dependency)
    q = (arr // 16) * 16 + 8
    uniq, counts = np.unique(q, axis=0, return_counts=True)
    order = np.argsort(-counts)

    # Estimate canvas polarity from border pixels
    full_arr = np.array(im)
    borders = np.concatenate([full_arr[0, :], full_arr[-1, :], full_arr[:, 0], full_arr[:, -1]], axis=0)
    bg_rgb = tuple(int(x) for x in np.median(borders, axis=0))
    bg_hex = _rgb_to_hex(bg_rgb)
    is_dark = _luminance(bg_rgb) < 0.38

    saturated: List[Tuple[str, int, float]] = []
    tints: List[Tuple[str, int]] = []
    warm_accents: List[Tuple[str, int]] = []

    for idx in order[:80]:
        rgb = tuple(int(x) for x in uniq[idx])
        cnt = int(counts[idx])
        hx = _rgb_to_hex(rgb)
        h, s, v = _hsv(rgb)
        lum = _luminance(rgb)
        if s >= 0.35 and 0.20 <= v <= 0.95:
            if (h <= 0.11 or h >= 0.92) and s >= 0.48:
                warm_accents.append((hx, cnt))
            else:
                saturated.append((hx, cnt, h))
        elif 0.86 <= lum < 0.985 and s >= 0.04:
            tints.append((hx, cnt))

    primary = saturated[0][0] if saturated else ("DEC086" if is_dark else "1543E0")
    secondary = primary
    p_hue = saturated[0][2] if saturated else 0.62
    for hx, cnt, hue in saturated[1:]:
        if abs(hue - p_hue) > 0.06:
            secondary = hx
            break
    if secondary == primary:
        secondary = _blend(primary, "FFFFFF" if is_dark else "000000", 0.18)

    warm = warm_accents[0][0] if warm_accents else None
    tint = tints[0][0] if tints else None

    name = theme_name or f"img_{image_path.stem[:20].replace(' ', '_')}"
    preset = _build_theme_from_palette(
        name=name, is_dark=is_dark, primary=primary, secondary=secondary,
        accent_warm=warm, tint_bg=tint, canvas_bg=bg_hex if is_dark else "FFFFFF",
        font_cn=None, source_label=image_path.name,
    )
    return {
        "source": str(image_path),
        "source_type": "image",
        "detected_mode": "dark" if is_dark else "light",
        "detected_primary": f"#{primary}",
        "detected_secondary": f"#{secondary}",
        "detected_warm": f"#{warm}" if warm else None,
        "theme": preset.to_dict(),
    }


def extract_style_from_reference(
    reference_path: Path,
    theme_name: Optional[str] = None,
    save_to_style_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Auto-dispatch reference .pptx or image (.png/.jpg) and optionally persist into <style_dir>/themes/."""
    ref = Path(reference_path).expanduser().resolve()
    if not ref.exists():
        raise FileNotFoundError(f"Reference file not found: {ref}")
    ext = ref.suffix.lower()
    if ext == ".pptx":
        res = extract_style_from_pptx(ref, theme_name=theme_name)
    elif ext in (".png", ".jpg", ".jpeg", ".webp"):
        res = extract_style_from_image(ref, theme_name=theme_name)
    else:
        raise ValueError(f"Unsupported reference file type '{ext}'. Expected .pptx, .png, .jpg, or .webp.")

    if save_to_style_dir is not None:
        tdir = Path(save_to_style_dir).expanduser().resolve() / "themes"
        tdir.mkdir(parents=True, exist_ok=True)
        out_json = tdir / f"{res['theme']['name']}.json"
        out_json.write_text(json.dumps(res["theme"], ensure_ascii=False, indent=2), encoding="utf-8")
        res["saved_theme_path"] = str(out_json)

    return res
