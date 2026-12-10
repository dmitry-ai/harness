# 2026-12-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-10 "Reject blocked reports that blame a local Harness defect": https://github.com/dmitry-ai/harness/issues/672
from __future__ import annotations
from pathlib import Path
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
for _p in (WT_ROOT / 'scripts', WT_ROOT / 'tests'):
	if str(_p) not in sys.path:
		sys.path.insert(0, str(_p))
from agent_tools import blocked_report
from agent_tools.path_registry import project_paths
from test_blocked_report_code_workspace import _doc5_with_issue, _seed_code_ws
class BlockedReportLocalDefectTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_prose_blaming_a_local_harness_defect_is_rejected(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj = _seed_code_ws(Path(td).resolve())
			pp = project_paths(proj, exact_root=True)
			base = _doc5_with_issue('https://github.com/acme/demo/issues/10')
			for bad in ('harness.py collect-browser failed with PermissionError because the M-2A anchor extension is not loaded', 'GuardedCdp cannot create a tab: regression after the V2 path move', 'Traceback in df_text.py: FileNotFoundError for browser_extension'):
				errs = blocked_report.blocked_report_issues(pp, base + f'\n{bad}.  \n', workflow_exists=False, is_finalized=False)
				self.assertTrue(any(('not an external blocker' in e for e in errs)), (bad, errs))
	# @used-by :mod:`unittest`
	def test_02_continuation_blocker_blaming_a_local_harness_defect_is_rejected(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj = _seed_code_ws(Path(td).resolve())
			pp = project_paths(proj, exact_root=True)
			base = _doc5_with_issue('https://github.com/acme/demo/issues/10')
			(proj / '\ua616/data/continuation.md').write_text('# Continuation\n\n## Active Blocker\n\nBlocker: GuardedCdp PermissionError, M-2A extension missing; the user must reload it.\n', encoding='utf-8')
			errs = blocked_report.blocked_report_issues(pp, base, workflow_exists=False, is_finalized=False)
			self.assertTrue(any(('not an external blocker' in e for e in errs)), errs)
	# @used-by :mod:`unittest`
	def test_03_fenced_mentions_and_external_blockers_are_accepted(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj = _seed_code_ws(Path(td).resolve())
			pp = project_paths(proj, exact_root=True)
			base = _doc5_with_issue('https://github.com/acme/demo/issues/10')
			(proj / '\ua616/data/continuation.md').write_text('# Continuation\n\n## Active Blocker\n\nBlocker: external API credentials missing in tracked workspace.\n', encoding='utf-8')
			fenced = base + '\n```text\nGuardedCdp PermissionError M-2A not loaded\n```\n'
			self.assertEqual([], blocked_report.blocked_report_issues(pp, fenced, workflow_exists=False, is_finalized=False))
	# @used-by :mod:`unittest`
	def test_04_external_causes_and_generic_failure_words_are_not_local_defects(self) -> None:
		from Df.Harness.Grounding.LocalHarnessDefectBlockerSpecification import LocalHarnessDefectBlockerSpecification
		for ok in ('Upwork shows a Cloudflare captcha; harness.py collect-browser failed with 403, user must solve it', 'The client account login is missing; GuardedCdp needs the user session', 'Client repo is missing credentials for harness.py publish', 'harness.py run-tests failed on the client test suite', 'The build is broken and the deploy failed'):
			self.assertIsNone(LocalHarnessDefectBlockerSpecification.issue(ok), ok)
		self.assertIsNotNone(LocalHarnessDefectBlockerSpecification.issue('first line is fine\nGuardedCdp raised PermissionError: M-2A is not loaded'))
	# @used-by :mod:`unittest`
	def test_05_exec_1_rule_states_the_invariant(self) -> None:
		text = (WT_ROOT / 'rules' / '08-execution-and-tools.md').read_text(encoding='utf-8')
		exec1 = text.split('## EXEC-1', 1)[1].split('## EXEC-2', 1)[0]
		self.assertIn('local Harness defect', exec1)
		self.assertIn('never an external blocker', exec1)
if '__main__' == __name__:
	unittest.main()
