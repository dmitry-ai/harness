# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.GateEngine import GateEngine
from Df.Harness.Aspect.HarnessGateSpecs import HarnessGateSpecs
from Df.Harness.Aspect.Polarity import Polarity
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Issue.IssueAtomicityVerifier import IssueAtomicityVerifier
from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
import json
import sys
import tempfile
import unittest
# 2026-12-27 "Implement IssueAtomicityVerifier and register exec5.issue_atomic_scope in AspectCatalog": https://github.com/dmitry-ai/harness/issues/1051
# @used-by :mod:`unittest`
class T77(unittest.TestCase):
	# 2026-12-27 "Implement IssueAtomicityVerifier and register exec5.issue_atomic_scope in AspectCatalog": https://github.com/dmitry-ai/harness/issues/1051
	# @used-by :meth:`T77.t2()`
	# @used-by :meth:`T77.t3()`
	# @used-by :meth:`T77.t5()`
	@staticmethod
	def _fake_extractor(atomic: bool, calls: list[str], tasks: list[str] | None=None):
		# @used-by :meth:`T77._fake_extractor()`
		def _extract(prompt: str, *, timeout: float=12.0) -> dict:
			calls.append(prompt)
			sha = next((ln.split(':', 1)[1].strip() for ln in prompt.splitlines() if ln.startswith('package_sha256:')), '')
			pay = {'atomic': atomic, 'detected_tasks': list(tasks or ()), 'package_sha256': sha, 'rationale': 'checked', 'schema_version': 1}
			return {'latency_ms': 1, 'model': 'test', 'platform': 'antigravity', 'raw_text': json.dumps(pay)}
		return type('_Ext', (), {'extract': staticmethod(_extract)})()
	# 2026-12-27 "Implement IssueAtomicityVerifier and register exec5.issue_atomic_scope in AspectCatalog": https://github.com/dmitry-ai/harness/issues/1051
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertEqual(frozenset({'exec5.issue_atomic_scope'}), AspectCatalog.ISSUE_SCOPE_ASPECT_IDS)
		self.assertEqual(('exec5.issue_atomic_scope', 'gate.arch_audit'), HarnessGateSpecs.aspect_ids_for_staged('diff_plane_purity'))
		mod = 'Df.Harness.Aspect.Checks.Exec5IssueAtomicScopeCheck'
		saved = sys.modules.pop(mod, None)
		try:
			reg = AspectCatalog.build_registry()
			self.assertNotIn(mod, sys.modules)
			spec = reg.get('exec5.issue_atomic_scope')
			self.assertIsNotNone(spec)
			self.assertEqual((Polarity.DEFAULT_ENFORCED, True, 'conversation', frozenset({Stage.ANSWER_PREPARE})), (spec.polarity, spec.waivable, spec.default_lifetime, spec.stages))
		finally:
			if None is not saved:
				sys.modules[mod] = saved
		repo_root = Path(__file__).resolve().parents[2]
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(repo_root, ['scripts/Df/Harness/Aspect/AspectCatalog.py', 'scripts/Df/Harness/Aspect/HarnessGateSpecs.py']))
	# 2026-12-27 "Implement IssueAtomicityVerifier and register exec5.issue_atomic_scope in AspectCatalog": https://github.com/dmitry-ai/harness/issues/1051
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		IssueAtomicityVerifier.clear_cache()
		body = 'Scope Kind: `executable_code`\nTarget Slice: `scripts/a.py`\nAcceptance Invariant: Validates the single parser contract cleanly.'
		prefixed = '```json\n{\n\t"Time": "2026-12-27T11:00:00+03:00",\n\t"Issue": "https://github.com/acme/demo/issues/1",\n\t"Project": {\n\t\t"Path": "C:/work/demo"\n\t}\n}\n```\n\n' + body
		self.assertEqual(IssueAtomicityVerifier.build_prompt('Fix parser', body)['package_sha256'], IssueAtomicityVerifier.build_prompt('Fix parser', prefixed)['package_sha256'])
		calls: list[str] = []
		ext = self._fake_extractor(False, calls, tasks=['Fix parser', 'Rewrite renderer'])
		v1 = IssueAtomicityVerifier.check_violations('Fix parser and rewrite renderer', body, {'extractor': ext})
		v2 = IssueAtomicityVerifier.check_violations('Fix parser and rewrite renderer', prefixed, {'extractor': ext})
		self.assertEqual((1, 1, 'BUNDLED_CONCERNS_DETECTED'), (len(calls), len(v1), v1[0]['code']))
		self.assertEqual(v1, v2)
		self.assertEqual([], IssueAtomicityVerifier.check_violations('Implement encode and decode helpers', body, {'extractor': self._fake_extractor(True, calls)}))
	# 2026-12-27 "Implement IssueAtomicityVerifier and register exec5.issue_atomic_scope in AspectCatalog": https://github.com/dmitry-ai/harness/issues/1051
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		IssueAtomicityVerifier.clear_cache()
		body = 'Scope Kind: `executable_code`\nTarget Slice: `scripts/a.py`\nAcceptance Invariant: Validates the disk cache read and write modes.'
		with tempfile.TemporaryDirectory() as td:
			tdir = Path(td) / '\ua616/data/turns'
			tdir.mkdir(parents=True)
			calls: list[str] = []
			ext = self._fake_extractor(False, calls, tasks=['Task A', 'Task B'])
			res_ro = IssueAtomicityVerifier.verify('Task A and Task B', body, {'allow_disk_write': False, 'extractor': ext, 'turn_key': 'tk1', 'turns_dir': tdir})
			self.assertFalse(res_ro['atomic'] or (tdir / 'tk1-issue-atomicity.json').exists())
			IssueAtomicityVerifier.clear_cache()
			res_rw = IssueAtomicityVerifier.verify('Task A and Task B', body, {'allow_disk_write': True, 'extractor': ext, 'turn_key': 'tk1', 'turns_dir': tdir})
			self.assertTrue((not res_rw['atomic']) and (tdir / 'tk1-issue-atomicity.json').is_file())
			IssueAtomicityVerifier.clear_cache()
			res_hit = IssueAtomicityVerifier.verify('Task A and Task B', body, {'allow_disk_write': False, 'extractor': ext, 'turn_key': 'tk1', 'turns_dir': tdir})
			self.assertTrue((not res_hit['atomic']) and res_hit['cached'] and 2 == len(calls))
	# 2026-12-27 "Implement IssueAtomicityVerifier and register exec5.issue_atomic_scope in AspectCatalog": https://github.com/dmitry-ai/harness/issues/1051
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		IssueAtomicityVerifier.clear_cache()
		bad_ext = type('_Bad', (), {'extract': staticmethod(lambda *_a, **_kw: {'raw_text': 'not-json'})})()
		err_ext = type('_Err', (), {'extract': staticmethod(lambda *_a, **_kw: (_ for _ in ()).throw(TimeoutError('slow')))})()
		self.assertEqual([], IssueAtomicityVerifier.check_violations('Title', 'Body', {'extractor': bad_ext}))
		self.assertEqual([], IssueAtomicityVerifier.check_violations('Title 2', 'Body', {'extractor': err_ext}))
		self.assertFalse(IssueAtomicityVerifier.verify('Offline', 'Body', {'env': {}})['available'])
		with tempfile.TemporaryDirectory() as td:
			root = Path(td)
			tdir = root / '\ua616/data/turns'
			ActiveTurnPointer.write(tdir, '11111111-1111-4111-8111-111111111111', {'backend': str(root / 'be'), 'platform': 'antigravity', 'role': 'primary', 'turn_key': 'tk-ag'})
			with patch('Df.Harness.Platform.Antigravity.DaemonPolicyAdapter.DaemonPolicyAdapter.extract', return_value={'raw_text': 'bad'}):
				res_ag = IssueAtomicityVerifier.verify('Ag check', 'Body', {'conversation_id': '11111111-1111-4111-8111-111111111111', 'env': {}, 'project_root': root})
			ActiveTurnPointer.write(tdir, 'ses_demo1234', {'backend': str(root / 'oc'), 'platform': 'opencode', 'role': 'primary', 'turn_key': 'tk-oc'})
			with patch('Df.Harness.Platform.OpenCode.DaemonPolicyAdapter.DaemonPolicyAdapter.extract', return_value={'raw_text': 'bad'}):
				res_oc = IssueAtomicityVerifier.verify('Oc check', 'Body', {'conversation_id': 'ses_demo1234', 'env': {}, 'project_root': root})
			self.assertEqual(('invalid_verifier_json', 'invalid_verifier_json'), (res_ag['error'], res_oc['error']))
	# 2026-12-27 "Implement IssueAtomicityVerifier and register exec5.issue_atomic_scope in AspectCatalog": https://github.com/dmitry-ai/harness/issues/1051
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		IssueAtomicityVerifier.clear_cache()
		eng = GateEngine(AspectCatalog.sub_registry(AspectCatalog.ISSUE_SCOPE_ASPECT_IDS))
		calls: list[str] = []
		good = 'Scope Kind: `executable_code`\nTarget Slice: `scripts/a.py`\nAcceptance Invariant: Validates the single cohesive parser contract.'
		tgt_bad, ctx_bad = StageAdapter.for_answer_prepare('No passport body.', surface='markdown_file', extra={'extractor': self._fake_extractor(True, calls), 'title': 'Fix parser'}, policy=TurnAspectPolicy.empty())
		dec_bad = eng.evaluate(Stage.ANSWER_PREPARE, tgt_bad, ctx_bad)
		self.assertEqual('deny', dec_bad['decision'])
		self.assertTrue(any(('MISSING_ATOMIC_ISSUE_PASSPORT' == v.fingerprint for v in dec_bad['violations'])))
		tgt_bun, ctx_bun = StageAdapter.for_answer_prepare(good, surface='markdown_file', extra={'extractor': self._fake_extractor(False, calls, tasks=['A', 'B']), 'title': 'Bundle A and B'}, policy=TurnAspectPolicy.empty())
		dec_bun = eng.evaluate(Stage.ANSWER_PREPARE, tgt_bun, ctx_bun)
		self.assertEqual(('deny', 'BUNDLED_CONCERNS_DETECTED'), (dec_bun['decision'], dec_bun['violations'][0].fingerprint))
		waived = TurnAspectPolicy(grants={'exec5.issue_atomic_scope': frozenset({'markdown_file'})})
		self.assertEqual('allow', eng.evaluate(Stage.ANSWER_PREPARE, tgt_bad, ctx_bad, policy=waived)['decision'])
		self.assertEqual('allow', eng.evaluate(Stage.ANSWER_PREPARE, tgt_bun, ctx_bun, policy=waived)['decision'])
if '__main__' == __name__:
	unittest.main()