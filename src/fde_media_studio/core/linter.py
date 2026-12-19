"""Schema, text overflow, icon, and brand-pack terminology linter."""

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import jsonschema

from fde_media_studio.core.compose import validate_compose_tree
from fde_media_studio.core.icons import ICON_SPECS


@dataclass
class LintIssue:
    level: str
    slide_id: str
    path: str
    message: str


@dataclass
class LintReport:
    ok: bool
    issues: List[LintIssue] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ok": self.ok,
            "error_count": sum(1 for i in self.issues if i.level == "error"),
            "warning_count": sum(1 for i in self.issues if i.level == "warning"),
            "issues": [
                {"level": i.level, "slide_id": i.slide_id, "path": i.path, "message": i.message}
                for i in self.issues
            ],
        }


def cjk_len(text: str) -> float:
    total = 0.0
    for ch in text:
        total += 1.0 if ord(ch) > 127 else 0.55
    return total


_PRESENTER_META_PATTERNS = [
    (re.compile(r"(全程\s*\d+\s*分钟|课程时间安排|时段\s*[（(]?\s*分\s*[）)]?|[（(]\s*\d+\s*分钟\s*[）)]|^\s*\d{2}\s*[–—-]\s*\d{2}\s*$|\b\d+\s*min\b|约\s*\d+\s*[s秒])", re.IGNORECASE),
     "speaker duration / time-allocation note"),
    (re.compile(r"(共\s*\d+\s*页|\bP\d{2}\s*[–—-]\s*P\d{2}\b|^\s*P\d{2}\s*$|第\s*\d+\s*[–—-]\s*\d+\s*页)"),
     "internal slide count / outline page range"),
    (re.compile(r"(教学重点|讲授重点|本页讲|讲师备注|演练时长|控时要求)"),
     "presenter/author outline instruction"),
]


def _check_presenter_meta(text: str, slide_id: str, path: str, issues: List[LintIssue]) -> None:
    for pat, label in _PRESENTER_META_PATTERNS:
        m = pat.search(text)
        if m:
            issues.append(LintIssue(
                "warning", slide_id, path,
                f"Presenter/outline meta leaked into audience-facing slide ({label}: '{m.group(0)}'); strip speaker timing, page ranges, or outline notes.",
            ))


def _walk(obj: Any, slide_id: str, path: str, issues: List[LintIssue], audience: str, forbidden: List[str]) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            sub = f"{path}.{k}" if path else k
            if k == "icon" and isinstance(v, str) and v and v not in ICON_SPECS:
                issues.append(LintIssue("warning", slide_id, sub, f"Unknown icon '{v}', will fallback to 'info'."))
            elif k in ("desc", "body", "subtitle") and isinstance(v, str) and cjk_len(v) > 64:
                issues.append(LintIssue("warning", slide_id, sub, f"Card body dense ({cjk_len(v):.0f} CJK eq > 64)."))
            _walk(v, slide_id, sub, issues, audience, forbidden)
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _walk(item, slide_id, f"{path}[{idx}]", issues, audience, forbidden)
    elif isinstance(obj, str):
        if audience == "national_lab_academic":
            for bad in ("降本", "产线", "工厂", "企业客户"):
                if bad in obj:
                    issues.append(LintIssue("warning", slide_id, path, f"Academic mode flagged commercial wording '{bad}'."))
        for term in forbidden:
            if term and term in obj:
                issues.append(LintIssue("error", slide_id, path, f"Forbidden term '{term}' detected by Brand Pack redline."))
        if re.search(r"R[²2]\s*[=>≈]\s*0\.\d+", obj):
            issues.append(LintIssue("warning", slide_id, path, "Contains precision metric (R²); ensure it is verified."))
        _check_presenter_meta(obj, slide_id, path, issues)


def lint_deck(spec: Dict[str, Any], forbidden_terms: Optional[List[str]] = None) -> LintReport:
    schema_file = Path(__file__).resolve().parent / "deck_spec.schema.json"
    schema = json.loads(schema_file.read_text(encoding="utf-8"))
    issues: List[LintIssue] = []

    validator = jsonschema.Draft202012Validator(schema)
    for err in sorted(validator.iter_errors(spec), key=lambda e: list(e.path)):
        p = ".".join(str(x) for x in err.path) or "root"
        issues.append(LintIssue("error", "deck", p, err.message))
    if any(i.level == "error" for i in issues):
        return LintReport(ok=False, issues=issues)

    meta = spec.get("meta", {})
    audience = meta.get("audience", "enterprise_industrial")
    forb = list(forbidden_terms or [])
    seen = set()
    for slide in spec.get("slides", []):
        sid = slide.get("id", "unknown")
        if sid in seen:
            issues.append(LintIssue("error", sid, "id", f"Duplicate slide id '{sid}'."))
        seen.add(sid)
        title_txt = slide.get("title", "")
        lead_txt = slide.get("lead", "")
        if cjk_len(title_txt) > 38:
            issues.append(LintIssue("warning", sid, "title", "Title may wrap past 1 line."))
        if re.match(r"^\s*【[^】]+】", title_txt):
            issues.append(LintIssue("warning", sid, "title", "Avoid bracketed prefix '【...】' in slide title; prefer clean '模块名：核心价值' or direct headline."))
        if re.search(r"[（(]\s*(总领|后附|见下页|详见后页|详见下页)[^）)]*[）)]", title_txt):
            issues.append(LintIssue("warning", sid, "title", "Avoid meta-commentary parentheticals like '（总领）' or '（后附...）' in slide title."))
        if lead_txt and cjk_len(lead_txt) > 72:
            issues.append(LintIssue("warning", sid, "lead", "Lead ribbon may wrap to 2 lines."))
        if lead_txt and re.search(r"[（(]\s*(总领|后附|见下页|详见后页|详见下页)[^）)]*[）)]", lead_txt):
            issues.append(LintIssue("warning", sid, "lead", "Avoid meta-commentary parentheticals like '（后附...）' in lead ribbon."))
        _check_presenter_meta(title_txt, sid, "title", issues)
        if lead_txt:
            _check_presenter_meta(lead_txt, sid, "lead", issues)
        if slide.get("takeaway"):
            _check_presenter_meta(slide["takeaway"], sid, "takeaway", issues)
        if slide.get("takeaway") and cjk_len(slide["takeaway"]) > 64:
            issues.append(LintIssue("warning", sid, "takeaway", "Takeaway ribbon may wrap."))
        if slide.get("layout") == "L00_COMPOSE":
            for lvl, pth, msg in validate_compose_tree(slide.get("data", {}), sid):
                issues.append(LintIssue(lvl, sid, pth, msg))
        _walk(slide.get("data", {}), sid, "data", issues, audience, forb)

    return LintReport(ok=not any(i.level == "error" for i in issues), issues=issues)
