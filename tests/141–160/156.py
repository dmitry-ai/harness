# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Aspect.AnswerPrepareReceipt import AnswerPrepareReceipt
from Df.Harness.Completion.AnswerPreparer import AnswerPreparer
from Df.Harness.Completion.FreestyleCompletionFastPath import FreestyleCompletionFastPath
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.FreestyleOverrideStore import FreestyleOverrideStore
# 2026-12-30
# "Wire analytical_mode charter and journal provenance into turn lifecycle":
# https://github.com/dmitry-ai/harness/issues/1342
from Df.Harness.Hook import FreestyleCapturer as _warm_fc, StopGate as _warm_sg
from Df.Harness.Perf.TelemetryDigestWriter import TelemetryDigestWriter
from Df.Harness.lib import completion_checks, completion_core, completion_state, journal_sync_ops as _warm_jso, path_resolve, trace_effects
from agent_tools import issue_lifecycle as _warm_il
import atexit
import json
import tempfile
import unittest
_TD = tempfile.TemporaryDirectory()
atexit.register(_TD.cleanup)
_TD_ROOT = Path(_TD.name).resolve()
_WARM_REG = path_resolve.dfh_load_registry()
_PP_CACHE: dict[Path, object] = {}
for _nm in ('fp_active', 'fp_revoked', 'fp_strict', 'fp_guard', 'fp_reprep', 'st_revoke', 'del_upwork'):
	_r = _TD_ROOT / _nm
	for _sub in ('ꘖ/data/turns', 'ꘖ/data/telemetry/timelines', 'ꘖ/data/answer-groups', 'ꙮ/≻/1–20', 'ꙮ/≺/1–20'):
		(_r / _sub).mkdir(parents=True, exist_ok=True)
	_proj_doc = {'fs_version': 2, 'name': _nm}
	if 'del_upwork' == _nm:
		_proj_doc['project_kind'] = 'upwork'
	(_r / 'ꘖ/project.json').write_text(json.dumps(_proj_doc), encoding='utf-8')
	_pp = path_resolve.dfh_project_paths(_r, registry=_WARM_REG, exact_root=True)
	_PP_CACHE[_r] = _pp
	_PP_CACHE[_r / 'ꙮ'] = _pp
# 2026-12-30
# "Implement FreestyleCompletionFastPath and revoked-step immunity":
# https://github.com/dmitry-ai/harness/issues/1309
class T156(unittest.TestCase):
	# 2026-12-30
	# "Implement FreestyleCompletionFastPath and revoked-step immunity":
	# https://github.com/dmitry-ai/harness/issues/1309
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		root, tdir, cid = self._seed_proj('fp_active', '11111111-1111-4111-8111-111111111111')
		FreestyleOverrideStore.enable(tdir, cid, reason='User /df--freestyle', options={'activated_step': 1, 'trigger_source': 'slash_command'})
		raw_resp = '# Unnumbered Heading\n\n| A | B |\n|---|---|\n| 1 | 2 |\n'
		runner, state, saved, telem = self._make_preparer(root, cid, raw_resp, {'extra_state': {'exec5_check': {'verified': False, 'violations': [{'commands': ['git status'], 'step': 1}]}}, 'start_step': 1})
		with patch.object(TelemetryDigestWriter, 'record_prepared', side_effect=lambda *a, **k: telem.append(a[3].get('completion_provenance'))):
			out = runner.run()
		self.assertEqual(('prepared', True, 'freestyle_mode'), (out['status'], out['ready'], out['completion_provenance']))
		self.assertEqual('freestyle_mode', state['completion_provenance'])
		self.assertTrue(AnswerPrepareReceipt.verify(state)['valid'])
		self.assertTrue(bool(saved) and ['freestyle_mode'] == telem)
	# 2026-12-30
	# "Implement FreestyleCompletionFastPath and revoked-step immunity":
	# https://github.com/dmitry-ai/harness/issues/1309
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		root, tdir, cid = self._seed_proj('fp_revoked', '22222222-2222-4222-8222-222222222222')
		FreestyleOverrideStore.enable(tdir, cid, reason='User /df--freestyle', options={'activated_step': 1, 'trigger_source': 'slash_command'})
		FreestyleOverrideStore.revoke(tdir, cid, reason='User /df--strict', revoked_step=5)
		runner_same, _, _, _ = self._make_preparer(root, cid, '# Unnumbered\nSame turn.', {'start_step': 5})
		with patch.object(TelemetryDigestWriter, 'record_prepared'):
			out = runner_same.run()
		self.assertEqual(('prepared', 'freestyle_mode'), (out['status'], out['completion_provenance']))
		runner_next, _, _, _ = self._make_preparer(root, cid, '# Unnumbered\nNext strict turn.', {'start_step': 8})
		self.assertIsNone(FreestyleCompletionFastPath.try_run(runner_next, ops=self._base_ops(root, cid, {'start_step': 8, 'state': {'status': 'open'}})))
	# 2026-12-30
	# "Implement FreestyleCompletionFastPath and revoked-step immunity":
	# https://github.com/dmitry-ai/harness/issues/1309
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		root, tdir, cid = self._seed_proj('fp_guard', '33333333-3333-4333-8333-333333333333')
		FreestyleOverrideStore.enable(tdir, cid, reason='User /df--freestyle', options={'activated_step': 1, 'trigger_source': 'slash_command'})
		ActiveTurnPointer.write(tdir, cid, {'project_root': str(root), 'role': 'ARCH', 'turn_key': 'tk-arch'})
		r_rev, _, _, _ = self._make_preparer(root, cid, 'Reviewer output.', {'start_step': 1})
		self.assertIsNone(FreestyleCompletionFastPath.try_run(r_rev, ops=self._base_ops(root, cid, {'start_step': 1, 'state': {'status': 'open'}})))
		ActiveTurnPointer.clear_if_turn_key(tdir, cid, 'tk-arch')
		r_conf, _, _, _ = self._make_preparer(root, cid, 'Conflict reply.', {'extra_state': {'status': 'conflict'}, 'start_step': 1})
		with self.assertRaisesRegex(ValueError, 'native delivery conflict'):
			r_conf.run()
		r_deliv, _, _, _ = self._make_preparer(root, cid, 'Changed bytes.', {'extra_state': {'delivery': {'verified': True}, 'prepared': {'body_sha256': '0' * 64, 'response_sha256': '0' * 64}, 'status': 'prepared'}, 'start_step': 1})
		with self.assertRaisesRegex(ValueError, 'immutable after delivery'):
			r_deliv.run()
	# 2026-12-30
	# "Implement FreestyleCompletionFastPath and revoked-step immunity":
	# https://github.com/dmitry-ai/harness/issues/1309
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		trn = {'exec5_violations': [{'commands': ['git status'], 'step': 3}, {'commands': ['git diff'], 'step': 7}], 'http_fetch_violations': [{'commands': ['curl https://example.com'], 'step': 5}]}
		e_pre = completion_checks.dfh_exec5_status(trn, ops={'revoked_step': 7})
		e_mix = completion_checks.dfh_exec5_status(trn, ops={'revoked_step': 5})
		h_pre = completion_checks.dfh_http_fetch_status(trn, ops={'revoked_step': 5})
		h_post = completion_checks.dfh_http_fetch_status(trn, ops={'revoked_step': 4})
		self.assertEqual((True, []), (e_pre['verified'], e_pre['violations']))
		self.assertEqual((False, [7]), (e_mix['verified'], [v['step'] for v in e_mix['violations']]))
		self.assertEqual((True, []), (h_pre['verified'], h_pre['violations']))
		self.assertEqual((False, [5]), (h_post['verified'], [v['step'] for v in h_post['violations']]))
	# 2026-12-30
	# "Implement FreestyleCompletionFastPath and revoked-step immunity":
	# https://github.com/dmitry-ai/harness/issues/1309
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		root = _TD_ROOT / 'del_upwork'
		pre_steps = list(range(1, 45))
		post_steps = [50, 51]
		reads = [(st, f'C:/p{st}/ꘖ/KB/source.md') for st in range(1, 15)]
		_, deleg = trace_effects.dfh_summarize_turn_activity([], pre_steps + post_steps, [], [], [], [], [], [], reads, [])
		trn = {'delegation': deleg, 'issue_actions': []}
		fast_hit = lambda k, *_a: _PP_CACHE.get(Path(k[1]), _PP_CACHE[root])
		with patch.object(path_resolve, 'dfh_lookup_fast_project_paths', side_effect=fast_hit):
			full_chk = completion_checks.dfh_delegation_status(root, trn)
			rev_chk = completion_checks.dfh_delegation_status(root, trn, revoked_step=45)
			strict_post = completion_checks.dfh_delegation_status(root, trn, revoked_step=2)
		self.assertFalse(full_chk['verified'])
		self.assertTrue(rev_chk['verified'])
		self.assertEqual((2, 2, 0), (rev_chk['tool_step_count'], rev_chk['max_unpersisted_step_streak'], rev_chk['max_unpersisted_source_reads']))
		self.assertFalse(strict_post['verified'])
	# 2026-12-30
	# "Implement FreestyleCompletionFastPath and revoked-step immunity":
	# https://github.com/dmitry-ai/harness/issues/1309
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		root, tdir, cid = self._seed_proj('st_revoke', '44444444-4444-4444-8444-444444444444')
		FreestyleOverrideStore.enable(tdir, cid, reason='User /df--freestyle', options={'activated_step': 1, 'trigger_source': 'slash_command'})
		FreestyleOverrideStore.revoke(tdir, cid, reason='User /df--strict', revoked_step=20)
		_, deleg = trace_effects.dfh_summarize_turn_activity([], list(range(1, 20)) + [25], [], [], [], [], [], [], [], [])
		nat = {'conversation_id': cid, 'native_backend': 'custom', 'platform': 'custom', 'source_file': str(root / 'log.jsonl')}
		trn = {'completed': False, 'delegation': deleg, 'exec5_violations': [{'commands': ['git status'], 'step': 10}], 'http_fetch_violations': [{'commands': ['curl https://example.com'], 'step': 15}], 'issue_actions': [], 'requests': [{'id': 'r1', 'text': 'strict'}], 'start_step': 21, 'turn_id': 't-21'}
		ops = {'budget_status': lambda *_a: {'verified': True}, 'code_lifecycle_status': lambda *_a: {'verified': True, 'violations': []}, 'compaction_status': lambda *_a: {'occurred': False, 'verified': True}, 'directory': lambda r, _j=None: r / 'ꙮ', 'folder': lambda _r: tdir, 'issue_first_status': lambda *_a, **_k: {'verified': True, 'violations': []}, 'policy': lambda: {}, 'tdd_status': lambda *_a, **_k: {'verified': True, 'violations': []}}
		fast_hit = lambda k, *_a: _PP_CACHE.get(Path(k[1]), _PP_CACHE[root])
		with patch.object(path_resolve, 'dfh_load_registry', return_value=_WARM_REG), patch.object(path_resolve, 'dfh_lookup_fast_project_paths', side_effect=fast_hit), patch.object(completion_state, 'dfh_similar_projects_metadata', return_value=([], [])), patch.object(completion_state, 'dfh_instruction_snapshot', return_value={'sources': []}):
			val = completion_state.dfh_new_turn_state(root, nat, trn, ops=ops)
		self.assertTrue(val['exec5_check']['verified'] and val['http_fetch_check']['verified'] and val['delegation_check']['verified'])
		self.assertEqual(1, val['delegation_check']['tool_step_count'])
	# 2026-12-30
	# "Implement FreestyleCompletionFastPath and revoked-step immunity":
	# https://github.com/dmitry-ai/harness/issues/1309
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		acc = trace_effects.dfh_init_turn_accumulator()
		for st, tname in ((2, 'upwork-aa'), (3, 'self'), (4, 'freestyle-oracle'), (5, 'arch-auditor'), (6, 'arch-strategist'), (7, 'custom-worker')):
			trace_effects.dfh_record_normalized_tool_effects(_TD_ROOT, st, 'invoke_subagent', {'TypeName': tname}, '', acc, track_turn_steps=True)
		self.assertEqual([2, 3], acc['aa_subagent_steps'])
		self.assertEqual([7], acc['af_subagent_steps'])
		self.assertEqual([2, 3, 4, 5, 6, 7], acc['subagent_steps'])
		_, deleg = trace_effects.dfh_summarize_turn_activity([], [1, 2, 7], acc['subagent_steps'], acc['aa_subagent_steps'], acc['af_subagent_steps'], [8], [], [], [(1, 'C:/p/ꘖ/KB/source.md'), (2, 'C:/p/other.py')], [], svc_steps=[9])
		self.assertEqual(([1, 2, 7], [2, 3], [7], [8], [9]), (deleg['tool_steps'], deleg['aa_subagent_steps'], deleg['af_subagent_steps'], deleg['kb_persistence_steps'], deleg['completion_service_steps']))
		self.assertEqual([(1, 'C:/p/ꘖ/KB/source.md')], deleg['source_read_steps'])
	# 2026-12-30
	# "Implement FreestyleCompletionFastPath and revoked-step immunity":
	# https://github.com/dmitry-ai/harness/issues/1309
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		root, tdir, cid = self._seed_proj('fp_reprep', '55555555-5555-4555-8555-555555555555')
		FreestyleOverrideStore.enable(tdir, cid, reason='User /df--freestyle', options={'activated_step': 1, 'trigger_source': 'slash_command'})
		old_prep = {'body_sha256': 'a' * 64, 'journal_steps': [1], 'response_file': str(root / 'ꙮ/≺/1–20/1.md'), 'response_sha256': 'a' * 64}
		runner, state, _, _ = self._make_preparer(root, cid, 'Updated freestyle text.', {'extra_state': {'prepared': old_prep, 'status': 'prepared'}, 'start_step': 1})
		with patch.object(TelemetryDigestWriter, 'record_prepared'):
			out = runner.run()
		self.assertTrue(runner.allow_reprepare and 'prepared' == out['status'] and AnswerPrepareReceipt.verify(state)['valid'])
		r_drift, _, _, _ = self._make_preparer(root, cid, 'Drift text.', {'native_drift': True, 'start_step': 1})
		with self.assertRaisesRegex(ValueError, 'requests changed during preparation'):
			r_drift.run()
	# 2026-12-30
	# "Wire analytical_mode charter and journal provenance into turn lifecycle":
	# https://github.com/dmitry-ai/harness/issues/1342
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		from Df.Harness.lib.journal_sync_ops import dfh_resolve_sync_provenance
		root, tdir, cid = self._seed_proj('fp_active', '66666666-6666-4666-8666-666666666666')
		an_st = {'aspect_policy': {'presets': ['analytical']}}
		runner, state, _, telem = self._make_preparer(root, cid, '# Report\n| A | B |\n|---|---|\n| 1 | 2 |\n', {'extra_state': an_st, 'start_step': 1})
		with patch.object(TelemetryDigestWriter, 'record_prepared', side_effect=lambda *a, **k: telem.append(a[3].get('completion_provenance'))):
			out = runner.run()
		self.assertEqual(('prepared', True, 'analytical_mode'), (out['status'], out['ready'], out['completion_provenance']))
		self.assertEqual(('analytical_mode', ['analytical_mode']), (state['completion_provenance'], telem))
		self.assertTrue(AnswerPrepareReceipt.verify(state)['valid'])
		self.assertEqual('analytical_mode', dfh_resolve_sync_provenance({'completion_provenance': 'analytical_mode', 'prepared': {'journal_steps': [1]}}, adopt_conflict=False))
		log_p = root / 'an_tx.jsonl'
		log_p.write_text(json.dumps({'created_at': '2026-12-30T00:00:00+00:00', 'step_index': 1, 'type': 'USER_INPUT'}) + '\n', encoding='utf-8')
		m_an = TelemetryDigestWriter.record_delivered(root, {'conversation_id': cid, 'platform': 'antigravity', 'source_file': str(log_p)}, {'completion_step': 1, 'start_step': 1, 'turn_id': 't9'}, {'aspect_policy': {'presets': ['analytical']}, 'completion_provenance': 'analytical_mode', 'key': 'tk_an9'}, ops={'model_pricing': {}, 'quota_query': lambda: None})
		self.assertTrue(m_an['freestyle'])
		m_mix = TelemetryDigestWriter.record_delivered(root, {'conversation_id': cid, 'platform': 'antigravity', 'source_file': str(log_p)}, {'completion_step': 1, 'start_step': 1, 'turn_id': 't9b'}, {'aspect_policy': {'presets': ['Analytical']}, 'key': 'tk_an9b'}, ops={'model_pricing': {}, 'quota_query': lambda: None})
		m_str = TelemetryDigestWriter.record_delivered(root, {'conversation_id': cid, 'platform': 'antigravity', 'source_file': str(log_p)}, {'completion_step': 1, 'start_step': 1, 'turn_id': 't9c'}, {'aspect_policy': {'presets': 'not_analytical'}, 'key': 'tk_an9c'}, ops={'model_pricing': {}, 'quota_query': lambda: None})
		m_em = TelemetryDigestWriter.record_delivered(root, {'conversation_id': cid, 'platform': 'antigravity', 'source_file': str(log_p)}, {'completion_step': 1, 'start_step': 1, 'turn_id': 't9d'}, {'aspect_policy': {'presets': ['analytical']}, 'completion_provenance': 'emergency_mode', 'key': 'tk_an9d'}, ops={'model_pricing': {}, 'quota_query': lambda: None})
		self.assertEqual((True, False, False), (m_mix['freestyle'], m_str['freestyle'], m_em['freestyle']))
	# 2026-12-30
	# "Wire analytical_mode charter and journal provenance into turn lifecycle":
	# https://github.com/dmitry-ai/harness/issues/1342
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		from Df.Harness.Hook.FreestyleCapturer import FreestyleCapturer
		from Df.Harness.Hook.StopGate import StopGate
		root, tdir, cid = self._seed_proj('fp_strict', '77777777-7777-4777-8777-777777777777')
		be = root / 'ag_be'
		log_p = be / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
		log_p.parent.mkdir(parents=True, exist_ok=True)
		log_p.write_text('\n'.join((json.dumps(r) for r in ({'content': 'Investigate orders', 'step_index': 1, 'type': 'USER_INPUT'}, {'content': 'Diagnostic findings.', 'step_index': 2, 'type': 'PLANNER_RESPONSE'}))) + '\n', encoding='utf-8')
		(tdir / 'tk_an10.json').write_text(json.dumps({'aspect_policy': {'presets': ['analytical']}, 'conversation_id': cid, 'key': 'tk_an10', 'native_start_step': 1, 'status': 'open'}), encoding='utf-8')
		pay = {'conversationId': cid, 'cwd': str(root), 'fullyIdle': True, 'terminationReason': 'NO_TOOL_CALL', 'transcriptPath': str(log_p)}
		seen: list[str] = []
		with patch('Df.Harness.Hook.FreestyleCapturer.FreestyleCapturer', side_effect=lambda r, s, st, c: (seen.append(c.get('completion_provenance')) or type('_C', (), {'run': lambda _self: {'captured': True}})())):
			dec = StopGate(pay, backend_override=be, settings_fn=lambda: {'platforms': {}}).run()
		self.assertEqual(('allow', ['analytical_mode']), (dec['decision'], seen))
		cap = FreestyleCapturer(root, cid, 1, {'completion_provenance': 'analytical_mode', 'last_planner_text': 'Diagnostic findings.', 'platform': 'antigravity', 'root': root})
		self.assertEqual('analytical_mode', cap.provenance)
		self.assertEqual('freestyle_mode', FreestyleCapturer(root, cid, 1, {'last_planner_text': 'x', 'platform': 'antigravity', 'root': root}).provenance)
	# 2026-12-30
	# "Implement FreestyleCompletionFastPath and revoked-step immunity":
	# https://github.com/dmitry-ai/harness/issues/1309
	# @used-by :meth:`T156._make_preparer()`
	# @used-by :meth:`T156.t2()`
	# @used-by :meth:`T156.t3()`
	@staticmethod
	def _base_ops(root: Path, cid: str, cfg: dict) -> dict:
		tdir, resp_f = (root / 'ꘖ/data/turns', root / 'ꙮ/≺/1–20/1.md')
		reqs = [{'id': 'r1', 'text': 'go'}]
		drift_reqs = [{'id': 'r1', 'text': 'go'}, {'id': 'r2', 'text': 'new'}] if cfg.get('native_drift') else reqs
		# @used-by :meth:`T156._base_ops()`
		def _rec(*args, **_kw):
			raw = args[3].encode('utf-8')
			resp_f.write_bytes(raw)
			sha = completion_core.dfh_hash(raw)
			return ({'body_sha256': sha, 'group_file': str(root / 'ꘖ/data/answer-groups/g.json'), 'journal_steps': [1], 'response_file': str(resp_f), 'response_sha256': sha}, {'status': 'verified'})
		return {'folder': lambda _r: tdir, 'key': lambda _n, _t: 'tk156', 'native': lambda *_a, **_k: {'active_turn_id': 't1', 'conversation_id': cid, 'native_backend': 'custom', 'platform': 'custom', 'primary': True, 'turns': [{'aborted': False, 'completed': False, 'owned': True, 'requests': drift_reqs, 'start_step': cfg['start_step'], 'turn_id': 't1'}]}, 'now': lambda: '2026-12-30T04:50:00+00:00', 'record': _rec, 'state': lambda _r, _n, _t: (tdir / 'tk156.json', cfg['state'])}
	# 2026-12-30
	# "Implement FreestyleCompletionFastPath and revoked-step immunity":
	# https://github.com/dmitry-ai/harness/issues/1309
	# @used-by :meth:`T156.t1()`
	# @used-by :meth:`T156.t2()`
	# @used-by :meth:`T156.t3()`
	# @used-by :meth:`T156.t8()`
	# @used-by :meth:`T156.t9()`
	@classmethod
	def _make_preparer(cls, root: Path, cid: str, response: str, cfg: dict) -> tuple[AnswerPreparer, dict, list[dict], list]:
		saved, telem = ([], [])
		state = {'compaction_check': {'occurred': False, 'verified': True}, 'conversation_id': cid, 'delegation_check': {'verified': True}, 'exec5_check': {'verified': True, 'violations': []}, 'http_fetch_check': {'verified': True, 'violations': []}, 'journal': str(root / 'ꙮ'), 'key': 'tk156', 'native_start_step': cfg['start_step'], 'prepared': None, 'status': 'open', **(cfg.get('extra_state') or {})}
		ops = {**cls._base_ops(root, cid, {**cfg, 'state': state}), 'persist': lambda _p, v: saved.append(dict(v))}
		nat = {'conversation_id': cid, 'native_backend': 'custom', 'platform': 'custom'}
		trn = {'completed': False, 'requests': [{'id': 'r1', 'text': 'go'}], 'start_step': cfg['start_step'], 'turn_id': 't1'}
		runner = AnswerPreparer(root, response, {'turn_key': 'tk156'}, nat, trn, _ops=ops)
		return (runner, state, saved, telem)
	# 2026-12-30
	# "Implement FreestyleCompletionFastPath and revoked-step immunity":
	# https://github.com/dmitry-ai/harness/issues/1309
	# @used-by :meth:`T156.t1()`
	# @used-by :meth:`T156.t10()`
	# @used-by :meth:`T156.t2()`
	# @used-by :meth:`T156.t3()`
	# @used-by :meth:`T156.t6()`
	# @used-by :meth:`T156.t8()`
	# @used-by :meth:`T156.t9()`
	@staticmethod
	def _seed_proj(name: str, cid: str) -> tuple[Path, Path, str]:
		root = _TD_ROOT / name
		tdir = root / 'ꘖ/data/turns'
		for fp in tdir.glob('*'):
			if fp.is_file():
				fp.unlink()
		return (root, tdir, cid)
if '__main__' == __name__:
	unittest.main()
