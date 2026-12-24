# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Switch DfAnalysisValidator facade onto GateEngine with remaining analysis checks": https://github.com/dmitry-ai/harness/issues/885
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import json
import sys
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.GateEngine import GateEngine
from Df.Harness.Aspect.Polarity import Polarity
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Grounding.DfAnalysisValidator import DfAnalysisValidator
from Df.Harness.Grounding.HeadingTreeParser import HeadingTreeParser
class DfAnalysisGateEngineTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_aspect_catalog_registers_all_eight_df_analysis_specs_lazily(self) -> None:
		from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
		expected = frozenset({'doc2.hypotheses', 'doc3.methods', 'doc4.heading_numbering', 'doc5.cli_hygiene', 'doc5.schema', 'doc5.verbatim_desc', 'exec5.problem_issue', 'file6.scatter_banner'})
		self.assertEqual(expected, AspectCatalog.DF_ANALYSIS_ASPECT_IDS)
		for mod in list(sys.modules):
			if mod in ('Df.Harness.Aspect.Checks.File6ScatterBannerCheck', 'Df.Harness.Aspect.Checks.Doc5CliHygieneCheck', 'Df.Harness.Aspect.Checks.Doc4HeadingNumberingCheck'):
				sys.modules.pop(mod, None)
		reg = AspectCatalog.build_registry()
		self.assertNotIn('Df.Harness.Aspect.Checks.File6ScatterBannerCheck', sys.modules)
		self.assertNotIn('Df.Harness.Aspect.Checks.Doc5CliHygieneCheck', sys.modules)
		self.assertNotIn('Df.Harness.Aspect.Checks.Doc4HeadingNumberingCheck', sys.modules)
		spec_sc = reg.get('file6.scatter_banner')
		self.assertIsNotNone(spec_sc)
		self.assertEqual(Polarity.HARD_INVARIANT, spec_sc.polarity)
		self.assertFalse(spec_sc.waivable)
		self.assertNotIn('file6.scatter_banner', reg.waivable_ids())
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(WT_ROOT, ('scripts/Df/Harness/Aspect/AspectCatalog.py',)))
	# @used-by :mod:`unittest`
	def test_02_scatter_banner_cli_hygiene_and_heading_numbering_checks_share_heading_tree(self) -> None:
		from Df.Harness.Aspect.Checks.Doc4HeadingNumberingCheck import Doc4HeadingNumberingCheck
		from Df.Harness.Aspect.Checks.Doc5CliHygieneCheck import Doc5CliHygieneCheck
		from Df.Harness.Aspect.Checks.File6ScatterBannerCheck import File6ScatterBannerCheck
		eng = GateEngine(AspectCatalog.sub_registry(('doc4.heading_numbering', 'doc5.cli_hygiene', 'file6.scatter_banner')))
		bad_scatter = '# Recommendation 1\nStore cache files in `%TEMP%/cache` outside the project root.\n'
		pol_try = TurnAspectPolicy.from_dict({'effective': {'grants': {'doc4.heading_numbering': ['chat_reply'], 'file6.scatter_banner': ['chat_reply']}}, 'policy_sha256': 's-885'})
		tgt, ctx = StageAdapter.for_answer_prepare(bad_scatter, surface='chat_reply', policy=pol_try)
		dec = eng.evaluate(Stage.ANSWER_PREPARE, tgt, ctx)
		self.assertEqual('deny', dec['decision'])
		self.assertEqual(['file6.scatter_banner'], [v.aspect_id for v in dec['violations']])
		self.assertTrue(bool(File6ScatterBannerCheck().evaluate(ctx)))
		self.assertTrue(bool(Doc4HeadingNumberingCheck().evaluate(ctx)))
		meta = json.dumps({'Issue': None, 'Project': 'demo', 'Time': '2026-12-24T12:00:00+03:00'}, indent='\t')
		prob_no_hyg = f'# 1. Primary\n## 1.0. Metadata\n```json\n{meta}\n```\n'
		_, ctx_hyg = StageAdapter.for_answer_prepare(prob_no_hyg, extra={'mode': 'problem', 'turn_context': {'cli_failures': [{'detail': 'git failed', 'kind': 'exit_nonzero'}]}})
		hyg_viols = Doc5CliHygieneCheck().evaluate(ctx_hyg)
		self.assertTrue(any('COMMAND_HYGIENE_REQUIRED' in v.message for v in hyg_viols), hyg_viols)
	# @used-by :mod:`unittest`
	def test_03_df_analysis_validator_facade_delegates_to_gate_engine_with_flags_and_telemetry(self) -> None:
		doc = '# Unnumbered Heading\n## Recommendation 1\nMove working logs to `%TEMP%/logs`.\n'
		orig_parse = HeadingTreeParser.parse
		calls = {'n': 0}
		# @used-by :meth:`DfAnalysisGateEngineTests.test_03_df_analysis_validator_facade_delegates_to_gate_engine_with_flags_and_telemetry()`
		def _count_parse(self_obj):
			calls['n'] += 1
			return orig_parse(self_obj)
		with patch.object(HeadingTreeParser, 'parse', _count_parse):
			errs_all, tel = DfAnalysisValidator(doc, mode='auto').validate_with_telemetry()
		self.assertEqual('none', tel['mode'])
		self.assertTrue(any('HEADING_ID_MISSING' in e for e in errs_all), errs_all)
		self.assertTrue(any('FILE-6' in e for e in errs_all), errs_all)
		self.assertEqual([], DfAnalysisValidator(doc, mode='auto').validate(include_scatter_banner=False, include_heading_numbering=False))
		pol_doc = {'effective': {'grants': {'doc4.heading_numbering': ['chat_reply'], 'file6.scatter_banner': ['chat_reply']}}, 'policy_sha256': 's-885-2'}
		errs_pol = DfAnalysisValidator(doc, mode='auto', turn_context={'aspect_policy': pol_doc}).validate()
		self.assertFalse(any('HEADING_ID_MISSING' in e for e in errs_pol), errs_pol)
		self.assertTrue(any('FILE-6' in e for e in errs_pol), errs_pol)
	# @used-by :mod:`unittest`
	def test_04_df_analysis_validator_resolves_policy_instances_and_persisted_repo(self) -> None:
		from Df.Harness.Policy.TurnPolicyRepository import TurnPolicyRepository
		import tempfile
		doc = '# Unnumbered Heading\nSome text.\n'
		pol_obj = TurnAspectPolicy.from_dict({'effective': {'grants': {'doc4.heading_numbering': ['chat_reply']}}, 'policy_sha256': 's-obj'})
		self.assertEqual([], DfAnalysisValidator(doc, mode='auto', turn_context={'aspect_policy': pol_obj}).validate())
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tdir = root / '\ua616/data/turns'
			tdir.mkdir(parents=True)
			cid, tk = ('88500000-1111-4222-8333-444444444444', 'tk-885')
			(tdir / f'{tk}.json').write_text(json.dumps({'conversation_id': cid, 'key': tk, 'status': 'open'}), encoding='utf-8')
			TurnPolicyRepository.write_policy(tdir, tk, {'effective': {'grants': {'doc4.heading_numbering': ['chat_reply']}}, 'policy_sha256': 's-disk'}, conversation_id=cid)
			self.assertEqual([], DfAnalysisValidator(doc, mode='auto', turn_context={'native': {'conversation_id': cid}, 'root': root, 'turn': {'conversation_id': cid, 'key': tk}}).validate())
if '__main__' == __name__:
	unittest.main()