"""Bidirectional human-AI refinement engine using invisible <p:cNvPr descr='fde:...'> slot IDs."""

from pathlib import Path
from typing import Any, Dict, List, Optional

from pptx import Presentation
from pptx.oxml.ns import qn

from fde_media_studio.ppt.compiler import compile_single_slide_to_prs


def _get_slot_id(shape) -> Optional[str]:
    cNvPr = shape._element.find(".//" + qn("p:cNvPr"))
    if cNvPr is not None:
        descr = cNvPr.get("descr", "")
        if descr.startswith("fde:"):
            return descr[4:]
    return None


def inspect_slots(pptx_path: Path) -> List[Dict[str, Any]]:
    """List all semantic slots and their current text per slide in an existing .pptx."""
    prs = Presentation(str(pptx_path))
    result: List[Dict[str, Any]] = []
    for s_idx, slide in enumerate(prs.slides, start=1):
        slots: Dict[str, str] = {}
        slide_id = None
        for shape in slide.shapes:
            sid = _get_slot_id(shape)
            if not sid:
                continue
            if slide_id is None and ":" in sid:
                slide_id = sid.split(":", 1)[0]
            if shape.has_text_frame:
                slots[sid] = shape.text_frame.text
            elif shape.has_table:
                rows = [[c.text for c in r.cells] for r in shape.table.rows]
                slots[sid] = f"[table {len(rows)}x{len(rows[0]) if rows else 0}]"
        result.append({
            "slide_index": s_idx,
            "slide_id": slide_id or f"slide_{s_idx}",
            "slot_count": len(slots),
            "slots": slots,
        })
    return result


def _replace_text_preserving_style(shape, new_text: str) -> None:
    """Update text lines in-place while preserving existing paragraph/run styling (font, size, color, alignment)."""
    tf = shape.text_frame
    new_lines = new_text.split("\n")
    existing_paras = list(tf.paragraphs)

    if not existing_paras:
        tf.text = new_text
        return

    # Capture template style from first paragraph / first run
    p0 = existing_paras[0]
    p0_align = p0.alignment
    p0_spacing = p0.line_spacing
    r0 = p0.runs[0] if p0.runs else None

    for idx, line in enumerate(new_lines):
        if idx < len(existing_paras):
            p = existing_paras[idx]
            if p.runs:
                p.runs[0].text = line
                for extra_r in p.runs[1:]:
                    extra_r.text = ""
            else:
                r = p.add_run()
                r.text = line
        else:
            p = tf.add_paragraph()
            p.alignment = p0_align
            p.line_spacing = p0_spacing
            r = p.add_run()
            r.text = line
            if r0 is not None:
                if r0.font.size:
                    r.font.size = r0.font.size
                if r0.font.name:
                    r.font.name = r0.font.name
                r.font.bold = r0.font.bold
                try:
                    if r0.font.color and r0.font.color.rgb:
                        r.font.color.rgb = r0.font.color.rgb
                except Exception:
                    pass

    # Clear any extra old paragraphs beyond new_lines
    for p in existing_paras[len(new_lines):]:
        for r in p.runs:
            r.text = ""


def patch_text_inplace(
    pptx_path: Path,
    updates: Dict[str, str],
    output_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Patch text of specific semantic slot IDs in an existing .pptx while preserving all manual layout edits."""
    pptx_path = Path(pptx_path)
    out = Path(output_path) if output_path else pptx_path
    prs = Presentation(str(pptx_path))

    # Normalize keys (allow both "s07:title" and "fde:s07:title")
    norm_updates = {(k[4:] if k.startswith("fde:") else k): v for k, v in updates.items()}
    patched: List[str] = []

    for slide in prs.slides:
        for shape in slide.shapes:
            sid = _get_slot_id(shape)
            if sid and sid in norm_updates and shape.has_text_frame:
                _replace_text_preserving_style(shape, norm_updates[sid])
                patched.append(sid)

    missing = [k for k in norm_updates if k not in patched]
    out.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out))
    return {
        "output_path": str(out),
        "patched_count": len(patched),
        "patched_slots": patched,
        "not_found": missing,
    }


def rebuild_slide_in_deck(
    pptx_path: Path,
    spec: Dict[str, Any],
    slide_id: str,
    output_path: Optional[Path] = None,
    base_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Rebuild ONLY the specified slide_id from spec and splice it into an existing .pptx without touching other slides."""
    pptx_path = Path(pptx_path)
    out = Path(output_path) if output_path else pptx_path
    prs = Presentation(str(pptx_path))

    # Find matching slide spec
    meta = spec.get("meta", {})
    start_page = int(meta.get("start_page_number", 1))
    target_spec = None
    target_page_num = start_page
    for idx, s in enumerate(spec.get("slides", [])):
        if s["id"] == slide_id:
            target_spec = s
            target_page_num = int(s.get("page_number", start_page + idx))
            break
    if target_spec is None:
        raise ValueError(f"Slide id '{slide_id}' not found in deck spec.")

    # Locate target slide index in existing pptx via fde:<slide_id>: slots
    target_idx = None
    for idx, slide in enumerate(prs.slides):
        for sh in slide.shapes:
            sid = _get_slot_id(sh)
            if sid and (sid == slide_id or sid.startswith(f"{slide_id}:")):
                target_idx = idx
                break
        if target_idx is not None:
            break

    if target_idx is None:
        raise ValueError(f"Slide id '{slide_id}' not found inside existing PPTX '{pptx_path}'.")

    # Append rebuilt slide at end, move its sldId element to target_idx, and drop old slide
    compile_single_slide_to_prs(prs, target_spec, meta, page_num=target_page_num, base_dir=base_dir)
    sldIdLst = prs.slides._sldIdLst
    new_sldId = sldIdLst[-1]
    old_sldId = sldIdLst[target_idx]
    old_rId = old_sldId.rId

    sldIdLst.remove(new_sldId)
    sldIdLst.insert(target_idx, new_sldId)
    sldIdLst.remove(old_sldId)
    prs.part.drop_rel(old_rId)

    out.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out))
    return {
        "output_path": str(out),
        "rebuilt_slide_id": slide_id,
        "slide_index": target_idx + 1,
        "total_slides": len(prs.slides),
    }
