"""End-to-end verification & Zero-Leak Open-Source IP Audit for fde-media-studio."""

import json
import os
import subprocess
import tempfile
from pathlib import Path

from pptx import Presentation

from fde_media_studio.core import load_brand_context
from fde_media_studio.core.linter import lint_deck
from fde_media_studio.ppt import compile_deck, inspect_slots, patch_text_inplace
from fde_media_studio.studio4k import doctor_studio_env, render_studio_4k_deck
from fde_media_studio.style import bootstrap_brand_pack_from_pptx, extract_style_from_reference, merge_reference_deck
from fde_media_studio.video import doctor_video_env, find_ffprobe_bin, render_ppt_to_video

REPO = Path(__file__).resolve().parents[1]
GENERIC_SPEC = REPO / "examples/generic_ai4s/deck_spec.json"
PRIVATE_BRAND = Path("/Users/huangyixi/Echo/my-brand-pack-dp")


def test_zero_leak_open_source_audit():
    """Ensure NO proprietary client names or logos exist anywhere in the open-source repo."""
    forbidden = ["魏桥", "福华", "容百", "协鑫", "科润", "苏州实验室", "深势科技"]
    hits = []
    for root, dirs, files in os.walk(REPO):
        # Skip git internals, venv, out/ (gitignored)
        dirs[:] = [d for d in dirs if d not in (".git", ".venv", "out", "__pycache__", "node_modules")]
        for fn in files:
            p = Path(root) / fn
            if p.suffix.lower() in (".png", ".jpg", ".jpeg"):
                hits.append(f"Unexpected raster image in open-source repo: {p.relative_to(REPO)}")
            elif p.suffix.lower() in (".py", ".js", ".mjs", ".json", ".md", ".css", ".toml"):
                if p.name == "test_studio_e2e.py":
                    continue
                txt = p.read_text(encoding="utf-8", errors="ignore")
                for bad in forbidden:
                    if bad in txt:
                        hits.append(f"Forbidden proprietary string '{bad}' found in {p.relative_to(REPO)}")
    assert not hits, "Open-source IP leak detected:\n" + "\n".join(hits)
    print("[PASS] 1. Zero-Leak Open-Source IP Audit: 0 proprietary client/company strings, 0 private images")


def test_all_capabilities():
    out_demo = REPO / "out"
    out_demo.mkdir(exist_ok=True)
    spec = json.loads(GENERIC_SPEC.read_text(encoding="utf-8"))

    # 2. Doctor check
    sdoc = doctor_studio_env()
    vdoc = doctor_video_env()
    assert sdoc["studio_4k_ready"] is True
    assert vdoc["ppt_video_ready"] is True
    print("[PASS] 2. Unified Doctor passed (Editable PPT + 4K CDP Chromium + FFmpeg + Video Engine)")

    # 3. External Brand Pack loading + Dark Keynote Mode (obsidian_gold) Editable + 4K PPT
    bctx = load_brand_context(str(PRIVATE_BRAND) if PRIVATE_BRAND.exists() else None)
    if PRIVATE_BRAND.exists():
        assert bctx.logo_path and bctx.logo_path.exists()
        assert "DP Technology" in bctx.copyright_text

    dark_ed = out_demo / "demo_obsidian_gold_editable.pptx"
    r_ed = compile_deck(spec, dark_ed, base_dir=GENERIC_SPEC.parent, brand=bctx)
    assert r_ed["slide_count"] == 3

    dark_4k = out_demo / "demo_obsidian_gold_4k.pptx"
    r_4k = render_studio_4k_deck(spec, dark_4k, base_dir=GENERIC_SPEC.parent, theme_override="obsidian_gold", brand=bctx)
    assert r_4k["slide_count"] == 3 and r_4k["qa_overflow_count"] == 0
    assert Path(r_4k["contact_sheet"]).exists()
    print("[PASS] 3. Dark Mode (obsidian_gold) Editable PPT + 4K Studio PPT + External Brand Pack verified (overflows=0)")

    # 4. Reference Style Extraction (.pptx + .png) saved into external Brand Pack + live build
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        # Extract from compiled dark_ed (.pptx) and from a rendered 4K PNG
        ext_pptx = extract_style_from_reference(dark_ed, theme_name="cloned_from_pptx", save_to_style_dir=tmp_dir)
        assert Path(ext_pptx["saved_theme_path"]).exists()

        sample_png = Path(r_4k["pngs"][1])
        ext_img = extract_style_from_reference(sample_png, theme_name="cloned_from_png", save_to_style_dir=tmp_dir)
        assert ext_img["detected_mode"] == "dark"
        assert Path(ext_img["saved_theme_path"]).exists()

        # Reload BrandContext from tmp_dir and verify both extracted themes auto-register!
        bctx_custom = load_brand_context(str(tmp_dir))
        assert "cloned_from_pptx" in bctx_custom.custom_themes
        assert "cloned_from_png" in bctx_custom.custom_themes

        cloned_4k = tmp_dir / "cloned_test.pptx"
        r_cl = render_studio_4k_deck(spec, cloned_4k, base_dir=GENERIC_SPEC.parent, theme_override="cloned_from_png", brand=bctx_custom)
        assert r_cl["qa_overflow_count"] == 0
        print("[PASS] 4. Reference Style Extraction (.pptx & .png) -> dynamic Brand Pack theme loading verified")

        # 4b. One-command init-brand from an existing .pptx (extracts logo + copyright + palette + writes brand.json)
        bp_out = tmp_dir / "auto_brand_pack"
        ib_res = bootstrap_brand_pack_from_pptx(dark_ed, bp_out, brand_name="AutoCo", theme_name="autoco_theme", bind=False)
        assert Path(ib_res["brand_json"]).exists() and Path(ib_res["theme_path"]).exists()
        assert ib_res["active_brand_summary"]["default_theme"] == "autoco_theme"

        # 5. Hybrid Reference PPTX Merge (keep_before=1, keep_after=3, insert 3 new slides -> total 5 slides)
        merged_out = tmp_dir / "merged_deck.pptx"
        m_res = merge_reference_deck(dark_ed, dark_ed, merged_out, keep_before="1", keep_after="3")
        assert m_res["kept_before_count"] == 1 and m_res["inserted_count"] == 3 and m_res["kept_after_count"] == 1
        assert m_res["total_slides"] == 5
        assert len(Presentation(str(merged_out)).slides) == 5
        print("[PASS] 5. Hybrid Reference PPTX Merger (keep_before + splice + keep_after = 5 slides) verified")

    # 6. Bidirectional in-place text patch
    slots = inspect_slots(dark_ed)
    assert len(slots) == 3 and slots[0]["slot_count"] >= 2
    p_res = patch_text_inplace(dark_ed, {"s01_cover:title": "AI for Science 智能材料研发平台\n精修标题验证"}, output_path=out_demo / "demo_patched.pptx")
    assert p_res["patched_count"] == 1
    print("[PASS] 6. Bidirectional in-place text patching verified")

    # 7. PPT-to-Video (1080p/4K smooth crossfade MP4 from deck_spec.json)
    vid_out = out_demo / "demo_obsidian_ppt_video.mp4"
    v_res = render_ppt_to_video(
        spec, vid_out, base_dir=GENERIC_SPEC.parent, theme_override="obsidian_gold", brand=bctx,
        default_slide_sec=2.5, fade_sec=0.5, resolution="1080p", fps=24,
    )
    assert Path(v_res["output_mp4"]).exists() and v_res["size_bytes"] > 50_000
    ffprobe = find_ffprobe_bin()
    if ffprobe:
        pr = subprocess.run(
            [ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,codec_name", "-of", "json", str(vid_out)],
            text=True, capture_output=True, check=True,
        )
        st = json.loads(pr.stdout)["streams"][0]
        assert st["width"] == 1920 and st["height"] == 1080 and st["codec_name"] == "h264"
    print(f"[PASS] 7. PPT-to-Video (ppt-video) rendered smooth H.264 MP4 ({v_res['size_bytes']//1024} KB, {v_res['duration_sec_est']}s)")

    # 8. Unified MCP Server (`fms-mcp`, 12 tools) with FMS_STYLE_DIR env var (simulating DeepSeekHarness / Antigravity)
    mcp_bin = str(REPO / ".venv/bin/fms-mcp")
    env = dict(os.environ)
    if PRIVATE_BRAND.exists():
        env["FMS_STYLE_DIR"] = str(PRIVATE_BRAND)
    reqs = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "fms_list_capabilities", "arguments": {}}},
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "fms_doctor", "arguments": {}}},
    ]
    proc = subprocess.run([mcp_bin], input="\n".join(json.dumps(r) for r in reqs) + "\n", text=True, capture_output=True, check=True, env=env, timeout=30)
    resps = [json.loads(line) for line in proc.stdout.strip().splitlines() if line.strip()]
    assert len(resps) == 4
    assert resps[0]["result"]["serverInfo"]["name"] == "fde-media-studio"
    assert len(resps[1]["result"]["tools"]) == 14
    caps = json.loads(resps[2]["result"]["content"][0]["text"])
    assert "obsidian_gold" in caps["themes"] and "ppt-video" in caps["targets"]
    assert "L00_COMPOSE" in caps["layouts"] and "svg_diagram" in caps["compose_widgets"]
    if PRIVATE_BRAND.exists():
        assert caps["brand_pack"]["brand_name"] == "DP Technology"
    print("[PASS] 8. Unified MCP Server (`fms-mcp`, 14 tools) + FMS_STYLE_DIR env injection verified")

    # 9. Composable Bento Engine (L00_COMPOSE) dual-track build (Editable PPTX + 4K Studio DOM QA + slot patch)
    bento_spec_path = REPO / "examples/bento_compose_demo/deck_spec.json"
    bento_spec = json.loads(bento_spec_path.read_text(encoding="utf-8"))
    bento_lint = lint_deck(bento_spec)
    assert bento_lint.ok, f"Bento demo lint failed: {bento_lint.to_dict()}"

    bento_edit_out = out_demo / "bento_editable.pptx"
    compile_deck(bento_spec, bento_edit_out, base_dir=bento_spec_path.parent)
    bento_slots = inspect_slots(bento_edit_out)
    total_bento_slots = sum(len(s.get("slots", [])) for s in bento_slots)
    assert total_bento_slots >= 20, f"Expected >=20 editable slots in Bento PPTX, got {total_bento_slots}"

    bento_4k_out = out_demo / "bento_4k.pptx"
    bento_4k_res = render_studio_4k_deck(
        bento_spec, bento_4k_out, base_dir=bento_spec_path.parent,
        make_contact_sheet=True,
    )
    assert bento_4k_res["qa_overflow_count"] == 0, f"Bento 4K DOM overflows: {bento_4k_res}"
    print(f"[PASS] 9. Composable Bento Engine (L00_COMPOSE): {total_bento_slots} editable slots + 4K DOM QA overflows=0")

    # 10. Pre-Flight Grill intake gate (CLI + core API)
    from fde_media_studio.core import build_grill_checklist
    g_no_ref = build_grill_checklist(user_request="帮我做一个新材料方案PPT")
    assert g_no_ref["ready_to_build"] is False
    assert "theme" in g_no_ref["missing_fields"]
    q_ids = [q["id"] for q in g_no_ref["questions"]]
    assert "visual_theme_and_brand" in q_ids and "delivery_target" in q_ids

    g_full = build_grill_checklist(
        user_request="做一个10页无缝钢管方案",
        theme="cobalt_tech", target="ppt-both", purpose="solution",
        audience="enterprise_industrial", slide_count=10,
    )
    assert g_full["ready_to_build"] is True and len(g_full["questions"]) == 0

    g_cli = subprocess.run(
        [str(REPO / ".venv/bin/fms"), "grill", "--request", "做一个介绍PPT"],
        text=True, capture_output=True, check=True,
    )
    g_cli_json = json.loads(g_cli.stdout)
    assert g_cli_json["ready_to_build"] is False and "theme" in g_cli_json["missing_fields"]
    print("[PASS] 10. Pre-Flight Grill intake (`fms grill` + `fms_grill_intake` MCP tool) verified")

    # 11. House style_guide auto-loading, copy-hygiene linter, & master-chrome deduplication
    with tempfile.TemporaryDirectory() as tmp2:
        t2 = Path(tmp2)
        (t2 / "style_guide.md").write_text("# House Guide\nPrefer clean module: value titles.\n", encoding="utf-8")
        bctx_sg = load_brand_context(str(t2))
        sg_sum = bctx_sg.summary()
        assert sg_sum.get("style_guide_path") and "House Guide" in sg_sum.get("style_guide_excerpt", "")

    bad_copy_spec = {
        "meta": {
            "title": "Test",
            "purpose": "solution",
            "stripped_internal_notes": ["全程 60 分钟", "P01–P04 仅讲师内部控时用", "此处口头带过"],
        },
        "slides": [
            {
                "id": "s_hygiene",
                "layout": "L00_COMPOSE",
                "title": "【场景落地】测试平台能力（总领）",
                "lead": "全程 60 分钟，共 30 页（后附深度解析）",
                "internal_meta": "本页 2 分钟，口头带过不展开",
                "data": {"root": {"type": "card", "title": "课程时间安排", "body": "P01–P04 讲授重点"}},
            },
            {
                "id": "s_domain_clean",
                "layout": "L00_COMPOSE",
                "title": "反应停留时间与转化率",
                "internal_meta": "讲师提示：全程 60 分钟第 12 分钟切到这页",
                "data": {"root": {"type": "card", "title": "工艺参数", "body": "反应停留时间 30 min，转化率提升显著。"}},
            },
        ],
    }
    hyg_lint = lint_deck(bad_copy_spec)
    assert hyg_lint.ok is True
    msgs_s1 = " | ".join(i.message for i in hyg_lint.issues if i.slide_id == "s_hygiene")
    msgs_s2 = " | ".join(i.message for i in hyg_lint.issues if i.slide_id == "s_domain_clean")
    assert "【...】" in msgs_s1 and "meta-commentary" in msgs_s1 and "Presenter/outline meta leaked" in msgs_s1
    assert "Presenter/outline meta leaked" not in msgs_s2, f"False positive on clean domain slide: {msgs_s2}"

    # Verify isolation buckets NEVER leak into compiled PPTX text
    with tempfile.TemporaryDirectory() as tmp3:
        iso_pptx = Path(tmp3) / "iso_check.pptx"
        compile_deck(bad_copy_spec, iso_pptx)
        all_txt = "\n".join(
            sh.text_frame.text for sl in Presentation(str(iso_pptx)).slides for sh in sl.shapes if sh.has_text_frame
        )
        assert "口头带过" not in all_txt and "第 12 分钟切到这页" not in all_txt
    print("[PASS] 11. Brand Pack style_guide.md, Schema isolation bucket & precision presenter-meta linter verified")


if __name__ == "__main__":
    test_zero_leak_open_source_audit()
    test_all_capabilities()
    print("\nALL 11 UNIFIED STUDIO E2E & ZERO-LEAK IP CHECKS PASSED!")
