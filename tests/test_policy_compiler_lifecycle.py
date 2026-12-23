# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Integrate PolicyCompilerService into turn-begin and O(1) GateEngine projection":
# https://github.com/dmitry-ai/harness/issues/853
from __future__ import annotations
from pathlib import Path
from typing import Any
from unittest.mock import patch
import json
import re
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :meth:`PolicyCompilerLifecycleTests.test_01_compile_turn_policy_circuit_breaker_cache_hit_and_clarification_recompute()`
# @used-by :meth:`PolicyCompilerLifecycleTests.test_02_daemon_timeout_fail_closed_pending_retry_and_single_pretool_retry_cap()`
# @used-by :meth:`PolicyCompilerLifecycleTests.test_03_multi_turn_conversation_inheritance_chronological_grant_revoke_and_presets()`
# @used-by :meth:`PolicyCompilerLifecycleTests.test_04_begin_live_pre_invocation_pointer_and_o1_gate_engine_short_circuit()`
# @used-by :meth:`PolicyCompilerLifecycleTests.test_06_r1_fixes_exhausted_circuit_key_pending_retry_roundtrip_locked_sig_and_turn_carry()`
def _build_registry() -> Any:
	from Df.Harness.Aspect.AspectRegistry import AspectRegistry
	from Df.Harness.Aspect.AspectSpec import AspectSpec
	from Df.Harness.Aspect.Polarity import Polarity
	from Df.Harness.Aspect.Stage import Stage
	reg = AspectRegistry()
	reg.register(AspectSpec(id='doc4.markdown_table', rule_ref='DOC-4', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.PRE_TOOL, Stage.ANSWER_PREPARE}), allowed_surfaces=frozenset({'chat_reply', 'markdown_file'}), default_lifetime='conversation', module_path='Df.Harness.Aspect.Checks._NeverImportedCheck', class_name='NeverImportedCheck'))
	reg.register(AspectSpec(id='turn.read_only', rule_ref='SCOPE-1', polarity=Polarity.OPT_IN_RESTRICTION, waivable=True, stages=frozenset({Stage.PRE_TOOL}), allowed_surfaces=frozenset({'any'}), default_lifetime='turn', module_path='Df.Harness.Aspect.Checks._NeverImportedReadOnly', class_name='NeverImportedReadOnly'))
	reg.register(AspectSpec(id='file3.turn_state_perimeter', rule_ref='FILE-3', polarity=Polarity.HARD_INVARIANT, waivable=False, stages=frozenset({Stage.PRE_TOOL}), allowed_surfaces=frozenset({'any'}), default_lifetime='turn', module_path='Df.Harness.Aspect.Checks.TurnStatePerimeterCheck', class_name='TurnStatePerimeterCheck'))
	return reg
# @used-by :meth:`PolicyCompilerLifecycleTests.test_01_compile_turn_policy_circuit_breaker_cache_hit_and_clarification_recompute()`
# @used-by :meth:`PolicyCompilerLifecycleTests.test_02_daemon_timeout_fail_closed_pending_retry_and_single_pretool_retry_cap()`
# @used-by :meth:`PolicyCompilerLifecycleTests.test_03_multi_turn_conversation_inheritance_chronological_grant_revoke_and_presets()`
# @used-by :meth:`PolicyCompilerLifecycleTests.test_04_begin_live_pre_invocation_pointer_and_o1_gate_engine_short_circuit()`
class _StubExtractor:
	# @used-by :meth:`PolicyCompilerLifecycleTests.test_01_compile_turn_policy_circuit_breaker_cache_hit_and_clarification_recompute()`
	# @used-by :meth:`PolicyCompilerLifecycleTests.test_02_daemon_timeout_fail_closed_pending_retry_and_single_pretool_retry_cap()`
	# @used-by :meth:`PolicyCompilerLifecycleTests.test_03_multi_turn_conversation_inheritance_chronological_grant_revoke_and_presets()`
	# @used-by :meth:`PolicyCompilerLifecycleTests.test_04_begin_live_pre_invocation_pointer_and_o1_gate_engine_short_circuit()`
	# @used-by :meth:`PolicyCompilerLifecycleTests.test_06_r1_fixes_exhausted_circuit_key_pending_retry_roundtrip_locked_sig_and_turn_carry()`
	def __init__(self, responses: list[Any]) -> None:
		self.calls = 0
		self.prompts: list[str] = []
		self.__responses = list(responses)
	# @used-by unused
	def extract(self, prompt: str, *, timeout: float=2.0) -> dict[str, Any]:
		self.calls += 1
		self.prompts.append(prompt)
		m = re.search(r'^package_sha256:\s*([0-9a-f]{64})$', prompt, re.M)
		sha = m.group(1) if None is not m else ''
		nxt = self.__responses.pop(0) if self.__responses else {'deltas': [], 'presets': []}
		if isinstance(nxt, BaseException):
			raise nxt
		payload = {'deltas': nxt.get('deltas', []), 'package_sha256': sha, 'presets': nxt.get('presets', []), 'schema_version': 1}
		return {'latency_ms': 12, 'model': 'stub-flash-lite', 'platform': 'antigravity', 'raw_text': json.dumps(payload, separators=(',', ':'))}
# @used-by :mod:`unittest`
class PolicyCompilerLifecycleTests(unittest.TestCase):
	# @used-by :meth:`PolicyCompilerLifecycleTests.test_04_begin_live_pre_invocation_pointer_and_o1_gate_engine_short_circuit()`
	@staticmethod
	def _seed_begin_workspace(td: str) -> tuple[Path, Path, dict[str, Any]]:
		root = Path(td).resolve()
		(root / '\ua616/data/turns').mkdir(parents=True)
		(root / '\ua66e').mkdir(parents=True)
		be = root / 'backend'
		be.mkdir()
		turn = {'aborted': False, 'compaction': {}, 'completed': False, 'delegation': {}, 'exec5_violations': [], 'final_step': None, 'http_fetch_violations': [], 'issue_actions': [], 'owned': True, 'requests': [{'id': 'r1', 'native_step': 0, 'text': 'Use tables'}], 'start_step': 0, 'touched_files': [], 'turn_id': 'ag-cid-b-0'}
		native = {'active_turn_id': 'ag-cid-b-0', 'conversation_id': 'cid-b', 'native_backend': str(be), 'platform': 'antigravity', 'primary': True, 'source_file': '', 'turns': [turn]}
		return (root, be, native)
	# @used-by :meth:`PolicyCompilerLifecycleTests.test_01_compile_turn_policy_circuit_breaker_cache_hit_and_clarification_recompute()`
	# @used-by :meth:`PolicyCompilerLifecycleTests.test_02_daemon_timeout_fail_closed_pending_retry_and_single_pretool_retry_cap()`
	# @used-by :meth:`PolicyCompilerLifecycleTests.test_03_multi_turn_conversation_inheritance_chronological_grant_revoke_and_presets()`
	# @used-by :meth:`PolicyCompilerLifecycleTests.test_06_r1_fixes_exhausted_circuit_key_pending_retry_roundtrip_locked_sig_and_turn_carry()`
	@staticmethod
	def _seed_turn(td: str, tk: str='tk-1', cid: str='cid-1', start_step: int=0) -> tuple[Path, Path]:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		root = Path(td).resolve()
		turns = root / '\ua616/data/turns'
		turns.mkdir(parents=True, exist_ok=True)
		st_p = turns / f'{tk}.json'
		st_p.write_text(json.dumps({'conversation_id': cid, 'key': tk, 'native_start_step': start_step, 'status': 'open'}), encoding='utf-8')
		ActiveTurnPointer.write(turns, cid, {'canon_root': str(root), 'conversation_id': cid, 'native_start_step': start_step, 'role': 'primary', 'turn_key': tk, 'turns_dir': str(turns)})
		return (root, turns)
	# @used-by :mod:`unittest`
	def test_01_compile_turn_policy_circuit_breaker_cache_hit_and_clarification_recompute(self) -> None:
		from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
		from Df.Harness.Policy.PolicyCompilerService import PolicyCompilerService
		reg = _build_registry()
		d1 = {'action': 'GRANT', 'aspect_id': 'doc4.markdown_table', 'lifetime': 'turn', 'native_step': 0, 'quote': 'Use tables', 'source_kind': 'user_input', 'surfaces': ['chat_reply']}
		d2 = {'action': 'RESTRICT', 'aspect_id': 'turn.read_only', 'lifetime': 'turn', 'native_step': 7, 'quote': 'Read only', 'source_kind': 'clarification', 'surfaces': ['any']}
		ext = _StubExtractor([{'deltas': [d1], 'presets': []}, {'deltas': [d1, d2], 'presets': ['lite']}])
		reqs = [{'native_step': 0, 'text': 'Use tables in your reply'}]
		with tempfile.TemporaryDirectory() as td:
			_, turns = self._seed_turn(td)
			p1 = PolicyCompilerService.compile_turn_policy(turns, 'tk-1', conversation_id='cid-1', platform='antigravity', requests=reqs, registry=reg, extractor=ext)
			self.assertEqual(1, ext.calls)
			self.assertFalse(p1['pending_retry'])
			self.assertEqual({'doc4.markdown_table': ['chat_reply']}, p1['effective']['grants'])
			dig1 = ActivePolicyProjection.read_digest(turns, 'cid-1', 'tk-1')
			self.assertIsNotNone(dig1)
			self.assertEqual({'doc4.markdown_table': ['chat_reply']}, dig1['active_grants'])
			p2 = PolicyCompilerService.compile_turn_policy(turns, 'tk-1', conversation_id='cid-1', platform='antigravity', requests=reqs, registry=reg, extractor=ext)
			self.assertEqual(1, ext.calls)
			self.assertEqual(p1['policy_sha256'], p2['policy_sha256'])
			p3 = PolicyCompilerService.compile_turn_policy(turns, 'tk-1', conversation_id='cid-1', platform='antigravity', requests=reqs, clarifications=[{'answer_step': None, 'answers': [{'id': 'A1', 'text': 'pending'}]}], registry=reg, extractor=ext)
			self.assertEqual(1, ext.calls)
			self.assertEqual(p1['policy_sha256'], p3['policy_sha256'])
			p4 = PolicyCompilerService.compile_turn_policy(turns, 'tk-1', conversation_id='cid-1', platform='antigravity', requests=reqs, clarifications=[{'answer_step': 7, 'answers': [{'id': 'A1', 'text': 'Read only'}]}], registry=reg, extractor=ext)
			self.assertEqual(2, ext.calls)
			self.assertEqual({'turn.read_only': ['any']}, p4['effective']['restrictions'])
			self.assertEqual(['lite'], p4['presets'])
			dig4 = ActivePolicyProjection.read_digest(turns, 'cid-1', 'tk-1')
			self.assertEqual(['lite'], dig4['presets'])
	# @used-by :mod:`unittest`
	def test_02_daemon_timeout_fail_closed_pending_retry_and_single_pretool_retry_cap(self) -> None:
		from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
		from Df.Harness.Policy.PolicyCompilerService import PolicyCompilerService
		reg = _build_registry()
		reqs = [{'native_step': 0, 'text': 'Use tables'}]
		with tempfile.TemporaryDirectory() as td:
			_, turns = self._seed_turn(td, tk='tk-fail', cid='cid-fail')
			ext_fail = _StubExtractor([TimeoutError('daemon timed out'), RuntimeError('still down')])
			base = PolicyCompilerService.compile_turn_policy(turns, 'tk-fail', conversation_id='cid-fail', platform='antigravity', requests=reqs, registry=reg, extractor=ext_fail)
			self.assertTrue(base['pending_retry'])
			self.assertIsNone(base['circuit_key'])
			self.assertEqual({'grants': {}, 'restrictions': {}}, base['effective'])
			self.assertFalse(base['policy_verification_required'])
			self.assertTrue(ActivePolicyProjection.read_digest(turns, 'cid-fail', 'tk-fail')['pending_retry'])
			r1 = PolicyCompilerService.maybe_retry_pending(turns, 'tk-fail', conversation_id='cid-fail', platform='antigravity', requests=reqs, registry=reg, extractor=ext_fail)
			self.assertIsNotNone(r1)
			self.assertEqual(2, ext_fail.calls)
			self.assertFalse(r1['pending_retry'])
			self.assertEqual(1, r1['retry_attempts'])
			r2 = PolicyCompilerService.maybe_retry_pending(turns, 'tk-fail', conversation_id='cid-fail', platform='antigravity', requests=reqs, registry=reg, extractor=ext_fail)
			self.assertIsNone(r2)
			self.assertEqual(2, ext_fail.calls)
			_, turns2 = self._seed_turn(td, tk='tk-rec', cid='cid-rec')
			d1 = {'action': 'GRANT', 'aspect_id': 'doc4.markdown_table', 'lifetime': 'turn', 'native_step': 0, 'quote': 'Use tables', 'source_kind': 'user_input', 'surfaces': ['chat_reply']}
			ext_rec = _StubExtractor([TimeoutError('cold'), {'deltas': [d1], 'presets': []}])
			PolicyCompilerService.compile_turn_policy(turns2, 'tk-rec', conversation_id='cid-rec', platform='antigravity', requests=reqs, registry=reg, extractor=ext_rec)
			recovered = PolicyCompilerService.maybe_retry_pending(turns2, 'tk-rec', conversation_id='cid-rec', platform='antigravity', requests=reqs, registry=reg, extractor=ext_rec)
			self.assertIsNotNone(recovered)
			self.assertFalse(recovered['pending_retry'])
			self.assertIsNotNone(recovered['circuit_key'])
			self.assertEqual({'doc4.markdown_table': ['chat_reply']}, ActivePolicyProjection.read_digest(turns2, 'cid-rec', 'tk-rec')['active_grants'])
	# @used-by :mod:`unittest`
	def test_03_multi_turn_conversation_inheritance_chronological_grant_revoke_and_presets(self) -> None:
		from Df.Harness.Policy.PolicyCompilerService import PolicyCompilerService
		reg = _build_registry()
		g1 = {'action': 'GRANT', 'aspect_id': 'doc4.markdown_table', 'lifetime': 'conversation', 'native_step': 0, 'quote': 'Allow tables everywhere', 'source_kind': 'user_input', 'surfaces': ['chat_reply', 'markdown_file']}
		rv2 = {'action': 'REVOKE', 'aspect_id': 'doc4.markdown_table', 'lifetime': 'conversation', 'native_step': 10, 'quote': 'No tables in markdown files', 'source_kind': 'user_input', 'surfaces': ['markdown_file']}
		rs2 = {'action': 'RESTRICT', 'aspect_id': 'turn.read_only', 'lifetime': 'turn', 'native_step': 10, 'quote': 'Read only this turn', 'source_kind': 'user_input', 'surfaces': ['any']}
		with tempfile.TemporaryDirectory() as td:
			_, turns = self._seed_turn(td, tk='tk-t1', cid='cid-m', start_step=0)
			PolicyCompilerService.compile_turn_policy(turns, 'tk-t1', conversation_id='cid-m', platform='antigravity', requests=[{'native_step': 0, 'text': 'Allow tables'}], registry=reg, extractor=_StubExtractor([{'deltas': [g1], 'presets': ['lite']}]))
			self._seed_turn(td, tk='tk-t2', cid='cid-m', start_step=10)
			p2 = PolicyCompilerService.compile_turn_policy(turns, 'tk-t2', conversation_id='cid-m', platform='antigravity', requests=[{'native_step': 10, 'text': 'Revoke markdown_file, read only'}], registry=reg, extractor=_StubExtractor([{'deltas': [rv2, rs2], 'presets': []}]))
			self.assertEqual({'doc4.markdown_table': ['chat_reply']}, p2['effective']['grants'])
			self.assertEqual({'turn.read_only': ['any']}, p2['effective']['restrictions'])
			self.assertEqual(['lite'], p2['presets'])
			self._seed_turn(td, tk='tk-t3', cid='cid-m', start_step=20)
			p3 = PolicyCompilerService.compile_turn_policy(turns, 'tk-t3', conversation_id='cid-m', platform='antigravity', requests=[{'native_step': 20, 'text': 'Continue'}], registry=reg, extractor=_StubExtractor([{'deltas': [], 'presets': []}]))
			self.assertEqual({'doc4.markdown_table': ['chat_reply']}, p3['effective']['grants'])
			self.assertEqual({}, p3['effective']['restrictions'])
			self.assertEqual(['lite'], p3['presets'])
	# @used-by :mod:`unittest`
	def test_04_begin_live_pre_invocation_pointer_and_o1_gate_engine_short_circuit(self) -> None:
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Aspect.StageContext import StageContext
		from Df.Harness.Hook.PreInvocationGate import PreInvocationGate
		from Df.Harness.Policy.TurnPolicyRepository import TurnPolicyRepository
		from Df.Harness.lib.completion_commands import dfh_begin
		reg = _build_registry()
		g1 = {'action': 'GRANT', 'aspect_id': 'doc4.markdown_table', 'lifetime': 'conversation', 'native_step': 0, 'quote': 'Use tables', 'source_kind': 'user_input', 'surfaces': ['chat_reply']}
		ext = _StubExtractor([{'deltas': [g1], 'presets': []}])
		with tempfile.TemporaryDirectory() as td:
			root, be, native = self._seed_begin_workspace(td)
			res = dfh_begin(root, 'cid-b', platform='antigravity', backend=be, ops={'native': lambda *a, **kw: native, 'policy_extractor': ext, 'policy_registry': reg, 'quota_query': lambda: None})
			self.assertIn('aspect_policy_digest', res)
			self.assertEqual({'doc4.markdown_table': ['chat_reply']}, res['aspect_policy_digest']['active_grants'])
			PreInvocationGate._PreInvocationGate__write_active_pointer({'backend': be, 'canon_root': root, 'conversation_id': 'cid-b', 'max_user_step': 0, 'platform': 'antigravity'}, res)
			turns_dir = root / '\ua616/data/turns'
			with patch.object(TurnPolicyRepository, 'read_policy', side_effect=AssertionError('Must use O(1) pointer digest')):
				pol = StageAdapter.resolve_policy(turns_dir=turns_dir, conversation_id='cid-b', turn_key=res['turn_key'])
			self.assertEqual(frozenset({'chat_reply'}), pol.grants.get('doc4.markdown_table'))
			tgt, ctx = StageAdapter.for_pre_tool({'toolCall': {'args': {'Content': '|a|b|\n|-|-|\n|1|2|\n', 'Path': str(root / '\ua616/data/scratch/answer-x.md')}, 'name': 'write_file'}}, policy=pol)
			dec = GateEngine(reg).evaluate(Stage.PRE_TOOL, tgt, ctx)
			self.assertEqual('allow', dec['decision'])
			self.assertEqual('GRANT', dec['applied_policy_events'][0]['action'])
			self.assertNotIn('Df.Harness.Aspect.Checks._NeverImportedCheck', sys.modules)
			st_p = turns_dir / f"{res['turn_key']}.json"
			st_data = json.loads(st_p.read_text(encoding='utf-8'))
			st_data['drift'] = True
			st_p.write_text(json.dumps(st_data), encoding='utf-8')
			pol_fb = StageAdapter.resolve_policy(turns_dir=turns_dir, conversation_id='cid-b', turn_key=res['turn_key'])
			self.assertEqual(frozenset({'chat_reply'}), pol_fb.grants.get('doc4.markdown_table'))
			self.assertEqual('allow', GateEngine(reg).evaluate(Stage.PRE_TOOL, tgt, StageContext(stage=Stage.PRE_TOOL, target=tgt, raw_text='ok', policy=pol_fb))['decision'])
			self.assertEqual(frozenset(), StageAdapter.resolve_policy().grants.get('doc4.markdown_table', frozenset()))
			self.assertEqual(frozenset({'chat_reply'}), StageAdapter.resolve_policy(policy_doc={'effective': {'grants': {'doc4.markdown_table': ['chat_reply']}}}).grants.get('doc4.markdown_table'))
			self.assertEqual(frozenset({'chat_reply'}), StageAdapter.resolve_policy(digest={'active_grants': {'doc4.markdown_table': ['chat_reply']}}).grants.get('doc4.markdown_table'))
	# @used-by :mod:`unittest`
	def test_05_hot_hook_startup_and_transitive_budgets_clean(self) -> None:
		from Df.Harness.Policy.PolicyCompilerService import PolicyCompilerService
		from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
		self.assertEqual('DaemonPolicyAdapter', type(PolicyCompilerService._PolicyCompilerService__resolve_extractor('antigravity', None, backend=None, instance=None, ops={})).__name__)
		self.assertEqual('DaemonPolicyAdapter', type(PolicyCompilerService._PolicyCompilerService__resolve_extractor('opencode', None, backend=None, instance=None, ops={})).__name__)
		with self.assertRaises(RuntimeError):
			PolicyCompilerService._PolicyCompilerService__resolve_extractor('codex', None, backend=None, instance=None, ops={})
		rels = [
			'scripts/Df/Harness/Aspect/GateEngine.py',
			'scripts/Df/Harness/Aspect/StageAdapter.py',
			'scripts/Df/Harness/Aspect/StageContext.py',
			'scripts/Df/Harness/Aspect/TurnAspectPolicy.py',
			'scripts/Df/Harness/Hook/PreInvocationGate.py',
			'scripts/Df/Harness/Policy/ActivePolicyProjection.py',
			'scripts/Df/Harness/Policy/PolicyCompilerService.py',
			'scripts/Df/Harness/lib/completion_commands.py',
		]
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(WT_ROOT, rels))
	# @used-by :mod:`unittest`
	def test_06_r1_fixes_exhausted_circuit_key_pending_retry_roundtrip_locked_sig_and_turn_carry(self) -> None:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
		from Df.Harness.Hook.PreInvocationGate import PreInvocationGate
		from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
		from Df.Harness.Policy.PolicyCompilerService import PolicyCompilerService
		reg = _build_registry()
		reqs = [{'native_step': 0, 'text': 'Use tables'}]
		with tempfile.TemporaryDirectory() as td:
			root, turns = self._seed_turn(td, tk='tk-f1', cid='cid-f1', start_step=0)
			ext_out = _StubExtractor([TimeoutError('out1'), TimeoutError('out2'), TimeoutError('clar-out')])
			p_fail = PolicyCompilerService.compile_turn_policy(turns, 'tk-f1', conversation_id='cid-f1', platform='antigravity', requests=reqs, registry=reg, extractor=ext_out)
			self.assertTrue(p_fail['pending_retry'])
			self.assertTrue(TurnAspectPolicy.from_dict(p_fail).pending_retry)
			self.assertTrue(StageAdapter.resolve_policy(turns_dir=turns, conversation_id='cid-f1', turn_key='tk-f1').pending_retry)
			PolicyCompilerService.compile_turn_policy(turns, 'tk-f1', conversation_id='cid-f1', platform='antigravity', requests=reqs, registry=reg, extractor=ext_out)
			self.assertEqual(1, ext_out.calls)
			p_exh = PolicyCompilerService.maybe_retry_pending(turns, 'tk-f1', conversation_id='cid-f1', platform='antigravity', requests=reqs, registry=reg, extractor=ext_out)
			self.assertFalse(p_exh['pending_retry'])
			self.assertIsNotNone(p_exh['circuit_key'])
			PolicyCompilerService.compile_turn_policy(turns, 'tk-f1', conversation_id='cid-f1', platform='antigravity', requests=reqs, registry=reg, extractor=ext_out)
			self.assertEqual(2, ext_out.calls)
			p_clar = PolicyCompilerService.compile_turn_policy(turns, 'tk-f1', conversation_id='cid-f1', platform='antigravity', requests=reqs, clarifications=[{'answer_step': 5, 'answers': [{'id': 'A1', 'text': 'Allow'}]}], registry=reg, extractor=ext_out)
			self.assertEqual(3, ext_out.calls)
			self.assertTrue(p_clar['pending_retry'])
			self.assertEqual(0, p_clar['retry_attempts'])
			rs_turn = {'action': 'RESTRICT', 'aspect_id': 'turn.read_only', 'lifetime': 'turn', 'native_step': 0, 'quote': 'RO', 'source_kind': 'user_input', 'surfaces': ['any']}
			_, turns_c = self._seed_turn(td, tk='tk-c1', cid='cid-c', start_step=0)
			PolicyCompilerService.compile_turn_policy(turns_c, 'tk-c1', conversation_id='cid-c', platform='antigravity', requests=reqs, registry=reg, extractor=_StubExtractor([{'deltas': [rs_turn], 'presets': []}]))
			self._seed_turn(td, tk='tk-c2', cid='cid-c', start_step=10)
			ext_c2 = _StubExtractor([{'deltas': [], 'presets': []}])
			PolicyCompilerService.compile_turn_policy(turns_c, 'tk-c2', conversation_id='cid-c', platform='antigravity', requests=[{'native_step': 10, 'text': 'Next'}], registry=reg, extractor=ext_c2)
			self.assertNotIn('"restrictions":{"turn.read_only"', ext_c2.prompts[0])
			stale_dig = {'active_grants': {}, 'active_restrictions': {}, 'compiled_clarifications_count': 0, 'compiled_user_step': 0, 'pending_retry': False, 'policy_sha256': 'stale', 'policy_state_sig': [1, 1], 'policy_verification_required': False, 'presets': []}
			PreInvocationGate._PreInvocationGate__write_active_pointer({'backend': root, 'canon_root': root, 'conversation_id': 'cid-f1', 'max_user_step': 0, 'platform': 'antigravity'}, {'aspect_policy_digest': stale_dig, 'turn_key': 'tk-f1'})
			self.assertIsNone(ActivePolicyProjection.read_digest(turns, 'cid-f1', 'tk-f1'))
	# @used-by :mod:`unittest`
	def test_07_active_policy_projection_ignores_foreign_turns_dir_in_shadow_clone(self) -> None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			real_turns, shadow_turns, launcher_turns = (base / 'real/\ua616/data/turns', base / 'shadow/\ua616/data/turns', base / 'launcher/\ua616/data/turns')
			for d in (real_turns, shadow_turns, launcher_turns):
				d.mkdir(parents=True)
			(shadow_turns / 'tk-s.json').write_text(json.dumps({'conversation_id': 'cid-s', 'key': 'tk-s', 'status': 'open'}), encoding='utf-8')
			ptr = {'canon_root': str(base / 'real'), 'conversation_id': 'cid-s', 'launcher_turns_dir': str(launcher_turns), 'native_start_step': 0, 'role': 'primary', 'turn_key': 'tk-s', 'turns_dir': str(real_turns)}
			ActiveTurnPointer.write(shadow_turns, 'cid-s', ptr)
			ActiveTurnPointer.write(launcher_turns, 'cid-s', ptr)
			before = (launcher_turns / 'cid-s-active-context.json').read_bytes()
			ActivePolicyProjection.sync(shadow_turns, 'cid-s', 'tk-s', {'effective': {'grants': {'doc4.markdown_table': ['chat_reply']}}, 'policy_sha256': 'sha-s', 'schema_version': 1})
			self.assertEqual(before, (launcher_turns / 'cid-s-active-context.json').read_bytes())
if '__main__' == __name__:
	unittest.main()
