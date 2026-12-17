"""Unified MCP JSON-RPC 2.0 stdio server (`fms-mcp`, 14 tools, Python 3.9+ compatible across all Agents)."""

import json
import sys
from pathlib import Path
from typing import Any, Dict

from fde_media_studio import __version__
from fde_media_studio.core import build_grill_checklist, load_brand_context, load_user_config, save_user_config
from fde_media_studio.core.icons import list_icons
from fde_media_studio.core.linter import lint_deck
from fde_media_studio.ppt import (
    LAYOUT_RENDERERS,
    compile_deck,
    inspect_slots,
    patch_text_inplace,
    rebuild_slide_in_deck,
    render_pptx_to_html,
)
from fde_media_studio.studio4k import doctor_studio_env, list_pending_photo_slots, render_studio_4k_deck
from fde_media_studio.style import (
    bootstrap_brand_pack_from_pptx,
    extract_style_from_reference,
    merge_reference_deck,
)
from fde_media_studio.video import doctor_video_env, render_ppt_to_video, run_cinema_cli

TOOLS = [
    {
        "name": "fms_doctor",
        "description": "Check readiness of Editable PPTX, 4K Studio Chromium, FFmpeg, Cinema Video Engine, and active Brand Pack / Style Directory.",
        "inputSchema": {"type": "object", "properties": {"style_dir": {"type": "string"}}},
    },
    {
        "name": "fms_list_capabilities",
        "description": "List all delivery targets (ppt-editable, ppt-4k, ppt-both, ppt-video, video-4k), built-in + custom themes from style_dir, L00_COMPOSE + 10 presets, 11 atomic widgets, 31 SVG icons, and 6 charts.",
        "inputSchema": {"type": "object", "properties": {"style_dir": {"type": "string"}}},
    },
    {
        "name": "fms_grill_intake",
        "description": "Pre-flight interactive Grill gatekeeper. ALWAYS call this BEFORE authoring deck_spec.json or building whenever the user starts a new deck/video request. Returns only missing high-leverage questions (especially visual theme & reference .pptx/image onboarding when no reference file is uploaded), ready to present to the user.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "user_request": {"type": "string"},
                "has_reference_pptx": {"type": "boolean", "default": False},
                "has_reference_image": {"type": "boolean", "default": False},
                "style_dir": {"type": "string"},
                "theme": {"type": "string"},
                "target": {"type": "string"},
                "purpose": {"type": "string"},
                "audience": {"type": "string"},
                "slide_count": {"type": "integer"},
                "skip_grill": {"type": "boolean", "default": False},
                "lang": {"type": "string", "enum": ["zh", "en"], "default": "zh"},
            },
        },
    },
    {
        "name": "fms_set_style_dir",
        "description": "Persist a user-specified external style/brand pack directory (~/.fde-media-studio/config.json) so the engine reads brand.json, custom themes/*.json, photos/, and references/ automatically.",
        "inputSchema": {
            "type": "object",
            "required": ["style_dir"],
            "properties": {"style_dir": {"type": "string"}},
        },
    },
    {
        "name": "fms_init_brand_from_pptx",
        "description": "One-command Brand Pack bootstrap: reads a user's existing .pptx, extracts its Logo, copyright footer, color palette, and font into a Brand Pack directory, and optionally binds it as default.",
        "inputSchema": {
            "type": "object",
            "required": ["reference_pptx", "output_dir"],
            "properties": {
                "reference_pptx": {"type": "string"},
                "output_dir": {"type": "string"},
                "brand_name": {"type": "string"},
                "theme_name": {"type": "string"},
                "bind": {"type": "boolean", "default": True},
                "copy_reference": {"type": "boolean", "default": True},
            },
        },
    },
    {
        "name": "fms_extract_style",
        "description": "Extract a reusable ThemePreset JSON from ANY reference .pptx or reference image (.png/.jpg), and optionally save it into <style_dir>/themes/.",
        "inputSchema": {
            "type": "object",
            "required": ["reference_path"],
            "properties": {
                "reference_path": {"type": "string"},
                "theme_name": {"type": "string"},
                "save_to_style_dir": {"type": "string"},
            },
        },
    },
    {
        "name": "fms_validate_spec",
        "description": "Validate a deck_spec against schema, text density, brand redlines, and list missing photo slots.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "spec": {"type": "object"},
                "spec_path": {"type": "string"},
                "style_dir": {"type": "string"},
            },
        },
    },
    {
        "name": "fms_list_photo_slots",
        "description": "List missing photo slots in a deck_spec along with redline-enforced no-text prompts for localized micro-visual generation.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "spec": {"type": "object"},
                "spec_path": {"type": "string"},
                "style_dir": {"type": "string"},
            },
        },
    },
    {
        "name": "fms_build",
        "description": "Build a deck_spec into ppt-editable (.pptx), ppt-4k (3840x2160 PNG+.pptx+contact sheet), ppt-both, or ppt-video (4K/1080p animated .mp4).",
        "inputSchema": {
            "type": "object",
            "required": ["output_path"],
            "properties": {
                "spec": {"type": "object"},
                "spec_path": {"type": "string"},
                "output_path": {"type": "string"},
                "target": {"type": "string", "enum": ["ppt-editable", "ppt-4k", "ppt-both", "ppt-video"], "default": "ppt-editable"},
                "theme": {"type": "string"},
                "style_dir": {"type": "string"},
                "generate_preview": {"type": "boolean", "default": True},
                "resolution": {"type": "string", "enum": ["4k", "1080p"], "default": "4k"},
                "slide_sec": {"type": "number", "default": 4.0},
            },
        },
    },
    {
        "name": "fms_merge_deck",
        "description": "Keep selected slides from an existing reference .pptx (keep_before / keep_after) and splice newly generated slides cleanly in between.",
        "inputSchema": {
            "type": "object",
            "required": ["reference_pptx", "insert_pptx", "output_path"],
            "properties": {
                "reference_pptx": {"type": "string"},
                "insert_pptx": {"type": "string"},
                "output_path": {"type": "string"},
                "keep_before": {"type": "string"},
                "keep_after": {"type": "string"},
            },
        },
    },
    {
        "name": "fms_inspect_slots",
        "description": "Inspect semantic fde:* text slots inside an editable .pptx file.",
        "inputSchema": {
            "type": "object",
            "required": ["pptx_path"],
            "properties": {"pptx_path": {"type": "string"}},
        },
    },
    {
        "name": "fms_patch_text_inplace",
        "description": "Update text slots inside an existing editable .pptx while preserving manual WPS/PowerPoint layout adjustments.",
        "inputSchema": {
            "type": "object",
            "required": ["pptx_path", "updates"],
            "properties": {
                "pptx_path": {"type": "string"},
                "updates": {"type": "object", "additionalProperties": {"type": "string"}},
                "output_path": {"type": "string"},
            },
        },
    },
    {
        "name": "fms_rebuild_slide",
        "description": "Rebuild only one slide by slide_id from updated deck_spec and splice it into an existing editable .pptx.",
        "inputSchema": {
            "type": "object",
            "required": ["pptx_path", "slide_id"],
            "properties": {
                "pptx_path": {"type": "string"},
                "spec": {"type": "object"},
                "spec_path": {"type": "string"},
                "slide_id": {"type": "string"},
                "output_path": {"type": "string"},
            },
        },
    },
    {
        "name": "fms_video_cli",
        "description": "Run integrated 4K Cinema Promo Video Engine commands (doctor | init | tts | qa | render | extract-pdf).",
        "inputSchema": {
            "type": "object",
            "required": ["args"],
            "properties": {"args": {"type": "array", "items": {"type": "string"}}},
        },
    },
]


def _resolve_spec(args: Dict[str, Any]):
    if args.get("spec"):
        return args["spec"], None
    if args.get("spec_path"):
        p = Path(args["spec_path"]).resolve()
        return json.loads(p.read_text(encoding="utf-8")), p.parent
    raise ValueError("Provide either 'spec' or 'spec_path'.")


def handle_tool_call(name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    if name == "fms_doctor":
        bctx = load_brand_context(args.get("style_dir"))
        return {"ppt_and_studio4k": doctor_studio_env(), "video": doctor_video_env(), "brand_pack": bctx.summary()}
    if name == "fms_list_capabilities":
        bctx = load_brand_context(args.get("style_dir"))
        all_t = bctx.available_themes()
        return {
            "targets": ["ppt-editable", "ppt-4k", "ppt-both", "ppt-video", "video-4k"],
            "themes": {k: {"label": v.label, "mode": v.mode} for k, v in all_t.items()},
            "layouts": sorted(LAYOUT_RENDERERS.keys()),
            "compose_widgets": [
                "card", "card_list", "kpi_strip", "flow_steps", "table",
                "chart", "layers", "image_slot", "callout", "diagram", "svg_diagram",
            ],
            "icons": list_icons(),
            "scientific_charts": [
                "pareto_front", "ternary_heatmap", "process_window_contour",
                "distribution_curve", "bar_comparison", "line_trend",
            ],
            "video_engine_themes": ["obsidian-gold", "ai4s-cobalt", "cobalt-tech-light", "engineering-slate-light"],
            "brand_pack": bctx.summary(),
        }
    if name == "fms_grill_intake":
        return build_grill_checklist(
            user_request=args.get("user_request", ""),
            has_reference_pptx=bool(args.get("has_reference_pptx", False)),
            has_reference_image=bool(args.get("has_reference_image", False)),
            style_dir=args.get("style_dir"),
            theme=args.get("theme"),
            target=args.get("target"),
            purpose=args.get("purpose"),
            audience=args.get("audience"),
            slide_count=args.get("slide_count"),
            skip_grill=bool(args.get("skip_grill", False)),
            lang=args.get("lang", "zh"),
        )
    if name == "fms_set_style_dir":
        p = str(Path(args["style_dir"]).expanduser().resolve())
        cfg = load_user_config()
        cfg["style_dir"] = p
        saved = save_user_config(cfg)
        bctx = load_brand_context(p)
        return {"saved": str(saved), "brand_pack": bctx.summary()}
    if name == "fms_init_brand_from_pptx":
        return bootstrap_brand_pack_from_pptx(
            Path(args["reference_pptx"]),
            Path(args["output_dir"]),
            brand_name=args.get("brand_name"),
            theme_name=args.get("theme_name"),
            bind=bool(args.get("bind", True)),
            copy_reference=bool(args.get("copy_reference", True)),
        )
    if name == "fms_extract_style":
        save_dir = Path(args["save_to_style_dir"]) if args.get("save_to_style_dir") else None
        return extract_style_from_reference(Path(args["reference_path"]), theme_name=args.get("theme_name"), save_to_style_dir=save_dir)
    if name == "fms_validate_spec":
        spec, base_dir = _resolve_spec(args)
        bctx = load_brand_context(args.get("style_dir"), meta_override=spec.get("meta"))
        rep = lint_deck(spec, forbidden_terms=bctx.forbidden_terms).to_dict()
        rep["pending_photo_slots"] = list_pending_photo_slots(spec, base_dir=base_dir, brand=bctx)
        return rep
    if name == "fms_list_photo_slots":
        spec, base_dir = _resolve_spec(args)
        bctx = load_brand_context(args.get("style_dir"), meta_override=spec.get("meta"))
        slots = list_pending_photo_slots(spec, base_dir=base_dir, brand=bctx)
        return {"pending_count": len(slots), "slots": slots}
    if name == "fms_build":
        spec, base_dir = _resolve_spec(args)
        if args.get("theme"):
            spec.setdefault("meta", {})["theme"] = args["theme"]
        bctx = load_brand_context(args.get("style_dir"), meta_override=spec.get("meta"))
        out = Path(args["output_path"])
        target = args.get("target", "ppt-editable")
        if target == "ppt-editable":
            res = compile_deck(spec, out, base_dir=base_dir, brand=bctx)
            if args.get("generate_preview", True):
                res["preview_html"] = str(render_pptx_to_html(out))
            return res
        if target == "ppt-4k":
            return render_studio_4k_deck(spec, out, base_dir=base_dir, theme_override=args.get("theme"), brand=bctx)
        if target == "ppt-both":
            s4k_out = out.with_name(f"{out.stem}_studio4k{out.suffix}")
            res_ed = compile_deck(spec, out, base_dir=base_dir, brand=bctx)
            if args.get("generate_preview", True):
                res_ed["preview_html"] = str(render_pptx_to_html(out))
            res_4k = render_studio_4k_deck(spec, s4k_out, base_dir=base_dir, theme_override=args.get("theme"), brand=bctx)
            return {"target": "ppt-both", "editable": res_ed, "studio4k": res_4k}
        if target == "ppt-video":
            return render_ppt_to_video(
                spec, out, base_dir=base_dir, theme_override=args.get("theme"), brand=bctx,
                default_slide_sec=float(args.get("slide_sec", 4.0)),
                resolution=args.get("resolution", "4k"),
            )
        raise ValueError(f"Unsupported target: {target}")
    if name == "fms_merge_deck":
        return merge_reference_deck(
            Path(args["reference_pptx"]), Path(args["insert_pptx"]), Path(args["output_path"]),
            keep_before=args.get("keep_before"), keep_after=args.get("keep_after"),
        )
    if name == "fms_inspect_slots":
        return {"slides": inspect_slots(Path(args["pptx_path"]))}
    if name == "fms_patch_text_inplace":
        return patch_text_inplace(
            Path(args["pptx_path"]), args["updates"],
            Path(args["output_path"]) if args.get("output_path") else None,
        )
    if name == "fms_rebuild_slide":
        spec, base_dir = _resolve_spec(args)
        return rebuild_slide_in_deck(
            Path(args["pptx_path"]), spec, args["slide_id"],
            output_path=Path(args["output_path"]) if args.get("output_path") else None,
            base_dir=base_dir,
        )
    if name == "fms_video_cli":
        return run_cinema_cli(args["args"])
    raise ValueError(f"Unknown tool: {name}")


def _send(msg: Dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(msg, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main() -> None:
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        req = None
        try:
            req = json.loads(line)
            method = req.get("method")
            req_id = req.get("id")
            params = req.get("params") or {}
            if method == "initialize":
                _send({
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {"tools": {}},
                        "serverInfo": {"name": "fde-media-studio", "version": __version__},
                    },
                })
            elif method == "notifications/initialized":
                continue
            elif method == "tools/list":
                _send({"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}})
            elif method == "tools/call":
                out = handle_tool_call(params.get("name"), params.get("arguments") or {})
                _send({
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {"content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False, indent=2)}], "isError": False},
                })
            elif req_id is not None:
                _send({"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}})
        except Exception as exc:
            if req and req.get("id") is not None:
                _send({
                    "jsonrpc": "2.0",
                    "id": req["id"],
                    "result": {"content": [{"type": "text", "text": f"Error: {exc}"}], "isError": True},
                })


if __name__ == "__main__":
    main()
