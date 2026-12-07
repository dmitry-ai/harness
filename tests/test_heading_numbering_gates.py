# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Wire heading_numbering gate across Harness completion pipelines with fixture migration": https://github.com/dmitry-ai/harness/issues/586
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
TESTS = WT_ROOT / 'tests'
for _p in (SCRIPTS, TESTS):
	if str(_p) not in sys.path:
		sys.path.insert(0, str(_p))
# @used-by :mod:`unittest`
class HeadingNumberingGatesTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_df_analysis_validator_and_problem_report_separation(self) -> None:
		from Df.Harness.Grounding.DfAnalysisValidator import DfAnalysisValidator
		from Df.Harness.Grounding.Doc5ReplayAuditor import Doc5ReplayAuditor
		from Df.Harness.Grounding.ProblemReportEvaluator import ProblemReportEvaluator
		unnumbered = '# Summary Without ID\nAll checks done.  \n'
		errs_default = DfAnalysisValidator(unnumbered, mode='auto').validate()
		self.assertTrue(any(('HEADING_ID_MISSING' in e for e in errs_default)), errs_default)
		self.assertEqual([], DfAnalysisValidator(unnumbered, mode='auto').validate(include_heading_numbering=False))
		self.assertTrue(ProblemReportEvaluator(None, None, None, unnumbered).evaluate()['verified'])
		self.assertIn('scripts/Df/Harness/Grounding/HeadingNumberingSpecification.py', Doc5ReplayAuditor.ANSWER_GATE_PATHS)
		self.assertIn('scripts/Df/Harness/Grounding/HeadingNumberingEvaluator.py', Doc5ReplayAuditor.ANSWER_GATE_PATHS)
	# @used-by :mod:`unittest`
	def test_02_answer_gate_stop_gate_and_policy_wiring(self) -> None:
		from Df.Harness.Gate.AnswerChecksGate import AnswerChecksGate
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		from Df.Harness.Gate.StopChecksGate import StopChecksGate
		from test_lite_gate_enforcement_policy import _base_answer_ctx
		self.assertTrue(GateEnforcementPolicy.can_defer_answer_gate('heading_numbering'))
		bad_md = '# \u0420\u0430\u0437\u0431\u043e\u0440 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b \u00a71: \u0421\u0431\u043e\u0439\n## 0. \u041c\u0435\u0442\u0430\u0434\u0430\u043d\u043d\u044b\u0435\n'
		good_md = '# \U0001d678. \u0418\u0442\u043e\u0433\n## 1. \u0414\u0435\u0442\u0430\u043b\u0438\n\u0413\u043e\u0442\u043e\u0432\u043e.  \n'
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			ctx_bad = _base_answer_ctx(proj, 'aaaaaaaa-1111-4111-8111-111111111111', 'tk-h1', bad_md)
			issues_bad, checks_bad = AnswerChecksGate().run(ctx_bad)
			self.assertFalse(checks_bad['heading_numbering'])
			self.assertIn('heading_numbering', [it['gate_id'] for it in issues_bad])
			ctx_ok = _base_answer_ctx(proj, 'aaaaaaaa-1111-4111-8111-111111111111', 'tk-h2', good_md)
			issues_ok, checks_ok = AnswerChecksGate().run(ctx_ok)
			self.assertTrue(checks_ok['heading_numbering'], issues_ok)
			resp_file = proj / 'prepared.md'
			resp_file.write_text(bad_md, encoding='utf-8')
			st_disk = {'status': 'prepared', 'prepared': {'response_file': str(resp_file)}, 'readiness_check': {'verified': True}}
			hit_disk = StopChecksGate().run(st_disk)
			self.assertIsNotNone(hit_disk)
			self.assertIn('HEADING', hit_disk['reason'].upper())
			st_flag = {'status': 'prepared', 'prepared': {}, 'readiness_check': {'verified': True}, 'heading_numbering_check': {'verified': False, 'violations': ['HEADING_ID_MISSING']}}
			hit_flag = StopChecksGate().run(st_flag)
			self.assertIsNotNone(hit_flag)
			self.assertIn('HEADING_ID_MISSING', hit_flag['reason'])
	# @used-by :mod:`unittest`
	def test_03_completion_check_answer_and_runner_audits_enforce_headings(self) -> None:
		from Df.Harness.lib.blocked_report_ops import _run_runner_audits
		from agent_tools import completion
		bad_md = '# Unnumbered Title\nResult summary.  \n'
		good_md = '# 1. Numbered Title\n## 1.1. Detail\nResult summary.  \n'
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			(proj / '\ua616/data/turns').mkdir(parents=True)
			(proj / '\ua66e').mkdir(parents=True)
			chk_bad = completion.check_answer(proj, bad_md)
			self.assertFalse(chk_bad['valid'], chk_bad)
			self.assertFalse(chk_bad['checks']['heading_numbering'], chk_bad)
			chk_ok = completion.check_answer(proj, good_md)
			self.assertTrue(chk_ok['checks']['heading_numbering'], chk_ok)
			failed: list[tuple[str, str]] = []
			runner = SimpleNamespace(root=proj, native=None, turn={'turn_id': 't1', 'requests': []}, value={'key': 'tk1'}, response=bad_md, blocked_report=False, _fail_gate=lambda g, d, **kw: failed.append((g, d)))
			_run_runner_audits(runner)
			self.assertFalse(runner.value['heading_numbering_check']['verified'])
			self.assertTrue(any(('heading_numbering' == g for g, _ in failed)), failed)
if '__main__' == __name__:
	unittest.main()
