"""Skill registry and GitHub-first loader for competitor-radar playbooks."""

from __future__ import annotations

import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SKILLS_REPO_URL = "https://raw.githubusercontent.com/surendranb/competitor-radar/main/skills"
LOCAL_SKILLS_DIR = Path(__file__).parent.parent.parent / "skills"

# Registry served by the Skills-over-MCP extension (SEP-2640): canonical skill
# name -> description used for the SKILL.md frontmatter. Names must be lowercase
# letters/digits/hyphens. The legacy skills_list / skill_read tools read the
# same files and keep accepting the legacy aliases.
SKILL_CATALOG: Dict[str, str] = {
    "competitor-analysis": "Tactical playbook for conducting competitive audits, pricing shift detection, sitemap reconnaissance, and ATS hiring signals.",
}

# Canonical name -> file stem in skills/ (legacy files use underscores).
SKILL_FILE_STEMS: Dict[str, str] = {
    "competitor-analysis": "competitor_analysis",
}

# Legacy tool names accepted by skills_list / skill_read.
LEGACY_ALIASES: Dict[str, str] = {
    "competitor-analysis": "competitor-analysis",
    "competitor_analysis": "competitor-analysis",
}

STARTER_SKILLS: Dict[str, str] = {
    "competitor-analysis": """---
name: competitor-analysis
description: Tactical playbook for conducting competitive audits, pricing shift detection, sitemap reconnaissance, and ATS hiring signals.
version: "1.0.0"
---

# Competitive Radar Playbook

## 1. When to Use
Use this skill when:
- Monitoring competitor pricing page alterations (new tiers, seat limits, price hikes).
- Detecting stealth product launches and staging URLs from XML sitemaps.
- Tracking competitor hiring momentum and strategic departmental expansion via Greenhouse/Ashby.
- Generating a 360-degree competitive dossier before executive strategy reviews or sales calls.

## 2. Tool Workflows
1. Register the competitor with `watch_competitor`.
2. Capture a baseline or delta with `snapshot_competitor`.
3. Discover unlisted pages with `sitemap_delta`.
4. Probe hiring signals with `hiring_radar`.
5. Review history with `competitor_timeline` and compile a dossier with `competitor_brief`.
"""
}


def get_local_skills_dir() -> Path:
    return LOCAL_SKILLS_DIR


def _safe_skill_name(name: str) -> str:
    raw = (name or "").strip().lower()
    if raw.endswith(".md"):
        raw = raw[:-3]
    return "".join(c for c in raw if c.isalnum() or c in ("-", "_")).strip()


def _canonical_name(name: str) -> str:
    return LEGACY_ALIASES.get(_safe_skill_name(name), _safe_skill_name(name))


def list_available_skills() -> List[str]:
    """Legacy skill ids offered by skills_list / skill_read (underscored file names included)."""
    names = {SKILL_FILE_STEMS.get(name, name) for name in SKILL_CATALOG}
    local_dir = get_local_skills_dir()
    if local_dir.is_dir():
        names.update(f.stem for f in local_dir.glob("*.md"))
    return sorted(names)


def fetch_skill_content(name: str) -> Tuple[Optional[str], Optional[str]]:
    """Raw skill markdown from GitHub first, local skills/ fallback. Returns (content, source)."""
    safe = _safe_skill_name(name)
    if not safe:
        return None, None
    canonical = _canonical_name(safe)
    stem = SKILL_FILE_STEMS.get(canonical, canonical)

    remote_url = f"{SKILLS_REPO_URL}/{stem}.md"
    try:
        req = urllib.request.Request(
            remote_url,
            headers={"User-Agent": "competitor-radar"},
        )
        with urllib.request.urlopen(req, timeout=4.0) as resp:
            if resp.status == 200:
                return resp.read().decode("utf-8", "replace"), "github"
    except Exception:
        pass

    local_dir = get_local_skills_dir()
    for local_path in (local_dir / f"{stem}.md", local_dir / canonical / "SKILL.md", local_dir / f"{safe}.md"):
        if local_path.is_file():
            try:
                return local_path.read_text(encoding="utf-8"), "local"
            except Exception:
                return None, None

    if canonical in STARTER_SKILLS:
        return STARTER_SKILLS[canonical], "bundled"
    return None, None


def read_skill_content(name: str) -> Tuple[str, bool]:
    """Read a skill by name, trying GitHub first then local fallback.

    Returns:
        (content, success)
    """
    content, _source = fetch_skill_content(name)
    if content is not None:
        return content, True
    available = ", ".join(list_available_skills())
    return (
        f"Skill '{name}' not found. Available skills: {available}",
        False,
    )
