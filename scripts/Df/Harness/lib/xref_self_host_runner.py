# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
import json
import sys
# 2026-12-30
# "Extract XrefChecker self-hosted Python blob into xref_self_host_runner.py":
# https://github.com/dmitry-ai/harness/issues/1380
# @used-by :func:`main()`
def _strip_script_dir() -> None:
	here = str(Path(__file__).resolve().parent).casefold()
	sys.path[:] = [e for e in sys.path if not (e and str(Path(e).resolve()).casefold() == here)]
# 2026-12-30
# "Extract XrefChecker self-hosted Python blob into xref_self_host_runner.py":
# https://github.com/dmitry-ai/harness/issues/1380
# @used-by :mod:`Df.Harness.lib.xref_self_host_runner`
# @used-by tests/81–100/87.py::T87::t6
def main() -> None:
	_strip_script_dir()
	p = json.load(sys.stdin)
	roots = [s for s in (p['overlay_scripts'], p['repo_scripts'], p['host_scripts']) if s]
	for s in reversed(roots):
		if s in sys.path:
			sys.path.remove(s)
		sys.path.insert(0, s)
	import Df
	df_dirs = [str(Path(s) / 'Df') for s in roots if (Path(s) / 'Df').is_dir()]
	Df.__path__ = df_dirs
	if hasattr(Df, 'DotPyFinder'):
		sys.meta_path[:] = [*(Df.DotPyFinder('Df', Path(d)) for d in df_dirs), *(f for f in sys.meta_path if not isinstance(f, Df.DotPyFinder))]
	from Df.Harness.Xref.Engine import Engine
	sys.stdout.write(json.dumps(Engine(Path(p['repo'])).check(lang=p['lang'], files=p['files'], overrides_map=p['overrides'])))
if '__main__' == __name__:
	main()