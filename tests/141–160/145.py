# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.AspectSpec import AspectSpec
from Df.Harness.Aspect.Polarity import Polarity
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
# 2026-12-30
# "Wire analytical_mode charter and journal provenance into turn lifecycle":
# https://github.com/dmitry-ai/harness/issues/1342
from Df.Harness.Gate import EmergencyOverrideStore as _warm_eos
from Df.Harness.Gate.FreestyleCompletionSpecification import FreestyleCompletionSpecification
from Df.Harness.Gate.FreestyleOverrideCli import FreestyleOverrideCli
from Df.Harness.Gate.FreestyleOverrideStore import FreestyleOverrideStore
from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
from Df.Harness.lib import cli_registry_defs as defs, completion_core as _warm_cc, path_resolve as _warm_pr, storage as _warm_st
from Df.Harness.lib.hook_runtime_ops import AUX_TURN_SUFFIXES, dfh_iter_turn_state_files
import argparse
import atexit
import json
import os
import tempfile
import unittest
# 2026-12-29
# "Implement FreestyleOverrideStore policy preset and CLI":
# https://github.com/dmitry-ai/harness/issues/1283
class T145(unittest.TestCase):
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		root, tdir = self._tmp_project('store_life')
		cid = '11111111-1111-1111-1111-111111111111'
		self.assertIn('-freestyle.json', AUX_TURN_SUFFIXES)
		with self.assertRaises(ValueError):
			FreestyleOverrideStore.enable(tdir, cid, reason='Agent bypass', options={'trigger_source': 'agent_cli'})
		rec = FreestyleOverrideStore.enable(tdir, cid, reason='Deep architecture analysis', options={'activated_step': 8, 'trigger_source': 'slash_command'})
		self.assertEqual(('active', 1, 'slash_command', 8), (rec['status'], rec['epoch'], rec['trigger_source'], rec['activated_step']))
		self.assertEqual([], dfh_iter_turn_state_files(tdir))
		meta = FreestyleOverrideStore.build_journal_metadata(root, cid)
		self.assertEqual(('slash_command', 'Deep architecture analysis', 'active'), (meta['Trigger'], meta['Reason'], meta['Status']))
		rev = FreestyleOverrideStore.revoke(tdir, cid, reason='Back to strict', revoked_step=12)
		self.assertEqual(('revoked', 2, 12, 12), (rev['status'], rev['epoch'], rev['revoked_step'], rev['revoked_turn_step']))
		self.assertIsNone(FreestyleOverrideStore.load_active(tdir, cid))
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		self.assertEqual((3, 'analyze hooks'), FreestyleOverrideStore.has_slash_enter([{'native_step': 3, 'text': '  /df--freestyle analyze hooks'}]))
		self.assertEqual((4, 'Explicit $df--freestyle command'), FreestyleOverrideStore.has_slash_enter([{'native_step': 4, 'text': '$df--freestyle'}]))
		self.assertIsNone(FreestyleOverrideStore.has_slash_enter([{'native_step': 5, 'text': 'Discuss /df--freestyle later'}]))
		self.assertEqual((6, 'back to code'), FreestyleOverrideStore.has_slash_exit([{'native_step': 6, 'text': '/df--strict back to code'}]))
		self.assertEqual((7, 'Explicit /df--freestyle off command'), FreestyleOverrideStore.has_slash_exit([{'native_step': 7, 'text': '/df--freestyle off'}]))
		self.assertEqual((8, 'done'), FreestyleOverrideStore.has_slash_exit([{'native_step': 8, 'text': '/df--freestyle disable done'}]))
		self.assertIsNone(FreestyleOverrideStore.has_slash_exit([{'native_step': 9, 'text': 'Mention /df--strict in prose'}]))
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		root, tdir = self._tmp_project('payload_pred')
		p_cid, c_cid, r_cid, o_cid = ('aaaaaaaa-1111-1111-1111-111111111111', 'bbbbbbbb-1111-1111-1111-111111111111', 'cccccccc-1111-1111-1111-111111111111', 'dddddddd-1111-1111-1111-111111111111')
		FreestyleOverrideStore.enable(tdir, p_cid, reason='Research', options={'activated_step': 2, 'trigger_source': 'slash_command'})
		ActiveTurnPointer.write(tdir, p_cid, {'canon_root': str(root), 'conversation_id': p_cid, 'role': 'primary', 'turn_key': 'tkp', 'turns_dir': str(tdir)})
		ActiveTurnPointer.write(tdir, c_cid, {'agent': 'research', 'canon_root': str(root), 'conversation_id': c_cid, 'parent_cid': p_cid, 'role': 'child', 'turns_dir': str(tdir)})
		ActiveTurnPointer.write(tdir, r_cid, {'agent': 'arch-auditor', 'canon_root': str(root), 'conversation_id': r_cid, 'parent_cid': p_cid, 'role': 'child', 'turns_dir': str(tdir)})
		ActiveTurnPointer.write(tdir, o_cid, {'agent': 'freestyle-oracle', 'canon_root': str(root), 'conversation_id': o_cid, 'role': 'child', 'turns_dir': str(tdir)})
		self.assertTrue(FreestyleOverrideStore.is_freestyle_payload({'conversationId': p_cid, 'cwd': str(root)}))
		self.assertTrue(FreestyleOverrideStore.is_freestyle_payload({'conversationId': c_cid, 'cwd': str(root)}))
		self.assertFalse(FreestyleOverrideStore.is_freestyle_payload({'conversationId': r_cid, 'cwd': str(root)}))
		self.assertTrue(FreestyleOverrideStore.is_freestyle_payload({'conversationId': o_cid, 'cwd': str(root)}))
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		root, tdir = self._tmp_project('comp_spec')
		cid = '22222222-2222-2222-2222-222222222222'
		ActiveTurnPointer.write(tdir, cid, {'canon_root': str(root), 'conversation_id': cid, 'role': 'primary', 'turn_key': 'tk2', 'turns_dir': str(tdir)})
		FreestyleOverrideStore.enable(tdir, cid, reason='Analyze', options={'activated_step': 5, 'trigger_source': 'slash_command'})
		FreestyleOverrideStore.revoke(tdir, cid, reason='Strict', revoked_step=10)
		self.assertIsNotNone(FreestyleCompletionSpecification.matching_record(tdir, cid, 10))
		self.assertIsNone(FreestyleCompletionSpecification.matching_record(tdir, cid, 11))
		self.assertEqual(10, FreestyleCompletionSpecification.revoked_step_for(tdir, cid))
		self.assertTrue(FreestyleCompletionSpecification.is_step_exempt(tdir, cid, 10))
		self.assertFalse(FreestyleCompletionSpecification.is_step_exempt(tdir, cid, 11))
		pol = FreestyleCompletionSpecification.overlay_policy(TurnAspectPolicy.empty(), tdir, cid, 10)
		self.assertTrue(pol.is_freestyle())
		self.assertFalse(FreestyleCompletionSpecification.overlay_policy(TurnAspectPolicy.empty(), tdir, cid, 11).is_freestyle())
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		root, tdir = self._tmp_project('policy_proj')
		cid, tk = ('33333333-3333-3333-3333-333333333333', 'tk33')
		pol = TurnAspectPolicy.empty().with_freestyle(True)
		hard = AspectSpec(id='hard.test', rule_ref='TEST', polarity=Polarity.HARD_INVARIANT, waivable=False, allowed_surfaces=frozenset({'any'}), stages=frozenset({Stage.PRE_TOOL}), module_path='m', class_name='C')
		waiv = AspectSpec(id='doc4.test', rule_ref='DOC-4', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, allowed_surfaces=frozenset({'any'}), stages=frozenset({Stage.PRE_TOOL}), module_path='m', class_name='C')
		tgt = TargetDescriptor(surface='chat_reply')
		self.assertTrue(pol.is_freestyle() and (not pol.is_emergency()) and (not pol.is_unrestricted()))
		self.assertTrue(pol.is_active(hard, tgt) and (not pol.is_active(waiv, tgt)))
		self.assertEqual('PRESET_FREESTYLE', (pol.applied_event(waiv, tgt) or {}).get('action'))
		(tdir / f'{tk}.json').write_text(json.dumps({'conversation_id': cid, 'key': tk, 'status': 'open'}), encoding='utf-8')
		ActiveTurnPointer.write(tdir, cid, {'canon_root': str(root), 'conversation_id': cid, 'role': 'primary', 'turn_key': tk, 'turns_dir': str(tdir)})
		ActivePolicyProjection.sync_freestyle(tdir, cid, True)
		self.assertIn('freestyle', ((ActiveTurnPointer.read(tdir, cid) or {}).get(ActivePolicyProjection.DIGEST_KEY) or {}).get('presets') or ())
		ActivePolicyProjection.sync_freestyle(tdir, cid, False)
		self.assertNotIn('freestyle', ((ActiveTurnPointer.read(tdir, cid) or {}).get(ActivePolicyProjection.DIGEST_KEY) or {}).get('presets') or ())
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		self.assertEqual(frozenset({'freestyle-disable', 'freestyle-enable', 'freestyle-status'}), defs.FREESTYLE_COMMANDS)
		saved_reg, saved_grp = (dict(defs.REGISTRY), set(defs._LOADED_GROUPS))
		try:
			defs.REGISTRY.clear()
			defs._LOADED_GROUPS.clear()
			sub = argparse.ArgumentParser().add_subparsers(dest='cmd')
			self.assertTrue(defs.dfh_add_registered_parsers(sub, target_cmd='freestyle-status'))
			self.assertTrue(defs.FREESTYLE_COMMANDS.issubset(defs.REGISTRY))
			self.assertIn('freestyle', defs._LOADED_GROUPS)
		finally:
			defs.REGISTRY.clear()
			defs.REGISTRY.update(saved_reg)
			defs._LOADED_GROUPS.clear()
			defs._LOADED_GROUPS.update(saved_grp)
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		root, tdir = self._tmp_project('cli_guard')
		cid = '44444444-4444-4444-4444-444444444444'
		ActiveTurnPointer.write(tdir, cid, {'canon_root': str(root), 'conversation_id': cid, 'role': 'primary', 'turn_key': 'tk4', 'turns_dir': str(tdir)})
		(tdir / 'tk4.json').write_text(json.dumps({'conversation_id': cid, 'key': 'tk4', 'native_start_step': 9, 'status': 'open'}), encoding='utf-8')
		with patch.dict(os.environ, {'ANTIGRAVITY_CONVERSATION_ID': cid}, clear=False), patch.object(TurnScopeResolver, 'resolve_primary_cid', return_value=cid):
			blocked_env = FreestyleOverrideCli.exec_enable(SimpleNamespace(backend=None, conversation=cid, project=root, reason='Agent attempt'))
		self.assertFalse(blocked_env['valid'] or blocked_env['enabled'])
		with patch.dict(os.environ, {'ANTIGRAVITY_AGENT': '', 'ANTIGRAVITY_CONVERSATION_ID': '', 'ANTIGRAVITY_TRAJECTORY_ID': '', 'CODEX_THREAD_ID': '', 'OPENCODE_SESSION_ID': ''}, clear=False), patch.object(FreestyleOverrideCli, '_is_user_tty', return_value=False), patch.object(TurnScopeResolver, 'resolve_primary_cid', return_value=cid):
			blocked_open = FreestyleOverrideCli.exec_enable(SimpleNamespace(backend=None, conversation=cid, project=root, reason='Non-TTY active turn'))
		self.assertFalse(blocked_open['valid'] or blocked_open['enabled'])
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		root, tdir = self._tmp_project('cli_life')
		cid = '55555555-5555-5555-5555-555555555555'
		ActiveTurnPointer.write(tdir, cid, {'canon_root': str(root), 'conversation_id': cid, 'role': 'primary', 'turn_key': 'tk5', 'turns_dir': str(tdir)})
		(tdir / 'tk5.json').write_text(json.dumps({'conversation_id': cid, 'key': 'tk5', 'native_start_step': 9, 'status': 'open'}), encoding='utf-8')
		# 2026-12-31
		# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
		# https://github.com/dmitry-ai/harness/issues/1474
		with patch.dict(os.environ, dict.fromkeys(FreestyleOverrideCli.AGENT_ENV_KEYS, ''), clear=False), patch.object(FreestyleOverrideCli, '_is_user_tty', return_value=True), patch.object(TurnScopeResolver, 'resolve_primary_cid', return_value=cid):
			en = FreestyleOverrideCli.exec_enable(SimpleNamespace(backend=None, conversation=cid, project=root, reason='User shell freestyle'))
			st = FreestyleOverrideCli.exec_status(SimpleNamespace(backend=None, conversation=cid, project=root))
			dis = FreestyleOverrideCli.exec_disable(SimpleNamespace(backend=None, conversation=cid, project=root, reason='Done'))
		self.assertTrue(en['valid'] and en['enabled'] and ('user_cli' == en['record']['trigger_source']))
		self.assertTrue(st['valid'] and st['active'] and ('freestyle' == st['mode']) and dis['valid'] and dis['revoked'])
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		root, tdir = self._tmp_project('f1_f2_guard')
		rev_cid, tk = ('33333333-3333-3333-3333-333333333334', 'tk34')
		reg, pol, tgt = (AspectCatalog.default_registry(), TurnAspectPolicy.empty().with_freestyle(True), TargetDescriptor(surface='chat_reply'))
		perim, tab, doc4 = (reg.get('file3.turn_state_perimeter'), reg.get('browser.user_tab_guard'), reg.get('doc4.markdown_table'))
		self.assertTrue(pol.is_active(perim, tgt) and pol.is_active(tab, tgt) and (None is pol.applied_event(perim, tgt)))
		self.assertTrue((not pol.is_active(doc4, tgt)) and 'PRESET_FREESTYLE' == (pol.applied_event(doc4, tgt) or {}).get('action'))
		(tdir / f'{tk}.json').write_text(json.dumps({'conversation_id': rev_cid, 'key': tk, 'status': 'open'}), encoding='utf-8')
		ActiveTurnPointer.write(tdir, rev_cid, {'agent': 'upwork-aa', 'canon_root': str(root), 'conversation_id': rev_cid, 'role': 'primary', 'turn_key': tk, 'turns_dir': str(tdir)})
		self.assertIsNone(ActivePolicyProjection.sync_freestyle(tdir, rev_cid, True))
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		root, tdir = self._tmp_project('f3_f4_guard')
		p_cid, c_cid, s_cid, r_cid = ('aaaaaaaa-2222-2222-2222-222222222221', 'bbbbbbbb-2222-2222-2222-222222222222', 'cccccccc-2222-2222-2222-222222222223', 'dddddddd-2222-2222-2222-222222222224')
		FreestyleOverrideStore.enable(tdir, p_cid, reason='Research', options={'activated_step': 2, 'trigger_source': 'slash_command'})
		ActiveTurnPointer.write(tdir, c_cid, {'agent': 'research', 'canon_root': str(root), 'conversation_id': c_cid, 'parent_cid': p_cid, 'role': 'child', 'turns_dir': str(tdir)})
		ActiveTurnPointer.write(tdir, s_cid, {'canon_root': str(root), 'conversation_id': s_cid, 'role': 'strategist', 'turns_dir': str(tdir)})
		ActiveTurnPointer.write(tdir, r_cid, {'agent': 'upwork-aa', 'canon_root': str(root), 'conversation_id': r_cid, 'parent_cid': p_cid, 'role': 'child', 'turns_dir': str(tdir)})
		base = TurnAspectPolicy.empty()
		self.assertTrue(FreestyleOverrideStore.overlay_policy(base, tdir, c_cid).is_freestyle() and FreestyleOverrideStore.overlay_policy(base, tdir, s_cid).is_freestyle())
		self.assertTrue(FreestyleOverrideStore.is_freestyle_payload({'conversationId': s_cid, 'cwd': str(root)}))
		self.assertFalse(FreestyleOverrideStore.overlay_policy(base.with_freestyle(True), tdir, r_cid).is_freestyle())
		self.assertEqual((9, 'Explicit $df--freestyle off command'), FreestyleOverrideStore.has_slash_exit([{'native_step': 9, 'text': '$df--freestyle off'}]))
		self.assertEqual((10, 'done'), FreestyleOverrideStore.has_slash_exit([{'native_step': 10, 'text': '/df--freestyle\tdisable done'}]))
		self.assertIsNone(FreestyleOverrideStore.has_slash_enter([{'native_step': 11, 'text': '$df--freestyle off'}]))
		self.assertIsNone(FreestyleOverrideStore.has_slash_enter([{'native_step': 12, 'text': '/df--freestyle  off'}]))
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		l_root, l_tdir = self._tmp_project('f5_handoff_l')
		h_root, h_tdir = self._tmp_project('f5_handoff_h')
		cid = '66666666-6666-6666-6666-666666666666'
		ActiveTurnPointer.write(l_tdir, cid, {'canon_root': str(l_root), 'conversation_id': cid, 'handoff_target_root': str(h_root), 'role': 'primary', 'turn_key': 'tk6', 'turns_dir': str(l_tdir)})
		(h_tdir / 'tk6.json').write_text(json.dumps({'conversation_id': cid, 'key': 'tk6', 'native_start_step': 4, 'status': 'prepared'}), encoding='utf-8')
		clean_env = {'ANTIGRAVITY_AGENT': '', 'ANTIGRAVITY_CONVERSATION_ID': '', 'ANTIGRAVITY_TRAJECTORY_ID': '', 'CODEX_THREAD_ID': '', 'OPENCODE_SESSION_ID': ''}
		with patch.dict(os.environ, {**clean_env, 'ANTIGRAVITY_AGENT': '1'}, clear=False), patch.object(TurnScopeResolver, 'resolve_primary_cid', return_value=cid):
			b_ag = FreestyleOverrideCli.exec_enable(SimpleNamespace(backend=None, conversation=cid, project=l_root, reason='Agent env'))
		with patch.dict(os.environ, clean_env, clear=False), patch.object(FreestyleOverrideCli, '_is_user_tty', return_value=False), patch.object(TurnScopeResolver, 'resolve_primary_cid', return_value=cid):
			b_ho = FreestyleOverrideCli.exec_enable(SimpleNamespace(backend=None, conversation=cid, project=l_root, reason='Prepared handoff'))
		self.assertFalse(b_ag['valid'] or b_ag['enabled'] or b_ho['valid'] or b_ho['enabled'])
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		root, tdir = self._tmp_project('spec_helpers')
		cid = '77777777-7777-7777-7777-777777777777'
		ActiveTurnPointer.write(tdir, cid, {'canon_root': str(root), 'conversation_id': cid, 'role': 'primary', 'turn_key': 'tk7', 'turns_dir': str(tdir)})
		FreestyleOverrideStore.enable(tdir, cid, reason='Analyze', options={'activated_step': 6, 'trigger_source': 'slash_command'})
		FreestyleOverrideStore.revoke(tdir, cid, reason='Done', revoked_step=10)
		steps = FreestyleCompletionSpecification.stop_candidate_steps(10, {'native_start_step': 8}, {'native_start_step': 6})
		self.assertEqual((10, 8, 6), steps)
		rec, hit_step = FreestyleCompletionSpecification.matching_record_for_steps(tdir, cid, steps)
		self.assertTrue(None is not rec and 10 == hit_step)
		self.assertEqual(8, FreestyleCompletionSpecification.resolve_turn_step({'start_step': 8}, None))
		self.assertIsInstance(FreestyleOverrideCli._is_user_tty(), bool)
	# 2026-12-30
	# "Wire analytical_mode charter and journal provenance into turn lifecycle":
	# https://github.com/dmitry-ai/harness/issues/1342
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
		root, tdir = self._tmp_project('an_spec')
		cid, rev_cid = ('77777777-8888-4777-8777-777777777771', '77777777-8888-4777-8777-777777777772')
		ActiveTurnPointer.write(tdir, cid, {'canon_root': str(root), 'conversation_id': cid, 'role': 'primary', 'turn_key': 'tk-an', 'turns_dir': str(tdir)})
		ActiveTurnPointer.write(tdir, rev_cid, {'agent': 'arch-auditor', 'canon_root': str(root), 'conversation_id': rev_cid, 'role': 'child', 'turns_dir': str(tdir)})
		an_st = {'aspect_policy': {'presets': ['analytical']}, 'conversation_id': cid}
		self.assertEqual('analytical_mode', FreestyleCompletionSpecification.completion_provenance_for(tdir, cid, 1, an_st))
		self.assertIsNone(FreestyleCompletionSpecification.completion_provenance_for(tdir, rev_cid, 1, {'aspect_policy': {'presets': ['analytical']}, 'conversation_id': rev_cid}))
		EmergencyOverrideStore.enable(tdir, cid, reason='outage', options={'trigger_source': 'agent_cli'})
		self.assertIsNone(FreestyleCompletionSpecification.completion_provenance_for(tdir, cid, 1, an_st))
		EmergencyOverrideStore.revoke(tdir, cid, reason='done', revoked_step=1)
		self.assertIsNone(FreestyleCompletionSpecification.completion_provenance_for(tdir, cid, 1, an_st))
		self.assertEqual('analytical_mode', FreestyleCompletionSpecification.completion_provenance_for(tdir, cid, 2, an_st))
		FreestyleOverrideStore.enable(tdir, cid, reason='fs', options={'activated_step': 1, 'trigger_source': 'slash_command'})
		self.assertEqual('freestyle_mode', FreestyleCompletionSpecification.completion_provenance_for(tdir, cid, 1, an_st))
	# 2026-12-31
	# "Distinguish intrinsic read-only freestyle from user freestyle in TurnAspectPolicy":
	# https://github.com/dmitry-ai/harness/issues/1486
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		root, tdir = self._tmp_project('intrinsic_split')
		p_cid, c_cid, s_cid, o_cid, r_cid = ('aaaaaaaa-3333-4333-8333-333333333331', 'bbbbbbbb-3333-4333-8333-333333333332', 'cccccccc-3333-4333-8333-333333333333', 'eeeeeeee-3333-4333-8333-333333333335', 'dddddddd-3333-4333-8333-333333333334')
		FreestyleOverrideStore.enable(tdir, p_cid, reason='User session', options={'activated_step': 2, 'trigger_source': 'slash_command'})
		ActiveTurnPointer.write(tdir, c_cid, {'agent': 'research', 'canon_root': str(root), 'conversation_id': c_cid, 'parent_cid': p_cid, 'role': 'child', 'turns_dir': str(tdir)})
		ActiveTurnPointer.write(tdir, s_cid, {'agent': 'arch-strategist', 'canon_root': str(root), 'conversation_id': s_cid, 'role': 'child', 'turns_dir': str(tdir)})
		ActiveTurnPointer.write(tdir, o_cid, {'agent': 'freestyle-oracle', 'canon_root': str(root), 'conversation_id': o_cid, 'role': 'child', 'turns_dir': str(tdir)})
		ActiveTurnPointer.write(tdir, r_cid, {'agent': 'arch-auditor', 'canon_root': str(root), 'conversation_id': r_cid, 'parent_cid': p_cid, 'role': 'child', 'turns_dir': str(tdir)})
		base = TurnAspectPolicy.empty()
		p_pol, c_pol = (FreestyleOverrideStore.overlay_policy(base, tdir, p_cid), FreestyleOverrideStore.overlay_policy(base, tdir, c_cid))
		s_pol, o_pol = (FreestyleOverrideStore.overlay_policy(base, tdir, s_cid), FreestyleOverrideStore.overlay_policy(base, tdir, o_cid))
		self.assertTrue(p_pol.is_freestyle() and (not p_pol.is_intrinsic_freestyle()) and c_pol.is_freestyle() and (not c_pol.is_intrinsic_freestyle()))
		self.assertTrue(s_pol.is_freestyle() and s_pol.is_intrinsic_freestyle() and o_pol.is_freestyle() and o_pol.is_intrinsic_freestyle())
		demoted = FreestyleOverrideStore.overlay_policy(base.with_freestyle(True), tdir, s_cid)
		promoted = FreestyleOverrideStore.overlay_policy(base.with_freestyle(True, intrinsic=True), tdir, p_cid)
		stripped = FreestyleOverrideStore.overlay_policy(base.with_freestyle(True, intrinsic=True), tdir, r_cid)
		self.assertTrue(demoted.is_intrinsic_freestyle() and promoted.is_freestyle() and (not promoted.is_intrinsic_freestyle()))
		self.assertFalse(stripped.is_freestyle() or stripped.is_intrinsic_freestyle())
	# 2027-01-02
	# "Route Gate and TurnStatePerimeterCheck runtime lookups to V3 contours (Slice B2)":
	# https://github.com/dmitry-ai/harness/issues/1711
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		root, _ = self._tmp_project('v3_fos_fb')
		tdir = root / 'ꘖ/Ⰿ/♕/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		(root / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
		(root / 'ꘖ/Ⰿ/♕/paths.json').write_text('{"fs_version":3,"paths":{"turns_dir":"custom"},"version":1}\n', encoding='utf-8')
		cid = '15151515-1711-4151-8151-000000000015'
		FreestyleOverrideStore.enable(tdir, cid, reason='V3 fallback', options={'activated_step': 1, 'trigger_source': 'slash_command'})
		self.assertTrue(FreestyleOverrideStore.is_freestyle_payload({'conversationId': cid, 'cwd': str(root)}))
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`T145.t1()`
	# @used-by :meth:`T145.t10()`
	# @used-by :meth:`T145.t11()`
	# @used-by :meth:`T145.t12()`
	# @used-by :meth:`T145.t13()`
	# @used-by :meth:`T145.t14()`
	# @used-by :meth:`T145.t15()`
	# @used-by :meth:`T145.t3()`
	# @used-by :meth:`T145.t4()`
	# @used-by :meth:`T145.t5()`
	# @used-by :meth:`T145.t7()`
	# @used-by :meth:`T145.t8()`
	# @used-by :meth:`T145.t9()`
	@classmethod
	def _tmp_project(cls, name: str) -> tuple[Path, Path]:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / name
		tdir = root / 'ꘖ/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		return (root, tdir)