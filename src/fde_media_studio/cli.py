"""Unified CLI (`fms`) for PPT (Editable + 4K Studio), PPT-Video, 4K Cinema Video, Style Extraction, and Brand Packs."""

import argparse
import json
import sys
from pathlib import Path

from fde_media_studio.core import (
    build_grill_checklist,
    icons_dir,
    load_brand_context,
    load_user_config,
    save_user_config,
)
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


def _load_json(path: str):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="fms",
        description="FDE Media Studio — Unified Editable PPT, 4K Studio PPT, PPT-Video & 4K Cinema Promo CLI",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    # doctor
    p_doc = sub.add_parser("doctor", help="Check readiness of PPT, 4K Chromium, FFmpeg, Video Engine, and Brand Pack")
    p_doc.add_argument("--style-dir", help="Optional custom style/brand pack directory")

    # config
    p_cfg = sub.add_parser("config", help="View or set persistent user style/brand directory (~/.fde-media-studio/config.json)")
    cfg_sub = p_cfg.add_subparsers(dest="cfg_cmd", required=True)
    cfg_sub.add_parser("show", help="Show current configuration")
    p_cfg_set = cfg_sub.add_parser("set-style-dir", help="Set default external style/brand pack directory")
    p_cfg_set.add_argument("path", help="Directory containing brand.json, themes/*.json, photos/, references/")
    cfg_sub.add_parser("clear-style-dir", help="Clear default style/brand pack directory")

    # capabilities
    p_cap = sub.add_parser("capabilities", help="List output targets, built-in + custom themes, L00_COMPOSE + 10 presets, icons, and charts")
    p_cap.add_argument("--style-dir", help="Optional custom style/brand pack directory")

    # grill (interactive pre-flight intake checklist)
    p_grl = sub.add_parser("grill", help="Generate pre-flight interactive Grill questions for missing theme/reference/target/audience inputs")
    p_grl.add_argument("--request", default="", help="User's initial natural-language request")
    p_grl.add_argument("--has-ref-pptx", action="store_true", help="Whether user provided a reference .pptx")
    p_grl.add_argument("--has-ref-image", action="store_true", help="Whether user provided a reference image")
    p_grl.add_argument("--style-dir", help="Optional custom style/brand pack directory")
    p_grl.add_argument("--theme", help="Chosen visual theme (if already specified)")
    p_grl.add_argument("--target", help="Chosen delivery target (if already specified)")
    p_grl.add_argument("--purpose", help="Chosen purpose: solution|alignment|capability|promo")
    p_grl.add_argument("--audience", help="Chosen audience: enterprise_industrial|national_lab_academic|general")
    p_grl.add_argument("--slide-count", type=int, help="Target slide count if already specified")
    p_grl.add_argument("--skip", action="store_true", help="Skip Grill when user explicitly asks to use defaults")
    p_grl.add_argument("--lang", default="zh", choices=["zh", "en"], help="Language for Grill questions")

    # validate
    p_val = sub.add_parser("validate", help="Validate deck_spec.json against schema, overflow, and brand redlines")
    p_val.add_argument("spec", help="Path to deck_spec.json")
    p_val.add_argument("--style-dir", help="Optional custom style/brand pack directory")

    # photo-slots
    p_ps = sub.add_parser("photo-slots", help="List missing photo slots with enforced no-text generation prompts")
    p_ps.add_argument("spec", help="Path to deck_spec.json")
    p_ps.add_argument("--style-dir", help="Optional custom style/brand pack directory")

    # build (unified multi-target!)
    p_bld = sub.add_parser("build", help="Build deck_spec.json into ppt-editable, ppt-4k, ppt-both, or ppt-video")
    p_bld.add_argument("spec", help="Path to deck_spec.json")
    p_bld.add_argument("-o", "--output", required=True, help="Output file path (.pptx or .mp4)")
    p_bld.add_argument(
        "--target",
        choices=["ppt-editable", "ppt-4k", "ppt-both", "ppt-video"],
        default="ppt-editable",
        help="Delivery target (default: ppt-editable)",
    )
    p_bld.add_argument("--theme", help="Theme name (built-in or custom from --style-dir/themes/)")
    p_bld.add_argument("--style-dir", help="External style/brand pack directory")
    p_bld.add_argument("--preview", action="store_true", help="Also export 1:1 HTML preview for ppt-editable")
    p_bld.add_argument("--resolution", choices=["4k", "1080p"], default="4k", help="Resolution for ppt-video")
    p_bld.add_argument("--slide-sec", type=float, default=4.0, help="Default seconds per slide in ppt-video")

    # init-brand (one-command Brand Pack extraction + binding from ANY user .pptx)
    p_ib = sub.add_parser("init-brand", help="Auto-extract logo, copyright, palette, and font from an existing .pptx into a Brand Pack and optionally bind it")
    p_ib.add_argument("reference_pptx", help="Path to an existing company/personal .pptx file")
    p_ib.add_argument("-o", "--out", required=True, help="Output Brand Pack directory")
    p_ib.add_argument("--brand-name", help="Optional display name for the brand")
    p_ib.add_argument("--theme-name", help="Optional custom theme slug (default: derived from filename)")
    p_ib.add_argument("--bind", action="store_true", help="Immediately bind this Brand Pack as default in ~/.fde-media-studio/config.json")
    p_ib.add_argument("--no-copy-ref", action="store_true", help="Do not copy the source .pptx into <out>/references/")

    # extract-style
    p_ext = sub.add_parser("extract-style", help="Extract reusable theme JSON from ANY reference .pptx or .png/.jpg")
    p_ext.add_argument("reference", help="Path to reference .pptx or .png/.jpg image")
    p_ext.add_argument("--name", help="Name for the extracted theme")
    p_ext.add_argument("--save-to-style-dir", help="Save extracted theme JSON into <dir>/themes/<name>.json")

    # merge-deck
    p_mrg = sub.add_parser("merge-deck", help="Keep selected slides from a reference .pptx and splice new slides in between")
    p_mrg.add_argument("reference_pptx", help="Existing reference .pptx")
    p_mrg.add_argument("insert_pptx", help="Newly generated .pptx to splice in")
    p_mrg.add_argument("-o", "--output", required=True, help="Output merged .pptx path")
    p_mrg.add_argument("--keep-before", help="1-based page ranges to keep before insert (e.g. '1-5')")
    p_mrg.add_argument("--keep-after", help="1-based page ranges to keep after insert (e.g. '14-17')")

    # bidirectional patcher
    p_ins = sub.add_parser("inspect-slots", help="Inspect semantic fde:* text slots in an editable .pptx")
    p_ins.add_argument("pptx", help="Path to editable .pptx")

    p_pat = sub.add_parser("patch-text", help="Update specific text slots in-place preserving manual WPS/PPT layout edits")
    p_pat.add_argument("pptx", help="Existing editable .pptx")
    p_pat.add_argument("--updates-json", required=True, help="JSON string or path mapping slot_id -> new_text")
    p_pat.add_argument("-o", "--output", help="Optional output .pptx path")

    p_reb = sub.add_parser("rebuild-slide", help="Rebuild one slide from spec without touching other slides")
    p_reb.add_argument("pptx", help="Existing editable .pptx")
    p_reb.add_argument("--spec", required=True, help="Updated deck_spec.json")
    p_reb.add_argument("--slide-id", required=True, help="Target slide id")
    p_reb.add_argument("--style-dir", help="Optional style/brand pack directory")
    p_reb.add_argument("-o", "--output", help="Optional output .pptx path")

    # cinema 4k promo video pass-through
    p_vid = sub.add_parser("video", help="Run full 4K Cinema Promo Video pipeline (doctor|init|tts|qa|render|extract-pdf)")
    p_vid.add_argument("video_args", nargs=argparse.REMAINDER, help="Arguments forwarded to cinema video studio CLI")

    args = parser.parse_args(argv)

    if args.cmd == "doctor":
        bctx = load_brand_context(args.style_dir)
        out = {
            "ppt_and_studio4k": doctor_studio_env(),
            "video": doctor_video_env(),
            "brand_pack": bctx.summary(),
        }
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "config":
        cfg = load_user_config()
        if args.cfg_cmd == "show":
            bctx = load_brand_context()
            print(json.dumps({"config_file": cfg, "resolved_brand": bctx.summary()}, ensure_ascii=False, indent=2))
            return 0
        if args.cfg_cmd == "set-style-dir":
            p = str(Path(args.path).expanduser().resolve())
            cfg["style_dir"] = p
            saved = save_user_config(cfg)
            print(json.dumps({"saved": str(saved), "style_dir": p}, ensure_ascii=False, indent=2))
            return 0
        if args.cfg_cmd == "clear-style-dir":
            cfg.pop("style_dir", None)
            saved = save_user_config(cfg)
            print(json.dumps({"saved": str(saved), "style_dir": None}, ensure_ascii=False, indent=2))
            return 0

    if args.cmd == "capabilities":
        bctx = load_brand_context(args.style_dir)
        all_t = bctx.available_themes()
        info = {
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
            "video_aspects": ["16:9", "9:16"],
            "brand_pack": bctx.summary(),
        }
        print(json.dumps(info, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "grill":
        res = build_grill_checklist(
            user_request=args.request,
            has_reference_pptx=args.has_ref_pptx,
            has_reference_image=args.has_ref_image,
            style_dir=args.style_dir,
            theme=args.theme,
            target=args.target,
            purpose=args.purpose,
            audience=args.audience,
            slide_count=args.slide_count,
            skip_grill=args.skip,
            lang=args.lang,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "validate":
        sp = Path(args.spec).resolve()
        spec = _load_json(str(sp))
        bctx = load_brand_context(args.style_dir, meta_override=spec.get("meta"))
        rep = lint_deck(spec, forbidden_terms=bctx.forbidden_terms).to_dict()
        rep["pending_photo_slots"] = list_pending_photo_slots(spec, base_dir=sp.parent, brand=bctx)
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        return 0 if rep["ok"] else 1

    if args.cmd == "photo-slots":
        sp = Path(args.spec).resolve()
        spec = _load_json(str(sp))
        bctx = load_brand_context(args.style_dir, meta_override=spec.get("meta"))
        slots = list_pending_photo_slots(spec, base_dir=sp.parent, brand=bctx)
        print(json.dumps({"pending_count": len(slots), "slots": slots}, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "build":
        sp = Path(args.spec).resolve()
        spec = _load_json(str(sp))
        if args.theme:
            spec.setdefault("meta", {})["theme"] = args.theme
        bctx = load_brand_context(args.style_dir, meta_override=spec.get("meta"))
        out = Path(args.output)

        if args.target == "ppt-editable":
            res = compile_deck(spec, out, base_dir=sp.parent, brand=bctx)
            if args.preview:
                res["preview_html"] = str(render_pptx_to_html(out))
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0
        if args.target == "ppt-4k":
            res = render_studio_4k_deck(spec, out, base_dir=sp.parent, theme_override=args.theme, brand=bctx)
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0
        if args.target == "ppt-both":
            s4k_out = out.with_name(f"{out.stem}_studio4k{out.suffix}")
            res_ed = compile_deck(spec, out, base_dir=sp.parent, brand=bctx)
            if args.preview:
                res_ed["preview_html"] = str(render_pptx_to_html(out))
            res_4k = render_studio_4k_deck(spec, s4k_out, base_dir=sp.parent, theme_override=args.theme, brand=bctx)
            print(json.dumps({"target": "ppt-both", "editable": res_ed, "studio4k": res_4k}, ensure_ascii=False, indent=2))
            return 0
        if args.target == "ppt-video":
            res = render_ppt_to_video(
                spec, out, base_dir=sp.parent, theme_override=args.theme, brand=bctx,
                default_slide_sec=args.slide_sec, resolution=args.resolution,
            )
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0

    if args.cmd == "init-brand":
        res = bootstrap_brand_pack_from_pptx(
            Path(args.reference_pptx),
            Path(args.out),
            brand_name=args.brand_name,
            theme_name=args.theme_name,
            bind=bool(args.bind),
            copy_reference=not bool(args.no_copy_ref),
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "extract-style":
        save_dir = Path(args.save_to_style_dir) if args.save_to_style_dir else None
        res = extract_style_from_reference(Path(args.reference), theme_name=args.name, save_to_style_dir=save_dir)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "merge-deck":
        res = merge_reference_deck(
            Path(args.reference_pptx), Path(args.insert_pptx), Path(args.output),
            keep_before=args.keep_before, keep_after=args.keep_after,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "inspect-slots":
        print(json.dumps(inspect_slots(Path(args.pptx)), ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "patch-text":
        raw = args.updates_json
        updates = _load_json(raw) if Path(raw).exists() else json.loads(raw)
        res = patch_text_inplace(Path(args.pptx), updates, Path(args.output) if args.output else None)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "rebuild-slide":
        sp = Path(args.spec).resolve()
        spec = _load_json(str(sp))
        res = rebuild_slide_in_deck(
            Path(args.pptx), spec, args.slide_id,
            output_path=Path(args.output) if args.output else None,
            base_dir=sp.parent,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "video":
        res = run_cinema_cli(args.video_args)
        if res["stdout"]:
            sys.stdout.write(res["stdout"])
        if res["stderr"]:
            sys.stderr.write(res["stderr"])
        return int(res["returncode"])

    return 0


if __name__ == "__main__":
    sys.exit(main())
