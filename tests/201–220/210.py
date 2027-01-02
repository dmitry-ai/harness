# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
# 2026-12-31 "Add per-item dedupe_key support in AdvisoryBus":
# https://github.com/dmitry-ai/harness/issues/1560
from Df.Harness.Git.ActiveWorktreeLocator import ActiveWorktreeLocator
from Df.Harness.Hook.AdvisoryBus import AdvisoryBus
from Df.Harness.Hook.PreInvocationGate import PreInvocationGate
# 2026-12-31 "Add per-item dedupe_key support in AdvisoryBus":
# https://github.com/dmitry-ai/harness/issues/1560
from Df.Harness.Hook.WorkspaceContextFacade import WorkspaceContextFacade
from Df.Harness.Policy.PolicyCompilerService import PolicyCompilerService
from Df.Harness.lib import completion_commands as _warm_cc, completion_core as _warm_co, hook_addon_ops as _warm_ha, hook_opencode_ops as _warm_ho, journal_sync_ops as _warm_js
from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
from Df.Harness.lib.hook_pre_invocation_ops import dfh_format_turn_begin_message
import atexit
import check_pre_invocation
import hashlib
import json
# 2027-01-02
# "Route check_pre_invocation fast-exit turns and pointers to V3 contours":
# https://github.com/dmitry-ai/harness/issues/1708
import os
import pre_invocation_oc_fast
import shutil
import sqlite3
import tempfile
import unittest
# 2026-12-31
# "Implement AdvisoryBus with covered PreInvocation drain":
# https://github.com/dmitry-ai/harness/issues/1494
class T210(unittest.TestCase):
	_TMP = Path(tempfile.mkdtemp(prefix='df_t210_')).resolve()
	# 2026-12-31 "Add per-item dedupe_key support in AdvisoryBus":
	# https://github.com/dmitry-ai/harness/issues/1560
	_WARM = (ActiveWorktreeLocator, PolicyCompilerService, WorkspaceContextFacade, _warm_cc, _warm_co, _warm_ha, _warm_ho, _warm_js, dfh_evaluate_hot_hook_transitive_budgets(Path(__file__).resolve().parents[2], ['scripts/check_pre_invocation.py']))
	_WT = Path(__file__).resolve().parents[2]
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-31
	# "Implement AdvisoryBus with covered PreInvocation drain":
	# https://github.com/dmitry-ai/harness/issues/1494
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		tdir = self._TMP / 't1'
		tdir.mkdir(exist_ok=True)
		d1 = AdvisoryBus.publish(tdir, 'tk1', 'RULE-A', 'Use canonical wrapper')
		self.assertEqual({'decision': 'allow', 'reason': '[HARNESS HINT] (RULE-A): Use canonical wrapper'}, d1)
		self.assertNotIn('additionalContext', d1)
		d2 = AdvisoryBus.publish(tdir, 'tk1', 'RULE-A', 'Use canonical wrapper')
		self.assertEqual({'decision': 'allow'}, d2)
		d3 = AdvisoryBus.publish(tdir, 'tk1', 'RULE-B', 'Prefer rg over find')
		self.assertIn('[HARNESS HINT] (RULE-B):', d3['reason'])
		lines = [json.loads(ln) for ln in AdvisoryBus.advisories_path(tdir, 'tk1').read_text(encoding='utf-8').splitlines() if ln.strip()]
		self.assertEqual(['RULE-A', 'RULE-B'], [row['rule_id'] for row in lines])
	# 2026-12-31
	# "Implement AdvisoryBus with covered PreInvocation drain":
	# https://github.com/dmitry-ai/harness/issues/1494
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		self.assertEqual('urgent_fix', AdvisoryBus.parse_override('HARNESS_ADVISED_OVERRIDE=urgent_fix git push'))
		self.assertEqual('quoted reason', AdvisoryBus.parse_override('HARNESS_ADVISED_OVERRIDE="quoted reason" gh issue view 1'))
		self.assertEqual('', AdvisoryBus.parse_override('git status'))
		tdir = self._TMP / 't2'
		tdir.mkdir(exist_ok=True)
		bind = {'canon_root': self._TMP, 'log_file': None, 'rows': [], 'session_id': 'cid', 'turn_id': 'ag-1', 'turn_key': 'tk2', 'turns_dir': tdir}
		with patch('Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.resolve_turn_context', return_value=bind):
			res = AdvisoryBus.publish_for_payload({'cwd': str(self._TMP)}, 'RULE-P', 'Payload hint', override_reason='manual')
		self.assertIn('(RULE-P)', res['reason'])
		self.assertTrue(AdvisoryBus.advisories_path(tdir, 'tk2').is_file())
		with patch('Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.resolve_turn_context', return_value=None):
			fb = AdvisoryBus.publish_for_payload({'cwd': str(self._TMP)}, 'RULE-X', 'Fallback hint')
		self.assertEqual({'decision': 'allow', 'reason': '[HARNESS HINT] (RULE-X): Fallback hint'}, fb)
	# 2026-12-31
	# "Implement AdvisoryBus with covered PreInvocation drain":
	# https://github.com/dmitry-ai/harness/issues/1494
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		tdir = self._TMP / 't3'
		tdir.mkdir(exist_ok=True)
		AdvisoryBus.publish(tdir, 'tk3', 'RULE-1', 'First hint')
		AdvisoryBus.publish(tdir, 'tk3', 'RULE-2', 'Second hint')
		inj = pre_invocation_oc_fast.format_covered_injection_fast(tdir, 'tk3')
		self.assertIn('injectSteps', inj)
		msg = inj['injectSteps'][0]['systemMessage']['systemMessage']
		self.assertIn('RULE-1', msg)
		self.assertIn('RULE-2', msg)
		self.assertEqual({}, pre_invocation_oc_fast.format_covered_injection_fast(tdir, 'tk3'))
		AdvisoryBus.publish(tdir, 'tk3', 'RULE-3', 'Third hint')
		inj2 = pre_invocation_oc_fast.format_covered_injection_fast(tdir, 'tk3')
		self.assertIn('RULE-3', inj2['injectSteps'][0]['systemMessage']['systemMessage'])
		self.assertNotIn('RULE-1', inj2['injectSteps'][0]['systemMessage']['systemMessage'])
	# 2026-12-31
	# "Implement AdvisoryBus with covered PreInvocation drain":
	# https://github.com/dmitry-ai/harness/issues/1494
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		tdir = self._TMP / 't4'
		tdir.mkdir(exist_ok=True)
		tp = tdir / 'transcript.jsonl'
		tp.write_text('{"step": 1, "type": "TOOL", "output": "mentions CHECKPOINT text"}\n' + ('{"pad":"' + ('x' * 135000) + '"}\n'), encoding='utf-8')
		inj1 = pre_invocation_oc_fast.format_covered_injection_fast(tdir, 'tk4', str(tp))
		msg1 = inj1['injectSteps'][0]['systemMessage']['systemMessage']
		self.assertIn('Context Meter:', msg1)
		self.assertIn('compactions=0', msg1)
		self.assertEqual({}, pre_invocation_oc_fast.format_covered_injection_fast(tdir, 'tk4', str(tp)))
		cur = json.loads(AdvisoryBus.cursor_path(tdir, 'tk4').read_text(encoding='utf-8'))
		self.assertEqual(tp.stat().st_size, cur['t_offset'])
		with tp.open('a', encoding='utf-8') as fh:
			fh.write('{"step": 3, "type": "CHECKPOINT"}\n')
		inj2 = pre_invocation_oc_fast.format_covered_injection_fast(tdir, 'tk4', str(tp))
		self.assertIn('compactions=1', inj2['injectSteps'][0]['systemMessage']['systemMessage'])
	# 2026-12-31
	# "Implement AdvisoryBus with covered PreInvocation drain":
	# https://github.com/dmitry-ai/harness/issues/1494
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		root, be, cid = (self._TMP / 't5_proj', self._TMP / 't5_be', '55555555-5555-4555-8555-555555555555')
		tdir, cdir = (root / 'ꘖ/data/turns', be / 'conversations')
		tdir.mkdir(parents=True, exist_ok=True)
		cdir.mkdir(parents=True, exist_ok=True)
		self._seed_ag_dbs(be, cid, 2)
		tk = hashlib.sha256((json.dumps(['antigravity', str(be.resolve()), cid, f'ag-{cid}-2'], ensure_ascii=False, indent=2) + '\n').encode('utf-8')).hexdigest()[:40]
		(tdir / f'{tk}.json').write_text(json.dumps({'conversation_id': cid, 'key': tk, 'native_start_step': 2, 'native_turn_id': f'ag-{cid}-2', 'status': 'open'}), encoding='utf-8')
		AdvisoryBus.publish(tdir, tk, 'RULE-FAST', 'Covered fast hint')
		out1 = check_pre_invocation.evaluate_pre_invocation_payload({'conversationId': cid, 'cwd': str(root)}, backend_override=be)
		self.assertIn('RULE-FAST', out1['injectSteps'][0]['systemMessage']['systemMessage'])
		self.assertEqual({}, check_pre_invocation.evaluate_pre_invocation_payload({'conversationId': cid, 'cwd': str(root)}, backend_override=be))
	# 2026-12-31
	# "Implement AdvisoryBus with covered PreInvocation drain":
	# https://github.com/dmitry-ai/harness/issues/1494
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		tdir = self._TMP / 't6'
		tdir.mkdir(exist_ok=True)
		AdvisoryBus.publish(tdir, 'tk6', 'RULE-OPEN', 'Uncovered turn hint')
		out = dfh_format_turn_begin_message(self._TMP, {'advisories': AdvisoryBus.drain(tdir, 'tk6'), 'turn_key': 'tk6'}, conversation_id='cid6')
		msg = out['injectSteps'][0]['systemMessage']['systemMessage']
		self.assertIn('turn_key=tk6', msg)
		self.assertIn('RULE-OPEN', msg)
		self.assertEqual([], AdvisoryBus.drain(tdir, 'tk6'))
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(self._WT, ['scripts/check_pre_invocation.py', 'scripts/pre_invocation_oc_fast.py', 'scripts/Df/Harness/Hook/PreInvocationGate.py']))
	# 2026-12-31
	# "Implement AdvisoryBus with covered PreInvocation drain":
	# https://github.com/dmitry-ai/harness/issues/1494
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		root = self._TMP / 't8_proj'
		tdir = root / 'ꘖ/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		AdvisoryBus.publish(tdir, 'tk8', 'RULE-GATE', 'Gate drain hint')
		ag_ctx = {'backend': self._TMP / 'be8', 'brain_dir': self._TMP, 'canon_root': root, 'conversation_id': 'cid8', 'conversations_dir': self._TMP, 'platform': 'opencode', 't_path': None}
		# @used-by :meth:`T210.t8()`
		def _begin(_r, _c, **_k):
			return {'role': 'primary', 'status': 'open', 'turn_key': 'tk8'}
		with patch('Df.Harness.Hook.WorkspaceContextFacade.WorkspaceContextFacade.resolve_pre_invocation', return_value=(None, ag_ctx)), patch('Df.Harness.lib.hook_opencode_ops.dfh_oc_latest_user_turn', return_value=(1, 'hi')), patch('Df.Harness.lib.hook_pre_invocation_ops.dfh_resolve_opencode_pre_invocation_target', return_value=root), patch('Df.Harness.Git.ActiveWorktreeLocator.ActiveWorktreeLocator.list_active_worktrees', return_value=[]), patch('Df.Harness.lib.hook_addon_ops.dfh_format_pre_invocation_companion_warning', return_value=''):
			out = PreInvocationGate({'cwd': str(root)}, begin_fn=_begin).run()
		self.assertIn('RULE-GATE', out['injectSteps'][0]['systemMessage']['systemMessage'])
	# 2026-12-31
	# "Implement AdvisoryBus with covered PreInvocation drain":
	# https://github.com/dmitry-ai/harness/issues/1494
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		missing = self._TMP / 't7_missing'
		out_m = AdvisoryBus.publish(missing, 'tk7', 'RULE-M', 'Missing dir hint')
		self.assertEqual({'decision': 'allow', 'reason': '[HARNESS HINT] (RULE-M): Missing dir hint'}, out_m)
		tdir = self._TMP / 't7'
		tdir.mkdir(exist_ok=True)
		with patch('Df.Harness.Hook.AdvisoryBus.dfh_locked', side_effect=TimeoutError('busy')):
			out_t = AdvisoryBus.publish(tdir, 'tk7', 'RULE-T', 'Lock busy hint')
		self.assertEqual({'decision': 'allow', 'reason': '[HARNESS HINT] (RULE-T): Lock busy hint'}, out_t)
	# 2026-12-31
	# "Eliminate per-step turns_dir scans and redundant fsync writes in PreInvocation fast-exit":
	# https://github.com/dmitry-ai/harness/issues/1537
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		tdir = self._TMP / 't9'
		tdir.mkdir(exist_ok=True)
		cid = '99999999-9999-4999-8999-999999999999'
		(tdir / 'legacy.json').write_text(json.dumps({'conversation_id': cid, 'status': 'handed_off'}), encoding='utf-8')
		self.assertTrue(check_pre_invocation._fast_has_handoff(tdir, cid))
		self.assertTrue((tdir / 'handoff-index/index-v1.json').is_file())
		self.assertTrue((tdir / f'handoff-index/{cid}.json').is_file())
		self.assertEqual([], [p.name for p in tdir.glob('*.json') if 'legacy.json' != p.name])
		with patch.object(Path, 'iterdir', side_effect=AssertionError('must not scan turns_dir')):
			self.assertTrue(check_pre_invocation._fast_has_handoff(tdir, cid))
			self.assertFalse(check_pre_invocation._fast_has_handoff(tdir, 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'))
		tfail = self._TMP / 't9_fail'
		tfail.mkdir(exist_ok=True)
		(tfail / 'legacy.json').write_text(json.dumps({'conversation_id': cid, 'status': 'handed_off'}), encoding='utf-8')
		with patch.object(pre_invocation_oc_fast, 'atomic_write_json_fast', return_value=False):
			self.assertTrue(check_pre_invocation._fast_has_handoff(tfail, cid))
		self.assertFalse((tfail / 'handoff-index/index-v1.json').exists())
	# 2026-12-31
	# "Eliminate per-step turns_dir scans and redundant fsync writes in PreInvocation fast-exit":
	# https://github.com/dmitry-ai/harness/issues/1537
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		tdir = self._TMP / 't10'
		tdir.mkdir(exist_ok=True)
		cid = '10101010-1010-4101-8101-101010101010'
		doc = {'aspect_policy_digest': {'policy_sha256': 'abc'}, 'conversation_id': cid, 'role': 'primary', 'state_sig': [1, 2], 'turn_key': 'tk1', 'updated_at': '2026-12-31T00:00:01+00:00'}
		check_pre_invocation._fast_write_active_context(tdir, cid, doc)
		no_pol = {k: v for k, v in doc.items() if 'aspect_policy_digest' != k}
		with patch.object(pre_invocation_oc_fast, 'atomic_write_json_fast', wraps=pre_invocation_oc_fast.atomic_write_json_fast) as m_wr:
			check_pre_invocation._fast_write_active_context(tdir, cid, {**no_pol, 'updated_at': '2026-12-31T00:00:09+00:00'})
			self.assertEqual(0, m_wr.call_count)
			check_pre_invocation._fast_write_active_context(tdir, cid, {**no_pol, 'role': 'updated', 'updated_at': '2026-12-31T00:00:10+00:00'})
			self.assertEqual(1, m_wr.call_count)
		saved = json.loads((tdir / f'{cid}-active-context.json').read_text(encoding='utf-8'))
		self.assertEqual({'policy_sha256': 'abc'}, saved.get('aspect_policy_digest'))
	# 2026-12-31
	# "Eliminate per-step turns_dir scans and redundant fsync writes in PreInvocation fast-exit":
	# https://github.com/dmitry-ai/harness/issues/1537
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		tdir = self._TMP / 't11'
		tdir.mkdir(exist_ok=True)
		tp = tdir / 'small.jsonl'
		tp.write_text('{"step": 1, "type": "TOOL"}\n', encoding='utf-8')
		with patch.object(pre_invocation_oc_fast, 'atomic_write_json_fast', wraps=pre_invocation_oc_fast.atomic_write_json_fast) as m_wr:
			self.assertEqual({}, pre_invocation_oc_fast.format_covered_injection_fast(tdir, 'tk11', str(tp)))
			self.assertEqual(0, m_wr.call_count)
			with tp.open('a', encoding='utf-8') as fh:
				fh.write('{"pad":"' + ('x' * 135000) + '"}\n')
			inj = pre_invocation_oc_fast.format_covered_injection_fast(tdir, 'tk11', str(tp))
			self.assertIn('Context Meter:', inj['injectSteps'][0]['systemMessage']['systemMessage'])
			self.assertEqual(1, m_wr.call_count)
			with tp.open('a', encoding='utf-8') as fh:
				fh.write('{"step": 2, "type": "TOOL"}\n')
			self.assertEqual({}, pre_invocation_oc_fast.format_covered_injection_fast(tdir, 'tk11', str(tp)))
			self.assertEqual(1, m_wr.call_count)
	# 2026-12-31
	# "Eliminate per-step turns_dir scans and redundant fsync writes in PreInvocation fast-exit":
	# https://github.com/dmitry-ai/harness/issues/1537
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		from Df.Harness.lib.completion_recovery import _handoff_single_turn
		tdir, target = (self._TMP / 't12_launcher', self._TMP / 't12_target')
		tdir.mkdir(exist_ok=True)
		target.mkdir(exist_ok=True)
		cid = '12121212-1212-4121-8121-121212121212'
		sf = tdir / 'turn12.json'
		sf.write_text(json.dumps({'conversation_id': cid, 'key': 'turn12', 'requests': [], 'status': 'open'}), encoding='utf-8')
		with patch('Df.Harness.lib.completion_recovery.TurnTelemetryRepository.sync_handoff_pointer'), patch('Df.Harness.lib.completion_recovery.dfh_release_turn_steps'):
			res = _handoff_single_turn(sf, self._TMP / 't12_lroot', target, 'job-12', {'directory': lambda *_: tdir, 'folder': lambda *_: target, 'persist': lambda p, v: p.write_text(json.dumps(v), encoding='utf-8')})
		self.assertEqual('handed_off', (res or {}).get('status'))
		self.assertTrue((tdir / f'handoff-index/{cid}.json').is_file())
		with patch.object(Path, 'iterdir', side_effect=AssertionError('must not scan turns_dir')):
			self.assertTrue(check_pre_invocation._fast_has_handoff(tdir, cid))
	# 2026-12-31
	# "Cap interactive PreInvocation PolicyCompilerService timeout to 4.0s":
	# https://github.com/dmitry-ai/harness/issues/1541
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Policy.PolicyCompilerService import PolicyCompilerService
		self.assertEqual((4.0, 12.0), (PolicyCompilerService.INTERACTIVE_TIMEOUT_S, PolicyCompilerService.DEFAULT_TIMEOUT_S))
		root, seen_kw, seen_to = (self._TMP / 't13_proj', [], [])
		tdir = root / 'ꘖ/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		ag_ctx = {'backend': self._TMP / 'be13', 'brain_dir': self._TMP, 'canon_root': root, 'conversation_id': 'cid13', 'conversations_dir': self._TMP, 'platform': 'opencode', 't_path': None}
		# @used-by :meth:`T210.t13()`
		def _begin(_r, _c, **kw):
			seen_kw.append(kw)
			return {'role': 'primary', 'status': 'open', 'turn_key': 'tk13'}
		with patch('Df.Harness.Hook.WorkspaceContextFacade.WorkspaceContextFacade.resolve_pre_invocation', return_value=(None, ag_ctx)), patch('Df.Harness.lib.hook_opencode_ops.dfh_oc_latest_user_turn', return_value=(1, 'hi')), patch('Df.Harness.lib.hook_pre_invocation_ops.dfh_resolve_opencode_pre_invocation_target', return_value=root), patch('Df.Harness.Git.ActiveWorktreeLocator.ActiveWorktreeLocator.list_active_worktrees', return_value=[]), patch('Df.Harness.lib.hook_addon_ops.dfh_format_pre_invocation_companion_warning', return_value=''):
			PreInvocationGate({'cwd': str(root)}, begin_fn=_begin).run()
		self.assertEqual(4.0, seen_kw[0].get('policy_timeout_s'))
		# @used-by :meth:`T210.t13()`
		class _SlowExt:
			# @used-by :meth:`T210.t13()`
			def extract(self, _prompt, *, timeout=12.0):
				seen_to.append(timeout)
				raise TimeoutError('slow daemon')
		val = {'conversation_id': 'cid13', 'key': 'tk13', 'platform': 'antigravity', 'requests': [{'native_step': 1, 'text': 'hi'}], 'status': 'open'}
		PolicyCompilerService.compile_in_begin(root, {'conversation_id': 'cid13', 'platform': 'antigravity'}, {'requests': val['requests'], 'start_step': 1}, val, ops={'folder': lambda _r: tdir, 'policy_extractor': _SlowExt(), 'policy_registry': AspectCatalog.build_registry(), 'policy_timeout_s': 4.0})
		self.assertEqual(([4.0], True), (seen_to, bool(val['aspect_policy'].get('pending_retry'))))
	# 2026-12-31 "Add per-item dedupe_key support in AdvisoryBus":
	# https://github.com/dmitry-ai/harness/issues/1560
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		tdir = self._TMP / 't14'
		tdir.mkdir(exist_ok=True)
		a1 = AdvisoryBus.publish_item(tdir, 'tk14', {'dedupe_key': 'a.py:111', 'hint': 'a v1', 'rule_id': 'CODE-SIZE-RATCHET-GATE'})
		a1_dup = AdvisoryBus.publish_item(tdir, 'tk14', {'dedupe_key': 'a.py:111', 'hint': 'a v1', 'rule_id': 'CODE-SIZE-RATCHET-GATE'})
		a2 = AdvisoryBus.publish_item(tdir, 'tk14', {'dedupe_key': 'a.py:222', 'hint': 'a v2', 'rule_id': 'CODE-SIZE-RATCHET-GATE'})
		b1 = AdvisoryBus.publish_item(tdir, 'tk14', {'dedupe_key': 'b.py:111', 'hint': 'b v1', 'rule_id': 'CODE-SIZE-RATCHET-GATE'})
		self.assertIn('a v1', a1.get('reason') or '')
		self.assertEqual({'decision': 'allow'}, a1_dup)
		self.assertIn('a v2', a2.get('reason') or '')
		self.assertIn('b v1', b1.get('reason') or '')
		rows = [json.loads(ln) for ln in AdvisoryBus.advisories_path(tdir, 'tk14').read_text(encoding='utf-8').splitlines() if ln.strip()]
		self.assertEqual(['a.py:111', 'a.py:222', 'b.py:111'], [row.get('dedupe_key') for row in rows])
		bind = {'canon_root': self._TMP, 'log_file': None, 'rows': [], 'session_id': 'cid14', 'turn_id': 'ag-14', 'turn_key': 'tk14', 'turns_dir': tdir}
		with patch('Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.resolve_turn_context', return_value=bind):
			self.assertEqual({'decision': 'allow'}, AdvisoryBus.publish_item_for_payload({'cwd': str(self._TMP)}, {'dedupe_key': 'b.py:111', 'hint': 'b v1', 'rule_id': 'CODE-SIZE-RATCHET-GATE'}))
			self.assertIn('c v1', AdvisoryBus.publish_item_for_payload({'cwd': str(self._TMP)}, {'dedupe_key': 'c.py:111', 'hint': 'c v1', 'rule_id': 'CODE-SIZE-RATCHET-GATE'}).get('reason') or '')
	# 2027-01-01
	# "Isolate current-turn PreInvocation initialization before foreign reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1615
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t15(self) -> None:
		root, events, seen_kw = (self._TMP / 't15_proj', [], [])
		tdir = root / 'ꘖ/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		AdvisoryBus.publish_item(tdir, 'tk15', {'dedupe_key': 'd15', 'hint': 'adv15', 'rule_id': 'TEST-RULE'})
		ag_ctx = {'backend': self._TMP / 'be15', 'brain_dir': self._TMP, 'canon_root': root, 'conversation_id': 'cid15', 'conversations_dir': self._TMP, 'platform': 'opencode', 't_path': None}
		# @used-by :meth:`T210.t15()`
		def _begin(_r, _c, **kw):
			events.append('begin')
			seen_kw.append(kw)
			return {'conversation_id': 'cid15', 'role': 'primary', 'status': 'open', 'turn_key': 'tk15'}
		# @used-by :meth:`T210.t15()`
		def _foreign(_r, _cid, **_kw):
			events.append(('foreign', (tdir / 'cid15-active-context.json').is_file(), not (tdir / 'tk15-advisories.cursor').is_file()))
			raise RuntimeError('foreign boom')
		with patch('Df.Harness.Hook.WorkspaceContextFacade.WorkspaceContextFacade.resolve_pre_invocation', return_value=(None, ag_ctx)), patch('Df.Harness.lib.hook_opencode_ops.dfh_oc_latest_user_turn', return_value=(1, 'hi')), patch('Df.Harness.lib.hook_pre_invocation_ops.dfh_resolve_opencode_pre_invocation_target', return_value=root), patch('Df.Harness.Git.ActiveWorktreeLocator.ActiveWorktreeLocator.list_active_worktrees', return_value=[]), patch('Df.Harness.lib.hook_addon_ops.dfh_format_pre_invocation_companion_warning', return_value=''), patch('Df.Harness.lib.journal_sync_ops.dfh_reconcile_foreign_open_reservations', side_effect=_foreign):
			out = PreInvocationGate({'cwd': str(root)}, begin_fn=_begin).run()
		self.assertTrue(seen_kw[0].get('defer_foreign_reconcile'))
		self.assertEqual(['begin', ('foreign', True, True)], events)
		self.assertIn('adv15', json.dumps(out))
	# 2027-01-02
	# "Route check_pre_invocation fast-exit turns and pointers to V3 contours":
	# https://github.com/dmitry-ai/harness/issues/1708
	# @used-by :mod:`unittest`
	def t16(self) -> None:
		root = self._TMP / 't16_v3'
		tdir = root / 'ꘖ/Ⰿ/♕/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		(root / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
		ptr = root / 'ꘖ/♺/active-turns/cid16.json'
		seen_tmp: list[Path] = []
		orig_open = os.open
		# @used-by :meth:`T210.t16()`
		def _spy_open(path, *a, **k):
			seen_tmp.append(Path(path).parent)
			return orig_open(path, *a, **k)
		with patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '1'}), patch('os.open', side_effect=_spy_open):
			self.assertTrue(pre_invocation_oc_fast.atomic_write_json_fast(ptr, {'role': 'primary'}))
			self.assertTrue(pre_invocation_oc_fast.write_handoff_marker_fast(tdir, 'cid16'))
		self.assertTrue(ptr.is_file() and b'*\n' == (root / 'ꘖ/♺/.gitignore').read_bytes())
		self.assertIn(root / 'ꘖ/♺/atomic-tmp', seen_tmp)
		self.assertNotIn(tdir / 'handoff-index', seen_tmp)
		AdvisoryBus.publish_item(tdir, 'tk16', {'dedupe_key': 'd16', 'hint': 'adv16', 'rule_id': 'R16'})
		with patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '1'}):
			rows = pre_invocation_oc_fast.drain_advisories_fast(tdir, 'tk16')
		self.assertEqual(1, len(rows))
		self.assertTrue((root / 'ꘖ/♺/turns/tk16/advisories.cursor').is_file())
		self.assertFalse((tdir / 'tk16-advisories.cursor').exists())
	# 2026-12-31
	# "Implement AdvisoryBus with covered PreInvocation drain":
	# https://github.com/dmitry-ai/harness/issues/1494
	# @used-by :meth:`T210.t5()`
	@staticmethod
	def _seed_ag_dbs(be: Path, cid: str, step: int) -> None:
		# 2026-12-31
		# "Eliminate per-step turns_dir scans and redundant fsync writes in PreInvocation fast-exit":
		# https://github.com/dmitry-ai/harness/issues/1537
		with sqlite3.connect(be / 'conversation_summaries.db') as conn:
			conn.execute('PRAGMA synchronous=OFF')
			conn.execute('CREATE TABLE IF NOT EXISTS conversation_summaries (conversation_id TEXT, parent_conversation_id TEXT)')
			conn.execute('INSERT INTO conversation_summaries VALUES (?, NULL)', (cid,))
		with sqlite3.connect(be / 'conversations' / f'{cid}.db') as conn:
			conn.execute('PRAGMA synchronous=OFF')
			conn.execute('CREATE TABLE IF NOT EXISTS steps (idx INTEGER, step_type INTEGER, status INTEGER)')
			conn.execute('INSERT INTO steps VALUES (?, 14, 3)', (step,))