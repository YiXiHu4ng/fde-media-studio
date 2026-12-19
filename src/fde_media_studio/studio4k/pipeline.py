"""Self-contained 4K Studio Chromium rendering pipeline with BrandContext & DOM QA."""

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

from PIL import Image
from pptx import Presentation
from pptx.util import Inches

from fde_media_studio.core.brand_pack import BrandContext, fonts_dir, load_brand_context
from fde_media_studio.core.linter import lint_deck
from fde_media_studio.studio4k.photo_slots import list_pending_photo_slots
from fde_media_studio.studio4k.renderer import build_slide_html


def find_node_bin() -> Optional[str]:
    cand = shutil.which("node")
    if cand:
        return cand
    for extra in (
        Path.home() / ".local/bin/node",
        Path("/opt/homebrew/bin/node"),
        Path("/usr/local/bin/node"),
    ):
        if extra.exists():
            return str(extra)
    return None


def capture_script() -> Path:
    return Path(__file__).resolve().parent / "capture_cdp.mjs"


def doctor_studio_env() -> Dict[str, Any]:
    fdir = fonts_dir()
    noto_ok = (fdir / "NotoSansSC-VF.woff2").exists()
    mono_ok = (fdir / "JetBrainsMono-VF.woff2").exists()
    node_bin = find_node_bin()
    cdp_info: Dict[str, Any] = {"ok": False, "chromePath": None, "chromeSource": "node-missing"}
    if node_bin:
        proc = subprocess.run([node_bin, str(capture_script()), "--doctor"], text=True, capture_output=True)
        if proc.stdout.strip():
            try:
                cdp_info = json.loads(proc.stdout.strip())
            except Exception:
                cdp_info = {"ok": False, "error": proc.stdout + proc.stderr}
    return {
        "editable_pptx_ready": True,
        "bundled_fonts": {"NotoSansSC": noto_ok, "JetBrainsMono": mono_ok},
        "node_bin": node_bin,
        "studio_4k_ready": bool(node_bin and cdp_info.get("ok") and noto_ok),
        "chromium": cdp_info,
    }


def render_studio_4k_deck(
    spec: Dict[str, Any],
    output_pptx: Path,
    base_dir: Optional[Path] = None,
    work_dir: Optional[Path] = None,
    theme_override: Optional[str] = None,
    brand: Optional[BrandContext] = None,
    make_contact_sheet: bool = True,
    pptx_max_width: Optional[int] = None,
) -> Dict[str, Any]:
    meta = dict(spec.get("meta", {}))
    if theme_override:
        meta["theme"] = theme_override
    bctx = brand or load_brand_context(meta_override=meta)

    lint = lint_deck(spec, forbidden_terms=bctx.forbidden_terms)
    if not lint.ok:
        raise ValueError(f"Spec validation failed: {lint.to_dict()['issues']}")

    node_bin = find_node_bin()
    if not node_bin:
        raise RuntimeError("Node.js (>=22) not found for 4K Studio rendering. Run `fms doctor`.")

    output_pptx = Path(output_pptx).resolve()
    assets_out = Path(work_dir).resolve() if work_dir else output_pptx.parent / f"{output_pptx.stem}_4k_assets"
    assets_out.mkdir(parents=True, exist_ok=True)

    start_page = int(meta.get("start_page_number", 1))
    manifest: List[Dict[str, Any]] = []
    for idx, sl in enumerate(spec.get("slides", [])):
        pnum = int(sl.get("page_number", start_page + idx))
        html_str = build_slide_html(sl, meta, page_num=pnum, base_dir=base_dir, brand=bctx)
        html_file = assets_out / f"{sl['id']}.html"
        html_file.write_text(html_str, encoding="utf-8")
        manifest.append({
            "id": sl["id"],
            "page_number": pnum,
            "html": str(html_file),
            "png": str(assets_out / f"{sl['id']}_4k.png"),
        })

    manifest_path = assets_out / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    proc = subprocess.run([node_bin, str(capture_script()), str(manifest_path)], text=True, capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError(f"Chromium 4K capture failed:\n{proc.stdout}\n{proc.stderr}")

    qa_path = assets_out / "qa_report.json"
    qa_report = json.loads(qa_path.read_text(encoding="utf-8")) if qa_path.exists() else []

    prs = Presentation()
    prs.slide_width = Inches(13.333333)
    prs.slide_height = Inches(7.5)
    prs.core_properties.author = ""
    prs.core_properties.last_modified_by = ""
    prs.core_properties.title = meta.get("title", "Studio 4K Presentation")
    prs.core_properties.comments = ""
    blank = prs.slide_layouts[6]
    import io as _io
    for item in manifest:
        slide = prs.slides.add_slide(blank)
        im = Image.open(item["png"]).convert("RGB")
        if pptx_max_width and im.width > pptx_max_width:
            nh = int(round(im.height * (pptx_max_width / im.width)))
            im = im.resize((pptx_max_width, nh), Image.Resampling.LANCZOS)
        dpi_val = int(round(im.width / 13.333333))
        buf = _io.BytesIO()
        im.save(buf, format="PNG", dpi=(dpi_val, dpi_val), optimize=True)
        buf.seek(0)
        slide.shapes.add_picture(buf, 0, 0, prs.slide_width, prs.slide_height)

    output_pptx.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(output_pptx))

    contact_sheet_path = None
    if make_contact_sheet and manifest:
        cols = 2
        rows = (len(manifest) + cols - 1) // cols
        tw, th, pad = 960, 540, 24
        sheet = Image.new("RGB", (cols * tw + (cols + 1) * pad, rows * th + (rows + 1) * pad), (15, 23, 42))
        for idx, item in enumerate(manifest):
            im = Image.open(item["png"]).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
            r, c = idx // cols, idx % cols
            sheet.paste(im, (pad + c * (tw + pad), pad + r * (th + pad)))
        contact_sheet_path = assets_out / "qa_contact_sheet.jpg"
        sheet.save(contact_sheet_path, quality=92)

    overflow_total = sum(len(q.get("overflows", [])) for q in qa_report)
    return {
        "output_path": str(output_pptx),
        "slide_count": len(manifest),
        "size_bytes": output_pptx.stat().st_size,
        "assets_dir": str(assets_out),
        "pngs": [m["png"] for m in manifest],
        "contact_sheet": str(contact_sheet_path) if contact_sheet_path else None,
        "qa_report_path": str(qa_path),
        "qa_overflow_count": overflow_total,
        "brand_pack": str(bctx.style_dir) if bctx.style_dir else None,
        "pending_photo_slots": list_pending_photo_slots(spec, base_dir=base_dir, brand=bctx),
        "lint": lint.to_dict(),
    }
