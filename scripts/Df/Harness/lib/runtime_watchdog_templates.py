# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Raise hook watchdog budget with worktree self-repair allowlist and fast watchdog tests": https://github.com/dmitry-ai/harness/issues/879
from __future__ import annotations
from pathlib import Path
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @uses :mod:`Df.Harness.lib.templates.watchdog_analytical`
# @uses :mod:`Df.Harness.lib.templates.watchdog_routing`
_TEMPLATES_DIR = (Path(__file__).resolve().parent / 'templates').resolve()
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`dfh_read_template_section()`
def _strip_template_comments(lines: list[str]) -> str:
	kept = [ln for ln in lines if not ln.lstrip().startswith('#')]
	return ('\n'.join(kept) + '\n') if kept else ''
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :mod:`Df.Harness.lib.runtime_launcher_templates`
# @used-by :mod:`Df.Harness.lib.runtime_watchdog_templates`
def dfh_read_template_section(filename: str, start_marker: str, end_marker: str | None=None) -> str:
	lines = (_TEMPLATES_DIR / filename).read_text(encoding='utf-8').splitlines()
	start = lines.index(start_marker) + 1
	end = lines.index(end_marker, start) if None is not end_marker else len(lines)
	return _strip_template_comments(lines[start:end])
WATCHDOG_ROUTING = dfh_read_template_section('watchdog_analytical.py', '# __HARNESS_TEMPLATE_BODY__') + dfh_read_template_section('watchdog_routing.py', '# __HARNESS_TEMPLATE_BODY__')