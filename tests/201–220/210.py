# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Hook.AdvisoryBus import AdvisoryBus
from Df.Harness.Hook.PreInvocationGate import PreInvocationGate
from Df.Harness.lib import completion_commands as _warm_cc
from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
from Df.Harness.lib.hook_pre_invocation_ops import dfh_format_turn_begin_message
import atexit
import check_pre_invocation
import hashlib
import json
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
	_WARM = (_warm_cc,)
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
		tdir, cdir = (root / '\ua616/data/turns', be / 'conversations')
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
		tdir = root / '\ua616/data/turns'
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
	# "Implement AdvisoryBus with covered PreInvocation drain":
	# https://github.com/dmitry-ai/harness/issues/1494
	# @used-by :meth:`T210.t5()`
	@staticmethod
	def _seed_ag_dbs(be: Path, cid: str, step: int) -> None:
		with sqlite3.connect(be / 'conversation_summaries.db') as conn:
			conn.execute('CREATE TABLE IF NOT EXISTS conversation_summaries (conversation_id TEXT, parent_conversation_id TEXT)')
			conn.execute('INSERT INTO conversation_summaries VALUES (?, NULL)', (cid,))
		with sqlite3.connect(be / 'conversations' / f'{cid}.db') as conn:
			conn.execute('CREATE TABLE IF NOT EXISTS steps (idx INTEGER, step_type INTEGER, status INTEGER)')
			conn.execute('INSERT INTO steps VALUES (?, 14, 3)', (step,))