"""Hybrid Reference PPTX Merger: keeps selected slides from a reference .pptx and splices newly compiled slides cleanly."""

import copy
import io
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.oxml.ns import qn

from fde_media_studio.ppt.primitives import _master_or_layout_has_chrome


def parse_page_ranges(expr: Optional[str], max_page: int) -> List[int]:
    """Parse 1-based page range strings like '1-5,14-17' into sorted 0-based indices."""
    if not expr:
        return []
    indices: List[int] = []
    for part in str(expr).split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            start = max(1, int(a.strip()))
            end = min(max_page, int(b.strip()))
            indices.extend(range(start - 1, end))
        else:
            p = int(part)
            if 1 <= p <= max_page:
                indices.append(p - 1)
    # Deduplicate preserving order
    seen: Set[int] = set()
    out: List[int] = []
    for i in indices:
        if i not in seen:
            seen.add(i)
            out.append(i)
    return out


def _get_blank_layout(prs: Presentation):
    for master in prs.slide_masters:
        for layout in master.slide_layouts:
            if layout.name.lower() in ("blank", "空白"):
                return layout
    for master in prs.slide_masters:
        if len(master.slide_layouts) > 0:
            return master.slide_layouts[len(master.slide_layouts) - 1]
    return prs.slide_layouts[0]


def _import_generated_slide(src_slide, dst_prs: Presentation) -> None:
    """Cleanly import a newly generated slide (shapes, tables, embedded images) into dst_prs without relationship corruption."""
    blank = _get_blank_layout(dst_prs)
    dst_slide = dst_prs.slides.add_slide(blank)

    # Copy explicit slide background if present
    src_bg = src_slide._element.cSld.find(qn("p:bg"))
    if src_bg is not None:
        dst_cSld = dst_slide._element.cSld
        old_bg = dst_cSld.find(qn("p:bg"))
        if old_bg is not None:
            dst_cSld.remove(old_bg)
        dst_cSld.insert(0, copy.deepcopy(src_bg))

    # Detect if target master/layout already carries top-right logo or bottom copyright footer
    master_has_logo, master_has_copyright = _master_or_layout_has_chrome(dst_slide)

    # Copy each shape in z-order; re-embed images via python-pptx so OPC relationships are 100% valid
    for sh in src_slide.shapes:
        try:
            left_in = sh.left / 914400.0
            top_in = sh.top / 914400.0
            height_in = sh.height / 914400.0
        except Exception:
            left_in, top_in, height_in = 0.0, 0.0, 0.0

        if master_has_logo and sh.shape_type == MSO_SHAPE_TYPE.PICTURE and left_in >= 8.0 and top_in <= 1.2 and height_in <= 0.9:
            continue
        if master_has_copyright and sh.has_text_frame and top_in >= 6.4:
            txt_l = sh.text_frame.text.lower()
            if "©" in txt_l or "copyright" in txt_l or "rights reserved" in txt_l:
                continue

        if sh.shape_type == MSO_SHAPE_TYPE.PICTURE:
            try:
                blob = sh.image.blob
                pic = dst_slide.shapes.add_picture(io.BytesIO(blob), sh.left, sh.top, sh.width, sh.height)
                src_cNvPr = sh._element.find(".//" + qn("p:cNvPr"))
                dst_cNvPr = pic._element.find(".//" + qn("p:cNvPr"))
                if src_cNvPr is not None and dst_cNvPr is not None and src_cNvPr.get("descr"):
                    dst_cNvPr.set("descr", src_cNvPr.get("descr"))
            except Exception:
                continue
        else:
            # Pure vector shapes, textboxes, and native tables have no external media rels -> clean deep XML copy
            dst_slide.shapes._spTree.append(copy.deepcopy(sh._element))


def merge_reference_deck(
    reference_pptx: Path,
    insert_pptx: Path,
    output_pptx: Path,
    keep_before: Optional[str] = None,
    keep_after: Optional[str] = None,
) -> Dict[str, Any]:
    """Keep selected slides from reference_pptx (preserving all original layouts/media) and splice insert_pptx in between."""
    ref_path = Path(reference_pptx).expanduser().resolve()
    ins_path = Path(insert_pptx).expanduser().resolve()
    out_path = Path(output_pptx).expanduser().resolve()

    prs_ref = Presentation(str(ref_path))
    prs_ins = Presentation(str(ins_path))

    total_ref = len(prs_ref.slides)
    before_idxs = parse_page_ranges(keep_before, total_ref)
    after_idxs = parse_page_ranges(keep_after, total_ref)
    keep_set = set(before_idxs) | set(after_idxs)

    # 1. Import newly generated slides at the end of prs_ref
    orig_count = len(prs_ref.slides)
    for src_slide in prs_ins.slides:
        _import_generated_slide(src_slide, prs_ref)
    inserted_idxs = list(range(orig_count, len(prs_ref.slides)))

    # 2. Reorder sldIdLst to [keep_before] + [inserted] + [keep_after], dropping unselected reference slides
    sldIdLst = prs_ref.slides._sldIdLst
    all_sldIds = list(sldIdLst)
    final_order = before_idxs + inserted_idxs + after_idxs

    drop_rIds = [all_sldIds[i].rId for i in range(orig_count) if i not in keep_set]
    for el in all_sldIds:
        sldIdLst.remove(el)
    for idx in final_order:
        sldIdLst.append(all_sldIds[idx])
    for rId in drop_rIds:
        try:
            prs_ref.part.drop_rel(rId)
        except Exception:
            pass

    prs_ref.core_properties.author = ""
    prs_ref.core_properties.last_modified_by = ""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    prs_ref.save(str(out_path))

    return {
        "output_path": str(out_path),
        "kept_before_count": len(before_idxs),
        "inserted_count": len(inserted_idxs),
        "kept_after_count": len(after_idxs),
        "total_slides": len(prs_ref.slides),
        "size_bytes": out_path.stat().st_size,
    }
