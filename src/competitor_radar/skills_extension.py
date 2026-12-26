# SPDX-License-Identifier: MIT
"""Skills over MCP extension (`io.modelcontextprotocol/skills`, SEP-2640).

Advertises the extension through the MCP SDK's `Skills` provider, serving
`skills/list`, `skills/get`, `resources/directory/read`, and the
`skill://<skill-name>/SKILL.md` resources. Content comes from the same
GitHub-first skill loader the `skills_list` / `skill_read` tools serve, so
skills stay updatable without a release; those tools remain the fallback for
clients that do not implement the extension.

The assembled catalog is fetched concurrently and cached for a TTL so repeated
`skills/list` and `skills/get` calls do not hit GitHub.
"""

from __future__ import annotations

import asyncio
import json
import re
import threading
import time
from collections.abc import Callable, Mapping
from concurrent.futures import ThreadPoolExecutor

from mcp.extensions.skills.catalog import SkillCatalog
from mcp.extensions.skills.server import Skills

CATALOG_CACHE_TTL_SECONDS = 300.0
MAX_FETCH_WORKERS = 8

_FRONTMATTER_RE = re.compile(r"\A---\r?\n.*?\r?\n---[ \t]*(?:\r?\n|\Z)", re.DOTALL)


def _skill_body(raw: str) -> str:
    """The markdown body with any legacy frontmatter stripped and one trailing newline."""
    body = _FRONTMATTER_RE.sub("", raw, count=1).lstrip("\r\n").rstrip()
    return body + "\n"


def conformant_skill_md(name: str, description: str, raw: str) -> str:
    """A spec-conformant SKILL.md: required name/description frontmatter + the skill body.

    SEP-2640 requires the frontmatter name to match the last segment of the skill's
    URI path, so the extension normalizes legacy payloads instead of serving them
    verbatim.
    """
    return (
        "---\n"
        f"name: {name}\n"
        f"description: {json.dumps(description, ensure_ascii=False)}\n"
        "---\n\n"
        f"{_skill_body(raw)}"
    )


def build_catalog(
    registry: Mapping[str, str],
    loader: Callable[[str], tuple[str | None, bool]],
) -> SkillCatalog:
    """One skill per registry entry whose content is currently available.

    Skills are fetched concurrently (at most MAX_FETCH_WORKERS at a time),
    keeping one slow GitHub response from serializing the whole catalog.
    """
    names = list(registry)
    if not names:
        return SkillCatalog({})
    workers = min(MAX_FETCH_WORKERS, len(names))
    with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="skill-fetch") as pool:
        loaded = list(pool.map(loader, names))
    files: dict[str, str] = {}
    for name, (raw, _fetch_ok) in zip(names, loaded):
        if raw is not None:
            files[f"{name}/SKILL.md"] = conformant_skill_md(name, registry[name], raw)
    return SkillCatalog(files)


def build_skills_extension(
    registry: Mapping[str, str],
    loader: Callable[[str], tuple[str | None, bool]],
    *,
    cache_ttl: float = CATALOG_CACHE_TTL_SECONDS,
) -> Skills:
    """The Skills extension provider with a TTL-cached catalog."""
    lock = threading.Lock()
    cached: dict[str, object] = {"catalog": None, "built_at": 0.0, "registry": None}

    def _cached_catalog() -> SkillCatalog:
        registry_key = tuple(registry.items())
        now = time.monotonic()
        with lock:
            fresh = (
                cached["catalog"] is not None
                and cached["registry"] == registry_key
                and (now - cached["built_at"]) < cache_ttl
            )
            if fresh:
                return cached["catalog"]  # type: ignore[return-value]
        catalog = build_catalog(registry, loader)
        with lock:
            cached["catalog"] = catalog
            cached["built_at"] = time.monotonic()
            cached["registry"] = registry_key
        return catalog

    async def _get_catalog(_ctx) -> SkillCatalog:
        return await asyncio.to_thread(_cached_catalog)

    return Skills(get_catalog=_get_catalog)
