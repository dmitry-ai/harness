# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Implement HeadingTreeProvider and five atomic DfAnalysis aspect checks": https://github.com/dmitry-ai/harness/issues/883
from __future__ import annotations
from pathlib import Path
import json
import sys
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Grounding.DfAnalysisValidator import DfAnalysisValidator
# @used-by :meth:`DfAnalysisAspectChecksTests.test_01_stage_context_heading_tree_is_lazy_and_memoized()`
# @used-by :meth:`DfAnalysisAspectChecksTests.test_02_doc5_schema_and_verbatim_desc_checks_enforce_standalone_and_mixed_rules()`
# @used-by :meth:`DfAnalysisAspectChecksTests.test_03_doc2_hypotheses_and_doc3_methods_checks_share_telemetry_and_regimes()`
# @used-by :meth:`DfAnalysisAspectChecksTests.test_04_exec5_problem_issue_check_validates_metadata_issue_entries()`
# @used-by :meth:`DfAnalysisAspectChecksTests.test_05_parity_with_legacy_df_analysis_validator_across_modes()`
def _make_ctx(text: str, *, mode: str='auto', requests: tuple=(), turn_context: dict | None=None) -> StageContext:
	_, ctx = StageAdapter.for_answer_prepare(text, extra={'mode': mode, 'requests': requests, 'turn_context': turn_context or {}})
	return ctx
# @used-by :meth:`DfAnalysisAspectChecksTests.test_02_doc5_schema_and_verbatim_desc_checks_enforce_standalone_and_mixed_rules()`
# @used-by :meth:`DfAnalysisAspectChecksTests.test_04_exec5_problem_issue_check_validates_metadata_issue_entries()`
# @used-by :meth:`DfAnalysisAspectChecksTests.test_05_parity_with_legacy_df_analysis_validator_across_modes()`
def _valid_standalone_clean_doc(source_project: str='local-non-git-tool') -> str:
	meta = json.dumps({'Issue': None, 'Project': 'demo', 'Source Project': source_project, 'Time': '2026-12-24T12:00:00+03:00'}, indent='\t')
	tracks = ('Primary Problem', 'Culprit & Provenance Analysis', 'Test & Verification Escape Analysis', 'Journal & Reporting Integrity')
	parts = []
	for idx, title in enumerate(tracks, 1):
		parts.append(
			f'# {idx}. {title}\n'
			f'## {idx}.0. Metadata\n'
			f'```json\n{meta}\n```\n'
			f'## {idx}.1. Problem Description\n'
			f'Observed verbatim diagnostic output: `exit_code=0 verified_clean track={idx}`.\n'
			f'## {idx}.2. Root Cause Analysis\n'
			'Regime: verified_clean\n'
			'No active defects were found after direct inspection.\n'
			f'## {idx}.3. Source Project Attribution\n'
			f'Owning project is `{source_project}`.\n'
			f'## {idx}.4. Systemic Solutions\n'
			'Mode: no_remediation_required\n'
			'No code changes are required because verification passed cleanly.\n'
		)
	return ''.join(parts)
class DfAnalysisAspectChecksTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_stage_context_heading_tree_is_lazy_and_memoized(self) -> None:
		from Df.Harness.Aspect.Providers.HeadingTreeProvider import HeadingTreeProvider
		from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
		ctx = _make_ctx('# 1. Summary\nPlain text without problem blocks.\n')
		ht1 = ctx.heading_tree()
		ht2 = ctx.heading_tree()
		self.assertIsInstance(ht1, HeadingTreeProvider)
		self.assertIs(ht1, ht2)
		self.assertEqual('none', ht1.eff_mode)
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(WT_ROOT, ('scripts/Df/Harness/Aspect/StageContext.py',)))
		_, ctx_flat = StageAdapter.for_answer_prepare('# 1. Summary\nBroken run.\n', extra={'bug_report_signal': True, 'cli_failures': ['exit 1'], 'project_root': str(WT_ROOT), 'turn_context': {}})
		ht_flat = ctx_flat.heading_tree()
		self.assertEqual('problem', ht_flat.eff_mode)
		self.assertEqual(str(WT_ROOT), ht_flat.turn_context.get('root'))
		self.assertEqual(['exit 1'], ht_flat.turn_context.get('cli_failures'))
		_, ctx_repo = StageAdapter.for_git_staged('docs/a.md', '# 1. Ok\n', repo_root=str(WT_ROOT))
		self.assertEqual(str(WT_ROOT), ctx_repo.heading_tree().turn_context.get('root'))
	# @used-by :mod:`unittest`
	def test_02_doc5_schema_and_verbatim_desc_checks_enforce_standalone_and_mixed_rules(self) -> None:
		from Df.Harness.Aspect.Checks.Doc5SchemaCheck import Doc5SchemaCheck
		from Df.Harness.Aspect.Checks.Doc5VerbatimDescCheck import Doc5VerbatimDescCheck
		bad = (
			'# 1. Primary Problem\n'
			'## 1.0. Metadata\n'
			'No json fence here.\n'
			'## 1.1. Problem Description\n'
			'Too short.\n'
			'## 1.2. Root Cause Analysis\n'
			'Regime: verified_clean\n'
			'## 1.3. Source Project Attribution\n'
			'Short\n'
		)
		ctx_bad = _make_ctx(bad, mode='problem')
		s_msgs = [v.message for v in Doc5SchemaCheck().evaluate(ctx_bad)]
		d_msgs = [v.message for v in Doc5VerbatimDescCheck().evaluate(ctx_bad)]
		self.assertTrue(any('missing required section ## 4' in m for m in s_msgs), s_msgs)
		self.assertTrue(any('fenced ```json metadata block' in m for m in s_msgs), s_msgs)
		self.assertTrue(any('verbatim diagnostic messages' in m for m in d_msgs), d_msgs)
		self.assertTrue(any('Section ## 3' in m for m in d_msgs), d_msgs)
		ctx_ok = _make_ctx(_valid_standalone_clean_doc(), mode='problem')
		self.assertEqual((), Doc5SchemaCheck().evaluate(ctx_ok))
		self.assertEqual((), Doc5VerbatimDescCheck().evaluate(ctx_ok))
	# @used-by :mod:`unittest`
	def test_03_doc2_hypotheses_and_doc3_methods_checks_share_telemetry_and_regimes(self) -> None:
		from Df.Harness.Aspect.Checks.Doc2HypothesesCheck import Doc2HypothesesCheck
		from Df.Harness.Aspect.Checks.Doc3MethodsCheck import Doc3MethodsCheck
		ctx_empty = _make_ctx('# 1. Summary\nNo hypotheses or methods here.\n', mode='general', requests=('/df-analysis check this',))
		h_viols = Doc2HypothesesCheck().evaluate(ctx_empty)
		self.assertTrue(any('must present evaluated hypotheses' in v.message for v in h_viols), h_viols)
		doc_bad_m = (
			'# 1. Analysis\n'
			'## 1.1. Hypotheses\n'
			'### H-1: Stale cache\n'
			'- **Status:** hypothesis\n'
			'- **Essence:** stale cache\n'
			'- **For:** log\n'
			'- **Against:** unverified\n'
			'- **Expert plausibility:** 60%\n'
			'## 1.2. Methods\n'
			'### M-1: Decoy fix\n'
			'- **Status:** rejected\n'
			'- **Target Cause:** H-1\n'
			'- **Essence:** decoy\n'
			'- **For:** fast\n'
			'- **Against:** broken\n'
			'- **Score:** 20%\n'
		)
		ctx_m_only = _make_ctx(doc_bad_m, mode='general')
		m_viols = Doc3MethodsCheck().evaluate(ctx_m_only)
		self.assertTrue(bool(m_viols))
		ctx_both = _make_ctx(doc_bad_m, mode='general')
		from Df.Harness.Aspect.Providers.HeadingTreeProvider import HeadingTreeProvider
		ht = HeadingTreeProvider.for_context(ctx_both)
		Doc2HypothesesCheck().evaluate(ctx_both)
		Doc3MethodsCheck().evaluate(ctx_both)
		tel1 = ht.finalize_telemetry()
		Doc2HypothesesCheck().evaluate(ctx_both)
		tel2 = ht.finalize_telemetry()
		self.assertEqual(1, tel1['hypothesis_count'])
		self.assertEqual(1, tel1['method_count'])
		self.assertEqual(tel1, tel2)
	# @used-by :mod:`unittest`
	def test_04_exec5_problem_issue_check_validates_metadata_issue_entries(self) -> None:
		from Df.Harness.Aspect.Checks.Exec5ProblemIssueCheck import Exec5ProblemIssueCheck
		ctx_ok = _make_ctx(_valid_standalone_clean_doc('local-non-git-tool'), mode='problem')
		self.assertEqual((), Exec5ProblemIssueCheck().evaluate(ctx_ok))
		bad_meta = json.dumps({'Issue': 'not-a-github-url', 'Project': 'demo', 'Source Project': 'dmitry-ai/harness', 'Time': '2026-12-24T12:00:00+03:00'}, indent='\t')
		bad_doc = _valid_standalone_clean_doc('dmitry-ai/harness').replace(json.dumps({'Issue': None, 'Project': 'demo', 'Source Project': 'dmitry-ai/harness', 'Time': '2026-12-24T12:00:00+03:00'}, indent='\t'), bad_meta)
		ctx_bad = _make_ctx(bad_doc, mode='problem')
		viols = Exec5ProblemIssueCheck().evaluate(ctx_bad)
		self.assertTrue(bool(viols))
		self.assertTrue(all('exec5.problem_issue' == v.aspect_id for v in viols))
	# @used-by :mod:`unittest`
	def test_05_parity_with_legacy_df_analysis_validator_across_modes(self) -> None:
		from Df.Harness.Aspect.Checks.Doc2HypothesesCheck import Doc2HypothesesCheck
		from Df.Harness.Aspect.Checks.Doc3MethodsCheck import Doc3MethodsCheck
		from Df.Harness.Aspect.Checks.Doc5SchemaCheck import Doc5SchemaCheck
		from Df.Harness.Aspect.Checks.Doc5VerbatimDescCheck import Doc5VerbatimDescCheck
		from Df.Harness.Aspect.Checks.Exec5ProblemIssueCheck import Exec5ProblemIssueCheck
		checks = (Doc5SchemaCheck(), Doc5VerbatimDescCheck(), Doc2HypothesesCheck(), Doc3MethodsCheck(), Exec5ProblemIssueCheck())
		for doc, mode in ((_valid_standalone_clean_doc(), 'problem'), ('# 1. Analysis\nNo items.\n', 'general')):
			reqs = ('/df-analysis run',) if 'general' == mode else ()
			leg_errs, leg_tel = DfAnalysisValidator(doc, requests=reqs, mode=mode).validate_with_telemetry(include_scatter_banner=False, include_heading_numbering=False)
			ctx = _make_ctx(doc, mode=mode, requests=reqs)
			new_errs = [v.message for chk in checks for v in chk.evaluate(ctx)]
			self.assertEqual(sorted(leg_errs), sorted(new_errs))
			self.assertEqual(leg_tel, ctx.heading_tree().finalize_telemetry())
if '__main__' == __name__:
	unittest.main()