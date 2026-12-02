# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Exclude arch-check from Doc5RequirementChecker CLI failure escalation": https://github.com/dmitry-ai/harness/issues/517
from __future__ import annotations
from pathlib import Path
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
TESTS = WT_ROOT / 'tests'
for _p in (SCRIPTS, TESTS):
	if str(_p) not in sys.path:
		sys.path.insert(0, str(_p))
from problem_report_fixtures import ProblemReportFixtureBuilder
class Doc5ArchCheckExclusionTests(unittest.TestCase):
	# @used-by :meth:`Doc5ArchCheckExclusionTests.test_arch_check_excluded_while_answer_check_and_prepare_stay_tracked()`
	@staticmethod
	def __write_trace(base: Path, cmd: str, cid: str) -> dict:
		tx = base / 'tx.jsonl'
		rows = [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Audit status.'}, {'step_index': 10, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': cmd}}]}, {'step_index': 11, 'type': 'GENERIC', 'content': 'Command exited with code 1.\n{"valid": false}'}]
		tx.write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in rows)), encoding='utf-8')
		return {'platform': 'antigravity', 'conversation_id': cid, 'source_file': str(tx), 'primary': True}
	# @used-by :mod:`unittest`
	def test_arch_check_excluded_while_answer_check_and_prepare_stay_tracked(self) -> None:
		from Df.Harness.Grounding.Doc5RequirementChecker import Doc5RequirementChecker
		self.assertIsNotNone(Doc5RequirementChecker._EXCLUDED_CLI_RE.search('python harness.py arch-check "C:/p"'))
		self.assertIsNone(Doc5RequirementChecker._EXCLUDED_CLI_RE.search('python harness.py answer-check "C:/p"'))
		self.assertIsNone(Doc5RequirementChecker._EXCLUDED_CLI_RE.search('python harness.py answer-prepare "C:/p"'))
		with tempfile.TemporaryDirectory() as td:
			b = ProblemReportFixtureBuilder(Path(td)).with_git_repo().add_issue(520, step=15)
			ctx = b.build_workspace()
			root, cid = (ctx['root'], ctx['cid'])
			nat_arch = self.__write_trace(Path(td), f'python harness.py arch-check "{root}"', cid)
			self.assertFalse(Doc5RequirementChecker({'root': root, 'turn': ctx['turn'], 'turn_state': ctx['turn_state'], 'native': nat_arch}).is_required())
			nat_ans = self.__write_trace(Path(td), f'python harness.py answer-check "{root}" --response-file cand.md', cid)
			self.assertTrue(Doc5RequirementChecker({'root': root, 'turn': ctx['turn'], 'turn_state': ctx['turn_state'], 'native': nat_ans}).is_required())
if '__main__' == __name__:
	unittest.main()
