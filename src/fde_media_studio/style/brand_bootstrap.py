"""One-command Brand Pack Auto-Bootstrap from ANY existing user .pptx file.

Automatically extracts:
  1. Company Logo image (detected from slideMasters / slideLayouts / recurring corner placements)
  2. Footer copyright text (detected from layout/slide footers matching © / Copyright / 版权所有)
  3. Color palette, light/dark polarity, and dominant font -> themes/<name>.json
  4. Ready-to-use brand.json + optional auto-bind to ~/.fde-media-studio/config.json
"""

import io
import json
import re
import shutil
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import xml.etree.ElementTree as ET

from PIL import Image

from fde_media_studio.core.brand_pack import load_brand_context, load_user_config, save_user_config
from fde_media_studio.style.extractor import extract_style_from_pptx

NS = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}


def _resolve_rel_target(rels_xml: bytes, rId: str) -> Optional[str]:
    root = ET.fromstring(rels_xml)
    for rel in root:
        if rel.attrib.get("Id") == rId:
            tgt = rel.attrib.get("Target", "")
            if "../media/" in tgt:
                return "ppt/media/" + Path(tgt).name
    return None


def _extract_logo_candidate(pptx_path: Path) -> Optional[Tuple[bytes, str, str]]:
    """Heuristically locate the company logo inside slideLayouts, slideMasters, or recurring slide corners."""
    candidates: List[Tuple[float, str, bytes, str]] = []

    with zipfile.ZipFile(pptx_path) as z:
        names = set(z.namelist())

        # Determine slide dimensions (default 16:9 12192000 x 6858000 EMU)
        sw, sh = 12192000, 6858000
        if "ppt/presentation.xml" in names:
            proot = ET.fromstring(z.read("ppt/presentation.xml"))
            sldSz = proot.find(".//p:sldSz", NS)
            if sldSz is not None:
                sw = int(sldSz.attrib.get("cx", sw))
                sh = int(sldSz.attrib.get("cy", sh))

        # Count how many slides use each layout so we prioritize active layouts
        layout_usage: Counter = Counter()
        for f in names:
            if f.startswith("ppt/slides/_rels/slide") and f.endswith(".xml.rels"):
                rroot = ET.fromstring(z.read(f))
                for rel in rroot:
                    tgt = rel.attrib.get("Target", "")
                    if "slideLayout" in tgt:
                        layout_usage[Path(tgt).name] += 1

        # Scan slideLayouts, slideMasters, and first 3 slides
        scan_targets: List[Tuple[str, str, float]] = []
        for f in sorted(names):
            if f.startswith("ppt/slideLayouts/slideLayout") and f.endswith(".xml"):
                ln = Path(f).name
                weight = 3.0 + min(5.0, layout_usage.get(ln, 0) * 0.5)
                scan_targets.append((f, f"ppt/slideLayouts/_rels/{ln}.rels", weight))
            elif f.startswith("ppt/slideMasters/slideMaster") and f.endswith(".xml"):
                mn = Path(f).name
                scan_targets.append((f, f"ppt/slideMasters/_rels/{mn}.rels", 2.5))

        slide_files = sorted(
            [f for f in names if f.startswith("ppt/slides/slide") and f.endswith(".xml")],
            key=lambda x: int(re.search(r"slide(\d+)\.xml$", x).group(1)),
        )
        for sf in slide_files[:3]:
            sn = Path(sf).name
            scan_targets.append((sf, f"ppt/slides/_rels/{sn}.rels", 1.2))

        seen_media = set()
        for xml_path, rels_path, base_score in scan_targets:
            if rels_path not in names:
                continue
            root = ET.fromstring(z.read(xml_path))
            rels_bytes = z.read(rels_path)
            for pic in root.findall(".//p:pic", NS):
                blip = pic.find(".//a:blip", NS)
                if blip is None:
                    continue
                rId = blip.attrib.get(f"{{{NS['r']}}}embed")
                if not rId:
                    continue
                mpath = _resolve_rel_target(rels_bytes, rId)
                if not mpath or mpath not in names or mpath in seen_media:
                    continue
                ext = Path(mpath).suffix.lower()
                if ext not in (".png", ".jpg", ".jpeg"):
                    continue

                xfrm = pic.find(".//a:xfrm", NS)
                if xfrm is None or xfrm.find("a:off", NS) is None or xfrm.find("a:ext", NS) is None:
                    continue
                x = int(xfrm.find("a:off", NS).attrib["x"]) / sw
                y = int(xfrm.find("a:off", NS).attrib["y"]) / sh
                w = int(xfrm.find("a:ext", NS).attrib["cx"]) / sw
                h = int(xfrm.find("a:ext", NS).attrib["cy"]) / sh

                # Logos are compact (not full-slide background images!) and typically sit in top/bottom header/footer band
                if w > 0.45 or h > 0.28 or w < 0.03 or h < 0.012:
                    continue

                blob = z.read(mpath)
                try:
                    im = Image.open(io.BytesIO(blob))
                    has_alpha = im.mode in ("RGBA", "LA") or ("transparency" in im.info)
                    aspect = im.width / max(1, im.height)
                except Exception:
                    continue

                score = base_score
                if y < 0.14 or y > 0.84:
                    score += 4.0  # Header or footer band
                if x > 0.60 or x < 0.12:
                    score += 2.0  # Corner placement
                if has_alpha and ext == ".png":
                    score += 2.5  # Transparent PNG logo strongly preferred
                if 1.4 <= aspect <= 12.0:
                    score += 1.5  # Typical horizontal wordmark/logo aspect

                seen_media.add(mpath)
                candidates.append((score, mpath, blob, ext))

    if not candidates:
        return None
    candidates.sort(key=lambda t: -t[0])
    _, mpath, blob, ext = candidates[0]
    return blob, ext, mpath


def _extract_copyright_text(pptx_path: Path) -> str:
    """Detect copyright/footer string from slideLayouts, slideMasters, or slides."""
    pat = re.compile(r"(©[^\n]{4,80}|Copyright[^\n]{4,80}|All Rights Reserved[^\n]{0,40}|版权所有[^\n]{0,40})", re.IGNORECASE)
    found: Counter = Counter()
    with zipfile.ZipFile(pptx_path) as z:
        for f in z.namelist():
            if (f.startswith("ppt/slideLayouts/") or f.startswith("ppt/slideMasters/") or f.startswith("ppt/slides/")) and f.endswith(".xml"):
                try:
                    root = ET.fromstring(z.read(f))
                except Exception:
                    continue
                for tx in root.findall(".//p:txBody", NS):
                    txt = "".join(tx.itertext()).strip()
                    m = pat.search(txt)
                    if m:
                        found[m.group(1).strip()] += 1
    return found.most_common(1)[0][0] if found else ""


def bootstrap_brand_pack_from_pptx(
    reference_pptx: Path,
    output_dir: Path,
    brand_name: Optional[str] = None,
    theme_name: Optional[str] = None,
    bind: bool = False,
    copy_reference: bool = True,
) -> Dict[str, Any]:
    """Read ANY user .pptx, extract logo + copyright + theme palette, write a Brand Pack, and optionally bind it."""
    ref = Path(reference_pptx).expanduser().resolve()
    if not ref.exists():
        raise FileNotFoundError(f"Reference PPTX not found: {ref}")

    out_dir = Path(output_dir).expanduser().resolve()
    (out_dir / "themes").mkdir(parents=True, exist_ok=True)
    (out_dir / "photos").mkdir(parents=True, exist_ok=True)
    (out_dir / "references").mkdir(parents=True, exist_ok=True)

    # 1. Extract style palette & font -> <out_dir>/themes/<theme_name>.json
    tname = theme_name or re.sub(r"[^a-zA-Z0-9_-]+", "_", ref.stem).strip("_")[:24] or "custom_brand"
    style_res = extract_style_from_pptx(ref, theme_name=tname)
    theme_path = out_dir / "themes" / f"{tname}.json"
    theme_path.write_text(json.dumps(style_res["theme"], ensure_ascii=False, indent=2), encoding="utf-8")

    # 2. Extract company logo if detected
    logo_rel = None
    logo_source = None
    logo_hit = _extract_logo_candidate(ref)
    if logo_hit is not None:
        blob, ext, mpath = logo_hit
        logo_rel = f"logo{ext}"
        (out_dir / logo_rel).write_bytes(blob)
        logo_source = mpath

    # 3. Extract copyright footer if detected
    copyright_str = _extract_copyright_text(ref)

    # 4. Copy reference PPTX into references/ for easy merge-deck reuse
    ref_copy = None
    if copy_reference:
        dst_ref = out_dir / "references" / ref.name
        if dst_ref != ref:
            shutil.copy2(ref, dst_ref)
        ref_copy = str(dst_ref)

    # 5. Write brand.json
    bname = brand_name or ref.stem[:32]
    brand_cfg: Dict[str, Any] = {
        "brand_name": bname,
        "default_theme": tname,
        "copyright": copyright_str,
    }
    if logo_rel:
        brand_cfg["logo_path"] = logo_rel
    brand_json = out_dir / "brand.json"
    brand_json.write_text(json.dumps(brand_cfg, ensure_ascii=False, indent=2), encoding="utf-8")

    # 6. Optionally bind globally in ~/.fde-media-studio/config.json
    bound_config = None
    if bind:
        cfg = load_user_config()
        cfg["style_dir"] = str(out_dir)
        bound_config = str(save_user_config(cfg))

    ctx = load_brand_context(str(out_dir))
    return {
        "brand_pack_dir": str(out_dir),
        "brand_json": str(brand_json),
        "extracted_theme": tname,
        "theme_path": str(theme_path),
        "detected_mode": style_res["detected_mode"],
        "detected_primary": style_res["detected_primary"],
        "detected_font": style_res["detected_font"],
        "extracted_logo": str(out_dir / logo_rel) if logo_rel else None,
        "logo_source_part": logo_source,
        "extracted_copyright": copyright_str,
        "copied_reference": ref_copy,
        "bound_as_default": bind,
        "config_file": bound_config,
        "active_brand_summary": ctx.summary(),
    }
