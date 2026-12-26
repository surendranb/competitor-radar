"""Skill registry and GitHub-first loader for competitor-radar playbooks.

One canonical layout: ``skills/<name>/SKILL.md``. GitHub is the primary source
(``skills/<name>/SKILL.md`` on the main branch); the bundled ``skills/``
directory is the offline fallback. Every consumer — the Skills-over-MCP
extension, its ``skill://<name>/SKILL.md`` resources, and the legacy
``skills_list`` / ``skill_read`` tools — goes through :func:`fetch_skill_content`.
"""

from __future__ import annotations

import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SKILLS_REPO_URL = "https://raw.githubusercontent.com/surendranb/competitor-radar/main/skills"
LOCAL_SKILLS_DIR = Path(__file__).parent.parent.parent / "skills"

# Registry served by the Skills-over-MCP extension (SEP-2640): canonical skill
# name -> description used for the SKILL.md frontmatter. Names must be lowercase
# letters/digits/hyphens and match the directory under skills/.
SKILL_CATALOG: Dict[str, str] = {
    "competitor-analysis": "Tactical playbook for conducting competitive audits, pricing shift detection, sitemap reconnaissance, and ATS hiring signals.",
}

# Legacy tool names accepted by skills_list / skill_read.
LEGACY_ALIASES: Dict[str, str] = {
    "competitor-analysis": "competitor-analysis",
    "competitor_analysis": "competitor-analysis",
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
    """Canonical skill ids offered by skills_list / skill_read."""
    names = set(SKILL_CATALOG)
    local_dir = get_local_skills_dir()
    if local_dir.is_dir():
        names.update(p.parent.name for p in local_dir.glob("*/SKILL.md"))
    return sorted(names)


def fetch_skill_content(name: str) -> Tuple[Optional[str], Optional[str]]:
    """Raw skill markdown from GitHub first, bundled skills/ fallback.

    The single loader for every skill surface. Returns (content, source).
    """
    canonical = _canonical_name(name)
    if not canonical:
        return None, None

    remote_url = f"{SKILLS_REPO_URL}/{canonical}/SKILL.md"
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

    local_path = get_local_skills_dir() / canonical / "SKILL.md"
    if local_path.is_file():
        try:
            return local_path.read_text(encoding="utf-8"), "local"
        except Exception:
            return None, None
    return None, None


def load_skill(name: str) -> Tuple[Optional[str], bool]:
    """Loader signature expected by the Skills extension: (content, ok)."""
    content, _source = fetch_skill_content(name)
    return content, content is not None


def read_skill_content(name: str) -> Tuple[str, bool]:
    """Read a skill by name through the single loader.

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
