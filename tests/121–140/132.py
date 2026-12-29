# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-12-29
# "Cover same-turn emergency-disable StopGate lifecycle in unit tests":
# https://github.com/dmitry-ai/harness/issues/1243
from unittest.mock import patch
from Df.Harness.Aspect import AnswerPrepareReceipt as _warm_apr, AspectCatalog as _warm_ac, HarnessGateSpecs as _warm_hgs
from Df.Harness.Gate import RefusalBannerSpecification as _warm_rbs, UnresolvedActionLedger as _warm_ual
from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
from Df.Harness.Gate.StopChecksGate import StopChecksGate
from Df.Harness.Grounding import ScatterBannerAuditor as _warm_sba
from Df.Harness.Hook.EmergencyCapturer import EmergencyCapturer
from Df.Harness.Hook.StopGate import StopGate
from Df.Harness.Policy import ActivePolicyProjection as _warm_app
from Df.Harness.lib import completion_core as _warm_cc, journal as _warm_j, storage as _warm_st
import atexit
import json
import tempfile
import unittest
# 2026-12-29
# "Preserve Emergency Mode bypassed_gates audit trail across epoch re-activation":
# https://github.com/dmitry-ai/harness/issues/1244
class T132(unittest.TestCase):
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-29
	# "Preserve Emergency Mode bypassed_gates audit trail across epoch re-activation":
	# https://github.com/dmitry-ai/harness/issues/1244
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		root, tdir = self._tmp_turns('same_turn_epoch_audit')
		cid = '10101010-1010-1010-1010-101010101010'
		EmergencyOverrideStore.enable(tdir, cid, reason='User slash', options={'activated_step': 10, 'trigger_source': 'slash_command'})
		EmergencyOverrideStore.record_bypassed_gate(tdir, cid, 'EXEC-5-ISSUE-FIRST-GATE')
		EmergencyOverrideStore.record_bypassed_gate(tdir, cid, 'EXEC-2-TDD-GATE')
		EmergencyOverrideStore.revoke(tdir, cid, reason='HTTP 200', revoked_step=10)
		e3 = EmergencyOverrideStore.enable(tdir, cid, reason='StopGate deadlock', options={'activated_step': 10, 'trigger_source': 'agent_cli'})
		self.assertEqual(['EXEC-5-ISSUE-FIRST-GATE', 'EXEC-2-TDD-GATE'], e3['bypassed_gates'])
		self.assertEqual('slash_command', e3['initial_trigger_source'])
		EmergencyOverrideStore.record_bypassed_gate(tdir, cid, 'ARCH-AUDIT-GATE')
		meta = EmergencyOverrideStore.build_journal_metadata(root, cid) or {}
		self.assertEqual(('agent_cli', 'slash_command', ['EXEC-5-ISSUE-FIRST-GATE', 'EXEC-2-TDD-GATE', 'ARCH-AUDIT-GATE']), (meta['Trigger'], meta.get('Initial Trigger'), meta['Bypassed Gates']))
		EmergencyOverrideStore.revoke(tdir, cid, reason='Done', revoked_step=10)
		e5 = EmergencyOverrideStore.enable(tdir, cid, reason='Next turn incident', options={'activated_step': 11, 'trigger_source': 'agent_cli'})
		self.assertEqual(([], 'agent_cli'), (e5['bypassed_gates'], e5['initial_trigger_source']))
		self.assertNotIn('Initial Trigger', EmergencyOverrideStore.build_journal_metadata(root, cid) or {})
	# 2026-12-29
	# "Preserve Emergency Mode bypassed_gates audit trail across epoch re-activation":
	# https://github.com/dmitry-ai/harness/issues/1244
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		root, tdir = self._tmp_turns('mid_turn_revoked_turn_step_audit')
		cid = '20202020-2020-2020-2020-202020202020'
		EmergencyOverrideStore.enable(tdir, cid, reason='Mid-turn slash', options={'activated_step': 720, 'trigger_source': 'slash_command'})
		EmergencyOverrideStore.record_bypassed_gate(tdir, cid, 'MAGENTO-3')
		EmergencyOverrideStore.revoke(tdir, cid, reason='HTTP 200', revoked_step=711)
		e3 = EmergencyOverrideStore.enable(tdir, cid, reason='Agent follow-up', options={'activated_step': 711, 'trigger_source': 'agent_cli'})
		self.assertEqual((['MAGENTO-3'], 'slash_command'), (e3['bypassed_gates'], e3['initial_trigger_source']))
		meta = EmergencyOverrideStore.build_journal_metadata(root, cid) or {}
		self.assertEqual(('agent_cli', 'slash_command', ['MAGENTO-3']), (meta['Trigger'], meta.get('Initial Trigger'), meta['Bypassed Gates']))
	# 2026-12-29
	# "Cover same-turn emergency-disable StopGate lifecycle in unit tests":
	# https://github.com/dmitry-ai/harness/issues/1243
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		root, tdir = self._tmp_turns('handoff_same_turn_revoke')
		cid, tgt = ('30303030-3030-3030-3030-303030303030', root / 'tgt')
		(tgt / '\ua616/data/turns').mkdir(parents=True, exist_ok=True)
		(tdir / 'tk_ho.json').write_text(json.dumps({'conversation_id': cid, 'handed_off_to': {'project_root': str(tgt)}, 'key': 'tk_ho', 'native_start_step': 1, 'status': 'handed_off'}), encoding='utf-8')
		EmergencyOverrideStore.enable(tdir, cid, reason='User /df--emergency', options={'activated_step': 1, 'trigger_source': 'slash_command'})
		EmergencyOverrideStore.revoke(tdir, cid, reason='HTTP 200', revoked_step=1)
		pay, be = self._seed_stop(root, cid, 1, 'Storefront restored.')
		captured: list[bool] = []
		with patch.object(EmergencyCapturer, 'run', side_effect=lambda: captured.append(True)):
			dec = StopGate(pay, backend_override=be, settings_fn=lambda: {'platforms': {}}).run()
		self.assertEqual(('allow', [True]), (dec['decision'], captured))
	# 2026-12-29
	# "Cover same-turn emergency-disable StopGate lifecycle in unit tests":
	# https://github.com/dmitry-ai/harness/issues/1243
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		root, tdir = self._tmp_turns('agent_cli_revoke_report_enforced')
		cid, tk = ('40404040-4040-4040-4040-404040404040', 'tk_cli')
		EmergencyOverrideStore.enable(tdir, cid, reason='Production HTTP 503', options={'activated_step': 3, 'trigger_source': 'agent_cli'})
		EmergencyOverrideStore.revoke(tdir, cid, reason='HTTP 200', revoked_step=3)
		rf = root / 'reply.md'
		rf.write_text('Restored without disclosure.', encoding='utf-8')
		st = {'aspect_policy': {'effective': {'grants': {}, 'restrictions': {}}, 'presets': []}, 'conversation_id': cid, 'issue_first_check': {'verified': False, 'violations': ['missing issue']}, 'key': tk, 'native_start_step': 3, 'prepared': {'response_file': str(rf)}, 'project_root': str(root), 'readiness_check': {'verified': True}, 'status': 'prepared', 'tdd_check': {'verified': False, 'violations': ['missing red']}}
		hit = StopChecksGate().run(st, turns_dir=tdir)
		self.assertIsNotNone(hit)
		self.assertIn('EMERGENCY-REPORT', hit['reason'])
		rf.write_text('\U0001d5d8 Activated Emergency Mode to recover production HTTP 503.', encoding='utf-8')
		self.assertIsNone(StopChecksGate().run(st, turns_dir=tdir))
	# 2026-12-29
	# "Cover same-turn emergency-disable StopGate lifecycle in unit tests":
	# https://github.com/dmitry-ai/harness/issues/1243
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		root, tdir = self._tmp_turns('cross_turn_revoke_boundary')
		cid, tk = ('50505050-5050-5050-5050-505050505050', 'tk_ct')
		EmergencyOverrideStore.enable(tdir, cid, reason='Outage turn 1', options={'activated_step': 1, 'trigger_source': 'slash_command'})
		EmergencyOverrideStore.revoke(tdir, cid, reason='Recovered turn 5', revoked_step=5)
		pay, be = self._seed_stop(root, cid, 5, 'Recovered on turn 5.')
		with patch.object(EmergencyCapturer, 'run', return_value=None):
			self.assertEqual('allow', StopGate(pay, backend_override=be, settings_fn=lambda: {'platforms': {}}).run()['decision'])
		rf = root / 'reply6.md'
		rf.write_text('Turn 6 edit.', encoding='utf-8')
		st6 = {'aspect_policy': {'effective': {'grants': {}, 'restrictions': {}}, 'presets': []}, 'conversation_id': cid, 'issue_first_check': {'verified': False, 'violations': ['missing issue']}, 'key': tk, 'native_start_step': 6, 'prepared': {'response_file': str(rf)}, 'project_root': str(root), 'readiness_check': {'verified': True}, 'status': 'prepared', 'tdd_check': {'verified': False, 'violations': ['missing red']}}
		hit6 = StopChecksGate().run(st6, turns_dir=tdir)
		self.assertIsNotNone(hit6)
		self.assertIn('ISSUE-FIRST', hit6['reason'])
	# 2026-12-29
	# "Cover same-turn emergency-disable StopGate lifecycle in unit tests":
	# https://github.com/dmitry-ai/harness/issues/1243
	# @used-by :meth:`T132.t3()`
	# @used-by :meth:`T132.t5()`
	@staticmethod
	def _seed_stop(root: Path, cid: str, step: int, reply: str) -> tuple[dict, Path]:
		(root / '\ua616/project.json').write_text('{"name":"demo"}', encoding='utf-8')
		be = root / 'ag_be'
		log_p = be / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
		log_p.parent.mkdir(parents=True, exist_ok=True)
		rows = ({'content': 'fix site', 'step_index': step, 'type': 'USER_INPUT'}, {'content': reply, 'step_index': step + 1, 'type': 'PLANNER_RESPONSE'})
		log_p.write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
		return ({'conversationId': cid, 'cwd': str(root), 'fullyIdle': True, 'terminationReason': 'NO_TOOL_CALL', 'transcriptPath': str(log_p)}, be)
	# 2026-12-29
	# "Preserve Emergency Mode bypassed_gates audit trail across epoch re-activation":
	# https://github.com/dmitry-ai/harness/issues/1244
	# @used-by :meth:`T132.t1()`
	# @used-by :meth:`T132.t2()`
	# @used-by :meth:`T132.t3()`
	# @used-by :meth:`T132.t4()`
	# @used-by :meth:`T132.t5()`
	@classmethod
	def _tmp_turns(cls, name: str) -> tuple[Path, Path]:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / name
		tdir = root / '\ua616/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		return (root, tdir)
if '__main__' == __name__:
	unittest.main()