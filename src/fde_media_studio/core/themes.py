"""Unified 5-theme visual system (Light + Dark) shared across Editable PPT, 4K PPT, PPT-Video, and 4K Cinema Video."""

from dataclasses import asdict, dataclass
from typing import Any, Dict, Optional, Tuple


@dataclass(frozen=True)
class ThemePreset:
    name: str
    label: str
    mode: str                 # "light" | "dark"
    # Canvas & Typography
    canvas_bg: str
    font_cn: str
    font_cn_bold: str
    font_en: str
    font_mono: str
    # Top chrome
    title_color: str
    top_bar_color: str
    top_bar_grad_end: str
    # Lead & Takeaway ribbons
    ribbon_bg: str
    ribbon_bg_end: str
    ribbon_border: str
    ribbon_text: str
    # Primary panels & headers
    panel_bg: str
    panel_border: str
    panel_border_pt: float
    header_bg: str
    header_bg_end: str
    header_text: str
    # Nested subcards
    subcard_bg: str
    subcard_bg_end: str
    subcard_border: str
    subcard_title: str
    body_text: str
    muted_text: str
    divider_color: str
    # Semantic highlights
    accent_primary: str
    accent_secondary: str
    spotlight_bg: str
    spotlight_border: str
    spotlight_text: str
    kpi_bg: str
    kpi_value: str
    success_bg: str
    success_border: str
    success_text: str
    pill_blue_bg: str
    pill_blue_text: str
    pill_mint_bg: str
    pill_mint_text: str
    # Geometry defaults
    card_radius: float
    header_style: str         # "cap_solid" | "clean_tint" | "slate_stripe" | "dark_optical"
    show_ribbons: bool
    copyright_text: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any], base: Optional["ThemePreset"] = None) -> "ThemePreset":
        ref = base or BUILTIN_THEMES["cobalt_tech"]
        merged = asdict(ref)
        for k, v in data.items():
            if k in merged and v is not None:
                merged[k] = v
        return cls(**merged)


BUILTIN_THEMES: Dict[str, ThemePreset] = {
    # 1. Light Tech Blue Cap (default light executive technical style)
    "cobalt_tech": ThemePreset(
        name="cobalt_tech",
        label="科技蓝顶帽风（明亮商务/技术方案）",
        mode="light",
        canvas_bg="FFFFFF",
        font_cn="阿里巴巴普惠体 3.0 55 Regular",
        font_cn_bold="阿里巴巴普惠体 3.0 75 SemiBold",
        font_en="Arial",
        font_mono="Consolas",
        title_color="0A2472",
        top_bar_color="1543E0",
        top_bar_grad_end="0B2EB8",
        ribbon_bg="EBF3FF",
        ribbon_bg_end="DDEAFF",
        ribbon_border="C7DCFF",
        ribbon_text="0E2356",
        panel_bg="FFFFFF",
        panel_border="B8CCF5",
        panel_border_pt=1.0,
        header_bg="0D3BC7",
        header_bg_end="1B4FE0",
        header_text="FFFFFF",
        subcard_bg="F7FAFF",
        subcard_bg_end="EEF4FF",
        subcard_border="C6D8FA",
        subcard_title="0D276B",
        body_text="263248",
        muted_text="5A667E",
        divider_color="9EB9EE",
        accent_primary="1543E0",
        accent_secondary="3764D5",
        spotlight_bg="FFF2F1",
        spotlight_border="E03A32",
        spotlight_text="C8231C",
        kpi_bg="ECEBFB",
        kpi_value="E56600",
        success_bg="ECFDF5",
        success_border="10B981",
        success_text="047857",
        pill_blue_bg="E8F0FF",
        pill_blue_text="1340D6",
        pill_mint_bg="EAF8F6",
        pill_mint_text="0D7A6F",
        card_radius=0.055,
        header_style="cap_solid",
        show_ribbons=True,
    ),
    # 2. Airy Indigo-Violet Native Clean Style
    "indigo_clean": ThemePreset(
        name="indigo_clean",
        label="通透蓝紫原生风（高雅科研/深度方案）",
        mode="light",
        canvas_bg="FFFFFF",
        font_cn="阿里巴巴普惠体 3.0 55 Regular",
        font_cn_bold="阿里巴巴普惠体 3.0 75 SemiBold",
        font_en="Arial",
        font_mono="Consolas",
        title_color="10264F",
        top_bar_color="1F23CB",
        top_bar_grad_end="7146EC",
        ribbon_bg="F5F8FD",
        ribbon_bg_end="EEF3FF",
        ribbon_border="D6E2F5",
        ribbon_text="1D2129",
        panel_bg="F7F9FE",
        panel_border="D6E2F5",
        panel_border_pt=0.8,
        header_bg="1689EE",
        header_bg_end="7846EA",
        header_text="FFFFFF",
        subcard_bg="FFFFFF",
        subcard_bg_end="FFFFFF",
        subcard_border="D6E2F5",
        subcard_title="1F23CB",
        body_text="2E3138",
        muted_text="5A6072",
        divider_color="CAC9F5",
        accent_primary="3D45DD",
        accent_secondary="7146EC",
        spotlight_bg="FFF2F1",
        spotlight_border="D93025",
        spotlight_text="C00000",
        kpi_bg="ECEBFB",
        kpi_value="E56600",
        success_bg="EAF8F6",
        success_border="27A6A1",
        success_text="137A75",
        pill_blue_bg="EEF3FF",
        pill_blue_text="2F3EDB",
        pill_mint_bg="EAF8F6",
        pill_mint_text="1E8A85",
        card_radius=0.045,
        header_style="clean_tint",
        show_ribbons=True,
    ),
    # 3. Minimal Engineering / SaaS Slate Style
    "engineering_slate": ThemePreset(
        name="engineering_slate",
        label="极简工程 SaaS 灰蓝风（平台架构/系统演示）",
        mode="light",
        canvas_bg="FFFFFF",
        font_cn="阿里巴巴普惠体 3.0 55 Regular",
        font_cn_bold="阿里巴巴普惠体 3.0 75 SemiBold",
        font_en="Arial",
        font_mono="Consolas",
        title_color="090D16",
        top_bar_color="2563EB",
        top_bar_grad_end="1D4ED8",
        ribbon_bg="F8FAFC",
        ribbon_bg_end="F1F5F9",
        ribbon_border="CBD5E1",
        ribbon_text="1E293B",
        panel_bg="FFFFFF",
        panel_border="CBD5E1",
        panel_border_pt=1.0,
        header_bg="0F172A",
        header_bg_end="1E293B",
        header_text="FFFFFF",
        subcard_bg="F8FAFC",
        subcard_bg_end="F8FAFC",
        subcard_border="E2E8F0",
        subcard_title="0F172A",
        body_text="334155",
        muted_text="64748B",
        divider_color="CBD5E1",
        accent_primary="2563EB",
        accent_secondary="0284C7",
        spotlight_bg="FEF2F2",
        spotlight_border="DC2626",
        spotlight_text="B91C1C",
        kpi_bg="EFF6FF",
        kpi_value="EA580C",
        success_bg="ECFDF5",
        success_border="10B981",
        success_text="059669",
        pill_blue_bg="EFF6FF",
        pill_blue_text="1D4ED8",
        pill_mint_bg="ECFDF5",
        pill_mint_text="047857",
        card_radius=0.04,
        header_style="slate_stripe",
        show_ribbons=True,
    ),
    # 4. Dark Swiss Optical Obsidian Gold (Unified with Cinema Promo Studio!)
    "obsidian_gold": ThemePreset(
        name="obsidian_gold",
        label="曜石黑金光学风（暗黑 Keynote / 4K 发布会大片）",
        mode="dark",
        canvas_bg="07090D",
        font_cn="阿里巴巴普惠体 3.0 55 Regular",
        font_cn_bold="阿里巴巴普惠体 3.0 75 SemiBold",
        font_en="Arial",
        font_mono="JetBrains Mono",
        title_color="F3DFB4",
        top_bar_color="DEC086",
        top_bar_grad_end="9E7B42",
        ribbon_bg="111622",
        ribbon_bg_end="171D2C",
        ribbon_border="2A3347",
        ribbon_text="EEF2F7",
        panel_bg="0E121B",
        panel_border="252E42",
        panel_border_pt=1.0,
        header_bg="1D2434",
        header_bg_end="2B261C",
        header_text="F3DFB4",
        subcard_bg="131926",
        subcard_bg_end="101520",
        subcard_border="263147",
        subcard_title="F3DFB4",
        body_text="D2D8E2",
        muted_text="8A93A2",
        divider_color="384561",
        accent_primary="DEC086",
        accent_secondary="7BB4D4",
        spotlight_bg="24171A",
        spotlight_border="D19266",
        spotlight_text="F5C29B",
        kpi_bg="161C2B",
        kpi_value="F3DFB4",
        success_bg="112320",
        success_border="78B79E",
        success_text="97D4BC",
        pill_blue_bg="1A2438",
        pill_blue_text="9BC8E8",
        pill_mint_bg="132823",
        pill_mint_text="87C9B0",
        card_radius=0.05,
        header_style="dark_optical",
        show_ribbons=True,
    ),
    # 5. Dark Scientific Cobalt (Unified with Cinema Promo Studio ai4s-cobalt!)
    "ai4s_cobalt_dark": ThemePreset(
        name="ai4s_cobalt_dark",
        label="深海钴蓝科研风（暗黑 AI4S / 科学计算大片）",
        mode="dark",
        canvas_bg="070A10",
        font_cn="阿里巴巴普惠体 3.0 55 Regular",
        font_cn_bold="阿里巴巴普惠体 3.0 75 SemiBold",
        font_en="Arial",
        font_mono="JetBrains Mono",
        title_color="EEF2F7",
        top_bar_color="3B82F6",
        top_bar_grad_end="9B9EE8",
        ribbon_bg="0F1624",
        ribbon_bg_end="141E32",
        ribbon_border="253552",
        ribbon_text="E2EAF6",
        panel_bg="0D1320",
        panel_border="22324F",
        panel_border_pt=1.0,
        header_bg="132852",
        header_bg_end="1E3A73",
        header_text="EEF2F7",
        subcard_bg="121B2E",
        subcard_bg_end="0F1727",
        subcard_border="243659",
        subcard_title="72B0D9",
        body_text="D0D9E6",
        muted_text="8B97AA",
        divider_color="2E4570",
        accent_primary="72B0D9",
        accent_secondary="9B9EE8",
        spotlight_bg="241A1C",
        spotlight_border="CF936B",
        spotlight_text="F0B995",
        kpi_bg="141F36",
        kpi_value="DFC38C",
        success_bg="102422",
        success_border="74B8A0",
        success_text="95D6BF",
        pill_blue_bg="162645",
        pill_blue_text="93C5FD",
        pill_mint_bg="122926",
        pill_mint_text="86D4B8",
        card_radius=0.05,
        header_style="dark_optical",
        show_ribbons=True,
    ),
}

# Backwards-compatible aliases (no proprietary names required in primary API)
THEME_ALIASES: Dict[str, str] = {
    "obsidian-gold": "obsidian_gold",
    "ai4s-cobalt": "ai4s_cobalt_dark",
    "dp_weiqiao_tech": "cobalt_tech",
    "dp_rongbai_clean": "indigo_clean",
}


def hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
