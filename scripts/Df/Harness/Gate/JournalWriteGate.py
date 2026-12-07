# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Command.CommandParser import CommandParser
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# 2026-12-07 "Implement PytestReceiptPlugin and migrate remaining command consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
class JournalWriteGate:
	NAME = 'FILE-3-JOURNAL-GATE'
	PRIORITY = 50
	TOOLS = frozenset({'run_command', 'write_file', 'edit_file'})
	__DIR_KINDS = frozenset({'req', 'res', '\u227a', '\u227b'})
	# @used-by :meth:`JournalWriteGate.__is_journal_path()`
	@staticmethod
	def __is_bucket(seg: str) -> bool:
		parts = seg.replace('\u2013', '-').split('-')
		return 2 == len(parts) and all((p.isdigit() for p in parts))
	# @used-by :meth:`JournalWriteGate.check()`
	@staticmethod
	def __is_journal_path(raw_path: str) -> bool:
		parts = [p for p in raw_path.replace('\\', '/').lower().split('/') if p]
		r = False
		if parts and parts[-1].endswith('.md') and '\ua66e' in parts:
			idx = len(parts) - 1 - parts[::-1].index('\ua66e')
			rest = parts[idx + 1:-1]
			if 1 <= len(rest) and rest[0] in JournalWriteGate.__DIR_KINDS:
				tail = rest[1:]
				r = (not tail) or (1 == len(tail) and JournalWriteGate.__is_bucket(tail[0]))
			elif 2 <= len(rest) and rest[1] in JournalWriteGate.__DIR_KINDS:
				tail = rest[2:]
				r = (not tail) or (1 == len(tail) and JournalWriteGate.__is_bucket(tail[0]))
		return r
	# @used-by :meth:`JournalWriteGate.check()`
	@staticmethod
	def __runs_record_step(cmd: str) -> bool:
		r = False
		for inv in CommandParser.parse_all(cmd):
			if 'git' == inv.executable and inv.args and 'rm' == inv.args[0].lower():
				continue
			tgt = inv.python_target if inv.is_python and 'script' == inv.python_target_kind else inv.raw_executable
			if 'record_step.py' == Path(str(tgt or '').replace('\\', '/')).name.lower():
				r = True
				break
		return r
	# @used-by :func:`agent_tools.gates.journal_write.check()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate.DfHarnessS11Wave2bGateTests.test_gate_pretool_classes_cover_all_guards()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_cdp_bypass_trace_review_and_gate_consumers_quine_safe()`
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		r = None
		if name in ('write_file', 'edit_file'):
			if JournalWriteGate.__is_journal_path(args.get('Path') or ''):
				r = 'FILE-3 / FILE-4: Direct write_file or edit_file to journal req/res (or \u227b/\u227a) files is prohibited; use harness.py answer-prepare to record primary responses with answer-groups receipts.'
		elif 'run_command' == name and JournalWriteGate.__runs_record_step(args.get('CommandLine') or ''):
			r = 'FILE-3 / FILE-4: Executing record_step.py is prohibited; use harness.py answer-prepare to record primary responses with answer-groups receipts.'
		return r
