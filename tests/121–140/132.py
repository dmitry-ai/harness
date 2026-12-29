# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
from Df.Harness.Policy import ActivePolicyProjection as _warm_app
from Df.Harness.lib import completion_core as _warm_cc, journal as _warm_j, storage as _warm_st
import atexit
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
	# "Preserve Emergency Mode bypassed_gates audit trail across epoch re-activation":
	# https://github.com/dmitry-ai/harness/issues/1244
	# @used-by :meth:`T132.t1()`
	# @used-by :meth:`T132.t2()`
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