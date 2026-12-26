# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Cli.GitShim import GitShim
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from Df.Harness.Gate.WorktreeIsolationGate import WorktreeIsolationGate
from Df.Harness.Git.ActiveWorktreeLocator import ActiveWorktreeLocator
from Df.Harness.Policy.PolicyCircuitBreaker import PolicyCircuitBreaker
from Df.Harness.Policy.PolicyCompilerService import PolicyCompilerService
from Df.Harness.Policy.PolicyPromptBuilder import PolicyPromptBuilder
from Df.Harness.Policy.PriorAssistantContextReader import PriorAssistantContextReader
from Df.Harness.Policy.PriorTurnContext import PriorTurnContext
from Df.Harness.lib import hook_budget_ops
from agent_tools import runtime_snapshot, worktree_flow
import json
import os
import tempfile
import unittest
# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
class T42(unittest.TestCase):
	_WT = Path(__file__).resolve().parents[2]
	_WARM = (AspectCatalog.build_registry(), PreToolRegistry.discover(tool_name='edit_file'), hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(_WT, [r for p in hook_budget_ops.HOOK_TRANSITIVE_POLICIES.values() for r in p['roots']]), runtime_snapshot.is_harness_code_repo, worktree_flow.is_linked_worktree)
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`T42.t10()`
	# @used-by :meth:`T42.t4()`
	# @used-by :meth:`T42.t5()`
	@staticmethod
	def _fake_extractor(payload_fn):
		prompts: list[str] = []
		return SimpleNamespace(extract=lambda prompt, timeout=12.0: (prompts.append(prompt) or {'latency_ms': 1, 'model': 'fake-policy', 'platform': 'antigravity', 'raw_text': json.dumps(payload_fn(next((ln.split(':', 1)[1].strip() for ln in prompt.splitlines() if ln.startswith('package_sha256:')), ''), json.loads(prompt.split('INPUT_JSON:\n', 1)[1])), ensure_ascii=False)}), prompts=prompts)
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`T42.t1()`
	# @used-by :meth:`T42.t10()`
	# @used-by :meth:`T42.t4()`
	# @used-by :meth:`T42.t5()`
	@staticmethod
	def _seed_prior_turn(base: Path, cid: str, response_text: str, policy: dict | None=None) -> Path:
		tdir = base / '\ua616/data/turns'
		resp_path = base / '\ua66e/\u227a/561\u2013580/562.md'
		tdir.mkdir(parents=True, exist_ok=True)
		resp_path.parent.mkdir(parents=True, exist_ok=True)
		header = '```json\n{\n\t"Time": "2026-12-26 22:52:22 UTC+3",\n\t"Project": {\n\t\t"Name": "Harness",\n\t\t"Path": "' + base.as_posix() + '"\n\t}\n}\n```\n\n'
		resp_path.write_text(header + response_text, encoding='utf-8', newline='\n')
		prev = {'aspect_policy': policy if None is not policy else {'deltas': [], 'effective': {'grants': {}, 'restrictions': {}}, 'presets': []}, 'conversation_id': cid, 'key': 'tk-prev', 'native_start_step': 0, 'prepared': {'response_file': str(resp_path)}, 'project_root': str(base), 'status': 'delivered'}
		(tdir / 'tk-prev.json').write_text(json.dumps(prev, ensure_ascii=False), encoding='utf-8')
		return resp_path
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			tdir, cid = (base / '\ua616/data/turns', '11111111-1111-4111-8111-111111111111')
			long_body = ('A' * 3000) + '\nEXEC-5-WORKTREE-GATE blocks C:/server.\n'
			resp_p = self._seed_prior_turn(base, cid, long_body, {'conversation_presets': ['lite'], 'deltas': [], 'presets': ['lite']})
			(tdir / 'tk-other.json').write_text(json.dumps({'aspect_policy': {}, 'conversation_id': '22222222-2222-4222-8222-222222222222', 'key': 'tk-other', 'native_start_step': 5, 'prepared': {'response_file': str(base / 'missing.md')}, 'status': 'delivered'}), encoding='utf-8')
			pctx = PriorAssistantContextReader.load_prior_context(tdir, cid, 'tk-cur', 10)
			self.assertEqual(['lite'], (pctx.policy or {}).get('presets'))
			self.assertIn('EXEC-5-WORKTREE-GATE blocks C:/server.', pctx.assistant_excerpt)
			self.assertNotIn('"Time":', pctx.assistant_excerpt)
			self.assertLessEqual(len(pctx.assistant_excerpt), PriorTurnContext.MAX_EXCERPT_CHARS)
			self.assertEqual(64, len(pctx.excerpt_sha256))
			resp_p.unlink()
			miss = PriorAssistantContextReader.load_prior_context(tdir, cid, 'tk-cur', 10)
			self.assertEqual(('', ''), (miss.assistant_excerpt, miss.excerpt_sha256))
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		base_k = PolicyCircuitBreaker.compute_key('req-1', 'clar-1', 'reg-1')
		same_k = PolicyCircuitBreaker.compute_key('req-1', 'clar-1', 'reg-1', '')
		ctx_k1 = PolicyCircuitBreaker.compute_key('req-1', 'clar-1', 'reg-1', 'ctx-a')
		ctx_k2 = PolicyCircuitBreaker.compute_key('req-1', 'clar-1', 'reg-1', 'ctx-b')
		self.assertEqual(base_k, same_k)
		self.assertNotEqual(base_k, ctx_k1)
		self.assertNotEqual(ctx_k1, ctx_k2)
		ex = {'circuit_key': ctx_k1, 'policy_sha256': 'p1', 'policy_verification_required': False}
		self.assertFalse(PolicyCircuitBreaker.check_key(ex, ctx_k1)['allowed'])
		self.assertTrue(PolicyCircuitBreaker.check_key(ex, ctx_k2)['allowed'])
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		reg = AspectCatalog.build_registry()
		reqs = [{'native_step': 266, 'text': 'сам всё сделай! Мы же уже все гейты сделали гибкими — вот и проверим, как это работает.'}]
		b_empty = PolicyPromptBuilder.build(reg, reqs)
		b_ctx = PolicyPromptBuilder.build(reg, reqs, prior_policy=PriorTurnContext.with_excerpt('EXEC-5-WORKTREE-GATE blocks C:/server.'))
		self.assertNotEqual(b_empty['package_sha256'], b_ctx['package_sha256'])
		self.assertIn('prior_assistant_context', b_ctx['prompt'])
		self.assertIn('["any"]', b_ctx['prompt'])
		self.assertFalse(hasattr(PolicyPromptBuilder, 'MAX_PRIOR_CONTEXT_CHARS'))
		payload = json.loads(b_ctx['prompt'].split('INPUT_JSON:\n', 1)[1])
		self.assertEqual('EXEC-5-WORKTREE-GATE blocks C:/server.', payload['prior_assistant_context'])
		b_big = PolicyPromptBuilder.build(reg, reqs, prior_policy=PriorTurnContext.with_excerpt('X' * 5000))
		big_p = json.loads(b_big['prompt'].split('INPUT_JSON:\n', 1)[1])['prior_assistant_context']
		self.assertLessEqual(len(big_p), PriorTurnContext.MAX_EXCERPT_CHARS)
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			tdir, cid, tk = (base / '\ua616/data/turns', '11111111-1111-4111-8111-111111111111', 'tk-563')
			self._seed_prior_turn(base, cid, 'EXEC-5-WORKTREE-GATE запрещает прямую правку C:/server.')
			(tdir / f'{tk}.json').write_text(json.dumps({'conversation_id': cid, 'key': tk, 'native_start_step': 266, 'status': 'open'}), encoding='utf-8')
			ActiveTurnPointer.write(tdir, cid, {'conversation_id': cid, 'role': 'primary', 'turn_key': tk})
			reqs = [{'native_step': 266, 'text': 'сам всё сделай! Мы же уже все гейты сделали гибкими — вот и проверим, как это работает.'}]
			fake = self._fake_extractor(lambda sha, raw: {'deltas': [{'action': 'GRANT', 'aspect_id': 'gate.worktree_isolation', 'lifetime': 'turn', 'native_step': 266, 'quote': 'сам всё сделай!', 'source_kind': 'user_input', 'surfaces': ['any']}] if 'EXEC-5-WORKTREE-GATE' in raw.get('prior_assistant_context', '') else [], 'package_sha256': sha, 'presets': [], 'schema_version': 1})
			doc = PolicyCompilerService.compile_turn_policy(tdir, tk, conversation_id=cid, platform='antigravity', requests=reqs, registry=AspectCatalog.build_registry(), extractor=fake, persist=True, cur_start_step=266)
			self.assertEqual(['any'], doc['effective']['grants'].get('gate.worktree_isolation'))
			self.assertEqual(1, len(fake.prompts))
			doc2 = PolicyCompilerService.compile_turn_policy(tdir, tk, conversation_id=cid, platform='antigravity', requests=reqs, registry=AspectCatalog.build_registry(), extractor=fake, persist=True, cur_start_step=266)
			self.assertEqual(1, len(fake.prompts))
			self.assertEqual(doc['policy_sha256'], doc2['policy_sha256'])
			live = StageAdapter.resolve_policy(turns_dir=tdir, conversation_id=cid, turn_key=tk)
			self.assertTrue(live.grants_aspect('gate.worktree_isolation', 'code_file'))
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			tdir, cid, tk = (base / '\ua616/data/turns', '11111111-1111-4111-8111-111111111111', 'tk-563b')
			self._seed_prior_turn(base, cid, 'EXEC-5-WORKTREE-GATE blocks C:/server.')
			(tdir / f'{tk}.json').write_text(json.dumps({'conversation_id': cid, 'key': tk, 'native_start_step': 266, 'status': 'open'}), encoding='utf-8')
			ActiveTurnPointer.write(tdir, cid, {'conversation_id': cid, 'role': 'primary', 'turn_key': tk})
			fake_no = self._fake_extractor(lambda sha, raw: {'deltas': [], 'package_sha256': sha, 'presets': [], 'schema_version': 1})
			doc_no = PolicyCompilerService.compile_turn_policy(tdir, tk, conversation_id=cid, platform='antigravity', requests=[{'native_step': 266, 'text': 'покажи статус'}], registry=AspectCatalog.build_registry(), extractor=fake_no, persist=True, cur_start_step=266)
			self.assertEqual({}, doc_no['effective']['grants'])
			wt_gates = tuple((g for g in PreToolRegistry.discover(tool_name='edit_file') if 'agent_tools.gates.worktree_isolation' == g['module']))
			fake_yes = self._fake_extractor(lambda sha, raw: {'deltas': [{'action': 'GRANT', 'aspect_id': 'gate.worktree_isolation', 'lifetime': 'turn', 'native_step': 267, 'quote': 'сам всё сделай', 'source_kind': 'user_input', 'surfaces': ['any']}], 'package_sha256': sha, 'presets': [], 'schema_version': 1})
			PolicyCompilerService.compile_turn_policy(tdir, tk, conversation_id=cid, platform='antigravity', requests=[{'native_step': 267, 'text': 'сам всё сделай'}], registry=AspectCatalog.build_registry(), extractor=fake_yes, persist=True, cur_start_step=266)
			pay = {'conversationId': cid, 'cwd': str(base)}
			args = {'Path': str(base / 'x.conf')}
			with patch.object(PreToolRegistry, 'discover', return_value=wt_gates), patch.object(WorktreeIsolationGate, 'check', return_value='EXEC-5: blocked'):
				self.assertEqual('allow', PreToolRegistry().run('edit_file', args, pay, record_stall=False)['decision'])
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			ws, ext, sub = (base / 'ws', base / 'external-server', base / 'ws/sub')
			tdir = ws / '\ua616/data/turns'
			tdir.mkdir(parents=True)
			sub.mkdir(parents=True)
			(ext / '.git').mkdir(parents=True)
			cid, tk = ('33333333-3333-4333-8333-333333333333', 'tk-cross-1')
			ap = {'effective': {'grants': {'gate.worktree_isolation': ['any']}, 'restrictions': {}}, 'policy_sha256': 'p-cross', 'presets': []}
			(tdir / f'{tk}.json').write_text(json.dumps({'aspect_policy': ap, 'conversation_id': cid, 'key': tk, 'status': 'open'}), encoding='utf-8')
			ActiveTurnPointer.write(tdir, cid, {'conversation_id': cid, 'role': 'primary', 'turn_key': tk})
			with patch.dict(os.environ, {'ANTIGRAVITY_CONVERSATION_ID': cid}, clear=False), patch('Df.Harness.Cli.GitShim.is_agent_git_context', return_value=True):
				_, env = GitShim(['status'], mode='prepare', cwd=sub).run()
			self.assertEqual(str(ws), env.get(StageAdapter.POLICY_ROOT_ENV))
			with patch.object(Path, 'cwd', return_value=ext), patch.dict(os.environ, {StageAdapter.POLICY_ROOT_ENV: str(ws)}, clear=False):
				self.assertTrue(StageAdapter.resolve_live_policy(ext, conversation_id=cid).grants_aspect('gate.worktree_isolation', 'code_file'))
				self.assertFalse(StageAdapter.resolve_live_policy(ext, conversation_id='44444444-4444-4444-8444-444444444444').grants_aspect('gate.worktree_isolation', 'code_file'))
			with patch.object(Path, 'cwd', return_value=sub):
				self.assertTrue(StageAdapter.resolve_live_policy(ext, conversation_id=cid).grants_aspect('gate.worktree_isolation', 'code_file'))
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			ws, ext = (base / 'ws', base / 'server')
			tdir = ws / '\ua616/data/turns'
			tdir.mkdir(parents=True)
			(ext / '.git').mkdir(parents=True)
			(ext / 'vhost.conf').write_text('DocumentRoot /\n', encoding='utf-8')
			now = datetime.now(timezone.utc)
			stale_ts = (now - timedelta(seconds=WorktreeIsolationGate.STALLED_FAILED_TURN_MAX_AGE_SECONDS + 120)).isoformat()
			fresh_ts = (now - timedelta(seconds=60)).isoformat()
			(tdir / 't1.json').write_text(json.dumps({'conversation_id': 'c1', 'status': 'open', 'updated_at': fresh_ts}), encoding='utf-8')
			(tdir / 't2.json').write_text(json.dumps({'conversation_id': 'c2', 'readiness_check': {'verified': False}, 'status': 'open', 'updated_at': stale_ts}), encoding='utf-8')
			old_epoch = (now - timedelta(seconds=WorktreeIsolationGate.STALLED_FAILED_TURN_MAX_AGE_SECONDS + 120)).timestamp()
			os.utime(tdir / 't2.json', (old_epoch, old_epoch))
			gate = WorktreeIsolationGate()
			with patch.object(ActiveWorktreeLocator, 'list_active_worktrees', return_value=[]):
				self.assertIsNone(gate.check('edit_file', {'Path': str(ext / 'vhost.conf')}, {'cwd': str(ws)}))
				(tdir / 't2.json').write_text(json.dumps({'conversation_id': 'c2', 'readiness_check': {'verified': False}, 'status': 'open', 'updated_at': fresh_ts}), encoding='utf-8')
				self.assertIsNotNone(gate.check('edit_file', {'Path': str(ext / 'vhost.conf')}, {'cwd': str(ws)}))
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		all_roots = [r for p in hook_budget_ops.HOOK_TRANSITIVE_POLICIES.values() for r in p['roots']]
		self.assertEqual([], hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(self._WT, all_roots))
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			tdir, cid = (base / '\ua616/data/turns', '55555555-5555-4555-8555-555555555555')
			tdir.mkdir(parents=True)
			bucket = base / '\ua66e/\u227a/1\u201320/5.md'
			bucket.parent.mkdir(parents=True)
			bucket.write_text('```json\n{"example": 1}\n```\nBlocker on step 5.', encoding='utf-8', newline='\n')
			(tdir / 't1.json').write_text(json.dumps({'aspect_policy': {'conversation_presets': ['lite'], 'deltas': [], 'presets': ['lite']}, 'conversation_id': cid, 'key': 't1', 'native_start_step': 1, 'status': 'delivered'}), encoding='utf-8')
			(tdir / 't2.json').write_text(json.dumps({'conversation_id': cid, 'delivery': {'response_file': '\ua66e/\u227a/5.md'}, 'key': 't2', 'native_start_step': 2, 'prepared': {'response_file': str(base / 'stale.md')}, 'project_root': str(base), 'status': 'delivered'}), encoding='utf-8')
			(tdir / 't3.json').write_text(json.dumps({'aspect_policy': {'conversation_presets': ['lite'], 'deltas': [], 'presets': ['lite']}, 'conversation_id': cid, 'key': 't3', 'native_start_step': 3, 'status': 'open'}), encoding='utf-8')
			(tdir / 't4-budget.json').write_text(json.dumps({'aspect_policy': {'presets': ['bogus']}, 'conversation_id': cid, 'native_start_step': 9}), encoding='utf-8')
			pctx = PriorAssistantContextReader.load_prior_context(tdir, cid, 't-cur', 10)
			self.assertEqual(['lite'], (pctx.policy or {}).get('presets'))
			self.assertIn('{"example": 1}', pctx.assistant_excerpt)
			self.assertIn('Blocker on step 5.', pctx.assistant_excerpt)
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			tdir, cid, tk = (base / '\ua616/data/turns', '66666666-6666-4666-8666-666666666666', 'tk-retry')
			self._seed_prior_turn(base, cid, 'EXEC-5-WORKTREE-GATE blocks C:/server.')
			pending = {'circuit_key': None, 'effective': {'grants': {}, 'restrictions': {}}, 'failed_circuit_key': 'old-pre-excerpt-key', 'pending_retry': True, 'policy_sha256': 'p0', 'presets': [], 'retry_attempts': 0}
			(tdir / f'{tk}.json').write_text(json.dumps({'aspect_policy': pending, 'conversation_id': cid, 'key': tk, 'native_start_step': 50, 'status': 'open'}), encoding='utf-8')
			reqs = [{'native_step': 50, 'text': 'сам всё сделай'}]
			fake = self._fake_extractor(lambda sha, raw: {'deltas': [{'action': 'GRANT', 'aspect_id': 'gate.worktree_isolation', 'lifetime': 'turn', 'native_step': 50, 'quote': 'сам всё сделай', 'source_kind': 'user_input', 'surfaces': ['any']}], 'package_sha256': sha, 'presets': [], 'schema_version': 1})
			doc = PolicyCompilerService.compile_turn_policy(tdir, tk, conversation_id=cid, platform='antigravity', requests=reqs, registry=AspectCatalog.build_registry(), extractor=fake, persist=True, cur_start_step=50, is_retry=True)
			self.assertFalse(doc['pending_retry'])
			self.assertEqual(['any'], doc['effective']['grants'].get('gate.worktree_isolation'))
			saved = json.loads((tdir / f'{tk}.json').read_text(encoding='utf-8'))['aspect_policy']
			self.assertFalse(saved['pending_retry'])
			self.assertEqual(['any'], saved['effective']['grants'].get('gate.worktree_isolation'))