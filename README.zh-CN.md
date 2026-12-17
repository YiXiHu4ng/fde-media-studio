# FDE Media Studio

> [English](README.md) | **简体中文**

一套由单一结构化 JSON 规范（`deck_spec.json`）驱动的演示文稿与 4K 视频一体化制作工具。支持一键产出 **100% 原生可编辑 PowerPoint/WPS PPT**、**真 4K Chromium 影棚级 PPT**、**4K/1080p 动效 PPT 视频** 以及 **4K 配音宣传片**，内置 **动手前自动需求追问（Pre-Flight Grill）**、从任意现有 `.pptx` 一键提取并绑定品牌包，并原生提供 14 工具 MCP Server 与 DeepSeek Harness 插件。

### 动手前智能需求追问（`fms grill` / `fms_grill_intake`）
每次新建演示文稿或视频前，Agent 会先调用 **`fms_grill_intake`** 对缺失的关键决策做精炼追问（Grill），避免盲猜返工：
- **未上传任何参考 PPT 或风格图时**：主动追问你想选哪套内置明/暗视觉主题（科技蓝 / 蓝紫通透 / 极简工程灰白 / 暗黑曜石金 / 深空科研钴蓝），或是否先提供一份现有 `.pptx`/截图一键抽取品牌风格；
- **只问缺项、不废话**：按需补齐交付形态（推荐 `ppt-both` 双出）、汇报受众/语气红线与页数范围，确认大纲后再编译；若用户明确说“直接出/用默认”，也可一键跳过。

---

## 交付形态（5 种模式自由选择）

基于同一份 `deck_spec.json`（或宣传片配置），按需选择交付格式：

| 模式 (`--target`) | 交付产物 | 适用场景 |
|---|---|---|
| `ppt-editable` | 100% 原生可编辑 `.pptx`（兼容 PowerPoint 与 WPS 演示）+ HTML 预览 | 团队协作、在 WPS/PowerPoint 中手工微调、AI 原位文案精修 |
| `ppt-4k` | 真 4K（`3840×2160`）PNG + DOM 防溢出 QA 报告 + 审片接触表 + `.pptx` | 追求极致排版阴影、SVG 花括号与精确字重的高规格对外汇报 |
| `ppt-both` | 同步产出 `ppt-editable` 与 `ppt-4k` 双版本 | 既要保留可编辑源文件，又要直接拿 4K 成品页展示 |
| `ppt-video` | 基于幻灯片直接编码的平滑转场 H.264 / BT.709 `.mp4`（4K 或 1080p） | 几秒内将整套 PPT 转化为高清演示视频 |
| `video-4k` | 通过 `fms video ...` 产出的 4K 24fps 带配音宣传片（`16:9` / `9:16`） | 含 WebGL2 影棚光效、48kHz Edge TTS 配音与声学对齐字幕的产品大片 |

---

## 自由积木排版引擎（`L00_COMPOSE`）+ 10 套高频预设

为彻底摆脱「穷举整页模板」的局限，**FDE Media Studio** 采用 **「Bento 自由栅格 + 11 类原子积木引擎（`L00_COMPOSE`）」** 与 **「10 套高频一键预设（`L01`–`L10`）」** 双轨架构，全部支持 `ppt-editable`、`ppt-4k` 与 `ppt-video` 互通输出：

- **`L00_COMPOSE`（自由 Bento 栅格组合引擎）**：支持任意多层嵌套 `row` / `col` 权重切分，在任意格子中自由拼装 **11 类原子积木**——`card`（要点卡片）、`card_list`（自动子卡列/网格）、`kpi_strip`（核心指标条）、`flow_steps`（横/纵向流程链）、`table`（原生可编辑表格）、`chart`（Matplotlib 数据图）、`layers`（分层架构）、`image_slot`（圆角配图/笔记本样机）、`callout`（高亮结论条）、`diagram`（辐射环 `hub_spoke` / 四象限 `matrix_2x2` / 漏斗 `funnel` / 时间轴 `timeline`）、以及 `svg_diagram`（允许 AI 用 `{{primary}}` / `{{title}}` 主题变量现场绘制自定义矢量拓扑图，同时编译为原生 PPT 形状与 4K 矢量 SVG）。

| 版式 ID | 结构说明 | 适用页面 |
|---|---|---|
| **`L00_COMPOSE`** | **任意嵌套 `row`/`col` Bento 栅格 + 11 类原子积木** | **任意自然语言描述的新版式或参考图结构复刻（不依赖穷举模板）** |
| `L01_COVER` | 高规格标题排版 + 右侧光学几何装饰带 | 封面页与提案扉页 |
| `L02_PROCESS_SPOTLIGHT` | 横向多步工艺/流程图 + 高亮切入点标注/花括号 + 右侧痛点卡 | 工业流程、研发链路与关键痛点拆解 |
| `L03_HUB_AND_UI` | 三栏布局：多源输入 + 中心辐射知识底座环 + 界面线框与应用列表 | 知识库、RAG 与企业智能平台总览 |
| `L04_THREE_COL_SCIENCE` | 三栏深度方案：痛点挑战 + 混合技术路线/科学图表 + 价值与帕累托图 | 核心技术场景详解（内置 `io_model` / `visual_funnel` / `evolution_metrics` / `charts_only` 四种子模式） |
| `L05_LAYERED_CLOSED_LOOP` | 左侧干实验栏 + 中部 5–7 层渐变架构 + 右侧湿实验栏 + 上下闭环大弧 | 全栈系统架构与干湿闭环示意图 |
| `L06_CARD_MATRIX` | 可选顶部水平流程条 + 2×2 / 2×3 序号卡片矩阵（支持要点与标签） | 平台能力矩阵与多模块功能拆解 |
| `L07_CASE_STUDY` | 顶部背景/2×2能力/成果三栏 + Chevron 燕尾实施路径 + 底部 KPI 高亮栏 | 标杆项目案例与量化价值总结 |
| `L08_ROADMAP_DELIVERABLES` | 左侧首期试点卡 + 右侧 4 阶段路径、合作方式与交付物清单 | 试点建议、实施路线图与交付方案 |
| `L09_NATIVE_TABLE` | 顶部摘要药丸 + 斑马纹圆角表格（在 `ppt-editable` 中为原生 PPT 表格） | 项目排期表、里程碑与需求对齐清单 |
| `L10_TWO_COL_COMPARE` | 双栏对比面板，带左侧语义色条、状态徽章与底部特性标签 | SaaS vs 私有化、单目标 vs 多目标等方案对比 |

同时内置 **31 枚统一 2px 线性 SVG 图标** 与 **6 类参数化 Matplotlib 科学/业务图表**（`pareto_front` 帕累托前沿、`ternary_heatmap` 三元相图热力图、`process_window_contour` 工艺窗口等高线、`distribution_curve` 分布曲线、`bar_comparison` 对比柱图、`line_trend` 多序列趋势折线图）。

---

## 内置视觉主题（5 套明暗预设）

| 主题 ID | 明暗模式 | 风格特征 |
|---|---|---|
| `cobalt_tech` | 明亮 | 科技蓝顶帽卡片、淡蓝导语/结论胶囊、鲜明语义红框聚焦 |
| `indigo_clean` | 明亮 | 通透浅灰蓝底板、蓝紫渐变标题胶囊、淡蓝/薄荷绿药丸标签 |
| `engineering_slate` | 明亮 | 极简纯白 Slate 网格、1px 细分割线、左侧语义色条 |
| `obsidian_gold` | 暗黑 | 曜石黑基底、香槟金高亮、瑞士光学精雕 1px 顶光边 |
| `ai4s_cobalt_dark` | 暗黑 | 深空钴蓝暗黑基底、钛银与科技蓝科研高亮 |

完整宣传片模式（`video-4k`）内置 4 套主题：`obsidian-gold`、`ai4s-cobalt`、`cobalt-tech-light`、`engineering-slate-light`。

---

## 快速上手

### 1. 安装（macOS / Windows / Linux）

```bash
git clone <repo-url> fde-media-studio
cd fde-media-studio
python3 -m venv .venv
.venv/bin/pip install -e .

# 环境体检（检查原生 PPTX、Node 22+ CDP Chromium、FFmpeg 与品牌包状态）
.venv/bin/fms doctor
```

> **可选（启用完整 `video-4k` 宣传片引擎）**：如需使用 WebGL2 + Edge TTS 宣传片渲染，进入 `video_engine/` 执行一次 `npm install` 即可。`ppt-editable`、`ppt-4k` 和 `ppt-video` **无需任何 `npm install`**，仅需 Python 3.9+、Node 22+、本机任意 Chrome/Edge/Chromium 及 FFmpeg（`ppt-video` 需要）。

### 2. 一条命令从现有 PPT 提取并绑定自己的品牌包

指向你手头任意一份现有公司或个人 `.pptx`，`fms init-brand` 会自动从中抠出 **Logo**、**页脚版权**、**主题色板**与**主字体**，生成独立品牌包并立即绑定为默认风格：

```bash
.venv/bin/fms init-brand /path/to/your-company-deck.pptx \
  --out ~/my-brand-pack \
  --bind
```

自动生成的品牌包结构如下：

```text
~/my-brand-pack/
├── brand.json          # 品牌名、logo_path、版权页脚与默认主题
├── logo.png            # 从母版/版式中自动提取的透明 Logo
├── themes/             # 自动抽取的主题 JSON（以及 extract-style 添加的任意自定义主题）
├── photos/             # 可复用的本地行业图库（自动优先检索）
└── references/         # 参考 PPT 存档（便于后续用 merge-deck 混合拼装）
```

你也可以从任意参考风格截图（`.png`/`.jpg`）提取主题，或随时切换绑定的品牌包目录：

```bash
# 从参考风格截图抽取自定义主题并存入品牌包
.venv/bin/fms extract-style ./ref_slide.png --name my_theme --save-to-style-dir ~/my-brand-pack

# 切换或查看当前生效的品牌包目录
.venv/bin/fms config set-style-dir ~/my-brand-pack
.venv/bin/fms config show
```

### 3. 生成 PPT 与视频

```bash
# 使用已绑定的品牌包，一键双出原生可编辑版 + 真 4K 影棚版
.venv/bin/fms build examples/generic_ai4s/deck_spec.json \
  -o out/demo.pptx --target ppt-both --preview

# 切换暗黑 Keynote 风格渲染真 4K PPT
.venv/bin/fms build examples/generic_ai4s/deck_spec.json \
  -o out/demo_dark.pptx --target ppt-4k --theme obsidian_gold

# 将同一份 PPT 规范直接编码为平滑转场 MP4 演示视频
.venv/bin/fms build examples/generic_ai4s/deck_spec.json \
  -o out/demo_video.mp4 --target ppt-video --theme obsidian_gold

# 混合拼装：保留参考 PPT 的第 1-5 页与第 14-17 页，中间插入新生成的页面
.venv/bin/fms merge-deck ./company_ref.pptx out/demo.pptx \
  -o out/final_merged.pptx --keep-before 1-5 --keep-after 14-17
```

### 4. 人机双向精修（原生可编辑模式）

`ppt-editable` 生成的每个文本对象均自带不可见语义槽位 ID（`fde:<slide_id>:<slot>`）：

```bash
# 查看一份可编辑 PPT 中的所有语义槽位
.venv/bin/fms inspect-slots out/demo.pptx

# 原位更新指定文案，100% 保留你在 WPS / PowerPoint 中手工拖拽修改过的版式
.venv/bin/fms patch-text out/demo.pptx \
  --updates-json '{"s01_cover:title": "精修后的新主标题"}'

# 只重排某一页，其余手工精修过的页面一像素不动
.venv/bin/fms rebuild-slide out/demo.pptx \
  --spec examples/generic_ai4s/deck_spec.json --slide-id s02_science_route
```

---

## 接入任意 AI Agent（MCP + Skill）

支持 Antigravity、DeepSeekHarness、Claude Code、Codex、Cursor 等任意兼容 MCP 的 Agent。在配置中通过 `FMS_STYLE_DIR` 环境变量指定你的品牌包路径，或在对话中直接调用 `fms_init_brand_from_pptx` / `fms_set_style_dir` 完成绑定：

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

将 [adapters/SKILL.md](adapters/SKILL.md) 复制到对应 Agent 的 Skills 目录，即可通过自然语言直接完成排版策划、品牌包绑定与 PPT/视频交付。

### DeepSeek Harness (`dsh`) 原生插件（Bundle）

仓库内置了完整的 DeepSeek Harness 原生 Cordis 组合包 `integrations/dsh-plugin/`（自带图标、双语元信息与可视化设置表单填写 `styleDir` / 默认主题 / 默认交付模式，激活时自动挂载全部 13 个 MCP 工具并注册 `fde-media-studio` Skill）。

**图形界面直接安装（无需敲命令）**：在 DeepSeek Harness 左侧栏点 **插件 → 添加插件**，直接粘贴以下任意一项即可：
- **GitHub 仓库地址**：`git+https://github.com/YiXiHu4ng/fde-media-studio.git#main&path:/integrations/dsh-plugin`
- **本地目录路径**：`/path/to/fde-media-studio/integrations/dsh-plugin`

或使用命令行安装：

```bash
dsh plugin --profile desktop add /path/to/fde-media-studio/integrations/dsh-plugin
```

详见 [integrations/dsh-plugin/README.md](integrations/dsh-plugin/README.md)，或直接使用免安装 Patch 模板 [integrations/deepseek-harness/cordis.patch.example.yml](integrations/deepseek-harness/cordis.patch.example.yml)。

---

## 开源协议

核心引擎与脚本采用 MIT License；内置 Noto Sans SC 与 JetBrains Mono 可变字体采用 SIL OFL 1.1 协议（见 `assets/fonts/OFL-1.1.txt`）。
