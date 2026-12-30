# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
import json
import sys
# 2026-12-30
# "Extract Doc5ReplayAuditor inline Python blob into doc5_worktree_corpus_runner.py":
# https://github.com/dmitry-ai/harness/issues/1381
# @used-by :func:`main()`
def _strip_script_dir() -> None:
	here = str(Path(__file__).resolve().parent).casefold()
	sys.path[:] = [e for e in sys.path if not (e and str(Path(e).resolve()).casefold() == here)]
# 2026-12-30
# "Extract Doc5ReplayAuditor inline Python blob into doc5_worktree_corpus_runner.py":
# https://github.com/dmitry-ai/harness/issues/1381
# @used-by :mod:`Df.Harness.lib.doc5_worktree_corpus_runner`
# @used-by tests/161–180/176.py::T176::t8
def main(argv: list[str] | None=None) -> None:
	_strip_script_dir()
	args = list(sys.argv[1:] if None is argv else argv)
	if args[0] in sys.path:
		sys.path.remove(args[0])
	sys.path.insert(0, args[0])
	from Df.Harness.Grounding.Doc5ReplayAuditor import Doc5ReplayAuditor
	sys.stdout.write(json.dumps(Doc5ReplayAuditor.audit_worktree_corpora(Path(args[2]), Path(args[1]))) + '\n')
if '__main__' == __name__:
	main()