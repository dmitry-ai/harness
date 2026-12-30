# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
from __future__ import annotations
from pathlib import Path
from Df.Harness.lib.templates.runner_common import _exec_release_script, _run_from_snapshot
import os
import sys
FALLBACK_PRIMARY = ''
RUNTIME_STORE = ''
# __HARNESS_TEMPLATE_BODY__
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :mod:`Df.Harness.lib.templates.git_main`
# @used-by tests/161–180/179.py::T179::t10
def main() -> None:
	extra_argv = list(sys.argv[1:])
	needs_stdin = 2 <= len(extra_argv) and '--hook' == extra_argv[0] and 'pre-push' == extra_argv[1]
	raw_stdin = sys.stdin.read() if needs_stdin and (not sys.stdin.isatty()) else ''
	store_raw = os.environ.get('HARNESS_RUNTIME_STORE') or RUNTIME_STORE
	handled, rc = _run_from_snapshot(Path(store_raw), 'git_shim.py', extra_argv, {'capture_stdout': False, 'raw_stdin': raw_stdin})
	if not handled:
		_, rc = _exec_release_script(Path(FALLBACK_PRIMARY), 'git_shim.py', extra_argv, {'capture_stdout': False, 'raw_stdin': raw_stdin})
	raise SystemExit(rc)
if '__main__' == __name__:
	main()