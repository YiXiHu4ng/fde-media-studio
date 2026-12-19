---
name: fde-media-studio
description: Unified presentation and 4K video production skill generating natively editable PPTX, 4K Studio PPTX, animated slide videos (ppt-video), and 4K narrated promo videos (video-4k), with one-command Brand Pack extraction from any user .pptx and reference style cloning.
---

# FDE Media Studio · Agent Workflow

## 0. Mandatory Pre-Flight Grill & Brand Pack Onboarding

**NEVER jump straight to writing `deck_spec.json` or calling `fms_build` on a fresh request without grilling missing creative decisions first** (unless the user explicitly says "直接出 / skip grill / 用默认").

1. Call `fms_doctor` (or `fms doctor`) and **`fms_grill_intake`** (passing `user_request`, `has_reference_pptx`, `has_reference_image`, `theme`, `target`, `purpose`, `audience`, `slide_count` from what the user already stated).
2. **Whenever `fms_grill_intake` returns `ready_to_build == false`**, pause and ask the user those exact concise multiple-choice questions (using the host Agent's `ask_question` UI if supported, or a short numbered list in chat):
   - **No reference `.pptx`/image uploaded and no theme chosen?** → MUST ask whether they want to upload a reference `.pptx`/screenshot first (for 1-command brand/style extraction) OR pick from the 5 built-in light/dark themes (`cobalt_tech`, `indigo_clean`, `engineering_slate`, `obsidian_gold`, `ai4s_cobalt_dark`) / bound Brand Pack themes!
   - Also clarify missing **delivery target** (`ppt-both` recommended), **audience & purpose**, and **page count / redlines**.
3. **If the user provides an existing company/personal `.pptx` as their brand reference**:
   - Call `fms_init_brand_from_pptx(reference_pptx=..., output_dir=..., bind=True)` to automatically extract their logo, copyright footer, color palette, and dominant font into a Brand Pack and bind it immediately.
4. **If the user already has a style/brand folder**:
   - Call `fms_set_style_dir(style_dir=...)` (or read from `FMS_STYLE_DIR`).
   - **Always obey `active_brand_pack.style_guide_excerpt` / `style_guide.md`** if present in the bound Brand Pack — it encodes the user/team's house narrative arc, terminology, and aesthetic preferences.
5. **Confirm a brief slide-by-slide outline** after Grill answers before compiling!

## 1.5 Executive Narrative, Visual Cadence & Copy Hygiene

- **Enterprise Solution Arc (`enterprise_industrial` + `solution`)**:
  - Open with a **Strategy-First Visual Opener** before jumping into pain points/tables.
  - Pair abstract architecture with concrete **Before → After evidence** (e.g., document/data parsing proof) and **Enterprise Readiness** slides (User Workbench UI mockup + Role/Permission RBAC governance) alongside domain models and closed-loop value.
  - **Depth Calibration**: For executive `solution` proposals, frame AI/optimization at the **business capability & workflow level**; reserve heavy algorithm formulas/benchmarks for `alignment` technical reviews or appendix slides.
- **Visual Cadence Alternation**: Avoid 5+ consecutive dense text-card slides; alternate structured `L00_COMPOSE` Bento cards/tables with Visual Anchor slides (concept hero visual, parsing proof, UI mockup, persona/RBAC diagram).
- **Audience-Facing vs. Presenter/Outline Meta Separation (3-Layer Architecture)**:
  - **Layer 1 — Schema Isolation Bucket (Classify, Don't Silently Forget)**: When converting any user outline, brief, or script into `deck_spec.json`, actively classify every non-audience paragraph (speaking durations like `60 分钟` / `00–06` / `约 10s`, internal page ranges `P01–P04` / `共 30 页`, author cues like `教学重点` / `口头带过` / `内部审阅版`) into `meta.stripped_internal_notes` or per-slide `slide.internal_meta`. All compilers **100% discard** these fields at render time (never shown on slides, never written to PPT notes).
  - **Layer 2 — Explicit Stripped Confirmation**: When presenting the slide outline before compiling, add 1 concise line listing what presenter/internal notes were stripped so both you and the user verify nothing leaked.
  - **Layer 3 — Precision Smoke-Alarm Linter**: `fms_validate_spec` runs a targeted regex guard against obvious leaked outline cues without false-positiving on real domain durations (e.g. `反应时间 30 min`).
- **Copy Hygiene**:
  - Avoid bracketed title prefixes like `【场景落地】...` — use clean `主模块：核心价值` or direct headlines.
  - Avoid meta-commentary parentheticals (`（总领）`, `（后附...）`, `（见下页）`) in titles or lead ribbons.
  - Use one unified top-level platform name across the deck instead of fragmenting sub-tool names.

## 1. Confirm Delivery Target & Visual Theme

- **Targets (`target`)**:
  - `ppt-editable`: 100% native editable `.pptx` (PowerPoint/WPS compatible, supports bidirectional slot patching)
  - `ppt-4k`: 4K (`3840×2160`) Chromium renders + DOM overflow QA + contact sheet + `.pptx`
  - `ppt-both`: Generates both `ppt-editable` and `ppt-4k` from one `deck_spec.json`
  - `ppt-video`: Smooth crossfade 4K/1080p `.mp4` video rendered from the slide deck
  - `video-4k`: Full 4K 24fps narrated promo video via `fms_video_cli` (`init` -> confirm script -> `tts` -> `qa` -> confirm contact sheet -> `render`)
- **Themes**:
  - Call `fms_list_capabilities` to see all 5 built-in themes (`cobalt_tech`, `indigo_clean`, `engineering_slate`, `obsidian_gold`, `ai4s_cobalt_dark`) plus any custom themes in the user's Brand Pack.
  - If the user provides a reference image (`.png`/`.jpg`) or `.pptx` purely for style inspiration, call `fms_extract_style` to save a reusable theme JSON.

## 2. Author Structured `deck_spec.json` & Photo Slot Policy

1. **Prefer `L00_COMPOSE` (Bento Grid + 11 Atomic Widgets) whenever a slide needs a custom or bespoke layout** instead of forcing content into a rigid template:
   - Nest `{"type": "row"|"col", "weight": N, "children": [...]}` freely.
   - Place any of the 11 atomic widgets inside leaf cells: `card`, `card_list`, `kpi_strip`, `flow_steps`, `table`, `chart` (`bar_comparison`, `line_trend`, `pareto_front`, `ternary_heatmap`, `process_window_contour`, `distribution_curve`), `layers`, `image_slot`, `callout`, `diagram` (`hub_spoke`, `matrix_2x2`, `funnel`, `timeline`), and `svg_diagram` (custom inline `<svg>` using `{{primary}}`, `{{secondary}}`, `{{title}}`, `{{body}}`, `{{subcard_bg}}`, `{{border}}`, `{{warm}}`, `{{success}}`, `{{danger}}`).
   - Keep leaf widget count <= 8 per slide and nesting depth <= 4 for clean spacing.
2. For standard high-frequency archetypes, you may also use the 10 macro presets (`L01_COVER`, `L02_PROCESS_SPOTLIGHT`, `L03_HUB_AND_UI`, `L04_THREE_COL_SCIENCE`, `L05_LAYERED_CLOSED_LOOP`, `L06_CARD_MATRIX`, `L07_CASE_STUDY`, `L08_ROADMAP_DELIVERABLES`, `L09_NATIVE_TABLE`, `L10_TWO_COL_COMPARE`), 31 linear SVG icons, and 6 Matplotlib charts.
2. **Never use image-generation models to render full slides with text.** For small photo frames, follow the 3-tier policy:
   - Tier 1: Real photos or `<style_dir>/photos/` library;
   - Tier 2: Missing photo slots -> call `fms_list_photo_slots` to obtain enforced `NO text / NO labels / NO frames` prompts for localized visual generation;
   - Tier 3: Omit `photo` for clean vector-only rendering.

## 3. Validate, Build, Merge & Refine

1. Call `fms_validate_spec` before building.
2. Call `fms_build` with the user's chosen `target` and `theme`. Verify `qa_overflow_count == 0` for `ppt-4k` / `ppt-video`.
3. **Hybrid reference PPT reuse**: When asked to keep specific slides from an existing `.pptx`, call `fms_merge_deck(reference_pptx, insert_pptx, output_path, keep_before, keep_after)`.
4. **Bidirectional refinement**:
   - User edited layout in WPS/PowerPoint and wants wording tweaks only -> `fms_inspect_slots` + `fms_patch_text_inplace`.
   - User wants to redesign only one slide while keeping all other edited slides -> `fms_rebuild_slide`.
