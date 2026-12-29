# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Arch.StrategistTracePolicy import StrategistTracePolicy
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.Checks.Doc4HeadingNumberingCheck import Doc4HeadingNumberingCheck
from Df.Harness.Aspect.Checks.Doc5CliHygieneCheck import Doc5CliHygieneCheck
from Df.Harness.Aspect.Checks.File6ScatterBannerCheck import File6ScatterBannerCheck
from Df.Harness.Aspect.GateEngine import GateEngine
from Df.Harness.Aspect.Polarity import Polarity
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Grounding.DfAnalysisValidator import DfAnalysisValidator
from Df.Harness.Grounding.HeadingTreeParser import HeadingTreeParser
from Df.Harness.Issue.Linter import Linter
from Df.Harness.Platform.Antigravity.ExecutorMetadataReader import ExecutorMetadataReader as AgReader
from Df.Harness.Platform.Codex.ExecutorMetadataReader import ExecutorMetadataReader as CxReader
from Df.Harness.Platform.OpenCode.ExecutorMetadataReader import ExecutorMetadataReader as OcReader
from Df.Harness.Policy.PolicyCircuitBreaker import PolicyCircuitBreaker
# 2026-12-29
# "Direct turn-begin PolicyPromptBuilder to proactively match adopted referenced specs":
# https://github.com/dmitry-ai/harness/issues/1257
from Df.Harness.Policy.PolicyPromptBuilder import PolicyPromptBuilder
from Df.Harness.Policy.TurnPolicyRepository import TurnPolicyRepository
from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
from Df.Harness.lib.request_binding import dfh_review_project_id
import importlib.util
import json
# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
import markdown_it
import sys
import tempfile
import unittest
import uuid
# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
class T25(unittest.TestCase):
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		expected = frozenset({'doc2.hypotheses', 'doc3.methods', 'doc4.heading_numbering', 'doc5.cli_hygiene', 'doc5.schema', 'doc5.verbatim_desc', 'exec5.problem_issue', 'file6.scatter_banner'})
		self.assertEqual(expected, AspectCatalog.DF_ANALYSIS_ASPECT_IDS)
		lazy = ('Df.Harness.Aspect.Checks.File6ScatterBannerCheck', 'Df.Harness.Aspect.Checks.Doc5CliHygieneCheck', 'Df.Harness.Aspect.Checks.Doc4HeadingNumberingCheck')
		saved = {m: sys.modules.pop(m, None) for m in lazy}
		try:
			reg = AspectCatalog.build_registry()
			self.assertTrue(all((m not in sys.modules for m in lazy)))
			spec_sc = reg.get('file6.scatter_banner')
			self.assertIsNotNone(spec_sc)
			# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
			self.assertEqual(Polarity.DEFAULT_ENFORCED, spec_sc.polarity)
			self.assertTrue(spec_sc.waivable)
			self.assertIn('file6.scatter_banner', reg.waivable_ids())
		finally:
			for m, mod in saved.items():
				if None is not mod:
					sys.modules[m] = mod
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		eng = GateEngine(AspectCatalog.sub_registry(('doc4.heading_numbering', 'doc5.cli_hygiene', 'file6.scatter_banner')))
		bad_scatter = '# Recommendation 1\nStore cache files in `%TEMP%/cache` outside the project root.\n'
		pol_try = TurnAspectPolicy.from_dict({'effective': {'grants': {'doc4.heading_numbering': ['chat_reply']}}, 'policy_sha256': 's-885'})
		tgt, ctx = StageAdapter.for_answer_prepare(bad_scatter, surface='chat_reply', policy=pol_try)
		dec = eng.evaluate(Stage.ANSWER_PREPARE, tgt, ctx)
		self.assertEqual(('deny', ['file6.scatter_banner']), (dec['decision'], [v.aspect_id for v in dec['violations']]))
		# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
		pol_both = TurnAspectPolicy.from_dict({'effective': {'grants': {'doc4.heading_numbering': ['chat_reply'], 'file6.scatter_banner': ['chat_reply']}}, 'policy_sha256': 's-886'})
		self.assertEqual('allow', eng.evaluate(Stage.ANSWER_PREPARE, tgt, ctx, policy=pol_both)['decision'])
		self.assertTrue(bool(File6ScatterBannerCheck().evaluate(ctx)) and bool(Doc4HeadingNumberingCheck().evaluate(ctx)))
		meta = json.dumps({'Issue': None, 'Project': 'demo', 'Time': '2026-12-24T12:00:00+03:00'}, indent='\t')
		prob_no_hyg = f'# 1. Primary\n## 1.0. Metadata\n```json\n{meta}\n```\n'
		_, ctx_hyg = StageAdapter.for_answer_prepare(prob_no_hyg, extra={'mode': 'problem', 'turn_context': {'cli_failures': [{'detail': 'git failed', 'kind': 'exit_nonzero'}]}})
		self.assertTrue(any(('COMMAND_HYGIENE_REQUIRED' in v.message for v in Doc5CliHygieneCheck().evaluate(ctx_hyg))))
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		doc = '# Unnumbered Heading\n## Recommendation 1\nMove working logs to `%TEMP%/logs`.\n'
		orig, calls = (HeadingTreeParser.parse, [0])
		with patch.object(HeadingTreeParser, 'parse', lambda s: (calls.__setitem__(0, calls[0] + 1) or orig(s))):
			errs_all, tel = DfAnalysisValidator(doc, mode='auto').validate_with_telemetry()
		self.assertEqual('none', tel['mode'])
		self.assertTrue(any(('HEADING_ID_MISSING' in e for e in errs_all)) and any(('FILE-6' in e for e in errs_all)))
		self.assertEqual([], DfAnalysisValidator(doc, mode='auto').validate(include_scatter_banner=False, include_heading_numbering=False))
		# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
		errs_pol = DfAnalysisValidator(doc, mode='auto', turn_context={'aspect_policy': {'effective': {'grants': {'doc4.heading_numbering': ['chat_reply']}}, 'policy_sha256': 's-2'}}).validate()
		self.assertTrue((not any(('HEADING_ID_MISSING' in e for e in errs_pol))) and any(('FILE-6' in e for e in errs_pol)))
		self.assertEqual([], DfAnalysisValidator('# Unnumbered\nSome text.\n', mode='auto', turn_context={'aspect_policy': TurnAspectPolicy.from_dict({'effective': {'grants': {'doc4.heading_numbering': ['chat_reply']}}, 'policy_sha256': 's-obj'})}).validate())
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tdir, cid, tk = (root / '\ua616/data/turns', '88500000-1111-4222-8333-444444444444', 'tk-885')
			tdir.mkdir(parents=True)
			(tdir / f'{tk}.json').write_text(json.dumps({'conversation_id': cid, 'key': tk, 'status': 'open'}), encoding='utf-8')
			TurnPolicyRepository.write_policy(tdir, tk, {'effective': {'grants': {'doc4.heading_numbering': ['chat_reply']}}, 'policy_sha256': 's-disk'}, conversation_id=cid)
			self.assertEqual([], DfAnalysisValidator('# Unnumbered\nSome text.\n', mode='auto', turn_context={'native': {'conversation_id': cid}, 'root': root, 'turn': {'conversation_id': cid, 'key': tk}}).validate())
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		linter = Linter()
		clean = (
			'## Summary\n'
			'Commit [64c99e48](https://github.com/dmitry-ai/harness/commit/64c99e48) ([#880](https://github.com/dmitry-ai/harness/issues/880)) and bare https://github.com/dmitry-ai/harness/issues/886 or Commit 64c99e48.\n'
			'Template `https://github.com/<owner>/<repo>/issues/<N>` and command `curl https://example.com` and [`https://github.com/dmitry-ai/harness/issues/887`](https://github.com/dmitry-ai/harness/issues/887) and [commit `64c99e48`][c1] stay allowed.\n'
			'Ellipsis `https://...` stays allowed.\n'
			'````md\n```text\nCommit `64c99e48` (`https://example.com`)\n```\n````\n'
			'~~~text\nCommit `64c99e48` (`https://example.com`)\n~~~\n'
		)
		self.assertEqual([], linter.lint(clean, check_structure_policy=False))
		codes_both = {e['code'] for e in linter.lint('Commit `64c99e48` (`https://github.com/dmitry-ai/harness/issues/880`) broke it.\n', check_structure_policy=False)}
		self.assertTrue({'BACKTICKED_COMMIT_SHA', 'BACKTICKED_URL'}.issubset(codes_both))
		codes_between = {e['code'] for e in linter.lint('Inline `` ``` `` mention, then **Commit:** `64c99e48` and `HTTPS://Example.com/x`, then `` ``` ``.\n', check_structure_policy=False)}
		self.assertTrue({'BACKTICKED_COMMIT_SHA', 'BACKTICKED_URL'}.issubset(codes_between))
		for sample in ('- Commit: `290cd2998b14aaaa9978742ab83041fb830ea321`\n\u041a\u043e\u043c\u043c\u0438\u0442 `abcdef1` \u0441\u043b\u043e\u043c\u0430\u043b.\n', 'See commit SHA `abcdef1`.\n', 'Commits `64c99e48` and `abcdef1`.\n'):
			self.assertIn('BACKTICKED_COMMIT_SHA', {e['code'] for e in linter.lint(sample, check_structure_policy=False)}, sample)
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		self.assertIsNone(importlib.util.find_spec('Df.Harness.Policy.SubagentPolicyVerifierAdapter'))
		self.assertIsNone(importlib.util.find_spec('Df.Harness.Policy.PolicyVerifierPort'))
		self.assertFalse(hasattr(StrategistTracePolicy, 'ROLE_POLICY'))
		self.assertFalse(hasattr(StrategistTracePolicy, 'is_policy'))
		self.assertEqual('AA', StrategistTracePolicy.infer_role({'agent_name': 'policy-verifier'}))
		self.assertEqual('upwork_review_input', StrategistTracePolicy.receipt_key('POLICY'))
		self.assertFalse(StrategistTracePolicy.package_stem_matches_sha('policy-0123456789ab', '0123456789abcdef' * 4))
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			bare = root / 'bare-repo'
			(bare / '.git').mkdir(parents=True)
			with self.assertRaises(ValueError):
				dfh_review_project_id(bare, role='POLICY')
			for cls, kw in ((AgReader, {'backend': root / 'ag'}), (CxReader, {'backend': root / 'cx'}), (OcReader, {'backend': root / 'oc/opencode.db'})):
				with self.assertRaisesRegex(ValueError, 'Unknown executor role'):
					cls(root, str(uuid.uuid4()), role='POLICY', parent_id=str(uuid.uuid4()), **kw).run()
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		key1 = PolicyCircuitBreaker.compute_key('req-1', 'clar-1', 'reg-1')
		self.assertEqual(64, len(key1))
		first = PolicyCircuitBreaker.check(None, requests_sha256='req-1', clarifications_sha256='clar-1', registry_version='reg-1')
		self.assertTrue(first['allowed'] and (not first['cached']))
		existing = {'circuit_key': key1, 'policy_sha256': 'pol-sha-1', 'policy_verification_required': False}
		dup = PolicyCircuitBreaker.check(existing, requests_sha256='req-1', clarifications_sha256='clar-1', registry_version='reg-1')
		self.assertTrue((not dup['allowed']) and dup['cached'] and 'pol-sha-1' == dup['policy_sha256'])
		self.assertTrue(PolicyCircuitBreaker.check({**existing, 'policy_verification_required': True}, requests_sha256='req-1', clarifications_sha256='clar-1', registry_version='reg-1')['allowed'])
		self.assertTrue(PolicyCircuitBreaker.check(existing, requests_sha256='req-2', clarifications_sha256='clar-1', registry_version='reg-1')['allowed'])
		self.assertTrue(PolicyCircuitBreaker.check(existing, requests_sha256='req-1', clarifications_sha256='clar-2', registry_version='reg-1')['allowed'])
		self.assertTrue(PolicyCircuitBreaker.check(existing, requests_sha256='req-1', clarifications_sha256='clar-1', registry_version='reg-2')['allowed'])
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			fp = repo / 'scripts/Df/Harness/Policy/Small.py'
			fp.parent.mkdir(parents=True)
			fp.write_text('def ok() -> int:\n\treturn 1\n', encoding='utf-8')
			self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(repo, ['scripts/Df/Harness/Policy/Small.py']))
	# 2026-12-29
	# "Direct turn-begin PolicyPromptBuilder to proactively match adopted referenced specs":
	# https://github.com/dmitry-ai/harness/issues/1257
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		hdr = PolicyPromptBuilder.build(AspectCatalog.build_registry(), [{'native_step': 1, 'text': 'apply ꙮ.20.4.1'}])['prompt'].split('INPUT_JSON:\n', 1)[0]
		self.assertIn('proactively compare', hdr)
		self.assertIn('referenced_journal_specs', hdr)
		self.assertIn('waivable_aspects', hdr)