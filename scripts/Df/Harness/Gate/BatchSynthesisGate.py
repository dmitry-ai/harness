# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Command.CommandParser import CommandParser
import re
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# 2026-12-07 "Implement PytestReceiptPlugin and migrate remaining command consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
class BatchSynthesisGate:
	NAME = 'VERIFY-1-BATCH-SYNTHESIS-GATE'
	PRIORITY = 60
	TOOLS = frozenset({'run_command', 'write_file', 'edit_file'})
	__WRITE_CALL_RE = re.compile('\\b(?:write_' + 'text|write_' + 'bytes|open\\s*\\()\\b')
	# @used-by :meth:`BatchSynthesisGate.check()`
	@staticmethod
	def __runs_build_analyses(cmd: str) -> bool:
		r = False
		for inv in CommandParser.parse_all(cmd):
			tgt = inv.python_target if inv.is_python and 'script' == inv.python_target_kind else inv.raw_executable
			if 'build_analyses.py' == Path(str(tgt or '').replace('\\', '/')).name.lower():
				r = True
				break
		return r
	# @used-by :func:`agent_tools.gates.batch_synthesis.check()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate.DfHarnessS11Wave2bGateTests.test_gate_pretool_classes_cover_all_guards()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_cdp_bypass_trace_review_and_gate_consumers_quine_safe()`
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		r = None
		if name in ('write_file', 'edit_file'):
			path = (args.get('Path') or '').replace('\\', '/').lower()
			content = args.get('Content') if 'write_file' == name else args.get('Replacement')
			in_staging = ('/scratch/' in path or '/\ua616/' in path) and ('/data/worktrees/' not in path)
			if path.endswith('.py') and in_staging and isinstance(content, str) and ('analysis.md' in content.lower()) and BatchSynthesisGate.__WRITE_CALL_RE.search(content):
				r = 'FILE-5 / EXEC-1 / VERIFY-1: Writing batch Python generator scripts in scratch/ to synthesize analysis.md files from memory is prohibited. Write each analysis.md directly from its primary source.md or delegate via invoke_subagent.'
		elif 'run_command' == name and BatchSynthesisGate.__runs_build_analyses(args.get('CommandLine') or ''):
			r = 'FILE-5 / EXEC-1 / VERIFY-1: Executing batch analysis.md synthesis scripts is prohibited.'
		return r
