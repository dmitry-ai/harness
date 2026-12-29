# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
# 2026-12-29
# "Preserve same-turn Emergency Mode waiver on StopGate after emergency-disable":
# https://github.com/dmitry-ai/harness/issues/1241
from unittest.mock import patch
from Df.Harness.Aspect import AnswerPrepareReceipt as _warm_apr, AspectCatalog as _warm_ac, HarnessGateSpecs as _warm_hgs
from Df.Harness.Aspect.AspectSpec import AspectSpec
from Df.Harness.Aspect.Polarity import Polarity
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
# 2026-12-29
# "Preserve same-turn Emergency Mode waiver on StopGate after emergency-disable":
# https://github.com/dmitry-ai/harness/issues/1241
from Df.Harness.Gate.EmergencyCompletionSpecification import EmergencyCompletionSpecification
from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
# 2026-12-29
# "Preserve same-turn Emergency Mode waiver on StopGate after emergency-disable":
# https://github.com/dmitry-ai/harness/issues/1241
from Df.Harness.Gate.EmergencyReportSpecification import EmergencyReportSpecification
from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
# 2026-12-29
# "Preserve same-turn Emergency Mode waiver on StopGate after emergency-disable":
# https://github.com/dmitry-ai/harness/issues/1241
from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
# 2026-12-29
# "Preserve same-turn Emergency Mode waiver on StopGate after emergency-disable":
# https://github.com/dmitry-ai/harness/issues/1241
from Df.Harness.Gate.StopChecksGate import StopChecksGate
# 2026-12-29
# "Preserve same-turn Emergency Mode waiver on StopGate after emergency-disable":
# https://github.com/dmitry-ai/harness/issues/1241
from Df.Harness.Hook.EmergencyCapturer import EmergencyCapturer
from Df.Harness.Hook.StopGate import StopGate
from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
from Df.Harness.lib.hook_runtime_ops import AUX_TURN_SUFFIXES, dfh_iter_turn_state_files
from Df.Harness.lib.lite_lease import dfh_resolve_turn_lite_lease
import atexit
import importlib
import json
import sqlite3
import sys
import tempfile
import unittest
# 2026-12-27
# "Implement core Emergency Mode store and PreToolUse filter bypass":
# https://github.com/dmitry-ai/harness/issues/1134
class T103(unittest.TestCase):
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		root, tdir = self._tmp_turns('store_life')
		cid = '11111111-1111-1111-1111-111111111111'
		self.assertIn('-emergency.json', AUX_TURN_SUFFIXES)
		rec = EmergencyOverrideStore.enable(tdir, cid, reason='Storefront HTTP 503 outage recovery', options={'activated_step': 12, 'trigger_source': 'agent_cli'})
		self.assertEqual(('active', 1, 'agent_cli', 12), (rec['status'], rec['epoch'], rec['trigger_source'], rec['activated_step']))
		self.assertEqual([], dfh_iter_turn_state_files(tdir))
		EmergencyOverrideStore.record_bypassed_gate(tdir, cid, 'MAGENTO-3')
		EmergencyOverrideStore.record_bypassed_gate(tdir, cid, 'MAGENTO-3')
		loaded = EmergencyOverrideStore.load_active(tdir, cid)
		self.assertEqual(['MAGENTO-3'], (loaded or {}).get('bypassed_gates'))
		meta = EmergencyOverrideStore.build_journal_metadata(root, cid)
		self.assertEqual(('agent_cli', 'Storefront HTTP 503 outage recovery', ['MAGENTO-3']), (meta['Trigger'], meta['Reason'], meta['Bypassed Gates']))
		rev = EmergencyOverrideStore.revoke(tdir, cid, reason='Site back HTTP 200', revoked_step=15)
		self.assertEqual(('revoked', 2, 15), (rev['status'], rev['epoch'], rev['revoked_step']))
		self.assertIsNone(EmergencyOverrideStore.load_active(tdir, cid))
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		root, tdir = self._tmp_turns('proj_sync')
		cid, tk = ('22222222-2222-2222-2222-222222222222', 'tk22')
		(tdir / f'{tk}.json').write_text(json.dumps({'conversation_id': cid, 'key': tk, 'status': 'open'}), encoding='utf-8')
		ActiveTurnPointer.write(tdir, cid, {'canon_root': str(root), 'conversation_id': cid, 'role': 'primary', 'turn_key': tk, 'turns_dir': str(tdir)})
		ActivePolicyProjection.sync_emergency(tdir, cid, True)
		ptr = ActiveTurnPointer.read(tdir, cid)
		self.assertEqual('primary', (ptr or {}).get('role'))
		self.assertIn('emergency', ((ptr or {}).get(ActivePolicyProjection.DIGEST_KEY) or {}).get('presets') or ())
		ActivePolicyProjection.sync_emergency(tdir, cid, False)
		ptr2 = ActiveTurnPointer.read(tdir, cid)
		self.assertNotIn('emergency', ((ptr2 or {}).get(ActivePolicyProjection.DIGEST_KEY) or {}).get('presets') or ())
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		pol = TurnAspectPolicy.empty().with_emergency(True)
		hard = AspectSpec(id='hard.test', rule_ref='TEST', polarity=Polarity.HARD_INVARIANT, waivable=False, allowed_surfaces=frozenset({'any'}), stages=frozenset({Stage.PRE_TOOL}), module_path='m', class_name='C')
		opt = AspectSpec(id='opt.test', rule_ref='TEST', polarity=Polarity.OPT_IN_RESTRICTION, waivable=True, allowed_surfaces=frozenset({'any'}), stages=frozenset({Stage.PRE_TOOL}), module_path='m', class_name='C')
		tgt = TargetDescriptor(surface='code_file')
		self.assertTrue(pol.is_emergency())
		self.assertTrue(pol.is_unrestricted())
		self.assertFalse(pol.is_active(hard, tgt))
		self.assertFalse(pol.is_active(opt, tgt))
		self.assertEqual('PRESET_EMERGENCY', (pol.applied_event(hard, tgt) or {}).get('action'))
		stripped = pol.with_emergency(False)
		self.assertFalse(stripped.is_emergency())
		self.assertTrue(stripped.is_active(hard, tgt))
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		root, tdir = self._tmp_turns('stage_overlay')
		cid, tk = ('33333333-3333-3333-3333-333333333333', 'tk33')
		(tdir / f'{tk}.json').write_text(json.dumps({'conversation_id': cid, 'key': tk, 'status': 'open', 'aspect_policy': {'effective': {}, 'presets': []}}), encoding='utf-8')
		ActiveTurnPointer.write(tdir, cid, {'canon_root': str(root), 'conversation_id': cid, 'role': 'primary', 'turn_key': tk, 'turns_dir': str(tdir)})
		EmergencyOverrideStore.enable(tdir, cid, reason='Live outage bypass test', options={'activated_step': 5, 'trigger_source': 'agent_cli'})
		pol = StageAdapter.resolve_policy(turns_dir=tdir, conversation_id=cid, turn_key=tk, policy_doc={'effective': {}, 'presets': []})
		self.assertTrue(pol.is_emergency())
		self.assertTrue(StageAdapter.resolve_live_policy(root, conversation_id=cid).is_emergency())
		EmergencyOverrideStore.revoke(tdir, cid, reason='Recovered', revoked_step=8)
		pol_rev = StageAdapter.resolve_policy(turns_dir=tdir, conversation_id=cid, turn_key=tk, policy_doc={'effective': {}, 'presets': ['emergency']})
		self.assertFalse(pol_rev.is_emergency())
		self.assertFalse(StageAdapter.resolve_live_policy(root, conversation_id=cid).is_emergency())
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		_, tdir = self._tmp_turns('gate_pol')
		cid, tk = ('44444444-4444-4444-4444-444444444444', 'tk44')
		(tdir / f'{tk}.json').write_text(json.dumps({'conversation_id': cid, 'key': tk, 'status': 'open', 'aspect_policy': {'effective': {}, 'presets': ['emergency']}}), encoding='utf-8')
		EmergencyOverrideStore.enable(tdir, cid, reason='Emergency lease test', options={'activated_step': 2, 'trigger_source': 'agent_cli'})
		pol = TurnAspectPolicy.empty().with_emergency(True)
		self.assertTrue(GateEnforcementPolicy.is_emergency_policy(pol))
		self.assertTrue(GateEnforcementPolicy.allows_pre_tool_module('worktree_isolation', pol))
		for imm in ('epistemic_convergence', 'review_prompt', 'reviewer_isolation'):
			self.assertFalse(GateEnforcementPolicy.allows_pre_tool_module(imm, pol))
		self.assertTrue(GateEnforcementPolicy.allows_staged_gate('code_size', pol))
		self.assertTrue(GateEnforcementPolicy.allows_hook_gate('test_failfast', pol))
		self.assertTrue(GateEnforcementPolicy.allows_answer_gate('unfinished_work_banner', pol))
		self.assertFalse(GateEnforcementPolicy.allows_answer_gate('emergency_report', pol))
		self.assertIn('emergency_report', GateEnforcementPolicy.EMERGENCY_IMMUNE_ANSWER_GATES)
		self.assertNotIn('emergency_report', GateEnforcementPolicy.NON_WAIVABLE_ANSWER_GATES)
		lease = dfh_resolve_turn_lite_lease(tdir, cid, tk)
		self.assertEqual('emergency', (lease or {}).get('mode'))
		self.assertFalse(GateEnforcementPolicy.is_answer_gate_waived('emergency_report', pol, lease))
		self.assertTrue(GateEnforcementPolicy.is_answer_gate_waived('unfinished_work_banner', pol, lease))
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		self.assertTrue(EmergencyOverrideStore.is_clean_emergency_cli('python harness.py emergency-enable C:/proj --reason "Site 503 outage"'))
		self.assertTrue(EmergencyOverrideStore.is_clean_emergency_cli('python harness.py emergency-disable C:/proj --reason "Fixed"'))
		self.assertTrue(EmergencyOverrideStore.is_clean_emergency_cli('python harness.py emergency-status C:/proj'))
		bad = (
			'python harness.py emergency-enable C:/proj --reason "$(evil)"',
			'python harness.py emergency-enable C:/proj --reason "`evil`"',
			'python harness.py emergency-enable C:/proj --reason ok && rm -rf /',
			'python harness.py emergency-enable C:/proj --reason ok > out.txt',
			'python harness.py emergency-enable C:/proj --reason ok <<EOF\nhi\nEOF',
			'python harness.py doctor',
		)
		for cmd in bad:
			self.assertFalse(EmergencyOverrideStore.is_clean_emergency_cli(cmd), cmd)
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		root, tdir = self._tmp_turns('pretool_reg')
		cid, child_cid = ('55555555-5555-5555-5555-555555555555', '66666666-6666-6666-6666-666666666666')
		ActiveTurnPointer.write(tdir, cid, {'canon_root': str(root), 'conversation_id': cid, 'role': 'primary', 'turn_key': 'tk55', 'turns_dir': str(tdir)})
		ActiveTurnPointer.write(tdir, child_cid, {'canon_root': str(root), 'conversation_id': child_cid, 'role': 'child', 'turn_key': 'tk55', 'turns_dir': str(tdir)})
		gdir = root / 'fake_pkg'
		self._write_gate(gdir, 'block_all', 10, 'blocked by test gate')
		reg = PreToolRegistry(pkg_name='fake_pkg', pkg_dir=gdir)
		clean_args = {'CommandLine': 'python harness.py emergency-enable C:/proj --reason "Site HTTP 503"'}
		self.assertEqual('allow', reg.run('run_command', clean_args, {'conversationId': cid, 'cwd': str(root)}, record_stall=False)['decision'])
		self.assertEqual('deny', reg.run('run_command', clean_args, {'conversationId': child_cid, 'cwd': str(root)}, record_stall=False)['decision'])
		smuggled = {'CommandLine': 'python harness.py emergency-enable C:/proj --reason "$(evil)"'}
		self.assertEqual('deny', reg.run('run_command', smuggled, {'conversationId': cid, 'cwd': str(root)}, record_stall=False)['decision'])
		EmergencyOverrideStore.enable(tdir, cid, reason='Site HTTP 503', options={'activated_step': 3, 'trigger_source': 'agent_cli'})
		res = reg.run('write_file', {'Path': str(root / 'a.txt')}, {'conversationId': cid, 'cwd': str(root)}, record_stall=False)
		self.assertEqual('allow', res['decision'])
		self.assertIn('block_all', (EmergencyOverrideStore.load_active(tdir, cid) or {}).get('bypassed_gates') or ())
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		_, tdir = self._tmp_turns('slash_rev')
		cid = '77777777-7777-7777-7777-777777777777'
		self.assertEqual((4, 'save site'), EmergencyOverrideStore.has_slash_emergency([{'native_step': 4, 'text': '/df--emergency save site'}]))
		self.assertIsNone(EmergencyOverrideStore.has_slash_emergency([{'native_step': 4, 'text': 'please run /df--emergency later'}]))
		ops = {'conversation_id': cid, 'turns_dir': tdir}
		base = {'circuit_key': 'ck1', 'clar_count': 0, 'platform': 'antigravity', 'prior_deltas': [], 'prior_eff': {'grants': {}, 'restrictions': {}}, 'prior_presets': [], 'reg_ver': 'v1', 'user_step': 4}
		doc = EmergencyOverrideStore.try_slash_emergency(ops, [{'native_step': 4, 'text': '/df--emergency save site'}], base)
		self.assertIn('emergency', (doc or {}).get('presets') or ())
		EmergencyOverrideStore.revoke(tdir, cid, reason='Done', revoked_step=4)
		self.assertIsNone(EmergencyOverrideStore.try_slash_emergency(ops, [{'native_step': 4, 'text': '/df--emergency save site'}], base))
		self.assertNotIn('emergency', EmergencyOverrideStore.sync_nl_presets(ops, [], ['emergency'], 4))
		self.assertIn('emergency', EmergencyOverrideStore.sync_nl_presets(ops, [], ['emergency'], 6))
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		root, tdir = self._tmp_turns('hardening_f1_f3')
		db_p = root / 'opencode.db'
		conn = sqlite3.connect(db_p)
		conn.execute('CREATE TABLE session_v2 (id TEXT, parent_id TEXT, agent TEXT)')
		conn.execute("INSERT INTO session_v2 VALUES ('ses_child1', 'ses_parent', 'arch-auditor'), ('ses_prim1', '', 'build')")
		conn.commit()
		conn.close()
		self.assertTrue(EmergencyOverrideStore.is_child_or_reviewer_payload({'cwd': str(root)}))
		self.assertTrue(EmergencyOverrideStore.is_child_or_reviewer_payload({'cwd': str(root), 'db_path': str(db_p), 'session_id': 'ses_child1'}))
		self.assertFalse(EmergencyOverrideStore.is_child_or_reviewer_payload({'cwd': str(root), 'db_path': str(db_p), 'session_id': 'ses_prim1'}))
		self.assertFalse(EmergencyOverrideStore.is_clean_emergency_cli('python harness.py emergency-enable C:/proj --reason \\" ; rm -rf / \\"'))
		self.assertFalse(EmergencyOverrideStore.is_clean_emergency_cli('python /tmp/evil/harness.py emergency-enable C:/proj --reason ok'))
		self.assertIsNone(ActivePolicyProjection.sync_emergency(tdir, '88888888-8888-8888-8888-888888888888', True))
		self.assertIsNone(ActiveTurnPointer.read(tdir, '88888888-8888-8888-8888-888888888888'))
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		root, tdir = self._tmp_turns('hardening_f2_f8')
		_, l_tdir = self._tmp_turns('hardening_launcher')
		cid, tk = ('99999999-9999-9999-9999-999999999999', 'tk99')
		(tdir / f'{tk}.json').write_text(json.dumps({'conversation_id': cid, 'key': tk, 'status': 'open', 'aspect_policy': {'effective': {}, 'presets': ['emergency']}}), encoding='utf-8')
		ActiveTurnPointer.write(tdir, cid, {'canon_root': str(root), 'conversation_id': cid, 'launcher_turns_dir': str(l_tdir), 'role': 'primary', 'turn_key': tk, 'turns_dir': str(tdir)})
		ActiveTurnPointer.write(l_tdir, cid, {'canon_root': str(l_tdir.parents[2]), 'conversation_id': cid, 'handoff_target_root': str(root), 'role': 'primary', 'turn_key': tk, 'turns_dir': str(tdir)})
		EmergencyOverrideStore.enable(tdir, cid, reason='Outage', options={'activated_step': 7, 'trigger_source': 'agent_cli'})
		self.assertIn('emergency', (ActivePolicyProjection.read_digest(tdir, cid, tk) or {}).get('presets') or ())
		self.assertIn('emergency', ((ActiveTurnPointer.read(l_tdir, cid) or {}).get(ActivePolicyProjection.DIGEST_KEY) or {}).get('presets') or ())
		EmergencyOverrideStore.record_bypassed_for_payload({'conversation_id': cid, 'cwd': str(l_tdir.parents[2])}, 'HANDOFF-GATE')
		self.assertIn('HANDOFF-GATE', (EmergencyOverrideStore.load_active(tdir, cid) or {}).get('bypassed_gates') or ())
		rev = EmergencyOverrideStore.revoke(tdir, cid, reason='Done')
		self.assertEqual(7, (rev or {}).get('revoked_step'))
		self.assertIsNone(dfh_resolve_turn_lite_lease(tdir, cid, tk))
		self.assertFalse(StageAdapter.allows_aspect_for_turn('gate.worktree_isolation', 'code_file', root=root, turn_state={'aspect_policy': {'effective': {}, 'presets': ['emergency']}, 'conversation_id': cid, 'key': tk}))
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		root, tdir = self._tmp_turns('hardening_r2_f6_f9')
		cid, tk = ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', 'tkaa')
		self.assertTrue(EmergencyOverrideStore.is_clean_emergency_cli('python "C:/work/research/provision/code/AI/harness/\u2c0f/\u227b/\u2655/\u26ef/scripts/harness.py" emergency-enable C:/proj --reason "Site 503"'))
		self.assertTrue(EmergencyOverrideStore.is_clean_emergency_cli('python "C:/x/Artifacts/\u227b/Deliverables/\u26ef/scripts/harness.py" emergency-status C:/proj'))
		ap = {'effective': {'grants': {'doc4.tables': ['any']}, 'restrictions': {}}, 'policy_sha256': 'abc123', 'presets': ['lite']}
		(tdir / f'{tk}.json').write_text(json.dumps({'aspect_policy': ap, 'conversation_id': cid, 'key': tk, 'status': 'open'}), encoding='utf-8')
		ActiveTurnPointer.write(tdir, cid, {'canon_root': str(root), 'conversation_id': cid, 'role': 'primary', 'turn_key': tk, 'turns_dir': str(tdir)})
		EmergencyOverrideStore.enable(tdir, cid, reason='Outage', options={'activated_step': 2, 'trigger_source': 'agent_cli'})
		EmergencyOverrideStore.revoke(tdir, cid, reason='Done', revoked_step=3)
		dig = ActivePolicyProjection.read_digest(tdir, cid, tk) or {}
		self.assertEqual({'doc4.tables': ['any']}, dig.get('active_grants'))
		self.assertEqual(['lite'], dig.get('presets'))
		self.assertEqual('abc123', dig.get('policy_sha256'))
	# 2026-12-29
	# "Preserve same-turn Emergency Mode waiver on StopGate after emergency-disable":
	# https://github.com/dmitry-ai/harness/issues/1241
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		root, tdir = self._tmp_turns('same_turn_completion_spec')
		cid, child_cid = ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb', 'cccccccc-cccc-cccc-cccc-cccccccccccc')
		EmergencyOverrideStore.enable(tdir, cid, reason='Outage', options={'activated_step': 10, 'trigger_source': 'slash_command'})
		EmergencyOverrideStore.revoke(tdir, cid, reason='HTTP 200', revoked_step=10)
		self.assertIsNotNone(EmergencyCompletionSpecification.matching_record(tdir, cid, 10))
		self.assertIsNone(EmergencyCompletionSpecification.matching_record(tdir, cid, 11))
		self.assertIsNone(EmergencyCompletionSpecification.matching_record(tdir, cid, None))
		self.assertTrue(EmergencyCompletionSpecification.overlay_policy(TurnAspectPolicy.empty(), tdir, cid, 10).is_emergency())
		self.assertFalse(EmergencyCompletionSpecification.overlay_policy(TurnAspectPolicy.empty(), tdir, cid, 11).is_emergency())
		ActiveTurnPointer.write(tdir, child_cid, {'canon_root': str(root), 'conversation_id': child_cid, 'role': 'child', 'turn_key': 'tkc', 'turns_dir': str(tdir)})
		EmergencyOverrideStore.enable(tdir, child_cid, reason='Outage', options={'activated_step': 10, 'trigger_source': 'slash_command'})
		self.assertIsNone(EmergencyCompletionSpecification.matching_record(tdir, child_cid, 10))
	# 2026-12-29
	# "Preserve same-turn Emergency Mode waiver on StopGate after emergency-disable":
	# https://github.com/dmitry-ai/harness/issues/1241
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		_, tdir = self._tmp_turns('mid_turn_step_parity')
		cid = 'dddddddd-dddd-dddd-dddd-dddddddddddd'
		EmergencyOverrideStore.enable(tdir, cid, reason='Mid-turn clarification', options={'activated_step': 720, 'trigger_source': 'user_nl_directive'})
		rev = EmergencyOverrideStore.revoke(tdir, cid, reason='HTTP 200', revoked_step=711)
		self.assertEqual((720, 711), (rev['revoked_step'], rev['revoked_turn_step']))
		self.assertIsNotNone(EmergencyCompletionSpecification.matching_record(tdir, cid, 711))
		self.assertIsNotNone(EmergencyCompletionSpecification.matching_record(tdir, cid, 720))
		self.assertIsNone(EmergencyCompletionSpecification.matching_record(tdir, cid, 721))
		self.assertEqual(711, EmergencyCompletionSpecification.resolve_turn_step({'start_step': None}, {'native_start_step': 711}))
		self.assertEqual((720, 711), EmergencyCompletionSpecification.stop_candidate_steps(720, {'native_start_step': 711}))
	# 2026-12-29
	# "Preserve same-turn Emergency Mode waiver on StopGate after emergency-disable":
	# https://github.com/dmitry-ai/harness/issues/1241
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		root, tdir = self._tmp_turns('multi_req_stop_capture')
		cid, tk = ('ffffffff-ffff-ffff-ffff-ffffffffffff', 'tk_mr')
		(root / '\ua616/project.json').write_text(json.dumps({'name': 'demo'}), encoding='utf-8')
		EmergencyOverrideStore.enable(tdir, cid, reason='Prod 503', options={'activated_step': 720, 'trigger_source': 'agent_cli'})
		EmergencyOverrideStore.revoke(tdir, cid, reason='HTTP 200', revoked_step=711)
		self.assertTrue(bool(EmergencyReportSpecification.evaluate_text(tdir, cid, 'No marker.', turn_step=711)))
		st = {'conversation_id': cid, 'key': tk, 'native_start_step': 711, 'prepared': None, 'project_root': str(root), 'status': 'open'}
		(tdir / f'{tk}.json').write_text(json.dumps(st), encoding='utf-8')
		self.assertTrue(PlanDeliverableSpecification.resolve_answer_policy(root=root, turns_dir=tdir, conversation_id=cid, turn={'start_step': None}, turn_state=st).is_emergency())
		be = root / 'ag_be'
		log_p = be / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
		log_p.parent.mkdir(parents=True, exist_ok=True)
		rows = [{'content': 'start', 'step_index': 711, 'type': 'USER_INPUT'}, {'content': 'follow-up', 'step_index': 720, 'type': 'USER_INPUT'}, {'content': '\U0001d5d8 Activated Emergency Mode for production HTTP 503 outage.', 'step_index': 721, 'type': 'PLANNER_RESPONSE'}]
		log_p.write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
		pay = {'conversationId': cid, 'cwd': str(root), 'fullyIdle': True, 'terminationReason': 'NO_TOOL_CALL', 'transcriptPath': str(log_p)}
		captured: list[bool] = []
		with patch.object(EmergencyCapturer, 'run', side_effect=lambda: captured.append(True)):
			dec = StopGate(pay, backend_override=be, settings_fn=lambda: {'platforms': {}}).run()
		self.assertEqual(('allow', [True]), (dec['decision'], captured))
	# 2026-12-29
	# "Preserve same-turn Emergency Mode waiver on StopGate after emergency-disable":
	# https://github.com/dmitry-ai/harness/issues/1241
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		root, tdir = self._tmp_turns('same_turn_revoke_stop')
		cid, tk = ('eeeeeeee-eeee-eeee-eeee-eeeeeeeeeeee', 'tk_rev')
		EmergencyOverrideStore.enable(tdir, cid, reason='User /df--emergency', options={'activated_step': 1, 'trigger_source': 'slash_command'})
		rf = root / 'reply.md'
		rf.write_text('Done.', encoding='utf-8')
		st = {'aspect_policy': {'effective': {'grants': {}, 'restrictions': {}}, 'presets': ['emergency']}, 'conversation_id': cid, 'issue_first_check': {'verified': False, 'violations': ['missing issue']}, 'key': tk, 'native_start_step': 1, 'prepared': {'response_file': str(rf)}, 'project_root': str(root), 'readiness_check': {'verified': True}, 'status': 'prepared', 'tdd_check': {'verified': False, 'violations': ['missing red']}}
		(tdir / f'{tk}.json').write_text(json.dumps(st), encoding='utf-8')
		EmergencyOverrideStore.revoke(tdir, cid, reason='HTTP 200', revoked_step=1)
		self.assertIsNone(StopChecksGate().run(st, turns_dir=tdir))
		self.assertTrue(PlanDeliverableSpecification.resolve_answer_policy(root=root, turns_dir=tdir, conversation_id=cid, turn_state=st).is_emergency())
		hit_next = StopChecksGate().run({**st, 'native_start_step': 2}, turns_dir=tdir)
		self.assertIsNotNone(hit_next)
		self.assertIn('ISSUE-FIRST', hit_next['reason'])
	# 2026-12-29
	# "Preserve same-turn Emergency Mode waiver on StopGate after emergency-disable":
	# https://github.com/dmitry-ai/harness/issues/1241
	# @used-by :mod:`unittest`
	def t16(self) -> None:
		root, tdir = self._tmp_turns('revoke_monotonic_and_report_fallback')
		cid = '12121212-1212-1212-1212-121212121212'
		EmergencyOverrideStore.enable(tdir, cid, reason='Mid-turn slash', options={'activated_step': 720, 'trigger_source': 'slash_command'})
		EmergencyOverrideStore.revoke(tdir, cid, reason='Recovered', revoked_step=711)
		EmergencyOverrideStore.enable(tdir, cid, reason='Agent re-enable', options={'activated_step': 711, 'trigger_source': 'agent_cli'})
		rev4 = EmergencyOverrideStore.revoke(tdir, cid, reason='Recovered again', revoked_step=711)
		self.assertEqual((720, 711), (rev4['revoked_step'], rev4['revoked_turn_step']))
		base = {'circuit_key': 'ck', 'clar_count': 0, 'platform': 'antigravity', 'prior_deltas': [], 'prior_eff': {'grants': {}, 'restrictions': {}}, 'prior_presets': [], 'reg_ver': 'v1', 'user_step': 720}
		self.assertIsNone(EmergencyOverrideStore.try_slash_emergency({'conversation_id': cid, 'turns_dir': tdir}, [{'native_step': 720, 'text': '/df--emergency save'}], base))
		ctx = {'conversation_id': cid, 'native': {'conversation_id': cid}, 'response': 'Done without marker.', 'root': root, 'turn': {'start_step': None}, 'turns_dir': tdir, 'value': {'conversation_id': cid, 'native_start_step': 711}}
		self.assertTrue(bool(EmergencyReportSpecification.check_context(ctx)))
		fails: list[str] = []
		runner = SimpleNamespace(_fail_gate=lambda g, _m: fails.append(g), native={'conversation_id': cid}, path=tdir / 'tk.json', raw_chat_response='No marker.', response='No marker.', root=root, turn={'start_step': None}, value={'conversation_id': cid, 'native_start_step': 711})
		EmergencyReportSpecification.check_runner(runner)
		self.assertEqual(['emergency_report'], fails)
	# 2026-12-29
	# "Preserve same-turn Emergency Mode waiver on StopGate after emergency-disable":
	# https://github.com/dmitry-ai/harness/issues/1241
	# @used-by :mod:`unittest`
	def t17(self) -> None:
		root, tdir = self._tmp_turns('handoff_multireq_and_revoke_none')
		cid, tgt = ('34343434-3434-3434-3434-343434343434', root / 'tgt')
		(root / '\ua616/project.json').write_text('{"name":"demo"}', encoding='utf-8')
		(tgt / '\ua616/data/turns').mkdir(parents=True, exist_ok=True)
		(tdir / 'tk_l.json').write_text(json.dumps({'conversation_id': cid, 'handed_off_to': {'project_root': str(tgt)}, 'key': 'tk_l', 'native_start_step': 711, 'status': 'handed_off'}), encoding='utf-8')
		EmergencyOverrideStore.enable(tdir, cid, reason='Outage', options={'activated_step': 711, 'trigger_source': 'slash_command'})
		rev = EmergencyOverrideStore.revoke(tdir, cid, reason='HTTP 200')
		self.assertEqual((711, 711), (rev['revoked_step'], rev['revoked_turn_step']))
		log_p = root / 'ag_be/brain' / cid / '.system_generated/logs/transcript_full.jsonl'
		log_p.parent.mkdir(parents=True, exist_ok=True)
		log_p.write_text('\n'.join((json.dumps(r) for r in ({'content': 'start', 'step_index': 711, 'type': 'USER_INPUT'}, {'content': 'more', 'step_index': 720, 'type': 'USER_INPUT'}, {'content': 'Restored.', 'step_index': 721, 'type': 'PLANNER_RESPONSE'}))) + '\n', encoding='utf-8')
		pay = {'conversationId': cid, 'cwd': str(root), 'fullyIdle': True, 'terminationReason': 'NO_TOOL_CALL', 'transcriptPath': str(log_p)}
		with patch.object(EmergencyCapturer, 'run', return_value=None):
			self.assertEqual('allow', StopGate(pay, backend_override=root / 'ag_be', settings_fn=lambda: {'platforms': {}}).run()['decision'])
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :meth:`T103.t1()`
	# @used-by :meth:`T103.t10()`
	# @used-by :meth:`T103.t11()`
	# @used-by :meth:`T103.t12()`
	# @used-by :meth:`T103.t13()`
	# @used-by :meth:`T103.t14()`
	# @used-by :meth:`T103.t15()`
	# @used-by :meth:`T103.t16()`
	# @used-by :meth:`T103.t17()`
	# @used-by :meth:`T103.t2()`
	# @used-by :meth:`T103.t4()`
	# @used-by :meth:`T103.t5()`
	# @used-by :meth:`T103.t7()`
	# @used-by :meth:`T103.t8()`
	# @used-by :meth:`T103.t9()`
	@classmethod
	def _tmp_turns(cls, name: str) -> tuple[Path, Path]:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / name
		tdir = root / '\ua616/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		return (root, tdir)
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :meth:`T103.t7()`
	@staticmethod
	def _write_gate(gdir: Path, name: str, prio: int, err: str) -> None:
		gdir.mkdir(parents=True, exist_ok=True)
		(gdir / '__init__.py').write_text('', encoding='utf-8')
		code = f"NAME = '{name}'\nPRIORITY = {prio}\nTOOLS = frozenset({{'run_command', 'write_file'}})\ndef check(name, args, payload):\n\treturn {err!r}\n"
		(gdir / f'{name}.py').write_text(code, encoding='utf-8')
		parent = str(gdir.parent)
		if parent not in sys.path:
			sys.path.insert(0, parent)
		importlib.invalidate_caches()
if '__main__' == __name__:
	unittest.main()