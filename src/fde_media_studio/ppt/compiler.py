"""Core editable PPTX compiler accepting pluggable BrandContext & 5+ dynamic themes."""

from pathlib import Path
from typing import Any, Dict, Optional

from pptx import Presentation
from pptx.util import Inches

from fde_media_studio.core.brand_pack import BrandContext, load_brand_context
from fde_media_studio.core.linter import lint_deck
from fde_media_studio.ppt.layouts import render_layout
from fde_media_studio.ppt.primitives import add_slide_chrome


def _get_blank_layout(prs: Presentation):
    for master in prs.slide_masters:
        for layout in master.slide_layouts:
            if layout.name.lower() in ("blank", "空白"):
                return layout
    return prs.slide_layouts[len(prs.slide_layouts) - 1]


def compile_single_slide_to_prs(
    prs: Presentation,
    slide_spec: Dict[str, Any],
    meta: Dict[str, Any],
    page_num: int,
    base_dir: Optional[Path] = None,
    brand: Optional[BrandContext] = None,
):
    bctx = brand or load_brand_context(meta_override=meta)
    blank = _get_blank_layout(prs)
    slide = prs.slides.add_slide(blank)

    theme_name = slide_spec.get("theme_override") or meta.get("theme") or bctx.default_theme
    theme = bctx.resolve_theme(theme_name)
    # Attach resolved brand cover/logo assets dynamically for cover layout without mutating dataclass fields
    if hasattr(theme, "__dict__"):
        object.__setattr__(theme, "_logo_file", bctx.logo_path)
        object.__setattr__(theme, "_cover_bg_hex", bctx.cover_bg_hex)
        object.__setattr__(theme, "_cover_art_file", bctx.cover_art_path)
        object.__setattr__(theme, "_cover_logo_file", bctx.cover_logo_path)
        object.__setattr__(theme, "_cover_text_color", bctx.cover_text_color)

    if slide_spec["layout"] == "L01_COVER":
        box = (0.0, 0.0, 13.333, 7.5)
    else:
        box = add_slide_chrome(
            slide, slide_spec, theme, page_num=page_num,
            copyright_text=meta.get("copyright") or bctx.copyright_text,
            show_page_number=meta.get("show_page_number", True),
            logo_file=bctx.logo_path,
            show_copyright=meta.get("show_copyright"),
            show_logo=meta.get("show_logo"),
        )
    render_layout(slide, slide_spec, box, theme, base_dir=base_dir)
    return slide


def compile_deck(
    spec: Dict[str, Any],
    output_path: Path,
    base_dir: Optional[Path] = None,
    brand: Optional[BrandContext] = None,
    strict_lint: bool = False,
) -> Dict[str, Any]:
    meta = spec.get("meta", {})
    bctx = brand or load_brand_context(meta_override=meta)
    lint = lint_deck(spec, forbidden_terms=bctx.forbidden_terms)
    if not lint.ok:
        raise ValueError(f"Spec validation failed: {lint.to_dict()['issues']}")
    if strict_lint and lint.issues:
        raise ValueError(f"Strict lint failed: {lint.to_dict()['issues']}")

    prs = Presentation()
    prs.slide_width = Inches(13.333333)
    prs.slide_height = Inches(7.5)

    start_page = int(meta.get("start_page_number", 1))
    for idx, slide_spec in enumerate(spec.get("slides", [])):
        page_num = int(slide_spec.get("page_number", start_page + idx))
        compile_single_slide_to_prs(prs, slide_spec, meta, page_num=page_num, base_dir=base_dir, brand=bctx)

    cp = prs.core_properties
    cp.author = ""
    cp.last_modified_by = ""
    cp.title = meta.get("title", "Presentation")
    cp.comments = ""

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(output_path))

    return {
        "output_path": str(output_path),
        "slide_count": len(prs.slides),
        "size_bytes": output_path.stat().st_size,
        "brand_pack": str(bctx.style_dir) if bctx.style_dir else None,
        "lint": lint.to_dict(),
    }
