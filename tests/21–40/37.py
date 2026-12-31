# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import MagicMock, patch
# 2026-12-27 "Fix cold-start duration spikes in staged and policy test modules": https://github.com/dmitry-ai/harness/issues/1006
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Cli.GitShim import GitShim
from Df.Harness.Completion.AnswerPreparer import AnswerPreparer
from Df.Harness.Gate.AnswerChecksGate import AnswerChecksGate
# 2026-12-27 "Fix cold-start duration spikes in staged and policy test modules": https://github.com/dmitry-ai/harness/issues/1006
from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
from Df.Harness.Gate.RefusalBannerSpecification import RefusalBannerSpecification
from Df.Harness.Gate.RepoLinkGate import RepoLinkGate
from Df.Harness.Gate.RulesAuditor import RulesAuditor
from Df.Harness.Gate.StagedGates import StagedGates
from Df.Harness.Gate.StopChecksGate import StopChecksGate
from Df.Harness.Gate.XrefStagedGate import XrefStagedGate
from Df.Harness.Git.HookRunner import HookRunner
from Df.Harness.Git.IssueCloseVerifier import IssueCloseVerifier
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Issue.TurnAuditor import TurnAuditor
from Df.Harness.Tdd.PerTestDurationGate import PerTestDurationGate
import json
import tempfile
import unittest
# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
class T37(unittest.TestCase):
	# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			(repo / 'sample.py').write_text('def f(x):\n\treturn x == 1\n', encoding='utf-8')
			with patch.object(RulesAuditor, 'verify_staged', return_value=['R1']), patch.object(RepoLinkGate, 'verify_staged', return_value=['L1']), patch.object(XrefStagedGate, 'verify', return_value=['X1']), patch('Df.Harness.Gate.StagedGates.verify_staged_arch_audit', return_value=['A1']):
				base_v = StagedGates(repo, ['sample.py'], use_index=False, policy=TurnAspectPolicy.empty()).verify()
				self.assertTrue(all((tok in base_v for tok in ('A1', 'L1', 'R1', 'X1'))))
				self.assertTrue(any(('yoda' in v.lower() or 'CODE-1' in v for v in base_v)))
				partial = TurnAspectPolicy(grants={'code1.yoda': frozenset({'code_file'}), 'gate.arch_audit': frozenset({'any'}), 'gate.rules_audit': frozenset({'any'})}, policy_sha256='p1')
				part_v = StagedGates(repo, ['sample.py'], use_index=False, policy=partial).verify()
				self.assertEqual(['L1', 'X1'], part_v)
				self.assertEqual([], StagedGates(repo, ['sample.py'], use_index=False, policy=TurnAspectPolicy(presets=frozenset({'unrestricted'}), policy_sha256='u1')).verify())
	# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			resp = '# Recommendation\nStore temp cache in `%TEMP%/x`.  \n'
			base_ids = {it['gate_id'] for it in AnswerChecksGate().run(self._base_answer_ctx(root, resp, TurnAspectPolicy.empty()))[0]}
			self.assertTrue({'heading_numbering', 'language_and_stub', 'scatter_banner'}.issubset(base_ids))
			pol_g = TurnAspectPolicy(grants={'doc4.heading_numbering': frozenset({'chat_reply'}), 'file6.scatter_banner': frozenset({'chat_reply'})}, policy_sha256='g1')
			g_ids = {it['gate_id'] for it in AnswerChecksGate().run(self._base_answer_ctx(root, resp, pol_g))[0]}
			self.assertNotIn('scatter_banner', g_ids)
			self.assertNotIn('heading_numbering', g_ids)
			self.assertIn('language_and_stub', g_ids)
			unr_issues = AnswerChecksGate().run(self._base_answer_ctx(root, resp, TurnAspectPolicy(presets=frozenset({'unrestricted'}), policy_sha256='u1')))[0]
			self.assertEqual([], unr_issues)
	# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / 'ꘖ/data/turns').mkdir(parents=True)
			state_p = root / 'ꘖ/data/turns/tk1.json'
			with self.assertRaises(ValueError):
				self._make_preparer(root, state_p, {'effective': {'grants': {}, 'restrictions': {}}, 'policy_sha256': 'e0'})._fail_gate('scatter_banner', 'FILE-6 missing')
			p_g = self._make_preparer(root, state_p, {'effective': {'grants': {'file6.scatter_banner': ['chat_reply']}, 'restrictions': {}}, 'policy_sha256': 'g1'})
			p_g._fail_gate('scatter_banner', 'FILE-6 missing')
			with self.assertRaises(ValueError):
				p_g._fail_gate('review_authorize', 'review missing')
			p_u = self._make_preparer(root, state_p, {'effective': {'grants': {}, 'restrictions': {}}, 'policy_sha256': 'u1', 'presets': ['unrestricted']})
			p_u._fail_gate('review_authorize', 'review missing')
			p_u._fail_gate('journal_admission', 'admission failed')
	# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		base_st = {'conversation_id': 'c1', 'key': 'tk1', 'plan_deliverable_check': {'verified': False, 'violations': ['plan missing']}, 'prepared': None, 'readiness_check': {'verified': False}, 'scatter_banner_check': {'issues': ['banner missing'], 'valid': False}, 'status': 'open'}
		self.assertIsNotNone(StopChecksGate().run(dict(base_st)))
		st_g = {**base_st, 'aspect_policy': {'effective': {'grants': {'file3.journal_required': ['chat_reply'], 'file6.scatter_banner': ['chat_reply']}, 'restrictions': {}}, 'policy_sha256': 'g1'}}
		hit_g = StopChecksGate().run(st_g)
		self.assertTrue(None is not hit_g and 'PLAN-DELIVERABLE' in hit_g['reason'])
		st_g2 = {**base_st, 'aspect_policy': {'effective': {'grants': {'file3.journal_required': ['chat_reply'], 'file6.scatter_banner': ['chat_reply'], 'gate.plan_deliverable': ['any']}, 'restrictions': {}}, 'policy_sha256': 'g2'}}
		self.assertIsNone(StopChecksGate().run(st_g2))
		st_unr = {**base_st, 'aspect_policy': {'effective': {'grants': {}, 'restrictions': {}}, 'policy_sha256': 'u1', 'presets': ['unrestricted']}}
		self.assertIsNone(StopChecksGate().run(st_unr))
	# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			turn = {'conversation_id': 'c1', 'issue_actions': [{'action': 'create', 'number': 984, 'repo': 'dmitry-ai/harness', 'state': 'open'}]}
			base_ts = {'conversation_id': 'c1', 'key': 'tk1'}
			self.assertTrue(bool(RefusalBannerSpecification.evaluate_blocked_report(root, 'Cannot proceed.', turn, base_ts)))
			g_ts = {**base_ts, 'aspect_policy': {'effective': {'grants': {'file6.refusal_banner': ['chat_reply']}, 'restrictions': {}}, 'policy_sha256': 'r1'}}
			self.assertEqual([], RefusalBannerSpecification.evaluate_blocked_report(root, 'Cannot proceed.', turn, g_ts))
			u_ts = {**base_ts, 'aspect_policy': {'effective': {'grants': {}, 'restrictions': {}}, 'policy_sha256': 'u1', 'presets': ['unrestricted']}}
			self.assertEqual([], RefusalBannerSpecification.evaluate_blocked_report(root, 'Cannot proceed.', turn, u_ts))
	# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			(repo / 'composer.json').write_text('{"name":"demo/mod","type":"magento2-module"}', encoding='utf-8')
			gate = MagicMock(root=repo)
			ver = IssueCloseVerifier(gate)
			fake_spec = MagicMock()
			fake_spec.is_magento_composer_module.return_value = True
			fake_spec.commit_touches_programming.return_value = True
			fake_spec.return_value.verify_release_error.return_value = 'MAGENTO-2 untagged'
			with patch('Df.Harness.App.AppRegistry.AppRegistry.load_symbol', return_value=fake_spec):
				with patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()):
					with self.assertRaises(ValueError):
						ver._IssueCloseVerifier__verify_magento_module_release('abc123')
				for pol in (TurnAspectPolicy(grants={'magento.module_release': frozenset({'any'})}, policy_sha256='m1'), TurnAspectPolicy(presets=frozenset({'unrestricted'}), policy_sha256='u1')):
					with patch.object(StageAdapter, 'resolve_live_policy', return_value=pol):
						ver._IssueCloseVerifier__verify_magento_module_release('abc123')
	# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / 'composer.json').write_text('{"name":"demo/mod","type":"magento2-module"}', encoding='utf-8')
			fake_spec = MagicMock()
			fake_spec.return_value.audit_turn_repo.return_value = ['MAGENTO-2 release missing']
			with patch('Df.Harness.App.AppRegistry.AppRegistry.load_symbol', return_value=fake_spec):
				a0 = TurnAuditor(root, {}, turn_state={'aspect_policy': {'effective': {'grants': {}, 'restrictions': {}}, 'policy_sha256': 'e0'}})
				a0._TurnAuditor__audit_magento_module_release(root, ['Model/A.php'])
				self.assertEqual(['MAGENTO-2 release missing'], a0.violations)
				for ap in ({'effective': {'grants': {'magento.module_release': ['any']}, 'restrictions': {}}, 'policy_sha256': 'm1'}, {'effective': {'grants': {}, 'restrictions': {}}, 'policy_sha256': 'u1', 'presets': ['unrestricted']}):
					a1 = TurnAuditor(root, {}, turn_state={'aspect_policy': ap})
					a1._TurnAuditor__audit_magento_module_release(root, ['Model/A.php'])
					self.assertEqual([], a1.violations)
	# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			shards = base / 'shards'
			shards.mkdir()
			(shards / 's1.json').write_text(json.dumps({'tests/1–20/1.py::T1::t1': {'call': 0.05, 'passed': True, 'setup': 0.0, 'teardown': 0.0, 'total': 0.05}}), encoding='utf-8')
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()) as mock_live:
				ok_fast, v_fast, _ = PerTestDurationGate.evaluate(base, base, shards, total_tests=1)
				self.assertTrue(ok_fast and (not v_fast))
				mock_live.assert_not_called()
			(shards / 's1.json').write_text(json.dumps({'tests/1–20/1.py::T1::t1': {'call': 0.25, 'passed': True, 'setup': 0.0, 'teardown': 0.0, 'total': 0.25}}), encoding='utf-8')
			cfn = lambda td_p, nids: {nid: {'call': 0.25, 'passed': True, 'setup': 0.0, 'teardown': 0.0, 'total': 0.25} for nid in nids}
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()):
				self.assertFalse(PerTestDurationGate.evaluate(base, base, shards, total_tests=1, confirm_fn=cfn)[0])
			for pol in (TurnAspectPolicy(grants={'gate.test_duration': frozenset({'any'})}, policy_sha256='d1'), TurnAspectPolicy(presets=frozenset({'unrestricted'}), policy_sha256='u1')):
				with patch.object(StageAdapter, 'resolve_live_policy', return_value=pol):
					ok_w, v_w, _ = PerTestDurationGate.evaluate(base, base, shards, total_tests=1, confirm_fn=cfn)
					self.assertTrue(ok_w and (not v_w))
			self.assertEqual((0.100, 25), (PerTestDurationGate.HARD_MAX_TEST_SECONDS, PerTestDurationGate.MAX_CONFIRM_CANDIDATES))
	# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / 'ꘖ/data/turns').mkdir(parents=True)
			captured: dict = {}
			# @used-by :meth:`T37.t9()`
			def _fake_record(r_p, n, t, resp, d, **kw):
				captured['lang_res'] = kw['ops']['lang_issues'](t['requests'], resp)
				return ({'journal_steps': [1], 'group_file': str(root / 'g.json')}, {'verified': True})
			state_p = root / 'ꘖ/data/turns/tk1.json'
			val = {'aspect_policy': {'effective': {'grants': {'gate.language_and_stub': ['chat_reply']}, 'restrictions': {}}, 'policy_sha256': 'l1'}, 'conversation_id': 'c1', 'journal': str(root / 'j'), 'key': 'tk1', 'prepared': None, 'status': 'open'}
			prep = AnswerPreparer(root, 'Stub', {'turn_key': 'tk1'}, {'conversation_id': 'c1'}, {'requests': [{'text': 'hi'}]}, _ops={'folder': lambda r: root / 'ꘖ/data/turns', 'lang_issues': lambda rq, rs: ['stub'], 'now': lambda: '2026-12-26T00:00:00Z', 'persist': lambda p, v: None, 'state': lambda r, n, t: (state_p, val)})
			with patch('Df.Harness.Completion.AnswerPreparer.dfh_record', side_effect=_fake_record):
				prep._record_journal_entry()
			self.assertEqual([], captured['lang_res'])
			val_u = {'aspect_policy': {'effective': {'grants': {}, 'restrictions': {}}, 'policy_sha256': 'u2', 'presets': ['unrestricted']}, 'conversation_id': 'c1', 'journal': str(root / 'j'), 'key': 'tk1', 'prepared': None, 'status': 'open'}
			prep_u = AnswerPreparer(root, 'Ok.  \n', {'turn_key': 'tk1'}, {'conversation_id': 'c1'}, {'requests': [{'id': 'r1', 'text': 'hi'}]}, _ops={'folder': lambda r: root / 'ꘖ/data/turns', 'now': lambda: '2026-12-26T00:00:00Z', 'persist': lambda p, v: None, 'record': lambda *a, **k: (_ for _ in ()).throw(ValueError('bad journal')), 'state': lambda r, n, t: (state_p, val_u)})
			prep_u.wf_state, prep_u.wf_identifiers, prep_u.wf_covered = ({'requests': [{'id': 'r1'}]}, {'r1'}, {'r1'})
			prep_u._AnswerPreparer__sync_authorized_workflow({'ok': True}, lambda: '2026-12-26T00:00:00Z')
			self.assertIsNone(prep_u.value['prepared'])
	# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			ctx_blk = {**self._base_answer_ctx(root, '# 1. Ok\nOk.  \n', TurnAspectPolicy(grants={'gate.blocked_report': frozenset({'chat_reply'})}, policy_sha256='b1')), 'blocked_report': True, 'lang_errs': [], 'wf_errs': ['FILE-3 / REVIEW-3 blocked-report: missing']}
			self.assertEqual([], AnswerChecksGate().run(ctx_blk)[0])
			ctx_kb = {**self._base_answer_ctx(root, '# 1. Ok\nOk.  \n', TurnAspectPolicy(grants={'gate.factual_kb_note': frozenset({'chat_reply'}), 'gate.review_authorize': frozenset({'chat_reply'})}, policy_sha256='k1')), 'lang_errs': [], 'wf_errs': ['KB-2 / DOC-1 violation in factual research note: bad', 'Align unanswered tracked requests with current turn']}
			self.assertEqual([], AnswerChecksGate().run(ctx_kb)[0])
			ctx_raw = {**self._base_answer_ctx(root, '# 1. Ok\nOk.  \n', TurnAspectPolicy.empty()), 'lang_errs': [], 'wf_errs': ['KB-2 / DOC-1 violation in factual research note: bad']}
			self.assertEqual('factual_kb_note', AnswerChecksGate().run(ctx_raw)[0][0]['gate_id'])
	# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / 'composer.json').write_text('{"name":"demo/mod","type":"magento2-module"}', encoding='utf-8')
			gate, fake_spec = (MagicMock(root=root), MagicMock())
			fake_spec.is_magento_composer_module.return_value = True
			fake_spec.commit_touches_programming.return_value = True
			fake_spec.return_value.verify_release_error.return_value = 'MAGENTO-2 untagged'
			aud = TurnAuditor(root, {}, turn_state={'aspect_policy': {'effective': {'grants': {'magento.module_release': ['any']}, 'restrictions': {}}, 'policy_sha256': 'm9'}})
			with patch('Df.Harness.App.AppRegistry.AppRegistry.load_symbol', return_value=fake_spec), patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()), patch.object(TurnAuditor, '_TurnAuditor__verify_fn', None), patch('Df.Harness.Issue.TurnAuditor.RepoGate') as mock_rg:
				mock_rg.return_value.verify_issue_ready_for_close.side_effect = lambda s, n, **kw: IssueCloseVerifier(gate)._IssueCloseVerifier__verify_magento_module_release('abc123', project_root=kw.get('project_root')) or {'verified': True}
				self.assertTrue(aud._TurnAuditor__verify_close_ready(root, 'o/r', 1)['verified'])
	# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			(repo / 'sample.py').write_text('def f(x):\n\treturn x == 1\n', encoding='utf-8')
			self.assertTrue(bool(StagedGates(repo, ['sample.py'], use_index=False, policy=TurnAspectPolicy.empty()).verify_per_file()))
			pol_agg = TurnAspectPolicy(grants={'gate.code_style': frozenset({'code_file'})}, policy_sha256='c1')
			self.assertEqual([], StagedGates(repo, ['sample.py'], use_index=False, policy=pol_agg).verify_per_file())
			pol_wrong_surf = TurnAspectPolicy(grants={'gate.code_style': frozenset({'markdown_file'})}, policy_sha256='c2')
			self.assertTrue(bool(StagedGates(repo, ['sample.py'], use_index=False, policy=pol_wrong_surf).verify_per_file()))
	# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			auth_errs = ['Complete current research questions/gaps and resolve KB/evidence diagnostics before publication', 'Complete current research questions/gaps before publication', "[Errno 2] No such file or directory: 'C:/p/KB/Analysis.json'", 'Expecting value: line 1 column 1 (char 0)']
			ctx_raw = {**self._base_answer_ctx(root, '# 1. Ok\nOk.  \n', TurnAspectPolicy()), 'lang_errs': [], 'wf_errs': auth_errs}
			raw_ids = {it['gate_id'] for it in AnswerChecksGate().run(ctx_raw)[0]}
			self.assertEqual({'review_authorize'}, raw_ids)
			ctx_grant = {**self._base_answer_ctx(root, '# 1. Ok\nOk.  \n', TurnAspectPolicy(grants={'gate.review_authorize': frozenset({'chat_reply'})}, policy_sha256='ra1')), 'lang_errs': [], 'wf_errs': auth_errs}
			self.assertEqual([], AnswerChecksGate().run(ctx_grant)[0])
			ctx_wf = {**self._base_answer_ctx(root, '# 1. Ok\nOk.  \n', TurnAspectPolicy(grants={'gate.workflow': frozenset({'chat_reply'})}, policy_sha256='wf1')), 'lang_errs': [], 'wf_errs': auth_errs}
			self.assertEqual(4, len(AnswerChecksGate().run(ctx_wf)[0]))
	# 2026-12-26 "Wire SCOPE-1 policy overrides into Git hook drivers": https://github.com/dmitry-ai/harness/issues/985
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			rg = RepoGate(Path(td).resolve())
			calls: list[str] = []
			with patch.object(rg, 'verify_issue_workflow', side_effect=lambda *a, **k: calls.append('issue')), patch.object(rg, 'verify_tdd_commit', side_effect=lambda *a, **k: calls.append('tdd')), patch.object(rg, 'verify_code_size_ratchet', side_effect=lambda *a, **k: calls.append('size')), patch.object(RepoGate, '_RepoGate__run_staged_gate', side_effect=lambda *a, **k: calls.append('extra')):
				with patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy()):
					rg.verify_agent_staged(['a.py'])
				self.assertEqual(['issue', 'tdd', 'size', 'extra'], calls)
				calls.clear()
				pol_p = TurnAspectPolicy(grants={'gate.code_size': frozenset({'code_file'}), 'gate.tdd': frozenset({'any'})}, policy_sha256='p1')
				with patch.object(StageAdapter, 'resolve_live_policy', return_value=pol_p):
					rg.verify_agent_staged(['a.py'])
				self.assertEqual(['issue', 'extra'], calls)
				calls.clear()
				with patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy(presets=frozenset({'unrestricted'}), policy_sha256='u1')):
					rg.verify_agent_staged(['a.py'])
				self.assertEqual([], calls)
	# 2026-12-26 "Wire SCOPE-1 policy overrides into Git hook drivers": https://github.com/dmitry-ai/harness/issues/985
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			msg_f = root / 'COMMIT_EDITMSG'
			msg_f.write_text('wip\n', encoding='utf-8')
			rg = RepoGate(root)
			hr = HookRunner(rg)
			with patch.object(rg, 'staged_paths', return_value=['docs/note.md']), patch.object(rg, 'verify_issue_workflow', side_effect=ValueError('EXEC-5 URL required')):
				for pol in (TurnAspectPolicy(), TurnAspectPolicy(grants={'gate.git_write': frozenset({'shell'})}, policy_sha256='gw1')):
					with patch.object(StageAdapter, 'resolve_live_policy', return_value=pol):
						self.assertEqual(2, hr.run('commit-msg', [str(msg_f)], agent_context=True))
				for pol in (TurnAspectPolicy(grants={'gate.issue_first': frozenset({'markdown_file'})}, policy_sha256='md1'), TurnAspectPolicy(presets=frozenset({'unrestricted'}), policy_sha256='u1')):
					with patch.object(StageAdapter, 'resolve_live_policy', return_value=pol):
						self.assertEqual(0, hr.run('commit-msg', [str(msg_f)], agent_context=True))
	# 2026-12-26 "Wire SCOPE-1 policy overrides into Git hook drivers": https://github.com/dmitry-ai/harness/issues/985
	# @used-by :mod:`unittest`
	def t16(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / '.git').mkdir()
			rg = RepoGate(root)
			with patch.object(rg, 'ensure_hooks'), patch.object(rg, 'verify_staged_blob_sizes'), patch.object(rg, 'is_issue_tracked', return_value=True), patch.object(rg, 'verify_issue_workflow'), patch.object(rg, 'verify_tdd_commit'), patch.object(rg, 'verify_code_size_ratchet'), patch('Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.verify_or_raise', side_effect=ValueError('MAIN_BLOCKED')), patch.object(StagedGates, 'verify', return_value=[]):
				with patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy()):
					with self.assertRaises(ValueError):
						rg.verify_write_invocation(['commit', '-a', '-m', 'wip', '--', 'note.md'], subcommand='commit', cwd=root, agent_context=True)
				pol_ok = TurnAspectPolicy(grants={'gate.git_write': frozenset({'shell'}), 'gate.issue_first': frozenset({'markdown_file'}), 'gate.main_checkout_git_mutation': frozenset({'shell'})}, policy_sha256='ok1')
				with patch.object(StageAdapter, 'resolve_live_policy', return_value=pol_ok) as m_live:
					rg.verify_write_invocation(['commit', '-a', '-m', 'wip', '--', 'note.md'], subcommand='commit', cwd=root, agent_context=True)
					self.assertEqual(1, m_live.call_count)
				with patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy(presets=frozenset({'unrestricted'}), policy_sha256='u1')):
					rg.verify_write_invocation(['commit', '--no-verify', '-a', '-m', 'wip', '--', 'a.py'], subcommand='commit', cwd=root, agent_context=True)
	# 2026-12-26 "Wire SCOPE-1 policy overrides into Git hook drivers": https://github.com/dmitry-ai/harness/issues/985
	# @used-by :mod:`unittest`
	def t17(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / '.git').mkdir()
			rg, seen = (RepoGate(root), {})
			with patch.object(rg, 'verify_issue_workflow'), patch.object(rg, 'verify_tdd_commit', side_effect=lambda rel, **k: seen.__setitem__('tdd', list(rel))), patch.object(rg, 'verify_code_size_ratchet', side_effect=lambda rel, **k: seen.__setitem__('size', list(rel))), patch.object(RepoGate, '_RepoGate__run_staged_gate'):
				pol_mix = TurnAspectPolicy(grants={'gate.code_size': frozenset({'code_file'}), 'gate.tdd': frozenset({'code_file'})}, policy_sha256='mx1')
				rg.verify_agent_staged(['a.py', 'README.md'], policy=pol_mix)
			self.assertEqual({'size': ['README.md'], 'tdd': ['README.md']}, seen)
			with patch('Df.Harness.Cli.GitShim.is_agent_git_context', return_value=True), patch('Df.Harness.Git.AgentContextDetector.AgentContextDetector.detect', return_value=True), patch('Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification._MainCheckoutMutationSpecification__is_protected_main_checkout', return_value=True), patch.object(RepoGate, 'ensure_hooks'), patch.object(RepoGate, 'verify_staged_blob_sizes'), patch.object(RepoGate, 'is_issue_tracked', return_value=True):
				with patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy()):
					with self.assertRaises(ValueError):
						GitShim(['add', 'README.md'], mode='prepare', cwd=root).run()
				with patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy(grants={'gate.main_checkout_git_mutation': frozenset({'shell'})}, policy_sha256='mc1')) as m_add:
					GitShim(['add', 'README.md'], mode='prepare', cwd=root).run()
					self.assertEqual(1, m_add.call_count)
				with patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy(presets=frozenset({'unrestricted'}), policy_sha256='u2')) as m_cm:
					GitShim(['commit', '-m', 'wip', '--', 'a.py'], mode='prepare', cwd=root).run()
					self.assertEqual(1, m_cm.call_count)
	# 2026-12-26 "Wire SCOPE-1 policy overrides into Git hook drivers": https://github.com/dmitry-ai/harness/issues/985
	# @used-by :mod:`unittest`
	def t18(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / '.git').mkdir()
			msg_f = root / 'COMMIT_EDITMSG'
			msg_f.write_text('wip\n', encoding='utf-8')
			rg, seen = (RepoGate(root), [])
			pol_code = TurnAspectPolicy(grants={'gate.issue_first': frozenset({'code_file'})}, policy_sha256='ic1')
			with patch.object(rg, 'staged_paths', return_value=['a.py', 'README.md']), patch.object(rg, 'verify_issue_workflow', side_effect=lambda rel, **k: seen.extend(rel)), patch.object(StageAdapter, 'resolve_live_policy', return_value=pol_code):
				self.assertEqual(0, HookRunner(rg).run('commit-msg', [str(msg_f)], agent_context=True))
			self.assertEqual(['README.md'], seen)
			with patch.object(rg, 'ensure_hooks'), patch.object(rg, 'verify_staged_blob_sizes'), patch.object(rg, 'is_issue_tracked', return_value=True), patch.object(rg, 'verify_issue_workflow'), patch.object(rg, 'verify_tdd_commit'), patch.object(rg, 'verify_code_size_ratchet'), patch('Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.verify_or_raise'), patch.object(StageAdapter, 'resolve_live_policy', return_value=pol_code):
				with self.assertRaises(ValueError):
					rg.verify_write_invocation(['commit', '-m', 'wip', '--', 'a.py', 'README.md'], subcommand='commit', cwd=root, agent_context=True)
				rg.verify_write_invocation(['commit', '-m', 'wip', '--', 'a.py'], subcommand='commit', cwd=root, agent_context=True)
	# 2026-12-29
	# "Reorder interleaved gate classes to place instance methods before static helpers":
	# https://github.com/dmitry-ai/harness/issues/1261
	# @used-by :mod:`unittest`
	def t19(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			ctx = {**self._base_answer_ctx(root, '# 1. Ok\nOk.  \n', TurnAspectPolicy.empty()), 'exec5_chk': {'verified': False, 'violations': [{'commands': ['git status']}]}, 'http_chk': {'verified': False, 'violations': [{'commands': ['curl x']}]}, 'lang_errs': [], 'lifecycle_chk': {'verified': False, 'violations': ['unpushed']}}
			issues, checks = AnswerChecksGate().run(ctx)
			# 2026-12-31
			# "Retire post-hoc exec5 git read gate in AnswerChecksGate":
			# https://github.com/dmitry-ai/harness/issues/1507
			# "Retire post-hoc http_fetch gate in AnswerChecksGate":
			# https://github.com/dmitry-ai/harness/issues/1567
			self.assertEqual({'code_lifecycle'}, {it['gate_id'] for it in issues})
			self.assertEqual((False, False, False, True), (checks['exec5'], checks['http_fetch'], checks['code_lifecycle'], checks['heading_numbering']))
	# 2026-12-29
	# "Reorder StopChecksGate class body to place instance run before static helpers":
	# https://github.com/dmitry-ai/harness/issues/1266
	# @used-by :mod:`unittest`
	def t20(self) -> None:
		keys = list(StopChecksGate.__dict__)
		self.assertLess(keys.index('run'), keys.index('STOP_GATES'))
		st = {'code_lifecycle_check': {'verified': False, 'violations': ['unpushed']}, 'conversation_id': 'c1', 'issue_first_check': {'verified': False, 'violations': ['no issue']}, 'key': 'tk1', 'prepared': {'body_sha256': ''}, 'readiness_check': {'verified': True}, 'status': 'prepared', 'tdd_check': {'verified': False, 'violations': ['no red']}}
		hit1 = StopChecksGate().run(dict(st))
		hit2 = StopChecksGate().run({**st, 'issue_first_check': {'verified': True}})
		hit3 = StopChecksGate().run({**st, 'code_lifecycle_check': {'verified': True}, 'issue_first_check': {'verified': True}})
		self.assertTrue(None is not hit1 and 'ISSUE-FIRST' in hit1['reason'] and None is not hit2 and 'unpushed' in hit2['reason'] and None is not hit3 and 'no red' in hit3['reason'])
		self.assertIsNone(StopChecksGate().run({**st, 'code_lifecycle_check': {'verified': True}, 'issue_first_check': {'verified': True}, 'tdd_check': {'verified': True}}))
	# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
	# @used-by :meth:`T37.t10()`
	# @used-by :meth:`T37.t13()`
	# @used-by :meth:`T37.t19()`
	# @used-by :meth:`T37.t2()`
	# @used-by tests/21–40/37.py
	@staticmethod
	def _base_answer_ctx(root: Path, resp: str, pol: TurnAspectPolicy) -> dict:
		ok = {'verified': True}
		return {'addon_obs_chk': ok, 'arch_chk': ok, 'aspect_policy': pol, 'comp_chk': ok, 'del_chk': ok, 'doc4_errs': [], 'ephemeral_artifact_link_chk': ok, 'evicted_cited': [], 'exec5_chk': ok, 'hook_crash_chk': ok, 'http_chk': ok, 'issue_first_chk': ok, 'lang_errs': ['stub'], 'lifecycle_chk': ok, 'link_errs': [], 'plan_deliverable_chk': ok, 'prob_errs': [], 'problem_report_chk': ok, 'response': resp, 'role': 'primary', 'root': root, 'scope_deferral_chk': ok, 'source_errs': [], 'tdd_chk': ok, 'verification_observability_chk': ok, 'wf_errs': []}
	# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
	# @used-by :meth:`T37.t3()`
	@staticmethod
	def _make_preparer(root: Path, state_p: Path, ap: dict) -> AnswerPreparer:
		val = {'aspect_policy': ap, 'conversation_id': 'c1', 'key': 'tk1', 'prepared': None, 'status': 'open'}
		return AnswerPreparer(root, 'Ok.  \n', {'turn_key': 'tk1'}, {'conversation_id': 'c1'}, {'requests': []}, _ops={'folder': lambda r: root / 'ꘖ/data/turns', 'now': lambda: '2026-12-26T00:00:00Z', 'persist': lambda p, v: None, 'state': lambda r, n, t: (state_p, val)})
	# 2026-12-27 "Fix cold-start duration spikes in staged and policy test modules": https://github.com/dmitry-ai/harness/issues/1006
	# 2026-12-29
	# "Reorder interleaved gate classes to place instance methods before static helpers":
	# https://github.com/dmitry-ai/harness/issues/1261
	_WARM = (AnswerChecksGate().run(_base_answer_ctx(Path('.'), '# 1. W\nOk.  \n', TurnAspectPolicy.empty())), (lambda reg: tuple((reg.load_check(s) for s in reg.all_specs())))(AspectCatalog.sub_registry(AspectCatalog.GIT_STAGED_ASPECT_IDS)), GateEnforcementPolicy.allows_staged_gate('rules_audit', TurnAspectPolicy.empty()), TurnAuditor(Path('.'), {}))