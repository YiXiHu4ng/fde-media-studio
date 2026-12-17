# FDE Media Studio

> **English** | [简体中文](README.zh-CN.md)

A unified presentation and 4K video studio driven by a single structured JSON specification (`deck_spec.json`). Build **natively editable PowerPoint/WPS decks**, **4K Chromium-rendered slide decks**, **4K/1080p animated slide videos**, and **4K narrated cinema promo videos** — with **interactive Pre-Flight Grill intake** (`fms grill` / `fms_grill_intake`), automatic Brand Pack extraction from any existing `.pptx`, and full MCP support (14 tools) for AI Agents.

### Interactive Pre-Flight Grill (`fms grill` / `fms_grill_intake`)
Before compiling any new deck, Agents automatically run **`fms_grill_intake`** to grill the user on missing creative decisions — especially when **no reference `.pptx` or screenshot is uploaded** (prompting the user to either pick one of the 5 light/dark visual themes or drop in a reference file for 1-command brand/style extraction), plus delivery format (`ppt-both` / `ppt-editable` / `ppt-4k` / `ppt-video` / `video-4k`), target audience, and slide scope. Pass `--skip` (or tell the Agent to use defaults) to bypass anytime.

---

## Output Targets

From one `deck_spec.json` (or video project config), choose the deliverable you need:

| Target | Output | Best For |
|---|---|---|
| `ppt-editable` | 100% native editable `.pptx` (PowerPoint & WPS compatible) + HTML preview | Collaborative editing, manual tweaks in WPS/PowerPoint, AI in-place text patching |
| `ppt-4k` | Crisp 4K (`3840×2160`) PNGs + DOM overflow QA report + contact sheet + `.pptx` | High-craft executive decks with studio shadows, SVG braces, and exact typography |
| `ppt-both` | Both `ppt-editable` and `ppt-4k` generated together | Delivering an editable master alongside 4K presentation slides |
| `ppt-video` | Smooth crossfade H.264 / BT.709 `.mp4` (4K or 1080p) rendered directly from slides | Turning a slide deck into a clean demo video in seconds |
| `video-4k` | 4K 24fps narrated promo video (`16:9` / `9:16`) via `fms video ...` | Full WebGL2 + 48kHz Edge TTS + acoustic subtitle product launch videos |

---

## Composable Bento Grid Engine (`L00_COMPOSE`) + 10 Presets

Instead of forcing every slide into rigid pre-enumerated templates, **FDE Media Studio** pairs a **recursive Bento Grid + Atomic Component Engine (`L00_COMPOSE`)** with **10 high-frequency macro presets (`L01`–`L10`)**. All of them compile natively to `ppt-editable`, `ppt-4k`, and `ppt-video`:

- **`L00_COMPOSE` (Free-Form Bento Composition)**: Nest arbitrary `row` / `col` weighted splits (`flex` / exact inch solver) and place any of **11 atomic widgets** inside any cell — `card`, `card_list`, `kpi_strip`, `flow_steps`, `table`, `chart`, `layers`, `image_slot`, `callout`, `diagram` (`hub_spoke` / `matrix_2x2` / `funnel` / `timeline`), and `svg_diagram` (AI-authored inline vector SVG using `{{primary}}` / `{{title}}` theme tokens, parsed into native PPTX shapes + crisp 4K SVG).

| Layout ID | Structure | Ideal Use Case |
|---|---|---|
| **`L00_COMPOSE`** | **Arbitrary nested `row`/`col` Bento Grid + 11 atomic widgets** | **Any custom layout described in natural language or cloned from a reference slide** |
| `L01_COVER` | Executive typography + optical geometric accent band | Title slide & proposal cover |
| `L02_PROCESS_SPOTLIGHT` | Horizontal multi-step process chain + spotlight callouts/braces + side pain-point cards | Industrial / R&D workflow & AI entry-point mapping |
| `L03_HUB_AND_UI` | 3-column layout: data sources + radial hub-and-spoke knowledge diagram + UI mockup & apps | Knowledge base, RAG, & enterprise platform overview |
| `L04_THREE_COL_SCIENCE` | 3-column deep dive: challenges + hybrid technical pipeline & Matplotlib scientific charts + value/Pareto | Technical scenario deep-dive (supports `io_model`, `visual_funnel`, `evolution_metrics`, `charts_only`) |
| `L05_LAYERED_CLOSED_LOOP` | Dry-lab left panel + 5–7 graduated architecture layers + wet-lab right panel + closed-loop arcs | Full-stack system architecture & dry/wet closed-loop diagrams |
| `L06_CARD_MATRIX` | Optional horizontal workflow bar + 2×2 / 2×3 numbered cards with bullets & tags | Platform capabilities & multi-module matrix |
| `L07_CASE_STUDY` | 3-column background/2×2 capabilities/outcomes + Chevron milestone strip + KPI highlight bar | Customer case studies & impact summaries |
| `L08_ROADMAP_DELIVERABLES` | Priority pilot cards (left) + 4-stage roadmap, cooperation modes, & deliverables (right) | Pilot proposal, implementation roadmap, & engagement model |
| `L09_NATIVE_TABLE` | Top summary KPI pills + clean zebra-striped table (true native PPTX table in `ppt-editable`) | Project schedules, milestones, & requirement alignment matrices |
| `L10_TWO_COL_COMPARE` | Two side-by-side comparison panels with left accent stripes, badges, & footer tags | SaaS vs. Private deployment, single- vs. multi-objective contrast |

Built-in visual primitives also include **31 unified 2px linear SVG icons** and **6 parametric Matplotlib charts** (`pareto_front`, `ternary_heatmap`, `process_window_contour`, `distribution_curve`, `bar_comparison`, `line_trend`).

---

## Built-in Themes (5 Light & Dark Presets)

| Theme ID | Mode | Style |
|---|---|---|
| `cobalt_tech` | Light | Royal cobalt header caps, subtle blue ribbons, high-contrast crimson spotlight |
| `indigo_clean` | Light | Airy cool-tinted panels, blue-to-violet gradient pill headers, mint/blue tags |
| `engineering_slate` | Light | Minimal white & slate grid, crisp 1px dividers, left accent stripes |
| `obsidian_gold` | Dark | Obsidian canvas, champagne gold highlights, Swiss optical precision borders |
| `ai4s_cobalt_dark` | Dark | Deep space navy-black canvas, scientific cobalt & titanium silver accents |

For `video-4k` cinema promo videos, 4 themes are available: `obsidian-gold`, `ai4s-cobalt`, `cobalt-tech-light`, and `engineering-slate-light`.

---

## Quick Start

### 1. Install (macOS / Windows / Linux)

```bash
git clone <repo-url> fde-media-studio
cd fde-media-studio
python3 -m venv .venv
.venv/bin/pip install -e .

# Verify local environment (Python PPTX, Node 22+ CDP Chromium, FFmpeg)
.venv/bin/fms doctor
```

> **Optional (`video-4k` Cinema Promo Engine)**: run `cd video_engine && npm install` once if you also need the full WebGL2 + Edge TTS promo video renderer. `ppt-editable`, `ppt-4k`, and `ppt-video` require **zero `npm install`** — only Python 3.9+, Node 22+, any installed Chrome/Edge/Chromium, and FFmpeg (for `ppt-video`).

### 2. Import & Bind Your Own PPT Brand Pack in 1 Command

Point `fms init-brand` at **any existing company or personal `.pptx`**. It automatically extracts your **logo**, **copyright footer**, **color palette**, and **dominant font** into a standalone Brand Pack directory and binds it as your default style:

```bash
.venv/bin/fms init-brand /path/to/your-company-deck.pptx \
  --out ~/my-brand-pack \
  --bind
```

What gets created inside `~/my-brand-pack`:

```text
~/my-brand-pack/
├── brand.json          # Brand name, logo_path, copyright, default_theme
├── logo.png            # Automatically extracted logo from your PPT master/layout
├── themes/             # Extracted theme JSON (plus any extra themes from extract-style)
├── photos/             # Drop reusable domain photos here for automatic lookup
└── references/         # Reference PPTXs for hybrid slide merging (merge-deck)
```

You can also extract a theme from any reference screenshot (`.png`/`.jpg`) or switch Brand Pack paths anytime:

```bash
# Extract a custom theme from a reference slide image
.venv/bin/fms extract-style ./ref_slide.png --name my_theme --save-to-style-dir ~/my-brand-pack

# Switch or inspect the active Brand Pack directory
.venv/bin/fms config set-style-dir ~/my-brand-pack
.venv/bin/fms config show
```

### 3. Build Presentations & Videos

```bash
# Build both editable PPTX + 4K Studio PPTX using your bound Brand Pack
.venv/bin/fms build examples/generic_ai4s/deck_spec.json \
  -o out/demo.pptx --target ppt-both --preview

# Build a dark Keynote 4K deck
.venv/bin/fms build examples/generic_ai4s/deck_spec.json \
  -o out/demo_dark.pptx --target ppt-4k --theme obsidian_gold

# Render the same deck directly into a smooth crossfade MP4 video
.venv/bin/fms build examples/generic_ai4s/deck_spec.json \
  -o out/demo_video.mp4 --target ppt-video --theme obsidian_gold

# Hybrid merge: keep slides 1-5 and 14-17 from a reference PPTX, splice new slides in between
.venv/bin/fms merge-deck ./company_ref.pptx out/demo.pptx \
  -o out/final_merged.pptx --keep-before 1-5 --keep-after 14-17
```

### 4. Bidirectional Human-AI Refinement (Editable Mode)

Every text element compiled in `ppt-editable` carries an invisible semantic slot ID (`fde:<slide_id>:<slot>`):

```bash
# Inspect all slots inside an editable PPTX
.venv/bin/fms inspect-slots out/demo.pptx

# Update wording in-place WITHOUT overwriting manual moves/resizes done in WPS or PowerPoint
.venv/bin/fms patch-text out/demo.pptx \
  --updates-json '{"s01_cover:title": "Updated Executive Title"}'

# Rebuild only one slide from an updated spec without touching any other slide
.venv/bin/fms rebuild-slide out/demo.pptx \
  --spec examples/generic_ai4s/deck_spec.json --slide-id s02_science_route
```

---

## Connecting to AI Agents (MCP + Skill)

Works with any MCP-compatible Agent (Antigravity, DeepSeekHarness, Claude Code, Codex, Cursor). Pass `FMS_STYLE_DIR` in `env` to point the Agent at your Brand Pack directory, or call the `fms_init_brand_from_pptx` / `fms_set_style_dir` MCP tools directly in chat:

```json
{
  "mcpServers": {
    "fde-media-studio": {
      "command": "/path/to/fde-media-studio/.venv/bin/fms-mcp",
      "env": {
        "FMS_STYLE_DIR": "/path/to/my-brand-pack"
      }
    }
  }
}
```

Copy [adapters/SKILL.md](adapters/SKILL.md) into your Agent's skills directory to enable full natural-language slide planning, style extraction, and video workflows.

### Native DeepSeek Harness (`dsh`) Bundle Plugin

For **DeepSeek Harness (`dsh`)**, a native Cordis bundle is included under `integrations/dsh-plugin/` (with Web UI Settings fields for `styleDir`, `defaultTheme`, and `defaultTarget`, automatic MCP mounting, and bundled Skill registration).

**Install in DeepSeek Harness UI (no CLI needed):** open **Plugins → Add Plugin** and paste either:
- **GitHub URL**: `git+https://github.com/YiXiHu4ng/fde-media-studio.git#main&path:/integrations/dsh-plugin`
- **Local directory**: `/path/to/fde-media-studio/integrations/dsh-plugin`

Or via CLI:

```bash
dsh plugin --profile desktop add /path/to/fde-media-studio/integrations/dsh-plugin
```

See [integrations/dsh-plugin/README.md](integrations/dsh-plugin/README.md) or the zero-install patch template [integrations/deepseek-harness/cordis.patch.example.yml](integrations/deepseek-harness/cordis.patch.example.yml).

---

## License

MIT License. Bundled Noto Sans SC & JetBrains Mono variable fonts are licensed under SIL OFL 1.1 (`assets/fonts/OFL-1.1.txt`).
