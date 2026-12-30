# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
# 2026-12-29
# "Pre-warm lazy imports in borderline T68 and T113 duration tests":
# https://github.com/dmitry-ai/harness/issues/1292
import atexit
import json
import shutil
import sys
import tempfile
import unittest
_SCRIPTS = str(Path(__file__).resolve().parents[2] / 'scripts')
if _SCRIPTS not in sys.path:
	sys.path.insert(0, _SCRIPTS)
from Df.Harness.Completion.BlockedReportScopeSpecification import BlockedReportScopeSpecification
from Df.Harness.Gate.BlockedEscalationBannerSpecification import BlockedEscalationBannerSpecification
from Df.Harness.Gate.RefusalBannerSpecification import RefusalBannerSpecification
from Df.Harness.Gate.StopChecksGate import StopChecksGate
from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
from Df.Harness.lib import blocked_report_ops as bops
from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
# 2026-12-29 "Register Emergency Mode metadata key in HeaderRenderer.HARNESS_TOP_KEYS":
# https://github.com/dmitry-ai/harness/issues/1207
from Df.Harness.lib.hook_stop_ops import dfh_evaluate_prepared_match
from Df.Harness.lib.path_resolve import dfh_project_paths
import importlib
# 2026-12-29
# "Pre-warm lazy imports in borderline T68 and T113 duration tests":
# https://github.com/dmitry-ai/harness/issues/1292
for _mod in ('Df.Harness.Arch.Enforcement', 'Df.Harness.Arch.RepoOwnerResolver', 'Df.Harness.Arch.ReviewStorageRouter', 'Df.Harness.Aspect.AspectCatalog', 'Df.Harness.Aspect.Checks.Doc2HypothesesCheck', 'Df.Harness.Aspect.Checks.Doc3MethodsCheck', 'Df.Harness.Aspect.Checks.Doc4HeadingNumberingCheck', 'Df.Harness.Aspect.Checks.Doc5CliHygieneCheck', 'Df.Harness.Aspect.Checks.Doc5SchemaCheck', 'Df.Harness.Aspect.Checks.Doc5VerbatimDescCheck', 'Df.Harness.Aspect.Checks.Exec5ProblemIssueCheck', 'Df.Harness.Aspect.Checks.File6ScatterBannerCheck', 'Df.Harness.Aspect.Checks.RefusalBannerCheck', 'Df.Harness.Aspect.GateEngine', 'Df.Harness.Aspect.StageAdapter', 'Df.Harness.Completion.BlockedReportInputSpecification', 'Df.Harness.Completion.CompletionRefusalClassifier', 'Df.Harness.Completion.CorruptTranscriptFallbackState', 'Df.Harness.Gate.HookWorkspaceLocator', 'Df.Harness.Gate.PlanDeliverableSpecification', 'Df.Harness.Gate.RepoLinkResolver', 'Df.Harness.Gate.RepoOwnershipSpecification', 'Df.Harness.Gate.UnresolvedActionLedger', 'Df.Harness.Grounding.CommandHygieneAuditSpecification', 'Df.Harness.Grounding.ContinuationBlockerSpecification', 'Df.Harness.Grounding.DfAnalysisValidator', 'Df.Harness.Grounding.HeadingNumberingSpecification', 'Df.Harness.Grounding.HeadingTreeParser', 'Df.Harness.Grounding.LocalHarnessDefectBlockerSpecification', 'Df.Harness.Grounding.MixedTurnProblemSchema', 'Df.Harness.Grounding.ProblemIssueSpecification', 'Df.Harness.Grounding.ProblemTrackAuditor', 'Df.Harness.Grounding.ResponseAuditor', 'Df.Harness.Grounding.StandaloneProblemSchema', 'Df.Harness.Issue.CompetingTurnChecker', 'Df.Harness.Issue.Linter', 'Df.Harness.Issue.TurnAuditor', 'Df.Harness.Receipt.ExecutionReceiptRepository'):
	importlib.import_module(_mod)
importlib.import_module('Df.Harness.Aspect.AspectCatalog').AspectCatalog.default_registry()
# 2026-12-28
# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
# https://github.com/dmitry-ai/harness/issues/1165
class T113(unittest.TestCase):
	_ISSUE_URL = 'https://github.com/dmitry-ai/demo-repo/issues/1165'
	_REPO_SLUG = 'dmitry-ai/demo-repo'
	# 2026-12-29
	# "Pre-warm lazy imports in borderline T68 and T113 duration tests":
	# https://github.com/dmitry-ai/harness/issues/1292
	_TMP_ROOT = Path(tempfile.mkdtemp(prefix='df_t113_')).resolve()
	atexit.register(shutil.rmtree, _TMP_ROOT, True)
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		# 2026-12-29
		# "Pre-warm lazy imports in borderline T68 and T113 duration tests":
		# https://github.com/dmitry-ai/harness/issues/1292
		root = self._TMP_ROOT / 't1'
		self._seed_workspace(root, state='PIVOT_ESCALATION_READY', pivot_count=1)
		raw = self._terminal_response('PIVOT_ESCALATION_READY')
		hdr = HeaderRenderer({'Journal': '\ua66e/1', 'Project': {'Path': 'C:/work/demo'}, 'Time': '2026-12-28 00:00:00 MSK'}).render() + raw
		info = BlockedReportScopeSpecification.terminal_escalation_info(root, hdr, None, None)
		self.assertTrue(info['verified'])
		self.assertEqual('PIVOT_ESCALATION_READY', info['trigger'])
		self.assertIn(self._ISSUE_URL, info['blocked_urls'])
		self._seed_workspace(root, state='PIVOT_ESCALATION_READY', pivot_count=0, pivot_kind='TRUE_NORM_CONFLICT')
		tnc = BlockedReportScopeSpecification.terminal_escalation_info(root, raw, None, None)
		self.assertTrue(tnc['verified'])
		self.assertEqual('TRUE_NORM_CONFLICT', tnc['trigger'])
		self._seed_workspace(root, state='STRATEGIC_PIVOT_REQUIRED', pivot_count=0)
		self.assertFalse(BlockedReportScopeSpecification.terminal_escalation_info(root, raw, None, None)['verified'])
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		valid = self._terminal_response('PIVOT_ESCALATION_READY')
		hdr_valid = HeaderRenderer({'Journal': '\ua66e/1', 'Project': {'Path': 'C:/work/demo'}, 'Time': '2026-12-28 00:00:00 MSK'}).render() + valid
		ctx = {'blocked_urls': (self._ISSUE_URL,), 'expected_trigger': 'PIVOT_ESCALATION_READY'}
		self.assertEqual([], BlockedEscalationBannerSpecification.validate_terminal_escalation_response(valid, ctx))
		self.assertEqual([], BlockedEscalationBannerSpecification.validate_terminal_escalation_response(hdr_valid, ctx))
		wrong_trig = self._terminal_response('TRUE_NORM_CONFLICT')
		self.assertTrue(bool(BlockedEscalationBannerSpecification.validate_terminal_escalation_response(wrong_trig, ctx)))
		missing_url = self._terminal_response('PIVOT_ESCALATION_READY', '# 1. Blocked\nNo issue cited.\n')
		self.assertTrue(bool(BlockedEscalationBannerSpecification.validate_terminal_escalation_response(missing_url, ctx)))
		missing_pass = f'{BlockedEscalationBannerSpecification.UNFINISHED_BORDER}\n{BlockedEscalationBannerSpecification.UNFINISHED_LINE_2}\n{BlockedEscalationBannerSpecification.UNFINISHED_BORDER}\n# 1. Blocked\n{self._ISSUE_URL}\n'
		self.assertTrue(bool(BlockedEscalationBannerSpecification.validate_terminal_escalation_response(missing_pass, ctx)))
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		# 2026-12-29
		# "Pre-warm lazy imports in borderline T68 and T113 duration tests":
		# https://github.com/dmitry-ai/harness/issues/1292
		root = self._TMP_ROOT / 't3'
		self._seed_workspace(root, state='PIVOT_ESCALATION_READY', pivot_count=1)
		ts = {'github_issues': {self._ISSUE_URL: {'number': 1165, 'repo': self._REPO_SLUG, 'state': 'open'}}}
		term = self._terminal_response('PIVOT_ESCALATION_READY')
		self.assertEqual([], RefusalBannerSpecification.evaluate_blocked_report(root, term, None, ts))
		five_line = f'{RefusalBannerSpecification.BANNER_BORDER}\n{RefusalBannerSpecification.BANNER_LINE_2}\n{RefusalBannerSpecification.BANNER_LINE_3}\n{RefusalBannerSpecification.BANNER_LINE_4}\n{RefusalBannerSpecification.BANNER_BORDER}\nBlocked Issue/Step: #1165\nGate/Metric: arch\nWhy Worktree Self-Repair Failed: pivot\n\n' + self._doc5_body(self._ISSUE_URL)
		self.assertTrue(bool(RefusalBannerSpecification.evaluate_blocked_report(root, five_line, None, ts)))
		ts_fb = {**ts, 'corrupt_transcript_fallback': True}
		self.assertEqual([], RefusalBannerSpecification.evaluate_blocked_report(root, five_line, None, ts_fb))
		self.assertTrue(bool(RefusalBannerSpecification.evaluate_blocked_report(root, term, None, ts_fb)))
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		# 2026-12-29
		# "Pre-warm lazy imports in borderline T68 and T113 duration tests":
		# https://github.com/dmitry-ai/harness/issues/1292
		root = self._TMP_ROOT / 't4'
		self._seed_workspace(root, state='PIVOT_ESCALATION_READY', pivot_count=1)
		rf = root / '\ua66e/1.md'
		rf.parent.mkdir(parents=True, exist_ok=True)
		rf.write_text(HeaderRenderer({'Journal': '\ua66e/1', 'Project': {'Path': 'C:/work/demo'}, 'Time': '2026-12-28 00:00:00 MSK'}).render() + self._terminal_response('PIVOT_ESCALATION_READY'), encoding='utf-8')
		ts = {'completion_kind': 'blocked_report', 'github_issues': {self._ISSUE_URL: {'number': 1165, 'repo': self._REPO_SLUG, 'state': 'open'}}, 'key': 'k1', 'prepared': {'completion_kind': 'blocked_report', 'response_file': str(rf)}, 'project_root': str(root), 'readiness_check': {'verified': True}, 'status': 'prepared'}
		self.assertEqual([], StopChecksGate._StopChecksGate__audit_prepared_unfinished_banner(ts, root / '\ua616/data/turns', []))
		rf.write_text(HeaderRenderer({'Journal': '\ua66e/1', 'Project': {'Path': 'C:/work/demo'}, 'Time': '2026-12-28 00:00:00 MSK'}).render() + '# 1. Plain\nNo banner.\n', encoding='utf-8')
		self.assertTrue(bool(StopChecksGate._StopChecksGate__audit_prepared_unfinished_banner(ts, root / '\ua616/data/turns', [])))
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		# 2026-12-29
		# "Pre-warm lazy imports in borderline T68 and T113 duration tests":
		# https://github.com/dmitry-ai/harness/issues/1292
		pp = dfh_project_paths(self._T5_ROOT, exact_root=True)
		ts = {'github_issues': {self._ISSUE_URL: {'number': 1165, 'repo': self._REPO_SLUG, 'state': 'open'}}}
		term = self._terminal_response('PIVOT_ESCALATION_READY')
		with patch('Df.Harness.Grounding.ProblemIssueSpecification.ProblemIssueSpecification.has_github_repo', return_value=True), patch('Df.Harness.Grounding.ProblemIssueSpecification.ProblemIssueSpecification.is_valid_open_parent_issue', return_value=True), patch('Df.Harness.Completion.BlockedReportScopeSpecification.dfh_workspace_repo_slugs', return_value=set()) as m_ws:
			errs = bops.dfh_blocked_report_issues(pp, term, workflow_exists=False, is_finalized=False, turn_state=ts)
		self.assertEqual([], errs)
		self.assertFalse(m_ws.called)
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		repo = Path(__file__).resolve().parents[2]
		targets = ('scripts/Df/Harness/Gate/BlockedEscalationBannerSpecification.py', 'scripts/Df/Harness/Gate/RefusalBannerSpecification.py', 'scripts/Df/Harness/Aspect/Checks/RefusalBannerCheck.py')
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(repo, targets))
	# 2026-12-29 "Register Emergency Mode metadata key in HeaderRenderer.HARNESS_TOP_KEYS":
	# https://github.com/dmitry-ai/harness/issues/1207
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		# 2026-12-29
		# "Pre-warm lazy imports in borderline T68 and T113 duration tests":
		# https://github.com/dmitry-ai/harness/issues/1292
		d = self._TMP_ROOT / 't7'
		d.mkdir(parents=True, exist_ok=True)
		rf = d / '599.md'
		body = '# 1. Report\n\nEmergency Mode 𝗘 was revoked after deadlock recovery.  \n'
		meta = {'Emergency Mode': {'Bypassed Gates': ['EXEC-5-MAIN-CHECKOUT-GIT-GATE'], 'Epoch': 2, 'Status': 'revoked', 'Trigger': 'agent_cli'}, 'Journal': {'Step': [599]}, 'Project': {'Name': 'Demo', 'Path': 'C:/work/demo'}, 'Time': {'Response': '2026-12-29 03:01:18 UTC+3'}}
		rendered = HeaderRenderer(meta).render() + body
		parsed, clean = HeaderRenderer.extract_leading(rendered)
		self.assertIsNotNone(parsed)
		self.assertEqual(body, clean)
		self.assertEqual(body, HeaderRenderer.strip_leading(rendered))
		rf.write_text(rendered, encoding='utf-8', newline='\n')
		self.assertEqual({'decision': 'allow'}, dfh_evaluate_prepared_match({'prepared': {'response_file': str(rf)}}, body.rstrip('\n')))
	# 2026-12-30
	# "Register Freestyle Mode metadata key in HeaderRenderer.HARNESS_TOP_KEYS":
	# https://github.com/dmitry-ai/harness/issues/1306
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		d = self._TMP_ROOT / 't8'
		d.mkdir(parents=True, exist_ok=True)
		rf = d / '630.md'
		body = '# 1. Analysis\n\nFreestyle turn output.  \n'
		meta = {'Freestyle Mode': {'Epoch': 1, 'Reason': 'User /df--freestyle', 'Status': 'active', 'Trigger': 'slash_command'}, 'Journal': {'Step': [630]}, 'Project': {'Name': 'Demo', 'Path': 'C:/work/demo'}, 'Time': {'Response': '2026-12-30 03:30:00 UTC+3'}}
		rendered = HeaderRenderer(meta).render() + body
		parsed, clean = HeaderRenderer.extract_leading(rendered)
		self.assertIsNotNone(parsed)
		self.assertEqual('active', parsed['Freestyle Mode']['Status'])
		self.assertEqual(body, clean)
		self.assertEqual(body, HeaderRenderer.strip_leading(rendered))
		rf.write_text(rendered, encoding='utf-8', newline='\n')
		self.assertEqual({'decision': 'allow'}, dfh_evaluate_prepared_match({'prepared': {'response_file': str(rf)}}, body.rstrip('\n')))
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :meth:`T113._terminal_response()`
	# @used-by :meth:`T113.t3()`
	@classmethod
	def _doc5_body(cls, url: str) -> str:
		meta = f'```json\n{{\n\t"Issue": "{url}"\n}}\n```\n'
		mk = lambda n: f'## {n}.0 Metadata\n{meta}## {n}.1 Description\nBlocked at pivot escalation.  \n## {n}.2 Causes\nVerified conflict.  \n## {n}.3 Evidence\nLedger receipt.  \n## {n}.4 Solutions\nEscalate.  \n'
		return '# 1. Primary Problem\n' + mk(1) + '# 2. Culprit Analysis\n' + mk(2) + '# 3. Test Escape\n' + mk(3) + '# 4. Journal Integrity\n`verified_clean`: Journal consistent.  \n'
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :meth:`T113.t1()`
	# @used-by :meth:`T113.t3()`
	# @used-by :meth:`T113.t4()`
	# @used-by tests/101–120/113.py
	@classmethod
	def _seed_workspace(cls, root: Path, *, state: str='PIVOT_ESCALATION_READY', pivot_count: int=1, pivot_kind: str='STANDARD_PIVOT') -> None:
		arch = root / '\ua616/data/arch-reviews'
		arch.mkdir(parents=True, exist_ok=True)
		pivs = {'p1': {'pivot_kind': pivot_kind}} if 'TRUE_NORM_CONFLICT' == pivot_kind else {}
		entry = {'active_pivot_id': 'p1' if pivs else '', 'issue_url': cls._ISSUE_URL, 'pivot_count': pivot_count, 'state': state}
		(arch / 'index.json').write_text(json.dumps({'convergence_ledgers': {'k1': entry}, 'pivots': pivs}), encoding='utf-8')
		ev_dir = root / '\ua616/KB/Evidence/GitHub/dmitry-ai__demo-repo'
		ev_dir.mkdir(parents=True, exist_ok=True)
		(ev_dir / 'issue-1165.json').write_text(json.dumps({'html_url': cls._ISSUE_URL, 'number': 1165, 'repo': cls._REPO_SLUG, 'state': 'open', 'body': '## Problem\nParent issue.\n'}), encoding='utf-8')
		cont = root / '\ua616/data/continuation.md'
		cont.parent.mkdir(parents=True, exist_ok=True)
		(root / '\ua616/data/turns').mkdir(parents=True, exist_ok=True)
		cont.write_text(f'# Active Blocker\nBlocked on {cls._ISSUE_URL} after pivot escalation.\n', encoding='utf-8')
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :meth:`T113.t1()`
	# @used-by :meth:`T113.t2()`
	# @used-by :meth:`T113.t3()`
	# @used-by :meth:`T113.t4()`
	# @used-by :meth:`T113.t5()`
	# @used-by tests/101–120/113.py
	@classmethod
	def _terminal_response(cls, trigger: str='PIVOT_ESCALATION_READY', body: str | None=None) -> str:
		banner = f'{BlockedEscalationBannerSpecification.UNFINISHED_BORDER}\n{BlockedEscalationBannerSpecification.UNFINISHED_LINE_2}\n{BlockedEscalationBannerSpecification.UNFINISHED_BORDER}\n'
		passport = f'Scope: {cls._REPO_SLUG}#1165\nTrigger: {trigger}\nState: pivot_count=1; independent siblings closed\n\n'
		return banner + passport + (cls._doc5_body(cls._ISSUE_URL) if None is body else body)
# 2026-12-29
# "Pre-warm lazy imports in borderline T68 and T113 duration tests":
# https://github.com/dmitry-ai/harness/issues/1292
T113._T5_ROOT = T113._TMP_ROOT / 't5'
T113._seed_workspace(T113._T5_ROOT, state='PIVOT_ESCALATION_READY', pivot_count=1)
bops.dfh_blocked_report_issues(dfh_project_paths(T113._T5_ROOT, exact_root=True), T113._terminal_response('PIVOT_ESCALATION_READY'), workflow_exists=False, is_finalized=False, turn_state={})
if '__main__' == __name__:
	unittest.main()
