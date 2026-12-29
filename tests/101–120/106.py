# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
from Df.Harness.Gate.LandedRepoResolutionSpecification import LandedRepoResolutionSpecification
from Df.Harness.Gate.UnresolvedActionLedger import UnresolvedActionLedger
from Df.Harness.Git.BatchWorktreeLander import BatchWorktreeLander
from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
from Df.Harness.Policy.PolicyCircuitBreaker import PolicyCircuitBreaker
from Df.Harness.Policy.PolicyCompilerService import PolicyCompilerService
from Df.Harness.Policy.PolicyPromptBuilder import PolicyPromptBuilder
from Df.Harness.Policy.PolicyReportValidator import PolicyReportValidator
from Df.Harness.Policy.PriorAssistantContextReader import PriorAssistantContextReader
from Df.Harness.Policy.PriorTurnContext import PriorTurnContext
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
import atexit
import importlib
import json
import tempfile
import unittest
for _m in ('Df.Harness.Gate.GeneratedArtifactSpecification', 'Df.Harness.Gate.LandedRepoResolutionSpecification'):
	importlib.import_module(_m)
# 2026-12-28
# "Implement Emergency Mode policy compiler and recent gate denials":
# https://github.com/dmitry-ai/harness/issues/1146
class T106(unittest.TestCase):
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-28
	# "Implement Emergency Mode policy compiler and recent gate denials":
	# https://github.com/dmitry-ai/harness/issues/1146
	# @used-by :meth:`T106.t4()`
	# @used-by :meth:`T106.t5()`
	# @used-by :meth:`T106.t6()`
	# @used-by :meth:`T106.t7()`
	@staticmethod
	def _mk_extractor(presets: list[str], seen: list[str]) -> SimpleNamespace:
		return SimpleNamespace(extract=lambda p, timeout=1.0: (seen.append(p), {'model': 'm', 'platform': 'antigravity', 'raw_text': json.dumps({'deltas': [], 'package_sha256': p.split('package_sha256: ', 1)[1].split('\n', 1)[0], 'presets': presets, 'schema_version': 1})})[1])
	# 2026-12-28
	# "Implement Emergency Mode policy compiler and recent gate denials":
	# https://github.com/dmitry-ai/harness/issues/1146
	# @used-by :meth:`T106.t10()`
	# @used-by :meth:`T106.t11()`
	# @used-by :meth:`T106.t12()`
	# @used-by :meth:`T106.t13()`
	# @used-by :meth:`T106.t14()`
	# @used-by :meth:`T106.t3()`
	# @used-by :meth:`T106.t4()`
	# @used-by :meth:`T106.t5()`
	# @used-by :meth:`T106.t6()`
	# @used-by :meth:`T106.t7()`
	# @used-by :meth:`T106.t8()`
	# @used-by :meth:`T106.t9()`
	@classmethod
	def _tmp_turns(cls, name: str) -> tuple[Path, Path]:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / name
		tdir = root / '\ua616/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		return (root, tdir)
	# 2026-12-28
	# "Implement Emergency Mode policy compiler and recent gate denials":
	# https://github.com/dmitry-ai/harness/issues/1146
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		reg = AspectCatalog.default_registry()
		self.assertIn('emergency', PolicyReportValidator.VALID_PRESETS)
		out = PolicyReportValidator.validate_report({'deltas': [], 'package_sha256': 'sha1', 'presets': ['emergency'], 'schema_version': 1}, expected_package_sha256='sha1', registry=reg)
		self.assertEqual(['emergency'], out['presets'])
		with self.assertRaises(ValueError):
			PolicyReportValidator.validate_report({'deltas': [], 'package_sha256': 'sha1', 'presets': ['bogus'], 'schema_version': 1}, expected_package_sha256='sha1', registry=reg)
	# 2026-12-28
	# "Implement Emergency Mode policy compiler and recent gate denials":
	# https://github.com/dmitry-ai/harness/issues/1146
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		denials = [{'gate_name': 'MAGENTO-3', 'reason': 'Blocked SSH', 'target_display': 'ssh prod', 'tool_name': 'run_command'}]
		norm, sha = PriorTurnContext.normalize_denials(denials)
		self.assertEqual(1, len(norm))
		self.assertTrue(bool(sha))
		ctx0 = PriorTurnContext.empty()
		ctx1 = ctx0.with_recent_gate_denials(norm)
		self.assertNotEqual(PolicyCircuitBreaker.compute_key('r', 'c', 'v1', ctx0), PolicyCircuitBreaker.compute_key('r', 'c', 'v1', ctx1))
		built = PolicyPromptBuilder.build(AspectCatalog.default_registry(), [{'native_step': 1, 'text': 'fix prod now'}], prior_policy=ctx1)
		self.assertIn('"emergency"', built['prompt'])
		self.assertIn('recent_gate_denials', built['prompt'])
		self.assertIn('MAGENTO-3', built['prompt'])
	# 2026-12-28
	# "Implement Emergency Mode policy compiler and recent gate denials":
	# https://github.com/dmitry-ai/harness/issues/1146
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		_, tdir = self._tmp_turns('reader_denials')
		cid, tk = ('33333333-3333-3333-3333-333333333333', 'tk_cur')
		lpath = UnresolvedActionLedger.ledger_path(tdir, tk)
		lpath.write_text(json.dumps({'conversation_id': cid, 'entries': {'cmd:ssh': {'denied_at': '2026-12-28T00:00:00+00:00', 'gate_name': 'MAGENTO-3', 'reason': 'Blocked raw SSH', 'repo_root': '', 'resolved': False, 'target_display': 'ssh prod', 'target_key': 'cmd:ssh', 'tool_name': 'run_command'}}, 'turn_key': tk}), encoding='utf-8')
		ctx = PriorAssistantContextReader.load_prior_context(tdir, cid, tk, 5)
		self.assertEqual(1, len(ctx.recent_gate_denials))
		self.assertEqual('MAGENTO-3', ctx.recent_gate_denials[0]['gate_name'])
		self.assertTrue(bool(ctx.denials_sha256))
	# 2026-12-28
	# "Implement Emergency Mode policy compiler and recent gate denials":
	# https://github.com/dmitry-ai/harness/issues/1146
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		_, tdir = self._tmp_turns('slash_compile')
		cid, tk = ('44444444-4444-4444-4444-444444444444', 'tk_slash')
		calls: list[str] = []
		doc = PolicyCompilerService.compile_turn_policy(tdir, tk, conversation_id=cid, platform='antigravity', requests=[{'native_step': 4, 'text': '/df--emergency site down 503'}], extractor=self._mk_extractor([], calls), persist=False)
		self.assertEqual([], calls)
		self.assertIn('emergency', doc['presets'])
		self.assertNotIn('emergency', doc['conversation_presets'])
		self.assertEqual('slash_command', (EmergencyOverrideStore.load_active(tdir, cid) or {}).get('trigger_source'))
		EmergencyOverrideStore.revoke(tdir, cid, reason='Site up', revoked_step=4)
		doc2 = PolicyCompilerService.compile_turn_policy(tdir, 'tk_slash2', conversation_id=cid, platform='antigravity', requests=[{'native_step': 4, 'text': '/df--emergency site down 503'}], extractor=self._mk_extractor([], calls), persist=False)
		self.assertNotIn('emergency', doc2['presets'])
		self.assertEqual(1, len(calls))
	# 2026-12-28
	# "Implement Emergency Mode policy compiler and recent gate denials":
	# https://github.com/dmitry-ai/harness/issues/1146
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		_, tdir = self._tmp_turns('nl_compile')
		cid, tk = ('55555555-5555-5555-5555-555555555555', 'tk_nl1')
		seen: list[str] = []
		UnresolvedActionLedger.ledger_path(tdir, tk).write_text(json.dumps({'conversation_id': cid, 'entries': {'cmd:ssh': {'denied_at': '2026-12-28T00:00:00+00:00', 'gate_name': 'MAGENTO-3', 'reason': 'Blocked raw SSH', 'repo_root': '', 'resolved': False, 'target_display': 'ssh prod', 'target_key': 'cmd:ssh', 'tool_name': 'run_command'}}, 'turn_key': tk}), encoding='utf-8')
		doc = PolicyCompilerService.compile_turn_policy(tdir, tk, conversation_id=cid, platform='antigravity', requests=[{'native_step': 6, 'text': 'fix production right now'}], extractor=self._mk_extractor(['emergency'], seen), persist=False)
		self.assertIn('MAGENTO-3', seen[0])
		self.assertIn('emergency', doc['presets'])
		self.assertNotIn('emergency', doc['conversation_presets'])
		self.assertEqual('user_nl_directive', (EmergencyOverrideStore.load_active(tdir, cid) or {}).get('trigger_source'))
		EmergencyOverrideStore.revoke(tdir, cid, reason='Site up', revoked_step=6)
		doc_next = PolicyCompilerService.compile_turn_policy(tdir, 'tk_nl2', conversation_id=cid, platform='antigravity', requests=[{'native_step': 8, 'text': 'normal question'}], prior_policy={'conversation_presets': ['emergency', 'lite'], 'presets': ['emergency', 'lite']}, extractor=self._mk_extractor([], []), persist=False)
		self.assertEqual(['lite'], doc_next['presets'])
	# 2026-12-28
	# "Implement Emergency Mode policy compiler and recent gate denials":
	# https://github.com/dmitry-ai/harness/issues/1146
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		_, tdir = self._tmp_turns('revoked_no_zombie')
		cid, seen = ('66666666-6666-6666-6666-666666666666', [])
		EmergencyOverrideStore.enable(tdir, cid, reason='Outage', options={'activated_step': 4, 'trigger_source': 'slash_command'})
		EmergencyOverrideStore.revoke(tdir, cid, reason='Fixed', revoked_step=4)
		doc_same = PolicyCompilerService.compile_turn_policy(tdir, 'tk_r1', conversation_id=cid, platform='antigravity', requests=[{'native_step': 4, 'text': '/df--emergency site down'}], extractor=self._mk_extractor(['emergency'], seen), persist=False)
		self.assertNotIn('emergency', doc_same['presets'])
		self.assertIsNone(EmergencyOverrideStore.load_active(tdir, cid))
		seen2: list[str] = []
		PolicyCompilerService.compile_turn_policy(tdir, 'tk_r2', conversation_id=cid, platform='antigravity', requests=[{'native_step': 4, 'text': '/df--emergency site down'}, {'native_step': 6, 'text': 'check logs'}], extractor=self._mk_extractor([], seen2), persist=False)
		self.assertIn('"emergency_revoked_step":4', seen2[0])
		self.assertNotIn('/df--emergency', seen2[0].split('INPUT_JSON:\n', 1)[1])
	# 2026-12-28
	# "Implement Emergency Mode policy compiler and recent gate denials":
	# https://github.com/dmitry-ai/harness/issues/1146
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		root, tdir = self._tmp_turns('reconcile_sot')
		cid, tk = ('77777777-7777-7777-7777-777777777777', 'tk_sot')
		reqs = [{'native_step': 2, 'text': 'status'}]
		base = PolicyCompilerService.compile_turn_policy(tdir, tk, conversation_id=cid, platform='antigravity', requests=reqs, extractor=self._mk_extractor([], []), persist=False)
		EmergencyOverrideStore.enable(tdir, cid, reason='CLI emergency', options={'activated_step': 2, 'trigger_source': 'agent_cli'})
		cached_on = PolicyCompilerService.compile_turn_policy(tdir, tk, conversation_id=cid, platform='antigravity', requests=reqs, existing_policy=base, extractor=self._mk_extractor([], []), persist=False)
		self.assertIn('emergency', cached_on['presets'])
		fail_ext = SimpleNamespace(extract=lambda _p, timeout=1.0: (_ for _ in ()).throw(TimeoutError('boom')))
		fb = PolicyCompilerService.compile_turn_policy(tdir, 'tk_fb', conversation_id=cid, platform='antigravity', requests=[{'native_step': 3, 'text': 'next'}], extractor=fail_ext, persist=False)
		self.assertIn('emergency', fb['presets'])
		EmergencyOverrideStore.revoke(tdir, cid, reason='Recovered', revoked_step=3)
		dig = PolicyCompilerService.sync_begin_projection(root, {'conversation_id': cid}, {'aspect_policy': cached_on, 'conversation_id': cid, 'key': tk}, ops={'folder': lambda _r: tdir})
		self.assertNotIn('emergency', dig['presets'])
		self.assertNotIn('emergency', (ActivePolicyProjection.read_digest(tdir, cid, tk) or {}).get('presets') or ())
	# 2026-12-28
	# "Resolve superseded worktree_cleanup denials in LandedRepoResolutionSpecification after same-repo landing":
	# https://github.com/dmitry-ai/harness/issues/1176
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		root, tdir = self._tmp_turns('superseded_wt_cleanup')
		cid, tk = ('88888888-8888-8888-8888-888888888888', 'tk_sup')
		m_repo, wt1, wt2, wt3 = (root / 'main_repo', root / 'wt1', root / 'wt2', root / 'wt3')
		UnresolvedActionLedger.ledger_path(tdir, tk).write_text(json.dumps({'conversation_id': cid, 'entries': {'file:wt1': {'denied_at': '2026-12-28T03:11:00+00:00', 'gate_name': 'EXEC-2-TDD-GATE', 'reason': 'ratchet', 'repo_root': wt1.as_posix(), 'resolved': False, 'target_display': 'wt1/a.py', 'target_key': 'file:wt1', 'tool_name': 'edit_file'}, 'file:wt3': {'denied_at': '2026-12-28T03:20:00+00:00', 'gate_name': 'EXEC-2-TDD-GATE', 'reason': 'abandoned', 'repo_root': wt3.as_posix(), 'resolved': False, 'target_display': 'wt3/b.py', 'target_key': 'file:wt3', 'tool_name': 'edit_file'}}, 'turn_key': tk}), encoding='utf-8')
		rec_p = tdir / 'execution-receipts.jsonl'
		r_c1 = {'branch': 'task/wt1', 'conversation_id': cid, 'kind': 'worktree_cleanup', 'main_repo': m_repo.as_posix(), 'ok': True, 'ts': '2026-12-28T03:12:00+00:00', 'worktree_path': wt1.as_posix()}
		r_c3 = {'branch': 'task/wt3', 'conversation_id': cid, 'kind': 'worktree_cleanup', 'main_repo': m_repo.as_posix(), 'ok': True, 'ts': '2026-12-28T03:21:00+00:00', 'worktree_path': wt3.as_posix()}
		rec_p.write_text('\n'.join((json.dumps(r) for r in (r_c1, r_c3))) + '\n', encoding='utf-8')
		with patch('Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.resolve_turns_dir', return_value=tdir):
			self.assertEqual(2, len(UnresolvedActionLedger.read_unresolved(tdir, tk, conversation_id=cid)))
			r_land = {'branch': 'task/wt2', 'conversation_id': cid, 'kind': 'worktree_land', 'main_repo': m_repo.as_posix(), 'ok': True, 'ts': '2026-12-28T03:16:00+00:00', 'worktree_path': wt2.as_posix()}
			rec_p.write_text('\n'.join((json.dumps(r) for r in (r_c1, r_land, r_c3))) + '\n', encoding='utf-8')
			rem = UnresolvedActionLedger.read_unresolved(tdir, tk, conversation_id=cid)
		self.assertEqual(['file:wt3'], [it['target_key'] for it in rem])
	# 2026-12-28
	# "Resolve superseded worktree_cleanup denials in LandedRepoResolutionSpecification after same-repo landing":
	# https://github.com/dmitry-ai/harness/issues/1176
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		root, tdir = self._tmp_turns('reused_wt_post_cleanup')
		cid, tk = ('99999999-9999-9999-9999-999999999999', 'tk_reuse')
		m_repo, wt1, wt2 = (root / 'main_repo', root / 'wt1', root / 'wt2')
		UnresolvedActionLedger.ledger_path(tdir, tk).write_text(json.dumps({'conversation_id': cid, 'entries': {'file:wt1_old': {'denied_at': '2026-12-28T03:11:00+00:00', 'gate_name': 'EXEC-2-TDD-GATE', 'reason': 'old', 'repo_root': wt1.as_posix(), 'resolved': False, 'target_display': 'wt1/old.py', 'target_key': 'file:wt1_old', 'tool_name': 'edit_file'}, 'file:wt1_reused': {'denied_at': '2026-12-28T03:14:00+00:00', 'gate_name': 'EXEC-2-TDD-GATE', 'reason': 'new', 'repo_root': wt1.as_posix(), 'resolved': False, 'target_display': 'wt1/new.py', 'target_key': 'file:wt1_reused', 'tool_name': 'edit_file'}}, 'turn_key': tk}), encoding='utf-8')
		r_c1 = {'branch': 'task/wt1', 'conversation_id': cid, 'kind': 'worktree_cleanup', 'main_repo': m_repo.as_posix(), 'ok': True, 'ts': '2026-12-28T03:12:00+00:00', 'worktree_path': wt1.as_posix()}
		r_land = {'branch': 'task/wt2', 'conversation_id': cid, 'kind': 'worktree_land', 'main_repo': m_repo.as_posix(), 'ok': True, 'ts': '2026-12-28T03:16:00+00:00', 'worktree_path': wt2.as_posix()}
		(tdir / 'execution-receipts.jsonl').write_text('\n'.join((json.dumps(r) for r in (r_c1, r_land))) + '\n', encoding='utf-8')
		with patch('Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.resolve_turns_dir', return_value=tdir):
			rem = UnresolvedActionLedger.read_unresolved(tdir, tk, conversation_id=cid)
		self.assertEqual(['file:wt1_reused'], [it['target_key'] for it in rem])
	# 2026-12-29
	# "Resolve rotated worktree landings in LandedRepoResolutionSpecification":
	# https://github.com/dmitry-ai/harness/issues/1210
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		root, tdir = self._tmp_turns('rotated_wt_reflog')
		cid, tk = ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', 'tk_rot')
		m_repo = root / 'code_repo'
		(m_repo / '.git/logs').mkdir(parents=True, exist_ok=True)
		wt_ok, wt_nomerge, wt_live, wt_later = (root / 'ꘖ/data/worktrees/w_ok', root / 'ꘖ/data/worktrees/w_no', root / 'ꘖ/data/worktrees/w_live', root / 'ꘖ/data/worktrees/w_later')
		wt_live.mkdir(parents=True, exist_ok=True)
		(m_repo / '.git/logs/HEAD').write_text(f"{'1' * 40} {'2' * 40} Dev <d@e> 1798414325 +0300\tmerge task/w_ok: Fast-forward\n{'2' * 40} {'3' * 40} Dev <d@e> 1798414325 +0300\tmerge task/w_live: Fast-forward\n", encoding='utf-8')
		entries = {f'file:{k}': {'denied_at': '2026-12-27T19:11:00+00:00', 'gate_name': 'EXEC-2-TDD-GATE', 'reason': 'x', 'repo_root': p.as_posix(), 'resolved': False, 'target_display': p.name, 'target_key': f'file:{k}', 'tool_name': 'edit_file'} for k, p in (('ok', wt_ok), ('no', wt_nomerge), ('live', wt_live))}
		UnresolvedActionLedger.ledger_path(tdir, tk).write_text(json.dumps({'conversation_id': cid, 'entries': entries, 'turn_key': tk}), encoding='utf-8')
		(tdir / 'execution-receipts.jsonl').write_text(json.dumps({'branch': 'task/w_later', 'conversation_id': cid, 'kind': 'worktree_land', 'main_repo': m_repo.as_posix(), 'ok': True, 'ts': '2026-12-28T05:00:00+00:00', 'worktree_path': wt_later.as_posix()}) + '\n', encoding='utf-8')
		with patch('Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.resolve_turns_dir', return_value=tdir):
			rem = UnresolvedActionLedger.read_unresolved(tdir, tk, conversation_id=cid)
		self.assertEqual(['file:live', 'file:no'], [it['target_key'] for it in rem])
	# 2026-12-29
	# "Resolve rotated worktree landings in LandedRepoResolutionSpecification":
	# https://github.com/dmitry-ai/harness/issues/1210
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		root, tdir = self._tmp_turns('ws_wt_cleanup_supersede')
		cid, tk = ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb', 'tk_wsc')
		m_repo, wt_landed = (root / 'code_repo', root / 'ꘖ/data/worktrees/w_done')
		entries = {'cmd:harness:worktree-cleanup': {'denied_at': '2026-12-28T01:42:20+00:00', 'gate_name': 'EXEC-5-WORKTREE-GATE', 'reason': 'rm wt', 'repo_root': root.as_posix(), 'resolved': False, 'target_display': 'rm wt', 'target_key': 'cmd:harness:worktree-cleanup', 'tool_name': 'run_command'}, 'file:meta_doc': {'denied_at': '2026-12-28T01:42:20+00:00', 'gate_name': 'EXEC-2-TDD-GATE', 'reason': 'meta', 'repo_root': root.as_posix(), 'resolved': False, 'target_display': 'meta.md', 'target_key': 'file:meta_doc', 'tool_name': 'edit_file'}}
		UnresolvedActionLedger.ledger_path(tdir, tk).write_text(json.dumps({'conversation_id': cid, 'entries': entries, 'turn_key': tk}), encoding='utf-8')
		rec_p = tdir / 'execution-receipts.jsonl'
		rec_p.write_text('', encoding='utf-8')
		with patch('Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.resolve_turns_dir', return_value=tdir):
			self.assertEqual(2, len(UnresolvedActionLedger.read_unresolved(tdir, tk, conversation_id=cid)))
			rec_p.write_text(json.dumps({'branch': 'task/w_done', 'conversation_id': cid, 'kind': 'worktree_land', 'main_repo': m_repo.as_posix(), 'ok': True, 'ts': '2026-12-28T05:00:00+00:00', 'worktree_path': wt_landed.as_posix()}) + '\n', encoding='utf-8')
			rem = UnresolvedActionLedger.read_unresolved(tdir, tk, conversation_id=cid)
		self.assertEqual(['file:meta_doc'], [it['target_key'] for it in rem])
	# 2026-12-29
	# "Resolve rotated worktree landings in LandedRepoResolutionSpecification":
	# https://github.com/dmitry-ai/harness/issues/1210
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		root, tdir = self._tmp_turns('durable_batch_land_and_cache')
		cid, tk = ('cccccccc-cccc-cccc-cccc-cccccccccccc', 'tk_dur')
		m_repo, wt_b, wt_u = (root / 'repo', root / 'ꘖ/data/worktrees/w_batch', root / 'ꘖ/data/worktrees/w_unmerged')
		(root / '.git/logs').mkdir(parents=True, exist_ok=True)
		(root / '.git/logs/HEAD').write_text(f"{'1' * 40} {'2' * 40} Dev <d@e> 1798440000 +0300\tmerge task/batch-land-deadbeef: Fast-forward\n", encoding='utf-8')
		LandedRepoResolutionSpecification.mirror_landing(tdir, {'batch': True, 'branch': 'task/w_batch', 'conversation_id': cid, 'kind': 'worktree_land', 'main_repo': m_repo.as_posix(), 'ok': True, 'ts': '2026-12-28T05:00:00+00:00', 'worktree_path': wt_b.as_posix()})
		(tdir / ExecutionReceiptRepository.RECEIPT_FILENAME).write_text('', encoding='utf-8')
		entries = {f'file:{k}': {'denied_at': '2026-12-27T00:00:00+00:00', 'gate_name': 'EXEC-2-TDD-GATE', 'reason': 'x', 'repo_root': p.as_posix(), 'resolved': False, 'target_display': p.name, 'target_key': f'file:{k}', 'tool_name': 'edit_file'} for k, p in (('b', wt_b), ('u1', wt_u), ('u2', root / 'ꘖ/data/worktrees/w_u2'))}
		UnresolvedActionLedger.ledger_path(tdir, tk).write_text(json.dumps({'conversation_id': cid, 'entries': entries, 'turn_key': tk}), encoding='utf-8')
		orig = LandedRepoResolutionSpecification._LandedRepoResolutionSpecification__read_head_log
		with patch('Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.resolve_turns_dir', return_value=tdir), patch.object(LandedRepoResolutionSpecification, '_LandedRepoResolutionSpecification__read_head_log', side_effect=orig) as spy:
			rem = UnresolvedActionLedger.read_unresolved(tdir, tk, conversation_id=cid)
		self.assertEqual(['file:u1', 'file:u2'], [it['target_key'] for it in rem])
		self.assertEqual(1, spy.call_count)
	# 2026-12-29
	# "Resolve rotated worktree landings in LandedRepoResolutionSpecification":
	# https://github.com/dmitry-ai/harness/issues/1210
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		root, tdir = self._tmp_turns('ws_iso_empty_receipts_and_cleanup')
		other, cid, tk = (root.parent / 'foreign_ws', 'dddddddd-dddd-dddd-dddd-dddddddddddd', 'tk_iso')
		(root / '.git/logs').mkdir(parents=True, exist_ok=True)
		(other / '.git/logs').mkdir(parents=True, exist_ok=True)
		wt_ok, wt_no, wt_clean = (root / 'ꘖ/data/worktrees/w_self', root / 'ꘖ/data/worktrees/w_foreign', root / 'ꘖ/data/worktrees/w_clean')
		(root / '.git/logs/HEAD').write_text(f"{'1' * 40} {'2' * 40} Dev <d@e> 1798440000 +0300\tmerge task/w_self: Fast-forward\n{'2' * 40} {'3' * 40} Dev <d@e> 1798440000 +0300\tmerge task/w_clean: Fast-forward\n", encoding='utf-8')
		(other / '.git/logs/HEAD').write_text(f"{'4' * 40} {'5' * 40} Dev <d@e> 1798440000 +0300\tmerge task/w_foreign: Fast-forward\n", encoding='utf-8')
		entries = {'cmd:harness:worktree-cleanup': {'denied_at': '2026-12-28T01:42:20+00:00', 'gate_name': 'EXEC-5-WORKTREE-GATE', 'reason': 'rm', 'repo_root': wt_clean.as_posix(), 'resolved': False, 'target_display': 'rm', 'target_key': 'cmd:harness:worktree-cleanup', 'tool_name': 'run_command'}, 'file:no': {'denied_at': '2026-12-27T19:11:00+00:00', 'gate_name': 'EXEC-2-TDD-GATE', 'reason': 'x', 'repo_root': wt_no.as_posix(), 'resolved': False, 'target_display': 'w_foreign', 'target_key': 'file:no', 'tool_name': 'edit_file'}, 'file:ok': {'denied_at': '2026-12-27T19:11:00+00:00', 'gate_name': 'EXEC-2-TDD-GATE', 'reason': 'x', 'repo_root': wt_ok.as_posix(), 'resolved': False, 'target_display': 'w_self', 'target_key': 'file:ok', 'tool_name': 'edit_file'}}
		UnresolvedActionLedger.ledger_path(tdir, tk).write_text(json.dumps({'conversation_id': cid, 'entries': entries, 'turn_key': tk}), encoding='utf-8')
		(tdir / 'execution-receipts.jsonl').write_text(json.dumps({'branch': 'task/other_done', 'conversation_id': cid, 'kind': 'worktree_land', 'main_repo': other.as_posix(), 'ok': True, 'ts': '2026-12-28T05:00:00+00:00', 'worktree_path': (other / 'ꘖ/data/worktrees/other_done').as_posix()}) + '\n', encoding='utf-8')
		with patch('Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.resolve_turns_dir', return_value=tdir):
			rem = UnresolvedActionLedger.read_unresolved(tdir, tk, conversation_id=cid)
		self.assertEqual(['file:no'], [it['target_key'] for it in rem])
	# 2026-12-29
	# "Resolve rotated worktree landings in LandedRepoResolutionSpecification":
	# https://github.com/dmitry-ai/harness/issues/1210
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		root, tdir = self._tmp_turns('casefold_v1_and_batch_merge')
		cid, tk = ('eeeeeeee-eeee-eeee-eeee-eeeeeeeeeeee', 'tk_cf')
		m_repo, wt_mix, wt_bm = (root / 'code', root / '_/ꘖ/data/worktrees/Mix-Case', root / 'ꘖ/data/worktrees/w_bmerge')
		(m_repo / '.git/logs').mkdir(parents=True, exist_ok=True)
		(m_repo / '.git/logs/HEAD').write_text(f"{'1' * 40} {'2' * 40} Dev <d@e> 1798440000 +0300\tmerge task/Mix-Case: Fast-forward\n", encoding='utf-8')
		with patch('Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.resolve_turns_dir', return_value=tdir), patch('Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.is_suppressed', return_value=False), patch('Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository._ExecutionReceiptRepository__resolve_session_identity', return_value=('antigravity', cid, cid)):
			BatchWorktreeLander._BatchWorktreeLander__record_batch_receipts(m_repo, [{'branch': 'task/w_bmerge', 'wt': wt_bm}], {'landed': True, 'test_runs': 0, 'valid': True}, started_ts='2026-12-28T05:00:00+00:00')
		(tdir / ExecutionReceiptRepository.RECEIPT_FILENAME).write_text('', encoding='utf-8')
		entries = {'cmd:harness:worktree-cleanup': {'denied_at': '2026-12-27T00:00:00+00:00', 'gate_name': 'EXEC-5-WORKTREE-GATE', 'reason': 'rm', 'repo_root': root.as_posix().lower(), 'resolved': False, 'target_display': 'rm', 'target_key': 'cmd:harness:worktree-cleanup', 'tool_name': 'run_command'}, 'file:bm': {'denied_at': '2026-12-27T00:00:00+00:00', 'gate_name': 'EXEC-2-TDD-GATE', 'reason': 'x', 'repo_root': wt_bm.as_posix().lower(), 'resolved': False, 'target_display': 'bm', 'target_key': 'file:bm', 'tool_name': 'edit_file'}, 'file:mix': {'denied_at': '2026-12-27T00:00:00+00:00', 'gate_name': 'EXEC-2-TDD-GATE', 'reason': 'x', 'repo_root': wt_mix.as_posix().lower(), 'resolved': False, 'target_display': 'mix', 'target_key': 'file:mix', 'tool_name': 'edit_file'}}
		UnresolvedActionLedger.ledger_path(tdir, tk).write_text(json.dumps({'conversation_id': cid, 'entries': entries, 'turn_key': tk}), encoding='utf-8')
		with patch('Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.resolve_turns_dir', return_value=tdir):
			rem = UnresolvedActionLedger.read_unresolved(tdir, tk, conversation_id=cid)
		self.assertEqual([], rem)
if '__main__' == __name__:
	unittest.main()