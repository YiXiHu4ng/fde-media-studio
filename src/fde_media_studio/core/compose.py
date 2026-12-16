"""Shared Bento Grid geometry solver, node normalizer, and theme token resolver for L00_COMPOSE.

Eliminates monolithic full-slide template enumeration by allowing arbitrary nested
`row` / `col` Bento trees populated with 10 composable atomic blocks that compile
identically to BOTH native editable PPTX and 4K Studio HTML/CSS.
"""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from fde_media_studio.core.themes import ThemePreset

CONTAINER_TYPES = {"row", "col"}
WIDGET_TYPES = {
    "card",
    "card_list",
    "kpi_strip",
    "flow_steps",
    "table",
    "chart",
    "layers",
    "image_slot",
    "callout",
    "diagram",
    "svg_diagram",
}
ALL_NODE_TYPES = CONTAINER_TYPES | WIDGET_TYPES


@dataclass
class ResolvedLeaf:
    path: str
    node: Dict[str, Any]
    box: Tuple[float, float, float, float]  # (x, y, w, h) in inches


def normalize_compose_root(data: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize flexible LLM compose specs into a canonical root node."""
    if not isinstance(data, dict):
        return {"type": "col", "children": []}
    if isinstance(data.get("root"), dict):
        root = dict(data["root"])
        if "gap" not in root and "gap" in data:
            root["gap"] = data["gap"]
        return root
    if data.get("type") in ALL_NODE_TYPES:
        return dict(data)
    if isinstance(data.get("rows"), list):
        return {"type": "col", "gap": data.get("gap", 0.16), "children": data["rows"]}
    if isinstance(data.get("cols"), list):
        return {"type": "row", "gap": data.get("gap", 0.18), "children": data["cols"]}
    if isinstance(data.get("children"), list):
        direction = data.get("direction", "row")
        return {"type": "col" if direction == "col" else "row", "gap": data.get("gap", 0.18), "children": data["children"]}
    return {"type": "col", "children": []}


def solve_bento_tree(
    node: Dict[str, Any],
    box: Tuple[float, float, float, float],
    default_gap: float = 0.16,
    path: str = "r",
) -> List[ResolvedLeaf]:
    """Recursively compute exact non-overlapping (x, y, w, h) boxes for all leaf widgets."""
    x, y, w, h = box
    ntype = str(node.get("type", "card"))

    if ntype in CONTAINER_TYPES:
        children = [c for c in (node.get("children") or []) if isinstance(c, dict)]
        if not children:
            return []
        gap = float(node.get("gap", default_gap))
        gap = max(0.04, min(0.45, gap))
        weights = [max(0.1, float(c.get("weight", 1.0))) for c in children]
        total_w = sum(weights)

        leaves: List[ResolvedLeaf] = []
        if ntype == "row":
            usable_w = max(0.2, w - gap * (len(children) - 1))
            cx = x
            for idx, (child, wt) in enumerate(zip(children, weights)):
                cw = usable_w * (wt / total_w)
                leaves.extend(solve_bento_tree(child, (cx, y, cw, h), default_gap=default_gap, path=f"{path}_{idx}"))
                cx += cw + gap
        else:
            usable_h = max(0.2, h - gap * (len(children) - 1))
            cy = y
            for idx, (child, wt) in enumerate(zip(children, weights)):
                ch = usable_h * (wt / total_w)
                leaves.extend(solve_bento_tree(child, (x, cy, w, ch), default_gap=default_gap, path=f"{path}_{idx}"))
                cy += ch + gap
        return leaves

    return [ResolvedLeaf(path=path, node=node, box=(x, y, w, h))]


def resolve_tone_colors(tone: Optional[str], theme: ThemePreset) -> Dict[str, str]:
    """Map semantic tone names to theme-aware hex colors (without '#')."""
    t = (tone or "primary").lower()
    if t in ("warm", "amber", "orange"):
        return {
            "accent": theme.kpi_value,
            "bg": theme.kpi_bg,
            "border": theme.kpi_value,
            "pill_bg": theme.kpi_bg,
            "pill_text": theme.kpi_value,
        }
    if t in ("success", "mint", "green", "emerald"):
        return {
            "accent": theme.success_text,
            "bg": theme.success_bg,
            "border": theme.success_border,
            "pill_bg": theme.pill_mint_bg,
            "pill_text": theme.pill_mint_text,
        }
    if t in ("danger", "red", "alert", "pain"):
        return {
            "accent": theme.spotlight_border,
            "bg": theme.spotlight_bg,
            "border": theme.spotlight_border,
            "pill_bg": theme.spotlight_bg,
            "pill_text": theme.spotlight_text,
        }
    if t in ("secondary", "slate", "neutral"):
        return {
            "accent": theme.accent_secondary,
            "bg": theme.subcard_bg,
            "border": theme.subcard_border,
            "pill_bg": theme.pill_blue_bg,
            "pill_text": theme.pill_blue_text,
        }
    return {
        "accent": theme.accent_primary,
        "bg": theme.panel_bg,
        "border": theme.panel_border,
        "pill_bg": theme.pill_blue_bg,
        "pill_text": theme.pill_blue_text,
    }


def resolve_svg_tokens(svg_markup: str, theme: ThemePreset) -> str:
    """Substitute {{token}} placeholders inside custom AI-authored SVG markup with theme hex colors."""
    tokens = {
        "{{primary}}": f"#{theme.accent_primary}",
        "{{secondary}}": f"#{theme.accent_secondary}",
        "{{title}}": f"#{theme.title_color}",
        "{{body}}": f"#{theme.body_text}",
        "{{muted}}": f"#{theme.muted_text}",
        "{{canvas_bg}}": f"#{theme.canvas_bg}",
        "{{panel_bg}}": f"#{theme.panel_bg}",
        "{{subcard_bg}}": f"#{theme.subcard_bg}",
        "{{border}}": f"#{theme.panel_border}",
        "{{warm}}": f"#{theme.kpi_value}",
        "{{success}}": f"#{theme.success_text}",
        "{{danger}}": f"#{theme.spotlight_border}",
        "{{header_bg}}": f"#{theme.header_bg}",
        "{{header_text}}": f"#{theme.header_text}",
    }
    out = str(svg_markup or "")
    for k, v in tokens.items():
        out = out.replace(k, v)
    return out


def validate_compose_tree(data: Dict[str, Any], slide_id: str) -> List[Tuple[str, str, str]]:
    """Return list of (level, path, message) issues for an L00_COMPOSE slide."""
    issues: List[Tuple[str, str, str]] = []
    root = normalize_compose_root(data)

    def _visit(node: Dict[str, Any], path: str, depth: int) -> int:
        if depth > 5:
            issues.append(("warning", path, "Bento nesting depth > 5 may produce tiny cells; keep <= 4."))
        ntype = node.get("type")
        if ntype not in ALL_NODE_TYPES:
            issues.append(("error", path, f"Unknown L00_COMPOSE node type '{ntype}'. Allowed: {sorted(ALL_NODE_TYPES)}"))
            return 0
        if ntype in CONTAINER_TYPES:
            children = node.get("children") or []
            if not isinstance(children, list) or not children:
                issues.append(("error", path, f"Container '{ntype}' must have a non-empty 'children' list."))
                return 0
            if len(children) > 6:
                issues.append(("warning", path, f"Container '{ntype}' has {len(children)} children; > 5 may crowd the slide."))
            count = 0
            for i, ch in enumerate(children):
                if not isinstance(ch, dict):
                    issues.append(("error", f"{path}.children[{i}]", "Child node must be an object."))
                    continue
                wt = ch.get("weight", 1)
                if not isinstance(wt, (int, float)) or wt <= 0:
                    issues.append(("error", f"{path}.children[{i}].weight", "Weight must be a positive number."))
                count += _visit(ch, f"{path}.children[{i}]", depth + 1)
            return count
        return 1

    leaf_count = _visit(root, "data.root", 0)
    if leaf_count == 0:
        issues.append(("error", "data", "L00_COMPOSE slide has 0 leaf widgets."))
    elif leaf_count > 10:
        issues.append(("warning", "data", f"L00_COMPOSE slide has {leaf_count} leaf widgets; <= 8 recommended for clarity."))
    return issues
