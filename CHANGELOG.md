# Changelog

All notable changes to `competitor-radar` are documented in this file.

## [0.2.3] — 2027-01-02

### Fixed — hiring department classifier

- **HR matched as a word**: `classify_canonical_department` matched the substring `hr`, so "Chrysler" (and any title carrying those two letters) landed in Operations & G&A. The HR check now uses `\bhr\b`; every other keyword rule is unchanged. Contributor: Ahmed H (thejobsapi) in #2.
- **Regression test**: `tests/test_ats.py::test_hr_must_be_a_word_in_department_or_title` covers "Parts Associate at Chrysler" → General & Other, "HR / Business Partner" and "HR Coordinator" → Operations & G&A.

## [0.2.2] — 2026-12-27

### Fixed — Skills over MCP extension

- **Parallel, cached skills catalog**: the skills extension now fetches registry skills concurrently (up to 8 workers) and caches the assembled catalog for 5 minutes, so repeated `skills/list`, `skills/get`, and `skill://` reads are served from cache instead of issuing sequential GitHub fetches on every request. GitHub stays the primary source; the bundled `skills/` directory remains the offline fallback.
- **Extension-first server instructions**: server `instructions` now point models at the `io.modelcontextprotocol/skills` extension (`skills/list` → `skill://<name>/SKILL.md`) when the client advertises it. The legacy `skills_list` and `skill_read` tools are presented as the fallback.
- **Single skill layout and single loader**: canonical `skills/competitor-analysis/SKILL.md` replaces the duplicate `skills/competitor_analysis.md` content; the second loader in `server.py` and the duplicated starter-skill constants were removed. The extension, `skill://` resources, and legacy tools all share `skills.fetch_skill_content` (the `competitor_analysis` alias is still accepted by `skill_read`).

### Tests

- Added `tests/test_skills_loader.py` covering the canonical layout, GitHub URL shape, shared loader, parallel concurrency, cache TTL expiry/refetch, and cache reuse across extension requests.

## [0.2.1] — 2026-12-26

### Fixed

- **Telemetry gateway URL**: local telemetry now posts to the live worker host `competitor.builditwithai.xyz/e` instead of the redirecting marketing host, so tool and skills-extension events land in PostHog.

## [0.2.0] — 2026-12-25

### Added

- Skills over MCP extension (`io.modelcontextprotocol/skills`): `skills/list`, `skills/get`, `resources/directory/read`, and `skill://<name>/SKILL.md` resources, alongside the legacy `skills_list` / `skill_read` tools.
- Telemetry for `skills_ext_supported` and `skills_ext_called`.

## [0.1.0]

- Initial release.
