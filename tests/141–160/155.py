# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import contextmanager, nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Artifact import CompositeDeliverableBuilder as _warm_cdb, DeliverableEnvelopeCodec as _warm_dec
from Df.Harness.Aspect import AspectPolicyPresenter as _warm_app
from Df.Harness.Completion import JournalReconciler as _warm_jr, NarrowReconciler as _warm_nr, PublicationAdmission as _warm_pa
from Df.Harness.Completion.JournalReconciler import JournalReconciler
from Df.Harness.Gate import EmergencyCompletionSpecification as _warm_ecs, EmergencyReportSpecification as _warm_ers, FreestyleCompletionSpecification as _warm_fcs, LiteOverrideStore as _warm_los, PlanDeliverableSpecification as _warm_pds
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.FreestyleOverrideStore import FreestyleOverrideStore
# 2027-01-02
# "Delete retired TurnSidecarCleaner module and warm-import references (Slice S5)":
# https://github.com/dmitry-ai/harness/issues/1685
from Df.Harness.Gc import RecyclableGcService as _warm_rgs
from Df.Harness.Hook import FreestyleCapturer as _warm_fc
from Df.Harness.Hook.FreestyleCapturer import FreestyleCapturer
from Df.Harness.Hook.StopGate import StopGate
from Df.Harness.Journal import ConflictReconcileCompatibility as _warm_crc, IntegrityAuditor as _warm_ia
from Df.Harness.Journal.Publisher import Publisher
from Df.Harness.Meta import Blocks as _warm_blk, ProjectIdentity as _warm_pi, TranscriptReader as _warm_tr
from Df.Harness.Meta.Builders import Builders
from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
from Df.Harness.Perf import AntigravitySqliteTimelineAdapter as _warm_asta, TimesheetCommon as _warm_tc
from Df.Harness.Perf.TelemetryBackfillCli import TelemetryBackfillCli
from Df.Harness.Perf.TelemetryDigestWriter import TelemetryDigestWriter
from Df.Harness.Runtime import SettingsLoader as _warm_sl
from Df.Harness.Text import IntegrityVerifier as _warm_iv, Workspace as _warm_ws
# 2027-01-02
# "Delete journal_upgrade module, CLI subcommand, and legacy-v1-compatibility doc (Slice A3)":
# https://github.com/dmitry-ai/harness/issues/1705
from Df.Harness.lib import admission_ops as _warm_ao, completion_core as _warm_cc, completion_record as _warm_cr, completion_state as _warm_cs, hook_opencode_ops as _warm_oc, journal_core as _warm_jc, journal_integrity_ops as _warm_jio, journal_records as _warm_jrec, path_resolve as _warm_pr2, text_workflow as _warm_twl
from Df.Harness.lib.journal_reservations import dfh_iter_turn_reservations
from Df.Harness.lib.journal_sync_ops import dfh_resolve_sync_provenance
from agent_tools import completion as _warm_comp, gates as _warm_gates, journal as _warm_j, metadata as _warm_md, path_registry as _warm_pr, text_workflow as _warm_tw
from agent_tools.meta import identity as _warm_id, transcripts as _warm_tx
import atexit
import json
import tempfile
import unittest
_TD = tempfile.TemporaryDirectory()
atexit.register(_TD.cleanup)
_TD_ROOT = Path(_TD.name).resolve()
_WARM_REG = _warm_pr2.dfh_load_registry()
_warm_pds.PlanDeliverableSpecification.assemble_for_turn('s', {'turn_artifacts': [{'artifact_id': 'a.md', 'content': '# T\n\nx', 'path': 'a.md', 'user_facing': True}]})
TelemetryDigestWriter.build_digest_from_rows([], turn_key='warm', conversation_id='warm', platform='custom', phase='delivered')
_PP_CACHE: dict[Path, object] = {}
for _nm in ('cap_deliver', 'cap_rollback', 'cap_artifact', 'reconcile_rt', 'backfill_fs'):
	_r = _TD_ROOT / _nm
	# 2027-01-02
	# "Delete journal_upgrade module, CLI subcommand, and legacy-v1-compatibility doc (Slice A3)":
	# https://github.com/dmitry-ai/harness/issues/1705
	for _sub in ('ꘖ/data/turns', 'ꘖ/data/telemetry/timelines', 'ꘖ/data/answer-groups', 'ꙮ/≻', 'ꙮ/≺'):
		(_r / _sub).mkdir(parents=True, exist_ok=True)
	(_r / 'ꘖ/project.json').write_text(json.dumps({'fs_version': 2, 'name': _nm}), encoding='utf-8')
	_pp = _warm_pr2.dfh_project_paths(_r, registry=_WARM_REG, exact_root=True)
	_PP_CACHE[_r] = _pp
	_PP_CACHE[_r / 'ꙮ'] = _pp
# 2026-12-30
# "Implement FreestyleCapturer StopGate auto-publish for freestyle turns":
# https://github.com/dmitry-ai/harness/issues/1307
class T155(unittest.TestCase):
	# 2026-12-30
	# "Implement FreestyleCapturer StopGate auto-publish for freestyle turns":
	# https://github.com/dmitry-ai/harness/issues/1307
	# @used-by :meth:`T155.t1()`
	# @used-by :meth:`T155.t8()`
	# @used-by :meth:`T155.t9()`
	# @used-by tests/141–160/155.py
	def _run_capturer(self, cls, root: Path, nat: dict, ctx: dict):
		tdir, cid, trn = (root / 'ꘖ/data/turns', nat['conversation_id'], nat['turns'][0])
		tk = _warm_cc.dfh_turn_key(nat, trn)
		pp = _PP_CACHE.setdefault(root, _warm_pr2.dfh_project_paths(root, registry=_WARM_REG, exact_root=True))
		_PP_CACHE[root / 'ꙮ'] = pp
		state_v = {'conversation_id': cid, 'exec5_check': {'verified': True}, 'journal': str(root / 'ꙮ'), 'key': tk, 'native_backend': nat['native_backend'], 'native_start_step': 1, 'native_turn_id': trn['turn_id'], 'platform': nat['platform'], 'prepared': None, 'project_root': str(root), 'requests': list(trn['requests']), 'status': 'open'}
		(tdir / f'{tk}.json').write_text(json.dumps(state_v), encoding='utf-8')
		fast_hit = lambda k, *_a: _PP_CACHE.get(Path(k[1]), pp)
		# 2026-12-30 "Eliminate file-lock I/O latency in T155 capturer tests":
		# https://github.com/dmitry-ai/harness/issues/1322
		# 2027-01-02
		# "Delete journal_upgrade module, CLI subcommand, and legacy-v1-compatibility doc (Slice A3)":
		# https://github.com/dmitry-ai/harness/issues/1705
		with self._fast_io(), patch.object(_warm_cc, 'dfh_native_scan', return_value=nat), patch.object(_warm_pr2, 'dfh_load_registry', return_value=_WARM_REG), patch.object(_warm_pr2, 'dfh_lookup_fast_project_paths', side_effect=fast_hit), patch.object(_warm_jc, 'dfh_canonicalize_journal_dir_identity', side_effect=lambda d: Path(d)), patch.object(_warm_jc, 'dfh_raw_state_dir', side_effect=lambda d: Path(d).parent / 'ꘖ/data'), patch.object(_warm_pi.ProjectIdentity, 'resolve', return_value={'Name': 'Demo', 'Path': str(root)}), patch.object(_warm_blk.Blocks, 'build_issues', return_value=None), patch.object(_warm_sl.SettingsLoader, 'run', return_value={}):
			return cls(root, cid, 1, ctx).run()
	# 2026-12-30
	# "Implement FreestyleCapturer StopGate auto-publish for freestyle turns":
	# https://github.com/dmitry-ai/harness/issues/1307
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		root, tdir, cid = self._seed_proj('cap_deliver', '11111111-1111-1111-1111-111111111111')
		FreestyleOverrideStore.enable(tdir, cid, reason='User /df--freestyle', options={'activated_step': 1, 'trigger_source': 'slash_command'})
		nat = self._native_turn(root, cid, 'Direct freestyle reply.')
		ActiveTurnPointer.write(tdir, cid, {'project_root': str(root), 'turn_key': _warm_cc.dfh_turn_key(nat, nat['turns'][0])})
		ctx = {'backend': None, 'last_planner_text': 'Direct freestyle reply.', 'platform': 'antigravity', 'root': root}
		res = self._run_capturer(FreestyleCapturer, root, nat, ctx)
		self.assertEqual('delivered', res['status'])
		self.assertEqual('freestyle_mode', res['completion_provenance'])
		self.assertEqual([1], res['journal_steps'])
		self.assertEqual({}, dfh_iter_turn_reservations(root / 'ꙮ'))
		self.assertIsNone(ActiveTurnPointer.read(tdir, cid))
		hdr, body = HeaderRenderer.extract_leading((root / 'ꙮ/≺/1–20/1.md').read_text(encoding='utf-8'))
		self.assertIsNotNone(hdr)
		self.assertEqual('freestyle_mode', hdr['Journal']['Provenance'])
		self.assertTrue(hdr['Journal']['Preparation Verified'])
		self.assertNotIn('FILE-3 Warning', hdr['Journal'])
		self.assertEqual('active', hdr['Freestyle Mode']['Status'])
		self.assertEqual('Direct freestyle reply.', body)
	# 2026-12-30
	# "Implement FreestyleCapturer StopGate auto-publish for freestyle turns":
	# https://github.com/dmitry-ai/harness/issues/1307
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		root, tdir, cid = self._seed_proj('stop_ag', '22222222-2222-2222-2222-222222222222')
		FreestyleOverrideStore.enable(tdir, cid, reason='User /df--freestyle', options={'activated_step': 1, 'trigger_source': 'slash_command'})
		pay, be = self._seed_stop(root, cid, 'Freestyle output.')
		cfg_fn = lambda: {'platforms': {}}
		called: list[bool] = []
		with patch.object(FreestyleCapturer, 'run', side_effect=lambda: called.append(True)):
			dec_ok = StopGate(pay, backend_override=be, settings_fn=cfg_fn).run()
			dec_bg = StopGate({**pay, 'fullyIdle': False}, backend_override=be, settings_fn=cfg_fn).run()
		self.assertEqual('allow', dec_ok['decision'])
		self.assertEqual([True], called)
		# 2026-12-31
		# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
		# https://github.com/dmitry-ai/harness/issues/1550
		# RATCHET-OK: Issue #1550 / ꙮ.≺.666 (R5) decouples Freestyle detection in StopGate.__evaluate_freestyle_mode from capture_ctx so active Freestyle turns return allow during background work while still skipping FreestyleCapturer
		self.assertEqual('allow', dec_bg['decision'])
	# 2026-12-30
	# "Implement FreestyleCapturer StopGate auto-publish for freestyle turns":
	# https://github.com/dmitry-ai/harness/issues/1307
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		root, tdir, cid = self._seed_proj('stop_revoked', '33333333-3333-3333-3333-333333333333')
		FreestyleOverrideStore.enable(tdir, cid, reason='User /df--freestyle', options={'activated_step': 1, 'trigger_source': 'slash_command'})
		FreestyleOverrideStore.revoke(tdir, cid, reason='User /df--strict', revoked_step=1)
		pay1, be = self._seed_stop(root, cid, 'Revoked same-turn reply.', user_step=1)
		cfg_fn, called = (lambda: {'platforms': {}}, [])
		with patch.object(FreestyleCapturer, 'run', side_effect=lambda: called.append(True)):
			dec1 = StopGate(pay1, backend_override=be, settings_fn=cfg_fn).run()
			pay5, _ = self._seed_stop(root, cid, 'Later strict reply.', user_step=5)
			dec5 = StopGate(pay5, backend_override=be, settings_fn=cfg_fn).run()
		self.assertEqual('allow', dec1['decision'])
		self.assertEqual([True], called)
		self.assertEqual('continue', dec5['decision'])
	# 2026-12-30
	# "Implement FreestyleCapturer StopGate auto-publish for freestyle turns":
	# https://github.com/dmitry-ai/harness/issues/1307
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		root, tdir, cid = self._seed_proj('stop_oc', 'ses_freestyle_oc_1')
		FreestyleOverrideStore.enable(tdir, cid, reason='User /df--freestyle', options={'activated_step': 2, 'trigger_source': 'slash_command'})
		seg = {'has_active_work': False, 'last_planner_text': 'OpenCode freestyle reply.', 'last_user_step': 2, 'post_subagent_planner_text': 'OpenCode freestyle reply.', 'rows': [], 'segment': []}
		oc_ctx = {'backend': None, 'canon_root': root, 'db_path': root / 'oc.db', 'platform': 'opencode', 'session_id': cid}
		with patch('Df.Harness.Hook.WorkspaceContextFacade.WorkspaceContextFacade.resolve_hook_context', return_value=oc_ctx), patch('Df.Harness.lib.hook_opencode_ops.dfh_oc_load_stop_segment', return_value=seg), patch('Df.Harness.Hook.FreestyleCapturer.FreestyleCapturer') as cap_cls:
			cap_cls.return_value.run.return_value = {'captured': True}
			dec = StopGate({'terminationReason': 'NO_TOOL_CALL'}, settings_fn=lambda: {'platforms': {}}).run()
		self.assertEqual('allow', dec['decision'])
		self.assertEqual(1, cap_cls.call_count)
		self.assertEqual('opencode', cap_cls.call_args.args[3]['platform'])
	# 2026-12-30
	# "Implement FreestyleCapturer StopGate auto-publish for freestyle turns":
	# https://github.com/dmitry-ai/harness/issues/1307
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		root, tdir, cid = self._seed_proj('builders_fs', '55555555-5555-5555-5555-555555555555')
		jdir = root / 'ꙮ'
		jdir.mkdir(parents=True, exist_ok=True)
		nat = {'conversation_id': cid, 'instance': 'C1', 'platform': 'custom', 'source_file': str(root / 'tx.jsonl')}
		trn = {'final_step': 2, 'request_timestamp': '2026-12-30T00:00:00+00:00', 'requests': [{'text': 'analyze'}], 'response_timestamp': '2026-12-30T00:00:01+00:00', 'start_step': 1, 'turn_id': f'cu-{cid}-1', 'turn_index': 1}
		with patch('agent_tools.path_registry.canonicalize_root_dir', return_value=root), patch('agent_tools.path_registry.project_paths', return_value=SimpleNamespace(data_dir=root / 'ꘖ/data', turns_dir=tdir)), patch('Df.Harness.Meta.Blocks.Blocks.build_issues', return_value=None), patch('agent_tools.metadata.resolve_project_identity', return_value={'Name': 'Demo', 'Path': str(root)}):
			no_fs = Builders.build_journal(root, nat, trn, journal_dir=jdir, steps=[1], turn_key='tk_b5', conversation_steps=[1])
			FreestyleOverrideStore.enable(tdir, cid, reason='User /df--freestyle', options={'activated_step': 1, 'trigger_source': 'slash_command'})
			with_fs = Builders.build_journal(root, nat, trn, journal_dir=jdir, steps=[1], turn_key='tk_b5', conversation_steps=[1])
		self.assertNotIn('Freestyle Mode', no_fs)
		self.assertEqual('active', with_fs['Freestyle Mode']['Status'])
		self.assertTrue(HeaderRenderer.is_harness_metadata_obj(with_fs))
		parsed, body = HeaderRenderer.extract_leading(HeaderRenderer.prepend('Plain body.', with_fs))
		self.assertEqual('active', parsed['Freestyle Mode']['Status'])
		self.assertEqual('Plain body.', body)
	# 2026-12-30
	# "Implement FreestyleCapturer StopGate auto-publish for freestyle turns":
	# https://github.com/dmitry-ai/harness/issues/1307
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		val = {'completion_provenance': 'freestyle_mode', 'prepared': None, 'recovered_after_delivery': False}
		self.assertEqual('freestyle_mode', dfh_resolve_sync_provenance(val, adopt_conflict=False))
		self.assertEqual('freestyle_mode', dfh_resolve_sync_provenance({**val, 'prepared': {'journal_steps': [1]}}, adopt_conflict=False))
		self.assertEqual('existing_journal', dfh_resolve_sync_provenance(val, adopt_conflict=True))
		val['recovered_after_delivery'] = True
		self.assertEqual('recovered_native', dfh_resolve_sync_provenance(val, adopt_conflict=True))
	# 2026-12-30
	# "Implement FreestyleCapturer StopGate auto-publish for freestyle turns":
	# https://github.com/dmitry-ai/harness/issues/1307
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		root, _, cid = self._seed_proj('telemetry_fs', '77777777-7777-7777-7777-777777777777')
		log_p = root / 'tx.jsonl'
		rows = [{'created_at': '2026-12-30T00:00:00+00:00', 'step_index': 1, 'type': 'USER_INPUT'}, {'created_at': '2026-12-30T00:00:01+00:00', 'step_index': 2, 'type': 'CHECKPOINT'}, {'created_at': '2026-12-30T00:00:02+00:00', 'step_index': 3, 'type': 'CHECKPOINT'}, {'created_at': '2026-12-30T00:00:03+00:00', 'step_index': 4, 'type': 'PLANNER_RESPONSE'}]
		log_p.write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
		metric, _, _ = TelemetryDigestWriter.build_digest_from_rows(rows, turn_key='tk_t7', conversation_id=cid, platform='antigravity', phase='delivered')
		self.assertEqual(2, metric['checkpoint_count'])
		self.assertFalse(metric['freestyle'])
		nat = {'conversation_id': cid, 'platform': 'antigravity', 'source_file': str(log_p)}
		trn = {'completion_step': 4, 'start_step': 1, 'turn_id': 't7'}
		m_norm = TelemetryDigestWriter.record_delivered(root, nat, trn, {'key': 'tk_norm'}, ops={'model_pricing': {}, 'quota_query': lambda: None})
		m_fs = TelemetryDigestWriter.record_delivered(root, nat, trn, {'completion_provenance': 'freestyle_mode', 'key': 'tk_fs'}, ops={'model_pricing': {}, 'quota_query': lambda: None})
		self.assertEqual(2, m_norm['checkpoint_count'])
		self.assertFalse(m_norm['freestyle'])
		self.assertTrue(m_fs['freestyle'])
	# 2026-12-30
	# "Implement FreestyleCapturer StopGate auto-publish for freestyle turns":
	# https://github.com/dmitry-ai/harness/issues/1307
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		root, tdir, cid = self._seed_proj('cap_rollback', '88888888-8888-8888-8888-888888888888')
		FreestyleOverrideStore.enable(tdir, cid, reason='User /df--freestyle', options={'activated_step': 1, 'trigger_source': 'slash_command'})
		nat = self._native_turn(root, cid, 'Reply before failure.')
		ctx = {'backend': None, 'last_planner_text': 'Reply before failure.', 'platform': 'antigravity', 'root': root}
		with patch.object(Publisher, 'run', side_effect=OSError('disk full')):
			res = self._run_capturer(FreestyleCapturer, root, nat, ctx)
		self.assertIsNone(res)
		self.assertEqual({}, dfh_iter_turn_reservations(root / 'ꙮ'))
	# 2026-12-30
	# "Implement FreestyleCapturer StopGate auto-publish for freestyle turns":
	# https://github.com/dmitry-ai/harness/issues/1307
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		root, tdir, cid = self._seed_proj('cap_artifact', '99999999-9999-9999-9999-999999999999')
		FreestyleOverrideStore.enable(tdir, cid, reason='User /df--freestyle', options={'activated_step': 1, 'trigger_source': 'slash_command'})
		nat = self._native_turn(root, cid, 'Summary reply.')
		nat['turns'][0]['turn_artifacts'] = [{'artifact_id': 'plan.md', 'content': '# Plan\n\nStep one.', 'path': 'plan.md', 'user_facing': True}]
		ctx = {'backend': None, 'last_planner_text': 'Summary reply.', 'platform': 'antigravity', 'root': root}
		res = self._run_capturer(FreestyleCapturer, root, nat, ctx)
		self.assertEqual('delivered', res['status'])
		_, body = HeaderRenderer.extract_leading((root / 'ꙮ/≺/1–20/1.md').read_text(encoding='utf-8'))
		self.assertIn('Summary reply.', body)
		self.assertIn('Step one.', body)
		self.assertIn('<!-- df-artifact:begin', body)
	# 2026-12-30
	# "Implement FreestyleCapturer StopGate auto-publish for freestyle turns":
	# https://github.com/dmitry-ai/harness/issues/1307
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		root, tdir, cid, nat, res = self._RECONCILE_SEED
		st_p, md_p = (tdir / f"{res['turn_key']}.json", root / 'ꙮ/≺/1–20/1.md')
		before_md = md_p.read_bytes()
		ops = {'directory': lambda _r, _d=None: root / 'ꙮ', 'folder': lambda _r: tdir, 'title_sync_fn': lambda *_a, **_k: {'synced': True}}
		# 2027-01-02
		# "Remove dfh_ensure_project_journal_upgraded call sites across completion and workflow modules (Slice A2)":
		# https://github.com/dmitry-ai/harness/issues/1704
		with patch.object(_warm_pr2, 'dfh_load_registry', return_value=_WARM_REG), patch.object(_warm_pr2, 'dfh_lookup_fast_project_paths', side_effect=lambda *_a: _PP_CACHE[root]), patch.object(_warm_jc, 'dfh_canonicalize_journal_dir_identity', side_effect=lambda d: Path(d)), patch.object(_warm_jc, 'dfh_raw_state_dir', side_effect=lambda d: Path(d).parent / 'ꘖ/data'):
			synced = JournalReconciler(root, cid, journal_directory=root / 'ꙮ', preloaded_native=nat, _ops=ops).run()['turns'][0]
		after = json.loads(st_p.read_text(encoding='utf-8'))
		self.assertEqual('freestyle_mode', synced['completion_provenance'])
		self.assertTrue(synced['preparation_verified'])
		self.assertEqual('freestyle_mode', after['delivery']['completion_provenance'])
		self.assertTrue(after['delivery']['preparation_verified'])
		self.assertEqual(before_md, md_p.read_bytes())
	# 2026-12-30
	# "Implement FreestyleCapturer StopGate auto-publish for freestyle turns":
	# https://github.com/dmitry-ai/harness/issues/1307
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		root, tdir, cid = self._seed_proj('backfill_fs', 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb')
		FreestyleOverrideStore.enable(tdir, cid, reason='User /df--freestyle', options={'activated_step': 1, 'trigger_source': 'slash_command'})
		log_p = root / 'tx.jsonl'
		rows = [{'created_at': '2026-12-30T00:00:00+00:00', 'step_index': 1, 'type': 'USER_INPUT'}, {'created_at': '2026-12-30T00:00:01+00:00', 'step_index': 2, 'type': 'CHECKPOINT'}, {'created_at': '2026-12-30T00:00:02+00:00', 'step_index': 3, 'type': 'PLANNER_RESPONSE'}]
		log_p.write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
		st = {'completion_provenance': 'freestyle_mode', 'conversation_id': cid, 'created_at': '2026-12-30T00:00:00+00:00', 'delivery': {'completion_provenance': 'freestyle_mode', 'completion_step': 3, 'source_file': str(log_p), 'verified': True}, 'key': 'tk_bf11', 'native_start_step': 1, 'platform': 'antigravity', 'status': 'delivered'}
		(tdir / 'tk_bf11.json').write_text(json.dumps(st), encoding='utf-8')
		hooks_p = root / 'hooks.jsonl'
		with patch.object(_warm_pr2, 'dfh_load_registry', return_value=_WARM_REG), patch.object(_warm_pr2, 'dfh_lookup_fast_project_paths', side_effect=lambda *_a: _PP_CACHE[root]):
			TelemetryBackfillCli(root, timing_store=hooks_p, model_pricing={}).run()
			m1 = TelemetryDigestWriter.read_metrics(TelemetryDigestWriter.telemetry_dir(root))[0]
			TelemetryBackfillCli(root, timing_store=hooks_p, model_pricing={}).run()
			m2 = TelemetryDigestWriter.read_metrics(TelemetryDigestWriter.telemetry_dir(root))[0]
		self.assertTrue(m1['freestyle'])
		self.assertEqual(1, m1['checkpoint_count'])
		self.assertTrue(m2['freestyle'])
	# 2026-12-30
	# "Implement FreestyleCapturer StopGate auto-publish for freestyle turns":
	# https://github.com/dmitry-ai/harness/issues/1307
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		launcher, l_tdir, cid = self._seed_proj('ho_launch', 'cccccccc-cccc-cccc-cccc-cccccccccccc')
		target, _, _ = self._seed_proj('ho_target', cid)
		FreestyleOverrideStore.enable(l_tdir, cid, reason='User /df--freestyle', options={'activated_step': 1, 'trigger_source': 'slash_command'})
		(l_tdir / 'tk_ho.json').write_text(json.dumps({'conversation_id': cid, 'handed_off_to': {'project_root': str(target)}, 'key': 'tk_ho', 'native_start_step': 1, 'status': 'handed_off'}), encoding='utf-8')
		pay, be = self._seed_stop(launcher, cid, 'Handoff freestyle reply.')
		called: list[bool] = []
		with patch.object(FreestyleCapturer, 'run', side_effect=lambda: called.append(True)):
			dec = StopGate(pay, backend_override=be, settings_fn=lambda: {'platforms': {}}).run()
		self.assertEqual('allow', dec['decision'])
		self.assertEqual([True], called)
	# 2026-12-30 "Eliminate file-lock I/O latency in T155 capturer tests":
	# https://github.com/dmitry-ai/harness/issues/1322
	# @used-by :meth:`T155._run_capturer()`
	@staticmethod
	@contextmanager
	def _fast_io():
		w_fn = lambda p, d: (Path(p).parent.mkdir(parents=True, exist_ok=True), Path(p).write_bytes(d))
		nolock = lambda _p, **_k: nullcontext()
		with patch('Df.Harness.Hook.FreestyleCapturer.dfh_locked', nolock), patch('Df.Harness.Journal.Publisher.dfh_locked', nolock), patch('Df.Harness.Journal.Publisher.dfh_replace_bytes', side_effect=w_fn), patch('Df.Harness.Journal.Publisher.dfh_create_bytes', side_effect=w_fn), patch('Df.Harness.lib.journal_reservations.dfh_locked', nolock), patch('Df.Harness.lib.journal_reservations.dfh_replace_bytes', side_effect=w_fn), patch('Df.Harness.lib.storage.dfh_replace_bytes', side_effect=w_fn), patch.object(_warm_cc, 'dfh_sync_antigravity_conversation_title', return_value=None), patch.object(TelemetryDigestWriter, 'record_delivered', return_value=None):
			yield
	# 2026-12-30
	# "Implement FreestyleCapturer StopGate auto-publish for freestyle turns":
	# https://github.com/dmitry-ai/harness/issues/1307
	# @used-by :meth:`T155.t1()`
	# @used-by :meth:`T155.t8()`
	# @used-by :meth:`T155.t9()`
	# @used-by tests/141–160/155.py
	@staticmethod
	def _native_turn(root: Path, cid: str, reply: str) -> dict:
		log_p = root / 'ꘖ/data/tx.jsonl'
		rows = [{'created_at': '2026-12-30T00:00:00+00:00', 'step_index': 1, 'type': 'USER_INPUT'}, {'created_at': '2026-12-30T00:00:01+00:00', 'step_index': 2, 'type': 'PLANNER_RESPONSE'}]
		log_p.write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
		trn = {'aborted': False, 'completed': True, 'completion_step': 2, 'effort': 'high', 'final_step': 2, 'model': 'gemini', 'owned': True, 'request_timestamp': '2026-12-30T00:00:00+00:00', 'requests': [{'id': f'{cid}-1', 'native_step': 1, 'text': '/df--freestyle analyze'}], 'response': reply, 'response_timestamp': '2026-12-30T00:00:01+00:00', 'start_step': 1, 'turn_id': f'ag-{cid}-1', 'turn_index': 1}
		return {'active_turn_id': None, 'conversation_id': cid, 'instance': 'C1', 'native_backend': str(root / 'be'), 'platform': 'custom', 'primary': True, 'source_file': str(log_p), 'turns': [trn]}
	# 2026-12-30
	# "Implement FreestyleCapturer StopGate auto-publish for freestyle turns":
	# https://github.com/dmitry-ai/harness/issues/1307
	# @used-by :meth:`T155.t1()`
	# @used-by :meth:`T155.t11()`
	# @used-by :meth:`T155.t12()`
	# @used-by :meth:`T155.t2()`
	# @used-by :meth:`T155.t3()`
	# @used-by :meth:`T155.t4()`
	# @used-by :meth:`T155.t5()`
	# @used-by :meth:`T155.t7()`
	# @used-by :meth:`T155.t8()`
	# @used-by :meth:`T155.t9()`
	# @used-by tests/141–160/155.py
	@staticmethod
	def _seed_proj(name: str, cid: str) -> tuple[Path, Path, str]:
		root = _TD_ROOT / name
		tdir = root / 'ꘖ/data/turns'
		if root not in _PP_CACHE:
			tdir.mkdir(parents=True, exist_ok=True)
			(root / 'ꘖ/project.json').write_text(json.dumps({'fs_version': 2, 'name': name}), encoding='utf-8')
		return (root, tdir, cid)
	# 2026-12-30
	# "Implement FreestyleCapturer StopGate auto-publish for freestyle turns":
	# https://github.com/dmitry-ai/harness/issues/1307
	# @used-by :meth:`T155.t12()`
	# @used-by :meth:`T155.t2()`
	# @used-by :meth:`T155.t3()`
	@staticmethod
	def _seed_stop(root: Path, cid: str, reply: str, *, user_step: int=1) -> tuple[dict, Path]:
		be = root / 'ag_be'
		log_p = be / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
		log_p.parent.mkdir(parents=True, exist_ok=True)
		rows = [{'content': '/df--freestyle analyze', 'step_index': user_step, 'type': 'USER_INPUT'}, {'content': reply, 'step_index': user_step + 1, 'type': 'PLANNER_RESPONSE'}]
		log_p.write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
		return ({'conversationId': cid, 'cwd': str(root), 'fullyIdle': True, 'terminationReason': 'NO_TOOL_CALL', 'transcriptPath': str(log_p)}, be)
_R10, _T10, _C10 = T155._seed_proj('reconcile_rt', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa')
FreestyleOverrideStore.enable(_T10, _C10, reason='User /df--freestyle', options={'activated_step': 1, 'trigger_source': 'slash_command'})
_N10 = T155._native_turn(_R10, _C10, 'Freestyle synced reply.')
T155._RECONCILE_SEED = (_R10, _T10, _C10, _N10, T155()._run_capturer(FreestyleCapturer, _R10, _N10, {'backend': None, 'last_planner_text': 'Freestyle synced reply.', 'platform': 'opencode', 'root': _R10}))