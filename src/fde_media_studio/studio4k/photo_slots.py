"""3-tier photo slot discovery & redline-enforced text-free prompt builder."""

from pathlib import Path
from typing import Any, Dict, List, Optional

from fde_media_studio.core.brand_pack import BrandContext

NO_TEXT_REDLINE_SUFFIX = (
    "Clean photographic or high-craft 3D scientific visual only; "
    "strictly NO text, NO Chinese/English letters, NO numbers, NO labels, "
    "NO arrows, NO borders or UI frames; centered composition with clean edges."
)


def list_pending_photo_slots(spec: Dict[str, Any], base_dir: Optional[Path] = None, brand: Optional[BrandContext] = None) -> List[Dict[str, Any]]:
    """Inspect deck_spec for photo slots that do not yet exist locally or in assets/photos/.

    Returns actionable slot descriptors with enforced no-text image generation prompts.
    """
    pending: List[Dict[str, Any]] = []

    def check_obj(slide_id: str, slot_key: str, obj: Dict[str, Any], aspect: str) -> None:
        photo_rel = obj.get("photo") or obj.get("path")
        prompt = obj.get("photo_prompt")
        if not photo_rel and not prompt:
            return
        resolved = (brand.resolve_photo(photo_rel, base_dir) if brand else (base_dir / photo_rel if base_dir and (base_dir / photo_rel).exists() else None)) if photo_rel else None
        if resolved is None:
            suggested_rel = photo_rel or f"photos/{slide_id}_{slot_key}.png"
            base_prompt = prompt or obj.get("caption") or obj.get("label") or "clean industrial laboratory visual"
            pending.append({
                "slide_id": slide_id,
                "slot": slot_key,
                "target_path": str((base_dir / suggested_rel) if base_dir else Path(suggested_rel)),
                "relative_path": suggested_rel,
                "recommended_aspect": aspect,
                "enforced_prompt": f"{base_prompt}. {NO_TEXT_REDLINE_SUFFIX}",
            })

    for sl in spec.get("slides", []):
        sid = sl["id"]
        data = sl.get("data", {})
        if isinstance(data.get("left_photo"), dict):
            check_obj(sid, "left_photo", data["left_photo"], "16:9")
        for idx, st in enumerate(data.get("steps", [])):
            if isinstance(st, dict):
                check_obj(sid, f"step_{idx}", st, "4:3")
        for idx, bs in enumerate(data.get("branch_steps", [])):
            if isinstance(bs, dict):
                check_obj(sid, f"branch_step_{idx}", bs, "16:9")
        for idx, vp in enumerate(data.get("visual_panels", [])):
            if isinstance(vp, dict):
                check_obj(sid, f"visual_{idx}", vp, "3:4")
        for idx, bc in enumerate(data.get("bottom_charts", [])):
            if isinstance(bc, dict) and bc.get("kind") == "image":
                check_obj(sid, f"bchart_{idx}", bc, "3:4")
        for idx, rp in enumerate(data.get("right_compare_photos", [])):
            if isinstance(rp, dict):
                check_obj(sid, f"compare_{idx}", rp, "1:1")
        if sl.get("layout") == "L00_COMPOSE":
            def _walk_compose(node: Any, path_tag: str) -> None:
                if not isinstance(node, dict):
                    return
                if node.get("type") == "image_slot":
                    probe = {
                        "photo": node.get("image_path") or node.get("photo"),
                        "photo_prompt": node.get("photo_prompt"),
                        "caption": node.get("caption"),
                    }
                    check_obj(sid, path_tag, probe, "16:9")
                for ci, ch in enumerate(node.get("children") or []):
                    _walk_compose(ch, f"{path_tag}_{ci}")
            _walk_compose(data.get("root") or data, "compose")

    return pending
