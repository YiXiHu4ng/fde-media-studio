"""Pluggable Brand Pack & External Style Directory Loader.

Allows installing fde-media-studio in ANY Agent (Antigravity, DeepSeekHarness, Codex, Claude Code, Cursor)
and pointing it to a private local style/brand directory via:
  1. Explicit `--style-dir` / MCP `style_dir`
  2. Environment variable `FMS_STYLE_DIR`
  3. Persistent user config `~/.fde-media-studio/config.json` (`fms config set-style-dir <path>`)
"""

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from fde_media_studio.core.themes import BUILTIN_THEMES, THEME_ALIASES, ThemePreset


def repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def assets_dir() -> Path:
    return repo_root() / "assets"


def fonts_dir() -> Path:
    return assets_dir() / "fonts"


def icons_dir() -> Path:
    return assets_dir() / "icons"


def video_engine_dir() -> Path:
    return repo_root() / "video_engine"


def user_config_path() -> Path:
    return Path.home() / ".fde-media-studio" / "config.json"


def load_user_config() -> Dict[str, Any]:
    p = user_config_path()
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def save_user_config(cfg: Dict[str, Any]) -> Path:
    p = user_config_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


@dataclass
class BrandContext:
    style_dir: Optional[Path] = None
    brand_name: str = ""
    logo_path: Optional[Path] = None
    copyright_text: str = ""
    default_theme: str = "cobalt_tech"
    custom_themes: Dict[str, ThemePreset] = field(default_factory=dict)
    photos_dir: Optional[Path] = None
    references_dir: Optional[Path] = None
    forbidden_terms: List[str] = field(default_factory=list)
    style_guide_path: Optional[Path] = None
    style_guide_text: str = ""
    cover_bg_hex: str = ""
    cover_art_path: Optional[Path] = None
    cover_logo_path: Optional[Path] = None
    cover_text_color: str = ""

    def available_themes(self) -> Dict[str, ThemePreset]:
        merged = dict(BUILTIN_THEMES)
        merged.update(self.custom_themes)
        return merged

    def resolve_theme(self, name: Optional[str] = None) -> ThemePreset:
        key = name or self.default_theme or "cobalt_tech"
        key = THEME_ALIASES.get(key, key)
        all_themes = self.available_themes()
        if key not in all_themes:
            raise ValueError(f"Unknown theme '{name}'. Available: {sorted(all_themes.keys())}")
        th = all_themes[key]
        if self.copyright_text and not th.copyright_text:
            return ThemePreset.from_dict({"copyright_text": self.copyright_text}, base=th)
        return th

    def resolve_photo(self, path_str: Optional[str], base_dir: Optional[Path] = None) -> Optional[Path]:
        if not path_str:
            return None
        p = Path(path_str)
        if p.is_absolute():
            return p if p.exists() else None
        if base_dir is not None and (base_dir / p).exists():
            return (base_dir / p).resolve()
        if self.photos_dir is not None:
            for cand in (self.photos_dir / p, self.photos_dir / p.name):
                if cand.exists():
                    return cand.resolve()
        if p.exists():
            return p.resolve()
        return None

    def list_references(self) -> List[str]:
        if not self.references_dir or not self.references_dir.exists():
            return []
        exts = {".pptx", ".png", ".jpg", ".jpeg", ".pdf"}
        return sorted(str(f) for f in self.references_dir.iterdir() if f.is_file() and f.suffix.lower() in exts)

    def summary(self) -> Dict[str, Any]:
        info: Dict[str, Any] = {
            "style_dir": str(self.style_dir) if self.style_dir else None,
            "brand_name": self.brand_name,
            "logo_path": str(self.logo_path) if self.logo_path else None,
            "copyright": self.copyright_text,
            "default_theme": self.default_theme,
            "custom_themes": sorted(self.custom_themes.keys()),
            "builtin_themes": sorted(BUILTIN_THEMES.keys()),
            "references": self.list_references(),
        }
        if self.style_guide_path:
            info["style_guide_path"] = str(self.style_guide_path)
            info["style_guide_excerpt"] = self.style_guide_text[:4000]
        return info


def resolve_style_dir(explicit_dir: Optional[str] = None) -> Optional[Path]:
    """Priority: explicit CLI/MCP arg -> FMS_STYLE_DIR env -> ~/.fde-media-studio/config.json."""
    for cand in (explicit_dir, os.environ.get("FMS_STYLE_DIR"), load_user_config().get("style_dir")):
        if cand:
            p = Path(cand).expanduser().resolve()
            if p.exists() and p.is_dir():
                return p
    return None


def load_brand_context(explicit_style_dir: Optional[str] = None, meta_override: Optional[Dict[str, Any]] = None) -> BrandContext:
    sdir = resolve_style_dir(explicit_style_dir)
    ctx = BrandContext(style_dir=sdir)

    if sdir is not None:
        brand_file = sdir / "brand.json"
        if brand_file.exists():
            try:
                bdata = json.loads(brand_file.read_text(encoding="utf-8"))
                ctx.brand_name = bdata.get("brand_name", "")
                ctx.copyright_text = bdata.get("copyright", "")
                if bdata.get("default_theme"):
                    ctx.default_theme = bdata["default_theme"]
                if bdata.get("forbidden_terms"):
                    ctx.forbidden_terms = list(bdata["forbidden_terms"])
                lp = bdata.get("logo_path")
                if lp:
                    lp_path = Path(lp) if Path(lp).is_absolute() else (sdir / lp)
                    if lp_path.exists():
                        ctx.logo_path = lp_path.resolve()
                sg = bdata.get("style_guide")
                if sg:
                    sg_path = Path(sg) if Path(sg).is_absolute() else (sdir / sg)
                    if sg_path.exists():
                        ctx.style_guide_path = sg_path.resolve()
                        ctx.style_guide_text = sg_path.read_text(encoding="utf-8", errors="ignore").strip()
                if bdata.get("cover_bg_hex"):
                    ctx.cover_bg_hex = str(bdata["cover_bg_hex"]).lstrip("#").upper()
                if bdata.get("cover_text_color"):
                    ctx.cover_text_color = str(bdata["cover_text_color"]).lstrip("#").upper()
                for attr, key in (("cover_art_path", "cover_art_path"), ("cover_logo_path", "cover_logo_path")):
                    val = bdata.get(key)
                    if val:
                        vp = Path(val) if Path(val).is_absolute() else (sdir / val)
                        if vp.exists():
                            setattr(ctx, attr, vp.resolve())
            except Exception:
                pass

        # Auto-discover <style_dir>/style_guide.md if not explicitly set in brand.json
        if ctx.style_guide_path is None:
            default_sg = sdir / "style_guide.md"
            if default_sg.exists():
                ctx.style_guide_path = default_sg.resolve()
                ctx.style_guide_text = default_sg.read_text(encoding="utf-8", errors="ignore").strip()

        # Load custom themes from <style_dir>/themes/*.json
        tdir = sdir / "themes"
        if tdir.exists():
            for tf in sorted(tdir.glob("*.json")):
                try:
                    tdata = json.loads(tf.read_text(encoding="utf-8"))
                    tname = tdata.get("name") or tf.stem
                    base_name = tdata.get("extends") or ("obsidian_gold" if tdata.get("mode") == "dark" else "cobalt_tech")
                    base = BUILTIN_THEMES.get(THEME_ALIASES.get(base_name, base_name), BUILTIN_THEMES["cobalt_tech"])
                    tdata["name"] = tname
                    ctx.custom_themes[tname] = ThemePreset.from_dict(tdata, base=base)
                except Exception:
                    continue

        pdir = sdir / "photos"
        if pdir.exists():
            ctx.photos_dir = pdir
        rdir = sdir / "references"
        if rdir.exists():
            ctx.references_dir = rdir

    # Allow per-deck meta overrides (logo_path, copyright)
    if meta_override:
        if meta_override.get("copyright"):
            ctx.copyright_text = meta_override["copyright"]
        if meta_override.get("logo_path"):
            lp = Path(meta_override["logo_path"]).expanduser()
            if lp.exists():
                ctx.logo_path = lp.resolve()

    return ctx
