# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
import re
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# 2026-12-07 "Implement PytestReceiptPlugin and migrate remaining command consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
class BatchSynthesisGate:
	NAME = 'VERIFY-1-BATCH-SYNTHESIS-GATE'
	PRIORITY = 60
	# 2026-12-31 "Drop obsolete shell check in BatchSynthesisGate":
	# https://github.com/dmitry-ai/harness/issues/1574
	TOOLS = frozenset({'edit_file', 'write_file'})
	__WRITE_CALL_RE = re.compile('\\b(?:write_' + 'text|write_' + 'bytes|open\\s*\\()\\b')
	# @used-by :func:`agent_tools.gates.batch_synthesis.check()`
	# @used-by tests/221–240/233.py::T233::t1
	# @used-by tests/221–240/233.py::T233::t2
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		r = None
		if name in ('write_file', 'edit_file'):
			path = (args.get('Path') or '').replace('\\', '/').lower()
			content = args.get('Content') if 'write_file' == name else args.get('Replacement')
			in_staging = ('/scratch/' in path or '/ꘖ/' in path) and ('/data/worktrees/' not in path)
			if path.endswith('.py') and in_staging and isinstance(content, str) and ('analysis.md' in content.lower()) and BatchSynthesisGate.__WRITE_CALL_RE.search(content):
				r = 'FILE-5 / EXEC-1 / VERIFY-1: Writing batch Python generator scripts in scratch/ to synthesize analysis.md files from memory is prohibited. Write each analysis.md directly from its primary source.md or delegate via invoke_subagent.'
		# 2026-12-31 "Drop obsolete shell check in BatchSynthesisGate":
		# https://github.com/dmitry-ai/harness/issues/1574
		return r
