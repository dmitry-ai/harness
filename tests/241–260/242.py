# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Grounding.CommandHygieneAuditSpecification import CommandHygieneAuditSpecification
from Df.Harness.Perf.CommandIncidentClassifier import CommandIncidentClassifier
import atexit
import importlib
import json
import tempfile
import unittest
for _m in ('Df.Harness.Command.CommandParser', 'Df.Harness.Command.GitWriteCommandInspector', 'Df.Harness.Grounding.Doc5RequirementChecker', 'Df.Harness.Tdd.CommandInspector', 'Df.Harness.Tdd.OutcomeParser', 'Df.Harness.lib.hook_crash_ops', 'Df.Harness.lib.trace'):
	importlib.import_module(_m)
# 2027-01-01
# "Exclude benign search exit-1 codes from CommandHygieneAuditSpecification":
# https://github.com/dmitry-ai/harness/issues/1600
class T242(unittest.TestCase):
	_TD = tempfile.TemporaryDirectory()
	atexit.register(_TD.cleanup)
	_BASE = Path(_TD.name).resolve()
	# 2027-01-01
	# "Exclude benign search exit-1 codes from CommandHygieneAuditSpecification":
	# https://github.com/dmitry-ai/harness/issues/1600
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		ok_cmds = ('rg needle file.py', 'grep -q pat a.txt', 'egrep foo b.txt', 'fgrep bar c.txt', 'Select-String -Path a.py -Pattern x', 'sls foo a.py', 'findstr /i foo a.txt', 'diff a.txt b.txt', 'cmp a.bin b.bin', 'test -f missing.txt', '[ -f missing.txt ]', 'cd sub && rg needle a.py', 'git -C repo diff --quiet HEAD', 'git --no-optional-locks diff --exit-code')
		for cmd in ok_cmds:
			self.assertTrue(CommandIncidentClassifier.is_benign_search_or_diff_exit1(cmd, 1), cmd)
			self.assertFalse(CommandIncidentClassifier.is_benign_search_or_diff_exit1(cmd, 2), cmd)
		bad_cases = (('rg needle a.py', 0), ('rg needle a.py', None), ('rg needle a.py', True), ('git diff -- --quiet', 1), ('git status', 1), ('python bad.py && rg needle a.py', 1), ('rg needle a.py && python bad.py', 1), ('python bad.py | rg needle', 1))
		for cmd, rc in bad_cases:
			self.assertFalse(CommandIncidentClassifier.is_benign_search_or_diff_exit1(cmd, rc), f'{cmd} rc={rc}')
	# 2027-01-01
	# "Exclude benign search exit-1 codes from CommandHygieneAuditSpecification":
	# https://github.com/dmitry-ai/harness/issues/1600
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		benign = [('rg needle a.py', 1), ('grep -q x a.py', 1), ('Select-String -Path a.py -Pattern x', 1), ('diff a.txt b.txt', 1), ('git diff --quiet', 1), ('test -f missing', 1)]
		tc_ok = self._trace_ctx('t2_ok', [(c, f'Command exited with code {rc}.\n') for c, rc in benign])
		self.assertEqual([], CommandHygieneAuditSpecification.detect_cli_failures(tc_ok))
		self.assertEqual([], CommandHygieneAuditSpecification.audit_blocks([], tc_ok, mode='problem'))
		real = [('rg --bad-flag a.py', 'Command exited with code 2.\n'), ('rg needle a.py', "Command exited with code 1.\nThe term 'rg' is not recognized as the name of a cmdlet\n"), ('python broken.py', 'Command exited with code 1.\n')]
		tc_bad = self._trace_ctx('t2_bad', real)
		fails = CommandHygieneAuditSpecification.detect_cli_failures(tc_bad)
		self.assertEqual(3, len(fails))
		self.assertTrue(any(('COMMAND_HYGIENE_REQUIRED' in e for e in CommandHygieneAuditSpecification.audit_blocks([], tc_bad, mode='problem'))))
	# 2027-01-01
	# "Exclude benign search exit-1 codes from CommandHygieneAuditSpecification":
	# https://github.com/dmitry-ai/harness/issues/1600
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		tc_fixed = self._trace_ctx('t3_ok', [('python tool.py --bad', 'Command exited with code 1.\n'), ('python tool.py --ok', 'Command exited with code 0.\n')])
		self.assertEqual([], CommandHygieneAuditSpecification.detect_cli_failures(tc_fixed))
		tc_diff_sub = self._trace_ctx('t3_sub', [('git log --bad', 'Command exited with code 1.\n'), ('git status', 'Command exited with code 0.\n')])
		self.assertEqual(1, len(CommandHygieneAuditSpecification.detect_cli_failures(tc_diff_sub)))
		tc_compound = self._trace_ctx('t3_cmp', [('python bad.py && python ok.py', 'Command exited with code 1.\n'), ('python ok.py', 'Command exited with code 0.\n')])
		self.assertEqual(1, len(CommandHygieneAuditSpecification.detect_cli_failures(tc_compound)))
	# 2027-01-01
	# "Exclude benign search exit-1 codes from CommandHygieneAuditSpecification":
	# https://github.com/dmitry-ai/harness/issues/1600
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		tc_rep = self._trace_ctx('t4_rep', [('python tool.py --bad1', 'Command exited with code 1.\n'), ('python tool.py --bad2', 'Command exited with code 1.\n'), ('python tool.py --ok', 'Command exited with code 0.\n')])
		self.assertEqual(2, len(CommandHygieneAuditSpecification.detect_cli_failures(tc_rep)))
		tc_non = self._trace_ctx('t4_non', [('python tool.py', 'Tool call denied by PreToolUse hook: REJECTED (G): nope'), ('python tool.py', 'Command exited with code 0.\n'), ('python slow.py', 'Command timed out after 30s'), ('python slow.py', 'Command exited with code 0.\n')])
		self.assertEqual(['pretool_denial', 'timeout_fallback'], [f['kind'] for f in CommandHygieneAuditSpecification.detect_cli_failures(tc_non)])
		rows_bg = [{'step_index': 1, 'tool_calls': [{'args': {'CommandLine': 'python bg.py --fail'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'Tool is running as a background task with task id: c1/task-1', 'step_index': 2, 'type': 'GENERIC'}, {'step_index': 3, 'tool_calls': [{'args': {'CommandLine': 'python bg.py --ok'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'Command exited with code 0.\n', 'step_index': 4, 'type': 'GENERIC'}, {'content': 'Task id "c1/task-1" finished with result:\nCommand exited with code 1.\n', 'step_index': 5, 'type': 'SYSTEM_MESSAGE'}]
		self.assertEqual(1, len(CommandHygieneAuditSpecification.detect_cli_failures(self._rows_ctx('t4_bg', rows_bg))))
	# 2027-01-01
	# "Exclude benign search exit-1 codes from CommandHygieneAuditSpecification":
	# https://github.com/dmitry-ai/harness/issues/1600
	# @used-by :meth:`T242._trace_ctx()`
	# @used-by :meth:`T242.t4()`
	@classmethod
	def _rows_ctx(cls, name: str, rows: list[dict]) -> dict:
		tx = cls._BASE / f'{name}.jsonl'
		tx.write_bytes(('\n'.join((json.dumps(r, ensure_ascii=False) for r in rows)) + '\n').encode('utf-8'))
		return {'native': {'source_file': str(tx)}, 'turn': {'start_step': 0, 'turn_id': name}}
	# 2027-01-01
	# "Exclude benign search exit-1 codes from CommandHygieneAuditSpecification":
	# https://github.com/dmitry-ai/harness/issues/1600
	# @used-by :meth:`T242.t2()`
	# @used-by :meth:`T242.t3()`
	# @used-by :meth:`T242.t4()`
	@classmethod
	def _trace_ctx(cls, name: str, pairs: list[tuple[str, str]]) -> dict:
		rows: list[dict] = []
		for idx, (cmd, out) in enumerate(pairs):
			rows.append({'step_index': 2 * idx + 1, 'tool_calls': [{'args': {'CommandLine': cmd}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'})
			rows.append({'content': out, 'step_index': 2 * idx + 2, 'type': 'GENERIC'})
		return cls._rows_ctx(name, rows)