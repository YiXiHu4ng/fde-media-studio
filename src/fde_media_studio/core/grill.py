"""Pre-flight interactive intake ('Grill') generator for FDE Media Studio.

Ensures every Agent using FDE Media Studio interviews the user on missing high-leverage
decisions (especially visual theme & reference PPT/image onboarding when no reference
file is uploaded) before authoring `deck_spec.json` or running `fms build`.
"""

from typing import Any, Dict, List, Optional

from fde_media_studio.core.brand_pack import BrandContext, load_brand_context


def build_grill_checklist(
    user_request: str = "",
    has_reference_pptx: bool = False,
    has_reference_image: bool = False,
    style_dir: Optional[str] = None,
    theme: Optional[str] = None,
    target: Optional[str] = None,
    purpose: Optional[str] = None,
    audience: Optional[str] = None,
    slide_count: Optional[int] = None,
    skip_grill: bool = False,
    lang: str = "zh",
) -> Dict[str, Any]:
    """Inspect known inputs and return only the missing high-leverage Grill questions."""
    bctx: BrandContext = load_brand_context(style_dir)
    all_themes = bctx.available_themes()
    has_bound_brand = bool(bctx.style_dir)
    has_any_reference = bool(has_reference_pptx or has_reference_image)

    questions: List[Dict[str, Any]] = []
    missing_fields: List[str] = []

    if skip_grill:
        return {
            "ready_to_build": True,
            "skipped": True,
            "missing_fields": [],
            "questions": [],
            "active_brand_pack": bctx.summary(),
            "available_themes": {k: {"label": v.label, "mode": v.mode} for k, v in all_themes.items()},
            "next_action": "Proceed directly to outline & build with defaults.",
        }

    is_zh = str(lang or "zh").lower().startswith("zh")

    # 1. Visual Theme & Reference File Onboarding (ALWAYS asked if no reference file & no explicit theme)
    if not theme and not has_any_reference:
        missing_fields.append("theme")
        theme_opts: List[str] = []
        if has_bound_brand:
            theme_opts.append(
                f"(Recommended) 使用当前已绑定品牌包默认主题 `{bctx.default_theme}`（{bctx.brand_name}）"
                if is_zh else
                f"(Recommended) Use bound Brand Pack default theme `{bctx.default_theme}` ({bctx.brand_name})"
            )
        else:
            theme_opts.append(
                "(Recommended) 我有一份现有公司/个人 .pptx 或风格参考图，先发给你一键提取 Logo 与配色"
                if is_zh else
                "(Recommended) I have an existing .pptx or style screenshot — extract my brand & palette first"
            )

        builtin_descs = (
            [
                ("cobalt_tech", "科技蓝（明亮 · 商务提案/解决方案默认）"),
                ("indigo_clean", "蓝紫通透（明亮 · 科研平台/研发框架）"),
                ("engineering_slate", "极简工程灰白（明亮 · 学术/技术架构评审）"),
                ("obsidian_gold", "曜石黑金（暗黑 · Apple Keynote / 高端发布会）"),
                ("ai4s_cobalt_dark", "深空科研钴蓝（暗黑 · 硬核科研/数据大屏）"),
            ]
            if is_zh else
            [
                ("cobalt_tech", "Cobalt Tech (Light · enterprise proposals & solutions)"),
                ("indigo_clean", "Indigo Clean (Light · R&D platforms & airy technical decks)"),
                ("engineering_slate", "Engineering Slate (Light · minimal technical & academic reviews)"),
                ("obsidian_gold", "Obsidian Gold (Dark · Apple Keynote / executive showcase)"),
                ("ai4s_cobalt_dark", "Deep-Space Cobalt (Dark · hard-tech & scientific computing)"),
            ]
        )
        for tid, desc in builtin_descs:
            if tid in all_themes:
                theme_opts.append(f"`{tid}` — {desc}")
        for custom_id in sorted(bctx.custom_themes.keys()):
            theme_opts.append(f"`{custom_id}` — {bctx.custom_themes[custom_id].label}")

        questions.append({
            "id": "visual_theme_and_brand",
            "field": "theme",
            "priority": "required",
            "question": (
                "未检测到参考 PPT 或风格图——你希望采用哪种视觉主题（或是否要先提供一份现有 .pptx / 参考图让我提取风格）？"
                if is_zh else
                "No reference PPTX or style image was provided — which visual theme would you like, or do you want to share a reference .pptx / screenshot first?"
            ),
            "options": theme_opts,
        })
    elif has_reference_pptx and not has_bound_brand:
        missing_fields.append("reference_reuse_mode")
        questions.append({
            "id": "reference_reuse_mode",
            "field": "reference_reuse_mode",
            "priority": "recommended",
            "question": (
                "检测到你提供了参考 PPT：希望如何复用它？"
                if is_zh else
                "Reference PPTX detected — how should we use it?"
            ),
            "options": (
                [
                    "(Recommended) 无损保留指定旧页 + 提取同款风格，在中间无缝插入定制新页（merge-deck）",
                    "仅提取它的 Logo / 配色 / 字体作为品牌包（init-brand），整份内容全新制作",
                    "仅参考它的内容结构，改用全新视觉主题重新设计",
                ]
                if is_zh else
                [
                    "(Recommended) Keep selected original slides losslessly + clone style and splice new slides in between",
                    "Extract its logo/palette/font as a Brand Pack (init-brand) and build all slides fresh",
                    "Use its content structure only, redesigning with a new visual theme",
                ]
            ),
        })

    # 2. Delivery Target
    if not target:
        missing_fields.append("target")
        questions.append({
            "id": "delivery_target",
            "field": "target",
            "priority": "required",
            "question": (
                "本次需要交付哪种形态的成品？"
                if is_zh else
                "Which delivery format(s) would you like?"
            ),
            "options": (
                [
                    "(Recommended) `ppt-both` — 双轨同时输出：原生可编辑 PPTX（WPS/PowerPoint 随便改）+ 真 4K 影棚预览版",
                    "`ppt-editable` — 仅输出 100% 原生可编辑 PPTX（适合二次修改、插视频与写备注）",
                    "`ppt-4k` — 仅输出真 4K 影棚级渲染 PPTX（视觉极高精，适合直接放映）",
                    "`ppt-video` — 直接将本套 PPT 渲染为平滑转场 MP4 演示视频",
                    "`video-4k` — 制作带 48kHz 配音与 WebGL2 动效的 4K 宣传片",
                ]
                if is_zh else
                [
                    "(Recommended) `ppt-both` — Dual-track: 100% native editable PPTX + 4K Studio render PPTX",
                    "`ppt-editable` — Native editable PPTX only (PowerPoint/WPS ready)",
                    "`ppt-4k` — 4K (3840x2160) Studio render PPTX only",
                    "`ppt-video` — Render slides directly into a smooth crossfade MP4 video",
                    "`video-4k` — Full 4K 24fps narrated promo video (WebGL2 + Edge TTS)",
                ]
            ),
        })

    # 3. Purpose & Audience
    if not purpose or not audience:
        missing_fields.append("purpose_and_audience")
        questions.append({
            "id": "purpose_and_audience",
            "field": "purpose",
            "priority": "recommended",
            "question": (
                "这份材料的汇报对象和核心目的是什么？（决定文案语气、信息密度与术语边界）"
                if is_zh else
                "Who is the target audience and primary goal? (Guides tone, density, and terminology)"
            ),
            "options": (
                [
                    "(Recommended) 工业/企业客户解决方案（`solution` · 突出痛点、落地路径与业务 ROI）",
                    "技术方案/研发进度深度交流（`alignment` · 突出架构、算法机制、图表与排期表）",
                    "国家实验室/科研院所学术汇报（`capability` · `national_lab_academic`，严控商业化措辞）",
                    "对外品牌/产品发布宣传（`promo` · 强视觉冲击、大字核心结论与标杆案例）",
                ]
                if is_zh else
                [
                    "(Recommended) Enterprise Solution Proposal (`solution` · pain points, workflow, ROI)",
                    "Technical Alignment / R&D Review (`alignment` · architecture, metrics, milestones)",
                    "Academic / National Lab Briefing (`capability` · `national_lab_academic` tone)",
                    "Product Launch / Promotional Showcase (`promo` · high-impact headlines & cases)",
                ]
            ),
        })

    # 4. Layout freedom & page budget (ask if user didn't specify slide count and request is brief)
    if not slide_count and len(str(user_request or "").strip()) < 160:
        missing_fields.append("scope_and_length")
        questions.append({
            "id": "scope_and_length",
            "field": "slide_count",
            "priority": "optional",
            "question": (
                "预计做多少页、封面客户名/落款以及有没有必须遵守的术语红线或重点模块？"
                if is_zh else
                "Roughly how many slides, cover client/author info, or any mandatory terminology redlines?"
            ),
            "options": (
                [
                    "(Recommended) 6–10 页精炼版：先出逐页结构大纲给我确认，再开始编译",
                    "3–5 页极简核心版（重点页用 L00_COMPOSE 自由积木精细排版）",
                    "12+ 页完整深度方案版（含背景、痛点、架构、案例、落地路线图）",
                ]
                if is_zh else
                [
                    "(Recommended) 6–10 concise slides — show page-by-page outline for approval first",
                    "3–5 focused executive slides (custom L00_COMPOSE Bento layouts)",
                    "12+ comprehensive proposal slides (context, architecture, cases, roadmap)",
                ]
            ),
        })

    ready = len(questions) == 0
    return {
        "ready_to_build": ready,
        "skipped": False,
        "missing_fields": missing_fields,
        "question_count": len(questions),
        "questions": questions,
        "active_brand_pack": bctx.summary(),
        "available_themes": {k: {"label": v.label, "mode": v.mode} for k, v in all_themes.items()},
        "agent_instruction": (
            "Ask the user these concise Grill questions (using ask_question / interactive picker if supported, or a short numbered list) BEFORE writing deck_spec.json or building. Skip only if the user explicitly asks to skip."
            if not ready else
            "All key creative & delivery parameters are confirmed. Separate presenter/outline-only notes into `meta.stripped_internal_notes` / `slide.internal_meta` (dropped at render time), state in 1 line what internal notes were stripped, present a brief slide-by-slide outline, and proceed to build."
        ),
    }
