# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.HarnessGateSpecs import HarnessGateSpecs
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Gate.NlParserBanSpecification import NlParserBanSpecification
from Df.Harness.Policy.PolicyCircuitBreaker import PolicyCircuitBreaker
from Df.Harness.Policy.PolicyCompilerService import PolicyCompilerService
from Df.Harness.Policy.PolicyPromptBuilder import PolicyPromptBuilder
from Df.Harness.Policy.PriorAssistantContextReader import PriorAssistantContextReader
from Df.Harness.Policy.PriorTurnContext import PriorTurnContext
from Df.Harness.lib import hook_budget_ops
import json
import tempfile
import unittest
# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
class T56(unittest.TestCase):
	_WT = Path(__file__).resolve().parents[2]
	_POLICY_RELS = ('scripts/Df/Harness/Policy/PriorTurnContext.py', 'scripts/Df/Harness/Policy/PriorAssistantContextReader.py', 'scripts/Df/Harness/Policy/PolicyPromptBuilder.py', 'scripts/Df/Harness/Policy/PolicyCircuitBreaker.py', 'scripts/Df/Harness/Policy/PolicyCompilerService.py', 'scripts/Df/Harness/Aspect/HarnessGateSpecs.py')
	_POLICY_SRCS = (lambda wt, rels: tuple(((rel, (wt / rel).read_text(encoding='utf-8')) for rel in rels)))(_WT, _POLICY_RELS)
	_WARM = (AspectCatalog.build_registry(), NlParserBanSpecification.evaluate_source('x = 1\n', rel_path='scripts/x.py'), hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(_WT, [r for p in hook_budget_ops.HOOK_TRANSITIVE_POLICIES.values() for r in p['roots']]))
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertEqual((8, 4800, 3200), (PriorTurnContext.MAX_WINDOW_TURNS, PriorTurnContext.MAX_EXCERPTS_TOTAL_CHARS, PriorTurnContext.MAX_REQUESTS_TOTAL_CHARS))
		reqs = [{'native_step': i, 'status': 'conflict' if 2 == i else 'delivered', 'text': f'req-{i}-' + ('r' * 600), 'turn_key': f't{i}'} for i in range(1, 10)]
		excs = [{'native_step': i, 'text': f'exc-{i}-' + ('e' * 1200), 'turn_key': f't{i}'} for i in range(1, 7)]
		n_reqs, n_excs, h_sha = PriorTurnContext.normalize_window(reqs, excs)
		self.assertLessEqual(sum((len(x['text']) for x in n_reqs)), PriorTurnContext.MAX_REQUESTS_TOTAL_CHARS)
		self.assertLessEqual(sum((len(x['text']) for x in n_excs)), PriorTurnContext.MAX_EXCERPTS_TOTAL_CHARS)
		self.assertEqual('t9', n_reqs[-1]['turn_key'])
		self.assertEqual('t6', n_excs[-1]['turn_key'])
		self.assertEqual(64, len(h_sha))
		ctx = PriorTurnContext(assistant_excerpt='tail', excerpt_sha256='e1', prior_user_requests=n_reqs, prior_assistant_excerpts=n_excs, history_sha256=h_sha)
		ctx2 = ctx.with_policy({'presets': ['lite']}).with_referenced_specs(({'label': 'L', 'text': 'T'},), 'r1')
		self.assertEqual((n_reqs, n_excs, h_sha, {'presets': ['lite']}), (ctx2.prior_user_requests, ctx2.prior_assistant_excerpts, ctx2.history_sha256, ctx2.policy))
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base, cid = (Path(td).resolve(), '11111111-1111-4111-8111-111111111111')
			for i in range(1, 11):
				st = 'conflict' if 5 == i else ('open' if 8 == i else 'delivered')
				resp = None if st in ('conflict', 'open') else f'Blocker-{i} ' + ('B' * 1000)
				self._write_turn(base, f't{i:02d}', {'conversation_id': cid, 'native_start_step': i * 10, 'requests': [{'native_step': i * 10, 'text': f'user-turn-{i}'}], 'status': st}, resp)
			self._write_turn(base, 't99', {'conversation_id': cid, 'native_start_step': 95, 'requests': [{'native_step': 95, 'text': 'dropped-handoff'}], 'status': 'handed_off'})
			self._write_turn(base, 'other', {'conversation_id': '22222222-2222-4222-8222-222222222222', 'native_start_step': 96, 'requests': [{'native_step': 96, 'text': 'other-conv'}], 'status': 'delivered'})
			pctx = PriorAssistantContextReader.load_prior_context(base / '\ua616/data/turns', cid, 't-cur', 120)
			keys = [r['turn_key'] for r in pctx.prior_user_requests]
			self.assertEqual(['t03', 't04', 't05', 't06', 't07', 't08', 't09', 't10'], keys)
			self.assertEqual('conflict', next((r['status'] for r in pctx.prior_user_requests if 't05' == r['turn_key'])))
			self.assertLessEqual(sum((len(e['text']) for e in pctx.prior_assistant_excerpts)), PriorTurnContext.MAX_EXCERPTS_TOTAL_CHARS)
			self.assertIn('Blocker-10', pctx.assistant_excerpt)
			self.assertEqual(64, len(pctx.history_sha256))
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		reg = AspectCatalog.build_registry()
		reqs = [{'native_step': 500, 'text': 'продолжай'}]
		k_base = PolicyCircuitBreaker.compute_key('r1', 'c1', 'v1', PriorTurnContext(excerpt_sha256='e1'))
		k_hist1 = PolicyCircuitBreaker.compute_key('r1', 'c1', 'v1', PriorTurnContext(excerpt_sha256='e1', history_sha256='h1'))
		k_hist2 = PolicyCircuitBreaker.compute_key('r1', 'c1', 'v1', PriorTurnContext(excerpt_sha256='e1', history_sha256='h2'))
		self.assertNotEqual(k_base, k_hist1)
		self.assertNotEqual(k_hist1, k_hist2)
		p_reqs = ({'native_step': 266, 'policy_compiled': False, 'source_kind': 'user_input', 'status': 'conflict', 'text': 'сам всё сделай!', 'turn_key': 't2'},)
		p_excs = ({'native_step': 100, 'text': 'EXEC-5-WORKTREE-GATE blocks C:/server.', 'turn_key': 't1'},)
		built = PolicyPromptBuilder.build(reg, reqs, prior_policy=PriorTurnContext(assistant_excerpt='EXEC-5-WORKTREE-GATE blocks C:/server.', excerpt_sha256='e1', prior_user_requests=p_reqs, prior_assistant_excerpts=p_excs, history_sha256='h1'))
		payload = json.loads(built['prompt'].split('INPUT_JSON:\n', 1)[1])
		self.assertEqual([{'native_step': 266, 'policy_compiled': False, 'source_kind': 'user_input', 'status': 'conflict', 'text': 'сам всё сделай!', 'turn_key': 't2'}], payload['prior_user_requests'])
		self.assertEqual([{'native_step': 100, 'text': 'EXEC-5-WORKTREE-GATE blocks C:/server.', 'turn_key': 't1'}], payload['prior_assistant_excerpts'])
		hdr = built['prompt'].split('INPUT_JSON:\n', 1)[0]
		self.assertTrue('prior_user_requests' in hdr and 'prior_assistant_excerpts' in hdr and 'revoked_aspects' in hdr)
		dirty = PriorTurnContext(prior_user_requests=({'native_step': 'bad', 'text': 'R' * 4000, 'turn_key': 'tx'},), prior_assistant_excerpts=({'native_step': True, 'text': 'E' * 6000, 'turn_key': 'ty'},))
		b_dirty = json.loads(PolicyPromptBuilder.build(reg, reqs, prior_policy=dirty)['prompt'].split('INPUT_JSON:\n', 1)[1])
		self.assertEqual((0, 0), (b_dirty['prior_user_requests'][0]['native_step'], b_dirty['prior_assistant_excerpts'][0]['native_step']))
		self.assertLessEqual(len(b_dirty['prior_assistant_excerpts'][0]['text']), PriorTurnContext.MAX_EXCERPT_CHARS)
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		specs = {s.id: s for s in HarnessGateSpecs.specs()}
		for aid in ('gate.worktree_isolation', 'gate.issue_first', 'gate.code_lifecycle', 'gate.tdd', 'gate.main_checkout_git_mutation'):
			self.assertEqual('conversation', specs[aid].default_lifetime, aid)
		built = PolicyPromptBuilder.build(AspectCatalog.build_registry(), [{'native_step': 1, 'text': 'go'}])
		aspects = {it['id']: it for it in json.loads(built['prompt'].split('INPUT_JSON:\n', 1)[1])['waivable_aspects']}
		self.assertEqual('conversation', aspects['gate.worktree_isolation']['default_lifetime'])
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base, cid, reg = (Path(td).resolve(), '33333333-3333-4333-8333-333333333333', AspectCatalog.build_registry())
			tdir = base / '\ua616/data/turns'
			self._write_turn(base, 'tk-562', {'conversation_id': cid, 'native_start_step': 100, 'requests': [{'native_step': 100, 'text': 'обнови C:/server'}], 'status': 'delivered'}, 'EXEC-5-WORKTREE-GATE блокирует C:/server.')
			self._write_turn(base, 'tk-c2', {'conversation_id': cid, 'native_start_step': 266, 'requests': [{'native_step': 266, 'text': 'сам всё сделай! Мы же уже все гейты сделали гибкими'}], 'status': 'conflict'})
			fake = self._fake_extractor(lambda sha, raw: {'deltas': [{'action': 'GRANT', 'aspect_id': 'gate.worktree_isolation', 'lifetime': 'conversation', 'native_step': 266, 'quote': 'сам всё сделай!', 'source_kind': 'user_input', 'surfaces': ['any']}] if any(('сам всё сделай!' in r.get('text', '') for r in raw.get('prior_user_requests', ()))) and (not (raw.get('active_conversation_policy', {}).get('grants') or {}).get('gate.worktree_isolation')) else [], 'package_sha256': sha, 'presets': [], 'schema_version': 1})
			for tk, step, txt in (('tk-563', 300, 'уточнение 1'), ('tk-564', 400, 'уточнение 2'), ('tk-565', 500, 'доделывай')):
				self._write_turn(base, tk, {'conversation_id': cid, 'native_start_step': step, 'requests': [{'native_step': step, 'text': txt}], 'status': 'open'})
				PolicyCompilerService.compile_turn_policy(tdir, tk, conversation_id=cid, platform='antigravity', requests=[{'native_step': step, 'text': txt}], registry=reg, extractor=fake, persist=True, cur_start_step=step)
			pol5 = StageAdapter.resolve_policy(turns_dir=tdir, conversation_id=cid, turn_key='tk-565')
			self.assertTrue(pol5.grants_aspect('gate.worktree_isolation', 'code_file'))
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base, cid, reg = (Path(td).resolve(), '44444444-4444-4444-8444-444444444444', AspectCatalog.build_registry())
			tdir = base / '\ua616/data/turns'
			f_turn = self._fake_extractor(lambda sha, _raw: {'deltas': [{'action': 'GRANT', 'aspect_id': 'gate.tdd', 'lifetime': 'turn', 'native_step': 10, 'quote': 'только в этом ходе', 'source_kind': 'user_input', 'surfaces': ['any']}, {'action': 'GRANT', 'aspect_id': 'gate.worktree_isolation', 'lifetime': 'conversation', 'native_step': 10, 'quote': 'в этом чате', 'source_kind': 'user_input', 'surfaces': ['any']}], 'package_sha256': sha, 'presets': [], 'schema_version': 1})
			self._write_turn(base, 't1', {'conversation_id': cid, 'native_start_step': 10, 'requests': [{'native_step': 10, 'text': 'x'}], 'status': 'open'})
			PolicyCompilerService.compile_turn_policy(tdir, 't1', conversation_id=cid, platform='antigravity', requests=[{'native_step': 10, 'text': 'x'}], registry=reg, extractor=f_turn, persist=True, cur_start_step=10)
			f_rev = self._fake_extractor(lambda sha, _raw: {'deltas': [{'action': 'REVOKE', 'aspect_id': 'gate.worktree_isolation', 'lifetime': 'conversation', 'native_step': 20, 'quote': 'верни гейт', 'source_kind': 'user_input', 'surfaces': ['any']}], 'package_sha256': sha, 'presets': [], 'schema_version': 1})
			self._write_turn(base, 't2', {'conversation_id': cid, 'native_start_step': 20, 'requests': [{'native_step': 20, 'text': 'верни гейт'}], 'status': 'open'})
			d2 = PolicyCompilerService.compile_turn_policy(tdir, 't2', conversation_id=cid, platform='antigravity', requests=[{'native_step': 20, 'text': 'верни гейт'}], registry=reg, extractor=f_rev, persist=True, cur_start_step=20)
			self.assertEqual({}, d2['effective']['grants'])
			self._write_turn(base, 't3', {'conversation_id': cid, 'native_start_step': 30, 'requests': [{'native_step': 30, 'text': 'next'}], 'status': 'open'})
			d3 = PolicyCompilerService.compile_turn_policy(tdir, 't3', conversation_id=cid, platform='antigravity', requests=[{'native_step': 30, 'text': 'next'}], registry=reg, extractor=self._fake_extractor(lambda sha, _r: {'deltas': [], 'package_sha256': sha, 'presets': [], 'schema_version': 1}), persist=True, cur_start_step=30)
			self.assertEqual({}, d3['effective']['grants'])
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		for rel, src in self._POLICY_SRCS[:3]:
			self.assertEqual([], NlParserBanSpecification.evaluate_source(src, rel_path=rel), rel)
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base, cid, reg = (Path(td).resolve(), '55555555-5555-4555-8555-555555555555', AspectCatalog.build_registry())
			ce = base / '\ua616/data/turns/conflict-reply.md'
			ce.parent.mkdir(parents=True, exist_ok=True)
			ce.write_text('EXEC-5-WORKTREE-GATE conflict blocker.', encoding='utf-8')
			self._write_turn(base, 'tc', {'aspect_policy': {'conversation_deltas': [{'action': 'REVOKE', 'aspect_id': 'gate.worktree_isolation', 'lifetime': 'conversation', 'native_step': 15, 'surfaces': ['any']}], 'effective': {'grants': {}, 'restrictions': {}}, 'pending_retry': False, 'presets': []}, 'clarifications': [{'answer_step': 14, 'answers': [{'id': 'A1', 'text': 'разреши всё'}]}], 'conversation_id': cid, 'delivery': {'conflict_evidence': '\ua616/data/turns/conflict-reply.md', 'native_requests': [{'native_step': 12, 'text': 'сделай сам'}]}, 'native_start_step': 10, 'requests': [{'native_step': 10, 'text': 'initial'}], 'status': 'conflict', 'uncovered_requests': [{'native_step': 11, 'text': 'доделай'}]})
			pctx = PriorAssistantContextReader.load_prior_context(base / '\ua616/data/turns', cid, 't-next', 30)
			by_txt = {r['text']: r for r in pctx.prior_user_requests}
			self.assertTrue(by_txt['initial']['policy_compiled'] and (not by_txt['доделай']['policy_compiled']) and (not by_txt['сделай сам']['policy_compiled']))
			self.assertEqual('clarification', by_txt['разреши всё']['source_kind'])
			self.assertIn('EXEC-5-WORKTREE-GATE conflict blocker.', pctx.assistant_excerpt)
			seen: list[dict] = []
			fake = self._fake_extractor(lambda sha, raw: (seen.append(raw) or {'deltas': [], 'package_sha256': sha, 'presets': [], 'schema_version': 1}))
			PolicyCompilerService.compile_turn_policy(base / '\ua616/data/turns', 't-next', conversation_id=cid, platform='antigravity', requests=[{'native_step': 30, 'text': 'go'}], registry=reg, extractor=fake, persist=False, cur_start_step=30)
			self.assertEqual([{'aspect_id': 'gate.worktree_isolation', 'native_step': 15, 'surfaces': ['any']}], seen[0]['active_conversation_policy']['revoked_aspects'])
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		for rel, src in self._POLICY_SRCS[3:]:
			self.assertEqual([], NlParserBanSpecification.evaluate_source(src, rel_path=rel), rel)
		roots = hook_budget_ops.HOOK_TRANSITIVE_POLICIES['PreInvocationGate.py']['roots'] + hook_budget_ops.HOOK_TRANSITIVE_POLICIES['check_rules_and_server_gate.py']['roots']
		self.assertEqual([], hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(self._WT, roots))
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base, cid = (Path(td).resolve(), '66666666-6666-4666-8666-666666666666')
			self._write_turn(base, 't1_fail', {'aspect_policy': {'compiled_user_step': 10, 'last_error': 'timeout', 'pending_retry': False}, 'conversation_id': cid, 'native_start_step': 10, 'requests': [{'native_step': 10, 'text': 'failed-retry'}], 'status': 'open'})
			self._write_turn(base, 't2_ver', {'aspect_policy': {'compiled_user_step': 20, 'pending_retry': False, 'policy_verification_required': True}, 'conversation_id': cid, 'native_start_step': 20, 'requests': [{'native_step': 20, 'text': 'needs-verify'}], 'status': 'open'})
			self._write_turn(base, 't3_wm', {'aspect_policy': {'compiled_clarifications_count': 1, 'compiled_user_step': 30, 'pending_retry': False}, 'clarifications': [{'answer_step': 31, 'answers': [{'id': 'A1', 'text': 'c-old'}]}, {'answer_step': 35, 'answers': [{'id': 'A2', 'text': 'c-new'}]}], 'conversation_id': cid, 'native_start_step': 30, 'requests': [{'native_step': 30, 'text': 'r-old'}, {'native_step': 34, 'text': 'r-new'}], 'status': 'conflict'})
			self._write_turn(base, 't4_turn', {'conversation_id': cid, 'native_start_step': 40, 'requests': [{'native_step': 40, 'text': 'one-turn-only'}], 'status': 'conflict'})
			self._write_turn(base, 't5_comp', {'aspect_policy': {'compiled_user_step': 50, 'deltas': [{'action': 'GRANT', 'aspect_id': 'gate.tdd', 'lifetime': 'turn', 'native_step': 40, 'source_kind': 'user_input', 'surfaces': ['any']}], 'pending_retry': False}, 'conversation_id': cid, 'native_start_step': 50, 'requests': [{'native_step': 50, 'text': 'after'}], 'status': 'delivered'})
			pctx = PriorAssistantContextReader.load_prior_context(base / '\ua616/data/turns', cid, 't6', 60)
			by_txt = {r['text']: r['policy_compiled'] for r in pctx.prior_user_requests}
			self.assertEqual({'after': True, 'c-new': False, 'c-old': True, 'failed-retry': False, 'needs-verify': False, 'one-turn-only': True, 'r-new': False, 'r-old': True}, by_txt)
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :meth:`T56.t5()`
	# @used-by :meth:`T56.t6()`
	# @used-by :meth:`T56.t8()`
	@staticmethod
	def _fake_extractor(payload_fn):
		prompts: list[str] = []
		return SimpleNamespace(extract=lambda prompt, timeout=12.0: (prompts.append(prompt) or {'latency_ms': 1, 'model': 'fake-policy', 'platform': 'antigravity', 'raw_text': json.dumps(payload_fn(next((ln.split(':', 1)[1].strip() for ln in prompt.splitlines() if ln.startswith('package_sha256:')), ''), json.loads(prompt.split('INPUT_JSON:\n', 1)[1])), ensure_ascii=False)}), prompts=prompts)
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :meth:`T56.t10()`
	# @used-by :meth:`T56.t2()`
	# @used-by :meth:`T56.t5()`
	# @used-by :meth:`T56.t6()`
	# @used-by :meth:`T56.t8()`
	@staticmethod
	def _write_turn(base: Path, name: str, data: dict, resp_text: str | None=None) -> Path:
		tdir = base / '\ua616/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		doc = {'key': name, 'project_root': str(base), **data}
		if None is not resp_text:
			rp = base / f'\ua66e/\u227a/1\u201320/{name}.md'
			rp.parent.mkdir(parents=True, exist_ok=True)
			rp.write_text(resp_text, encoding='utf-8', newline='\n')
			doc['prepared'] = {'response_file': str(rp)}
		p = tdir / f'{name}.json'
		p.write_text(json.dumps(doc, ensure_ascii=False), encoding='utf-8')
		return p