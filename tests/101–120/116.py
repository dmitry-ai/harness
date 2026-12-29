# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Aspect import AspectPolicyPresenter as _warm_app
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Completion.AnswerPreparer import AnswerPreparer
from Df.Harness.Gate.AnswerChecksGate import AnswerChecksGate
from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
from Df.Harness.Gate.EmergencyReportSpecification import EmergencyReportSpecification
from Df.Harness.Gate.StopChecksGate import StopChecksGate
from Df.Harness.Hook.EmergencyCapturer import EmergencyCapturer
from Df.Harness.Hook.StopGate import StopGate
# 2026-12-28
# "Project Emergency Mode metadata into journal response headers in Builders":
# https://github.com/dmitry-ai/harness/issues/1174
from Df.Harness.Meta.Builders import Builders
from Df.Harness.lib import hook_stop_ops
from Df.Harness.lib.journal_sync_ops import dfh_resolve_sync_provenance
from agent_tools import completion as _warm_comp, journal as _warm_j, path_registry as _warm_pr
import atexit
import json
import tempfile
import unittest
# 2026-12-28
# "Implement Emergency Mode accountability gate across completion and stop planes":
# https://github.com/dmitry-ai/harness/issues/1166
class T116(unittest.TestCase):
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-28
	# "Implement Emergency Mode accountability gate across completion and stop planes":
	# https://github.com/dmitry-ai/harness/issues/1166
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		_, tdir = self._tmp_turns('spec_sources')
		c_sl, c_nl, c_cli = ('11111111-1111-1111-1111-111111111111', '22222222-2222-2222-2222-222222222222', '33333333-3333-3333-3333-333333333333')
		EmergencyOverrideStore.enable(tdir, c_sl, reason='User slash command', options={'activated_step': 1, 'trigger_source': 'slash_command'})
		EmergencyOverrideStore.enable(tdir, c_nl, reason='User NL directive', options={'activated_step': 1, 'trigger_source': 'user_nl_directive'})
		EmergencyOverrideStore.enable(tdir, c_cli, reason='Storefront HTTP 503 outage', options={'activated_step': 1, 'trigger_source': 'agent_cli'})
		self.assertEqual([], EmergencyReportSpecification.evaluate_text(tdir, c_sl, 'Site restored.'))
		self.assertEqual([], EmergencyReportSpecification.evaluate_text(tdir, c_nl, 'Site restored.'))
		self.assertTrue(bool(EmergencyReportSpecification.evaluate_text(tdir, c_cli, 'Site restored without marker.')))
		self.assertTrue(bool(EmergencyReportSpecification.evaluate_text(tdir, c_cli, '\U0001d5d8 ok')))
		self.assertEqual([], EmergencyReportSpecification.evaluate_text(tdir, c_cli, '\U0001d5d8 Activated Emergency Mode because production returned HTTP 503.'))
	# 2026-12-28
	# "Implement Emergency Mode accountability gate across completion and stop planes":
	# https://github.com/dmitry-ai/harness/issues/1166
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		_, tdir = self._tmp_turns('spec_same_turn_revoke')
		cid = '44444444-4444-4444-4444-444444444444'
		EmergencyOverrideStore.enable(tdir, cid, reason='Storefront HTTP 503 outage', options={'activated_step': 10, 'trigger_source': 'agent_cli'})
		EmergencyOverrideStore.revoke(tdir, cid, reason='Storefront restored HTTP 200', revoked_step=10)
		self.assertTrue(bool(EmergencyReportSpecification.evaluate_text(tdir, cid, 'Done without marker.', turn_step=10)))
		self.assertEqual([], EmergencyReportSpecification.evaluate_text(tdir, cid, '\U0001d5d8 Used Emergency Mode to restore HTTP 200 on production.', turn_step=10))
		self.assertEqual([], EmergencyReportSpecification.evaluate_text(tdir, cid, 'Later normal turn reply.', turn_step=15))
	# 2026-12-28
	# "Implement Emergency Mode accountability gate across completion and stop planes":
	# https://github.com/dmitry-ai/harness/issues/1166
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		root, tdir = self._tmp_turns('answer_checks_em')
		cid = '55555555-5555-5555-5555-555555555555'
		EmergencyOverrideStore.enable(tdir, cid, reason='Production HTTP 503 outage', options={'activated_step': 5, 'trigger_source': 'agent_cli'})
		iss_bad, chk_bad = AnswerChecksGate().run(self._answer_ctx(root, tdir, cid, 'Fixed storefront.'))
		self.assertEqual(['emergency_report'], [i['gate_id'] for i in iss_bad])
		self.assertFalse(chk_bad['emergency_report'])
		iss_ok, chk_ok = AnswerChecksGate().run(self._answer_ctx(root, tdir, cid, '\U0001d5d8 Activated Emergency Mode because production returned HTTP 503.'))
		self.assertEqual([], iss_ok)
		self.assertTrue(chk_ok['emergency_report'])
	# 2026-12-28
	# "Implement Emergency Mode accountability gate across completion and stop planes":
	# https://github.com/dmitry-ai/harness/issues/1166
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		root, tdir = self._tmp_turns('preparer_em')
		cid, tk = ('66666666-6666-6666-6666-666666666666', 'tk_prep')
		EmergencyOverrideStore.enable(tdir, cid, reason='Production HTTP 503 outage', options={'activated_step': 8, 'trigger_source': 'agent_cli'})
		st_p = tdir / f'{tk}.json'
		st_v = {'compaction_check': {'verified': True}, 'conversation_id': cid, 'delegation_check': {'verified': True}, 'exec5_check': {'verified': True}, 'http_fetch_check': {'verified': True}, 'key': tk, 'native_start_step': 8, 'prepared': None, 'status': 'open'}
		ops = {'folder': lambda _r: tdir, 'persist': lambda _p, _v: None, 'state': lambda _r, _n, _t: (st_p, st_v)}
		prep = AnswerPreparer(root, 'Missing marker text', {'turn_key': tk}, {'conversation_id': cid}, {'requests': [{'text': 'fix'}], 'start_step': 8}, _ops=ops)
		with self.assertRaises(ValueError):
			EmergencyReportSpecification.check_runner(prep)
		self.assertFalse(st_v['emergency_report_check']['verified'])
		prep._fail_gate('unfinished_work_banner', 'waived under emergency')
		prep_ok = AnswerPreparer(root, '\U0001d5d8 Activated Emergency Mode to recover HTTP 503 production storefront.', {'turn_key': tk}, {'conversation_id': cid}, {'requests': [{'text': 'fix'}], 'start_step': 8}, _ops=ops)
		EmergencyReportSpecification.check_runner(prep_ok)
		self.assertTrue(st_v['emergency_report_check']['verified'])
	# 2026-12-28
	# "Implement Emergency Mode accountability gate across completion and stop planes":
	# https://github.com/dmitry-ai/harness/issues/1166
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		root, tdir = self._tmp_turns('stop_checks_em')
		cid, tk = ('77777777-7777-7777-7777-777777777777', 'tk_sc')
		EmergencyOverrideStore.enable(tdir, cid, reason='Production HTTP 503 outage', options={'activated_step': 3, 'trigger_source': 'agent_cli'})
		rf = root / 'reply.md'
		rf.write_text('Restored site without marker.', encoding='utf-8')
		state = {'aspect_policy': {'effective': {'grants': {}, 'revokes': {}}, 'presets': []}, 'conversation_id': cid, 'key': tk, 'native_start_step': 3, 'prepared': {'response_file': str(rf)}, 'project_root': str(root), 'status': 'open'}
		hit_bad = StopChecksGate().run(state, turns_dir=tdir)
		self.assertIsNotNone(hit_bad)
		self.assertIn('EMERGENCY-REPORT', hit_bad['reason'])
		rf.write_text('\U0001d5d8 Activated Emergency Mode because production returned HTTP 503.', encoding='utf-8')
		self.assertIsNone(StopChecksGate().run(state, turns_dir=tdir))
	# 2026-12-28
	# "Implement Emergency Mode accountability gate across completion and stop planes":
	# https://github.com/dmitry-ai/harness/issues/1166
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		root, tdir = self._tmp_turns('stop_gate_unprepared')
		cid = '88888888-8888-8888-8888-888888888888'
		EmergencyOverrideStore.enable(tdir, cid, reason='Production HTTP 503 outage', options={'activated_step': 1, 'trigger_source': 'agent_cli'})
		pay_bad, be = self._seed_stop_workspace(root, cid, 'Restored without marker.')
		cfg_fn = lambda: {'platforms': {}}
		dec_bad = StopGate(pay_bad, backend_override=be, settings_fn=cfg_fn).run()
		self.assertEqual('continue', dec_bad['decision'])
		self.assertIn('EMERGENCY-REPORT', dec_bad['reason'])
		pay_ok, _ = self._seed_stop_workspace(root, cid, '\U0001d5d8 Activated Emergency Mode because production returned HTTP 503.')
		captured: list[bool] = []
		with patch.object(EmergencyCapturer, 'run', side_effect=lambda: captured.append(True)):
			dec_ok = StopGate(pay_ok, backend_override=be, settings_fn=cfg_fn).run()
		self.assertEqual('allow', dec_ok['decision'])
		self.assertEqual([True], captured)
	# 2026-12-28
	# "Implement Emergency Mode accountability gate across completion and stop planes":
	# https://github.com/dmitry-ai/harness/issues/1166
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		root, tdir = self._tmp_turns('stop_gate_handoff_prov')
		cid = '99999999-9999-9999-9999-999999999999'
		target_root = root / 'target_proj'
		(target_root / '\ua616/data/turns').mkdir(parents=True, exist_ok=True)
		(tdir / 'tk_ho.json').write_text(json.dumps({'conversation_id': cid, 'handed_off_to': {'project_root': str(target_root)}, 'key': 'tk_ho', 'native_start_step': 1, 'status': 'handed_off'}), encoding='utf-8')
		EmergencyOverrideStore.enable(tdir, cid, reason='User /df--emergency command', options={'activated_step': 1, 'trigger_source': 'slash_command'})
		pay, be = self._seed_stop_workspace(root, cid, 'Site restored immediately.')
		with patch.object(EmergencyCapturer, 'run', return_value=None):
			dec = StopGate(pay, backend_override=be, settings_fn=lambda: {'platforms': {}}).run()
		self.assertEqual('allow', dec['decision'])
		self.assertEqual('emergency_mode', EmergencyReportSpecification.resolve_capture_provenance(root, {'conversation_id': cid}))
		with EmergencyReportSpecification.capture_scope({'emergency_turns_dir': tdir}):
			self.assertEqual('emergency_mode', EmergencyReportSpecification.resolve_capture_provenance(target_root, {'conversation_id': cid}))
		EmergencyOverrideStore.revoke(tdir, cid, reason='Done', revoked_step=1)
		self.assertEqual('stop_gate_emergency_capture', EmergencyReportSpecification.resolve_capture_provenance(root, {'conversation_id': cid}))
	# 2026-12-28
	# "Implement Emergency Mode accountability gate across completion and stop planes":
	# https://github.com/dmitry-ai/harness/issues/1166
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		root, tdir = self._tmp_turns('stop_gate_optout_and_revoked_handoff')
		cid, cfg_fn = ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', lambda: {'platforms': {}})
		EmergencyOverrideStore.enable(tdir, cid, reason='Prod 503', options={'activated_step': 1, 'trigger_source': 'agent_cli'})
		(tdir / 'tk_opt.json').write_text(json.dumps({'conversation_id': cid, 'journal_required': False, 'key': 'tk_opt', 'native_start_step': 1, 'status': 'open'}), encoding='utf-8')
		pay_bad, be = self._seed_stop_workspace(root, cid, 'Done without marker.')
		dec_opt = StopGate(pay_bad, backend_override=be, settings_fn=cfg_fn).run()
		self.assertEqual('continue', dec_opt['decision'])
		self.assertIn('EMERGENCY-REPORT', dec_opt['reason'])
		target_root = root / 'handoff_rev'
		(target_root / '\ua616/data/turns').mkdir(parents=True, exist_ok=True)
		(tdir / 'tk_opt.json').write_text(json.dumps({'conversation_id': cid, 'handed_off_to': {'project_root': str(target_root)}, 'key': 'tk_opt', 'native_start_step': 1, 'status': 'handed_off'}), encoding='utf-8')
		(target_root / '\ua616/data/turns/tk_tgt.json').write_text(json.dumps({'conversation_id': cid, 'journal_required': False, 'key': 'tk_tgt', 'native_start_step': 1, 'status': 'open'}), encoding='utf-8')
		EmergencyOverrideStore.revoke(tdir, cid, reason='Restored', revoked_step=1)
		dec_ho = StopGate(pay_bad, backend_override=be, settings_fn=cfg_fn).run()
		self.assertEqual('continue', dec_ho['decision'])
		self.assertIn('EMERGENCY-REPORT', dec_ho['reason'])
	# 2026-12-28
	# "Implement Emergency Mode accountability gate across completion and stop planes":
	# https://github.com/dmitry-ai/harness/issues/1166
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		root, tdir = self._tmp_turns('stale_epoch_and_raw_chat')
		cid, tk = ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb', 'tk_st')
		st_v = {'conversation_id': cid, 'emergency_report_check': {'applicable': False, 'epoch': None, 'verified': True, 'violations': []}, 'key': tk, 'native_start_step': 4, 'prepared': None, 'project_root': str(root), 'status': 'open'}
		EmergencyOverrideStore.enable(tdir, cid, reason='Prod 503', options={'activated_step': 4, 'trigger_source': 'agent_cli'})
		hit_stale = StopChecksGate().run(st_v, turns_dir=tdir)
		self.assertIsNotNone(hit_stale)
		self.assertIn('EMERGENCY-REPORT', hit_stale['reason'])
		ctx = self._answer_ctx(root, tdir, cid, 'Plain chat reply.\n\n<!-- DF-ARTIFACT-BEGIN -->\n\U0001d5d8 Artifact text explaining emergency mode.\n<!-- DF-ARTIFACT-END -->')
		ctx['aspect_policy'] = {'effective': {'grants': {}, 'revokes': {}}, 'presets': []}
		ctx['raw_chat_response'] = 'Plain chat reply without marker.'
		iss, chk = AnswerChecksGate().run(ctx)
		self.assertEqual(['emergency_report'], [i['gate_id'] for i in iss])
		self.assertFalse(chk['emergency_report'])
		self.assertEqual(1, ctx['emergency_report_chk']['epoch'])
		self.assertTrue(ctx['emergency_report_chk']['applicable'])
	# 2026-12-28
	# "Implement Emergency Mode accountability gate across completion and stop planes":
	# https://github.com/dmitry-ai/harness/issues/1166
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		root, tdir = self._tmp_turns('persist_reconciler_roundtrip')
		cid, tk = ('cccccccc-cccc-cccc-cccc-cccccccccccc', 'tk_rt')
		EmergencyOverrideStore.enable(tdir, cid, reason='Prod 503', options={'activated_step': 1, 'trigger_source': 'slash_command'})
		val = {'conversation_id': cid, 'key': tk, 'prepared': None, 'status': 'open'}
		rec = {'journal_steps': [1], 'recorded_at': '2026-12-28T03:00:00+00:00'}
		with patch('Df.Harness.lib.completion_core.dfh_persist'), patch('Df.Harness.lib.hook_stop_ops.dfh_release_turn_steps'):
			with EmergencyReportSpecification.resolved_capture_scope(root, {'conversation_id': cid}) as prov:
				self.assertEqual('emergency_mode', prov)
				hook_stop_ops._persist_emergency_state(tdir / f'{tk}.json', val, rec, reason='Emergency Mode', jdir=root / '\ua66e', request_ids=['r1'])
		self.assertEqual('emergency_mode', val['emergency_capture']['provenance'])
		self.assertEqual('stop_gate_emergency_capture', val['completion_provenance'])
		self.assertEqual('stop_gate_emergency_capture', dfh_resolve_sync_provenance(val, adopt_conflict=False))
	# 2026-12-28
	# "Project Emergency Mode metadata into journal response headers in Builders":
	# https://github.com/dmitry-ai/harness/issues/1174
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		root, tdir = self._tmp_turns('builders_em_meta')
		cid, jdir = ('dddddddd-dddd-dddd-dddd-dddddddddddd', root / '\ua66e')
		jdir.mkdir(parents=True, exist_ok=True)
		nat = {'conversation_id': cid, 'platform': 'codex', 'source_file': str(root / 'rollout.jsonl')}
		trn = {'final_step': 2, 'requests': [{'text': 'fix'}], 'start_step': 1, 'turn_id': f'cx-{cid}-1'}
		with patch('agent_tools.path_registry.canonicalize_root_dir', return_value=root), patch('agent_tools.path_registry.project_paths', return_value=SimpleNamespace(turns_dir=tdir)), patch('Df.Harness.Meta.Blocks.Blocks.build_issues', return_value=None), patch('Df.Harness.Meta.Builders.Builders._Builders__resolve_journal_platform', return_value=(None, 'C1', None)), patch('Df.Harness.Meta.Builders.Builders._Builders__fn', side_effect=lambda name: (lambda r, **_k: {'Name': 'Demo', 'Path': str(r)}) if 'resolve_project_identity' == name else (lambda *_a, **_k: {})):
			no_em = Builders.build_journal(root, nat, trn, journal_dir=jdir, steps=[1], turn_key='tk_b1', conversation_steps=[1])
			EmergencyOverrideStore.enable(tdir, cid, reason='Prod 503', options={'activated_step': 1, 'trigger_source': 'agent_cli'})
			with_em = Builders.build_journal(root, nat, trn, journal_dir=jdir, steps=[1], turn_key='tk_b1', conversation_steps=[1])
		self.assertNotIn('Emergency Mode', no_em)
		self.assertEqual('active', with_em['Emergency Mode']['Status'])
		self.assertEqual('agent_cli', with_em['Emergency Mode']['Trigger'])
	# 2026-12-28
	# "Implement Emergency Mode accountability gate across completion and stop planes":
	# https://github.com/dmitry-ai/harness/issues/1166
	# @used-by :meth:`T116.t3()`
	# @used-by :meth:`T116.t9()`
	@staticmethod
	def _answer_ctx(root: Path, tdir: Path, cid: str, resp: str) -> dict:
		pol = TurnAspectPolicy.from_dict({'effective': {'grants': {}, 'revokes': {}}, 'presets': ['emergency']})
		return {'aspect_policy': pol, 'comp_chk': {'verified': False}, 'conversation_id': cid, 'del_chk': {'verified': True}, 'evicted_cited': [], 'exec5_chk': {'verified': False, 'violations': [{'commands': ['git status']}]}, 'http_chk': {'verified': True}, 'issue_first_chk': {'verified': False, 'violations': ['missing issue']}, 'lang_errs': ['stub'], 'lifecycle_chk': {'verified': True}, 'link_errs': ['bad link'], 'native': {'conversation_id': cid}, 'prob_errs': [], 'response': resp, 'role': 'primary', 'root': root, 'source_errs': [], 'tdd_chk': {'verified': True}, 'turn': {'requests': [{'text': 'fix site'}], 'start_step': 5}, 'turn_key': 'tk_em', 'turns_dir': tdir, 'value': {'conversation_id': cid, 'key': 'tk_em', 'native_start_step': 5}, 'wf_errs': ['workflow err']}
	# 2026-12-28
	# "Implement Emergency Mode accountability gate across completion and stop planes":
	# https://github.com/dmitry-ai/harness/issues/1166
	# @used-by :meth:`T116.t6()`
	# @used-by :meth:`T116.t7()`
	# @used-by :meth:`T116.t8()`
	@staticmethod
	def _seed_stop_workspace(root: Path, cid: str, reply: str) -> tuple[dict, Path]:
		(root / '\ua616').mkdir(parents=True, exist_ok=True)
		(root / '\ua616/project.json').write_text(json.dumps({'name': 'demo'}), encoding='utf-8')
		be = root / 'ag_be'
		log_p = be / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
		log_p.parent.mkdir(parents=True, exist_ok=True)
		rows = [{'content': 'site is down', 'step_index': 1, 'type': 'USER_INPUT'}, {'content': reply, 'step_index': 2, 'type': 'PLANNER_RESPONSE'}]
		log_p.write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
		payload = {'conversationId': cid, 'cwd': str(root), 'fullyIdle': True, 'terminationReason': 'NO_TOOL_CALL', 'transcriptPath': str(log_p)}
		return (payload, be)
	# 2026-12-28
	# "Implement Emergency Mode accountability gate across completion and stop planes":
	# https://github.com/dmitry-ai/harness/issues/1166
	# @used-by :meth:`T116.t1()`
	# @used-by :meth:`T116.t10()`
	# @used-by :meth:`T116.t11()`
	# @used-by :meth:`T116.t2()`
	# @used-by :meth:`T116.t3()`
	# @used-by :meth:`T116.t4()`
	# @used-by :meth:`T116.t5()`
	# @used-by :meth:`T116.t6()`
	# @used-by :meth:`T116.t7()`
	# @used-by :meth:`T116.t8()`
	# @used-by :meth:`T116.t9()`
	@classmethod
	def _tmp_turns(cls, name: str) -> tuple[Path, Path]:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / name
		tdir = root / '\ua616/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		return (root, tdir)