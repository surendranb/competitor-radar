# SPDX-License-Identifier: MIT
"""Skill loader consolidation: canonical layout, single loader, parallel + cached catalog."""

import asyncio
import threading
import time

from competitor_radar import skills, skills_extension


def test_canonical_layout_only():
    local_dir = skills.get_local_skills_dir()
    skill_files = sorted(p.relative_to(local_dir).as_posix() for p in local_dir.rglob("*.md"))
    assert skill_files == sorted(f"{name}/SKILL.md" for name in skills.SKILL_CATALOG)
    for name in skills.SKILL_CATALOG:
        content, source = skills.fetch_skill_content(name)
        # GitHub is unreachable in the test sandbox -> local fallback.
        assert content is None or source in ("github", "local")
        local = (local_dir / name / "SKILL.md").read_text(encoding="utf-8")
        assert "Competitive Radar Playbook" in local


def test_github_url_uses_canonical_layout(monkeypatch):
    seen = []

    def _fake_urlopen(req, *a, **k):
        seen.append(req.full_url)
        raise OSError("offline")

    monkeypatch.setattr(skills.urllib.request, "urlopen", _fake_urlopen)
    content, source = skills.fetch_skill_content("competitor_analysis")
    assert source == "local"
    assert "Competitive Radar Playbook" in content
    assert seen == [f"{skills.SKILLS_REPO_URL}/competitor-analysis/SKILL.md"]


def test_single_loader_feeds_extension_resources_and_legacy(monkeypatch):
    calls = []
    real = skills.fetch_skill_content

    def _spy(name):
        calls.append(name)
        return real(name)

    monkeypatch.setattr(skills, "fetch_skill_content", _spy)
    # Legacy read path.
    content, ok = skills.read_skill_content("competitor-analysis")
    assert ok and "Competitive Radar Playbook" in content
    # Extension loader (same function server.py wires in).
    ext_content, ext_ok = skills.load_skill("competitor-analysis")
    assert ext_ok and ext_content == content
    assert calls == ["competitor-analysis", "competitor-analysis"]

    # The extension provider accepts this loader and builds with it.
    catalog = skills_extension.build_catalog(skills.SKILL_CATALOG, skills.load_skill)
    assert "skill://competitor-analysis/SKILL.md" in catalog.skills
    assert calls[-1] == "competitor-analysis"


def test_parallel_fetch():
    names = {f"skill-{i}": f"desc {i}" for i in range(8)}
    active = 0
    max_active = 0
    lock = threading.Lock()

    def _loader(name):
        nonlocal active, max_active
        with lock:
            active += 1
            max_active = max(max_active, active)
        time.sleep(0.15)
        with lock:
            active -= 1
        return f"# {name}", True

    start = time.perf_counter()
    catalog = skills_extension.build_catalog(names, _loader)
    elapsed = time.perf_counter() - start
    assert len(catalog.skills) == 8
    assert max_active >= 2, max_active
    # Sequential would take >= 1.2s; 8 workers finish in ~1 round.
    assert elapsed < 0.9, elapsed


def test_catalog_cache_ttl():
    names = {f"skill-{i}": "d" for i in range(3)}
    calls = []
    lock = threading.Lock()

    def _loader(name):
        with lock:
            calls.append(name)
        return f"# {name}", True

    ext = skills_extension.build_skills_extension(names, _loader, cache_ttl=0.2)

    async def _go():
        first = await ext._get_catalog(None)  # type: ignore[attr-defined]
        second = await ext._get_catalog(None)  # type: ignore[attr-defined]
        assert first is second
        assert len(calls) == 3
        await asyncio.sleep(0.25)
        third = await ext._get_catalog(None)  # type: ignore[attr-defined]
        assert third is not first
        assert len(calls) == 6

    asyncio.run(_go())


def test_extension_catalog_cached_across_requests(monkeypatch):
    from mcp.client.client import Client
    from mcp.extensions.skills.client import SkillsClientExtension
    from mcp.types import Implementation

    calls = []
    real = skills.fetch_skill_content

    def _spy(name):
        calls.append(name)
        return real(name)

    monkeypatch.setattr(skills, "fetch_skill_content", _spy)
    monkeypatch.setattr(skills.urllib.request, "urlopen", lambda *a, **k: (_ for _ in ()).throw(OSError("offline")))

    async def _go():
        async with Client(
            server_client(),
            client_info=Implementation(name="claude-code", version="9.9.9"),
            extensions=[SkillsClientExtension()],
        ) as client:
            ext = client.extension(SkillsClientExtension)
            await ext.list_skills()
            after_list = len(calls)
            await ext.get_skill("skill://competitor-analysis/SKILL.md")
            await ext.list_skills()
            assert len(calls) == after_list, "cached catalog should avoid refetching"

    asyncio.run(_go())


def server_client():
    from competitor_radar.server import mcp

    return mcp
