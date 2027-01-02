# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Aspect.AnswerPrepareReceipt import AnswerPrepareReceipt
from Df.Harness.Completion.JournalReconciler import JournalReconciler
# 2027-01-02
# "Delete retired TurnSidecarCleaner module and warm-import references (Slice S5)":
# https://github.com/dmitry-ai/harness/issues/1685
from Df.Harness.Gc import RecyclableGcService as _warm_rgs
from Df.Harness.Journal.ConflictStepRestorer import ConflictStepRestorer
from Df.Harness.Journal.Publisher import Publisher
from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
from Df.Harness.lib.cli_registry_defs import dfh_add_registered_parsers
from Df.Harness.lib.cli_registry_handlers import dfh_exec_journal_restore_conflict
from Df.Harness.lib.completion_core import dfh_hash, dfh_turn_key
from Df.Harness.lib.journal_core import TURN_RESERVATIONS_FILE, dfh_journal_pair_dirs, dfh_state_dir, dfh_step_file
from Df.Harness.lib.journal_integrity_ops import SEQUENCE_RECOVERY_FILE, dfh_journal_validation_errors
from Df.Harness.lib.journal_reservations import RELEASED_CONFLICT_STATUS, dfh_iter_turn_reservations
import argparse
import atexit
import importlib
import json
import tempfile
import unittest
# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
# 2027-01-02
# "Delete journal_upgrade module, CLI subcommand, and legacy-v1-compatibility doc (Slice A3)":
# https://github.com/dmitry-ai/harness/issues/1705
_WARM = ('Df.Harness.Aspect.AnswerPrepareReceipt', 'Df.Harness.Aspect.AspectPolicyPresenter', 'Df.Harness.Completion.JournalReconciler', 'Df.Harness.Completion.NarrowReconciler', 'Df.Harness.Config.AtomicWriter', 'Df.Harness.Gate.ActiveTurnPointer', 'Df.Harness.Gate.LiteOverrideStore', 'Df.Harness.Issue.CompetingTurnChecker', 'Df.Harness.Issue.TurnAuditor', 'Df.Harness.Journal.ConflictReconcileCompatibility', 'Df.Harness.Journal.ConflictStepRestorer', 'Df.Harness.Journal.IntegrityAuditor', 'Df.Harness.Meta.Blocks', 'Df.Harness.Meta.Builders', 'Df.Harness.Meta.HeaderRenderer', 'Df.Harness.Meta.ProjectIdentity', 'Df.Harness.Meta.TimestampFormatter', 'Df.Harness.Meta.TranscriptReader', 'Df.Harness.Perf.AntigravitySqliteTimelineAdapter', 'Df.Harness.Perf.TelemetryDigestWriter', 'Df.Harness.Runtime.SettingsLoader', 'Df.Harness.Text.IntegrityVerifier', 'Df.Harness.Text.Workspace', 'Df.Harness.lib.admission_ops', 'Df.Harness.lib.artifact_envelope_ops', 'Df.Harness.lib.cli_input', 'Df.Harness.lib.completion_checks', 'Df.Harness.lib.completion_compaction', 'Df.Harness.lib.completion_core', 'Df.Harness.lib.completion_record', 'Df.Harness.lib.completion_state', 'Df.Harness.lib.journal_core', 'Df.Harness.lib.journal_sync_ops', 'Df.Harness.lib.path_resolve', 'Df.Harness.lib.request_binding', 'Df.Harness.lib.runtime_instances', 'Df.Harness.lib.text_workflow', 'agent_tools.completion', 'agent_tools.issue_lifecycle', 'agent_tools.journal', 'agent_tools.meta.blocks', 'agent_tools.meta.builders', 'agent_tools.meta.headers', 'agent_tools.meta.identity', 'agent_tools.meta.transcripts', 'agent_tools.metadata', 'agent_tools.path_registry', 'agent_tools.platforms.antigravity', 'agent_tools.source_grounding', 'agent_tools.text_workflow')
_M = {m: importlib.import_module(m) for m in _WARM}
_REST_MOD = _M['Df.Harness.Journal.ConflictStepRestorer']
_ORIG_PP, _ORIG_RJDD, _ORIG_CJDI, _ORIG_RES = (_M['Df.Harness.lib.path_resolve'].dfh_project_paths, _M['Df.Harness.lib.path_resolve'].dfh_resolve_journal_data_dir, _M['Df.Harness.lib.journal_core'].dfh_canonicalize_journal_dir_identity, Path.resolve)
_REG, _SETTINGS = (_M['Df.Harness.lib.path_resolve'].dfh_load_registry(), _M['Df.Harness.Runtime.SettingsLoader'].SettingsLoader().run())
importlib.import_module('Df.Harness.lib.cli_registry_defs').dfh_ensure_builtin_plugins(target_cmd='journal-restore-conflict')
# 2026-12-29
# "Pre-warm T124 SQLite fixture creation to eliminate duration jitter":
# https://github.com/dmitry-ai/harness/issues/1293
dfh_add_registered_parsers(argparse.ArgumentParser().add_subparsers(dest='command'), target_cmd='journal-restore-conflict')
_M['Df.Harness.lib.completion_checks'].dfh_intermediate_or_language_issues([{'text': 'Привет'}], 'Привет мир это короткий прогрев локали.')
_TD = tempfile.TemporaryDirectory()
atexit.register(_TD.cleanup)
_TD_ROOT = Path(_TD.name).resolve()
_TD_PREFIX = str(_TD_ROOT)
_PP_CACHE: dict[Path, object] = {}
for _name in ('t1', 't2', 't3', 't4', 't4_active', 't5', 't6', 't7', 't8', 't9', 't10', 't11', 't12'):
	_r = _TD_ROOT / _name
	for _d in (_r / 'ꘖ/data/turns', _r / 'ꘖ/data/scratch', _r / 'ꙮ/≻/1–20', _r / 'ꙮ/≺/1–20'):
		_d.mkdir(parents=True, exist_ok=True)
	_pp = _ORIG_PP(_r, registry=_REG, exact_root=True)
	_PP_CACHE[_r] = _PP_CACHE[_r / 'ꙮ'] = _pp
	(dfh_state_dir(_r / 'ꙮ') / 'answer-groups').mkdir(parents=True, exist_ok=True)
# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
class T64(unittest.TestCase):
	_CID = '22222222-2222-2222-2222-222222222222'
	_OTHER = '11111111-1111-1111-1111-111111111111'
	_RESP_RU = '# 1. Восстановленный отчёт\n\nРаботы по задаче выполнены и проверены полностью.  \n'
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`T64.t1()`
	# @used-by :meth:`T64.t10()`
	# @used-by :meth:`T64.t11()`
	# @used-by :meth:`T64.t12()`
	# @used-by :meth:`T64.t2()`
	# @used-by :meth:`T64.t3()`
	# @used-by :meth:`T64.t4()`
	# @used-by :meth:`T64.t5()`
	# @used-by :meth:`T64.t6()`
	# @used-by :meth:`T64.t7()`
	# @used-by :meth:`T64.t8()`
	# @used-by :meth:`T64.t9()`
	def _mk_root(self, name: str) -> Path:
		pm, jm, pid, jr_m = (_M['Df.Harness.lib.path_resolve'], _M['Df.Harness.lib.journal_core'], _M['Df.Harness.Meta.ProjectIdentity'].ProjectIdentity, _M['Df.Harness.Completion.JournalReconciler'])
		no_op, empty_l, get_reg, get_set = (lambda *_a, **_kw: None, lambda *_a, **_kw: [], lambda *_a, **_kw: _REG, lambda *_a, **_kw: _SETTINGS)
		# 2027-01-02
		# "Remove dfh_ensure_project_journal_upgraded call sites across completion and workflow modules (Slice A2)":
		# https://github.com/dmitry-ai/harness/issues/1704
		for obj, attr, fn in ((_M['agent_tools.metadata'], '_resolve_ag_paths_safe', no_op), (_M['agent_tools.meta.identity'], '_resolve_ag_paths_safe', no_op), (pid, 'resolve_ag_paths_safe', no_op), (pid, 'antigravity_project_dirs', empty_l), (_M['Df.Harness.lib.text_workflow'], 'dfh_text_roots', empty_l), (pm, 'dfh_load_registry', get_reg), (jm, 'dfh_load_registry', get_reg), (_M['Df.Harness.lib.admission_ops'], 'dfh_load_registry', get_reg), (_REST_MOD, 'dfh_load_registry', get_reg), (_M['Df.Harness.lib.completion_state'], 'dfh_load_registry', get_reg), (jr_m, 'dfh_load_registry', get_reg), (_M['Df.Harness.Perf.TelemetryDigestWriter'].TelemetryDigestWriter, 'record_delivered', no_op), (_M['Df.Harness.Runtime.SettingsLoader'].SettingsLoader, 'run', get_set), (pm, 'dfh_project_paths', T64._fast_pp), (_M['Df.Harness.lib.completion_core'], 'dfh_project_paths', T64._fast_pp), (jm, 'dfh_project_paths', T64._fast_pp), (_M['Df.Harness.lib.cli_input'], 'dfh_project_paths', T64._fast_pp), (_M['agent_tools.path_registry'], 'project_paths', T64._fast_pp), (pm, 'dfh_resolve_journal_data_dir', T64._fast_rjdd), (jm, 'dfh_canonicalize_journal_dir_identity', T64._fast_cjdi), (_M['Df.Harness.Config.AtomicWriter'].AtomicWriter, 'run', T64._fast_aw), (Path, 'resolve', T64._fast_resolve)):
			p = patch.object(obj, attr, new=fn)
			p.start()
			self.addCleanup(p.stop)
		return _TD_ROOT / name
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		root = self._mk_root('t1')
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		sc = self._SC['t1']
		_, res_dir = dfh_journal_pair_dirs(sc['jdir'])
		sib3 = dfh_step_file(res_dir, 3, directory=sc['jdir'])
		pre_sib3, pre_sf = (sib3.read_bytes(), sc['sf'].read_bytes())
		out = ConflictStepRestorer(root, sc['tk'], self._RESP_RU, {'dry_run': True, 'journal_directory': sc['jdir']}).run()
		self.assertTrue(out['valid'] and out['dry_run'])
		self.assertEqual((out['steps'], out['conversation'], out['sibling_steps']), ([2], '2, 3, 4', [3, 4]))
		self.assertFalse(dfh_step_file(res_dir, 2, directory=sc['jdir']).exists())
		self.assertEqual((sib3.read_bytes(), sc['sf'].read_bytes()), (pre_sib3, pre_sf))
		self.assertIn(sc['tk'], dfh_iter_turn_reservations(sc['jdir'], include_released=True))
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		root = self._mk_root('t2')
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		sc = self._SC['t2']
		u_c, u_x = ('https://github.com/dmitry-ai/harness/issues/971', 'https://github.com/dmitry-ai/harness/issues/972')
		out = ConflictStepRestorer(root, sc['tk'], self._RESP_RU, {'issues_closed': [u_x], 'issues_created': [u_c, u_x], 'journal_directory': sc['jdir']}).run()
		self.assertTrue(out['valid'] and (not out['dry_run']))
		self.assertEqual(dfh_journal_validation_errors(sc['jdir'], project_root=root, strict_sequence=True), [])
		self.assertNotIn(sc['tk'], dfh_iter_turn_reservations(sc['jdir'], include_released=True))
		_, res_dir = dfh_journal_pair_dirs(sc['jdir'])
		hdr2, body2 = HeaderRenderer.extract_leading(dfh_step_file(res_dir, 2, directory=sc['jdir']).read_text(encoding='utf-8'))
		self.assertEqual((hdr2['Journal'], hdr2['Issues'], body2), ({'Conversation': '2, 3, 4', 'Step': 2}, {'Closed': [u_x], 'Created': [u_c, u_x]}, self._RESP_RU))
		st2, sib_st = (json.loads(sc['sf'].read_text(encoding='utf-8')), json.loads(sc['sib_sf'].read_text(encoding='utf-8')))
		self.assertEqual((st2['status'], st2['prior_conflict_delivery']['final_step'], sib_st['journal_record']['body_sha256']), ('delivered', 520, sc['sib_bsha']))
		for st_num in (3, 4):
			hdr_s, _ = HeaderRenderer.extract_leading(dfh_step_file(res_dir, st_num, directory=sc['jdir']).read_text(encoding='utf-8'))
			self.assertEqual(hdr_s['Journal']['Conversation'], '2, 3, 4')
		self.assertEqual(sib_st['journal_record']['response_sha256'], dfh_hash(dfh_step_file(res_dir, 3, directory=sc['jdir']).read_bytes()))
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		root = self._mk_root('t3')
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		sc = self._SC['t3']
		req_dir, res_dir = dfh_journal_pair_dirs(sc['jdir'])
		res_f, sib3 = (dfh_state_dir(sc['jdir']) / TURN_RESERVATIONS_FILE, dfh_step_file(res_dir, 3, directory=sc['jdir']))
		pre = {p: p.read_bytes() for p in (sc['sf'], sc['sib_sf'], sc['sib_gf'], res_f, sib3)}
		adm_dir = root / 'ꘖ/data/publication-admissions'
		pre_adms = set(adm_dir.glob('*.json')) if adm_dir.is_dir() else set()
		orig_run, calls = (Publisher.run, [0])
		# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
		# @used-by :meth:`T64.t3()`
		def _boom(pub_self):
			calls[0] += 1
			if 2 == calls[0]:
				raise RuntimeError('simulated sibling publish failure')
			return orig_run(pub_self)
		with patch.object(Publisher, 'run', _boom), self.assertRaisesRegex(RuntimeError, 'simulated sibling publish failure'):
			ConflictStepRestorer(root, sc['tk'], self._RESP_RU, {'journal_directory': sc['jdir']}).run()
		self.assertFalse(dfh_step_file(req_dir, 2, directory=sc['jdir']).exists() or dfh_step_file(res_dir, 2, directory=sc['jdir']).exists() or (dfh_state_dir(sc['jdir']) / 'answer-groups' / f"native-{sc['tk']}.json").exists())
		self.assertEqual(({p: p.read_bytes() for p in pre}, set(adm_dir.glob('*.json')) if adm_dir.is_dir() else set()), (pre, pre_adms))
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		root = self._mk_root('t4')
		sc = self._seed_scenario(root)
		for bad_key in ('../escape', 'not-a-hex-key'):
			with self.assertRaisesRegex(ValueError, '40-hex'):
				ConflictStepRestorer(root, bad_key, self._RESP_RU, {'journal_directory': sc['jdir']}).run()
		with patch.object(Path, 'is_symlink', return_value=True), self.assertRaisesRegex(ValueError, 'symlink'):
			ConflictStepRestorer(root, sc['tk'], self._RESP_RU, {'journal_directory': sc['jdir']}).run()
		with self.assertRaisesRegex(ValueError, 'conflict'):
			ConflictStepRestorer(root, sc['sib_tk'], self._RESP_RU, {'journal_directory': sc['jdir']}).run()
		root_act = self._mk_root('t4_active')
		sc_act = self._seed_scenario(root_act, res_status='')
		with self.assertRaisesRegex(ValueError, 'released_conflict'):
			ConflictStepRestorer(root_act, sc_act['tk'], self._RESP_RU, {'journal_directory': sc_act['jdir']}).run()
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		root = self._mk_root('t5')
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		sc = self._SC['t5']
		with self.assertRaisesRegex(ValueError, 'empty'):
			ConflictStepRestorer(root, sc['tk'], '   \n', {'journal_directory': sc['jdir']}).run()
		with self.assertRaisesRegex(ValueError, 'TEXT-1|CYRILLIC|script'):
			ConflictStepRestorer(root, sc['tk'], 'This is purely English text with enough letters to fail locale check.', {'journal_directory': sc['jdir']}).run()
		with self.assertRaisesRegex(ValueError, 'issue URL'):
			ConflictStepRestorer(root, sc['tk'], self._RESP_RU, {'issues_created': ['not-a-url'], 'journal_directory': sc['jdir']}).run()
		(dfh_state_dir(sc['jdir']) / SEQUENCE_RECOVERY_FILE).write_text(json.dumps({'acknowledged_gaps': [2], 'reason': 'gap'}), encoding='utf-8')
		with self.assertRaisesRegex(ValueError, 'occupied|gap'):
			ConflictStepRestorer(root, sc['tk'], self._RESP_RU, {'journal_directory': sc['jdir']}).run()
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		root = self._mk_root('t6')
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		sc, scratch_f = (self._SC['t6'], root / 'ꘖ/data/scratch/restore-2.md')
		p = argparse.ArgumentParser()
		self.assertTrue(dfh_add_registered_parsers(p.add_subparsers(dest='command'), target_cmd='journal-restore-conflict'))
		ns_dry = p.parse_args(['journal-restore-conflict', str(root), '--turn-key', sc['tk'], '--response-file', str(scratch_f), '--journal', str(sc['jdir']), '--dry-run', '--consume-input'])
		res_dry = dfh_exec_journal_restore_conflict(ns_dry)
		self.assertTrue(res_dry['valid'] and res_dry['dry_run'] and scratch_f.exists())
		ns_live = p.parse_args(['journal-restore-conflict', str(root), '--turn-key', sc['tk'], '--response-file', str(scratch_f), '--journal', str(sc['jdir']), '--consume-input'])
		res_live = dfh_exec_journal_restore_conflict(ns_live)
		self.assertTrue(res_live['valid'] and (not scratch_f.exists()))
		self.assertEqual(Path(res_live['consumed_input']).resolve(), scratch_f.resolve())
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		root = self._mk_root('t7')
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		sc = self._SC['t7']
		seen: list[tuple[str, str]] = []
		# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
		# @used-by :meth:`T64.t7()`
		def _fake_sync(_root, native, _jdir=None, **_kw):
			seen.append((native['conversation_id'], str(native.get('native_backend') or '')))
			return {'changed': True, 'conversation_id': native['conversation_id'], 'steps': [2, 3, 4], 'synced': True, 'title': '2, 3, 4'}
		with patch('Df.Harness.Journal.ConflictStepRestorer.dfh_sync_antigravity_conversation_title', side_effect=_fake_sync):
			out_dry = ConflictStepRestorer(root, sc['tk'], self._RESP_RU, {'dry_run': True, 'journal_directory': sc['jdir'], 'sync_title': True}).run()
			self.assertEqual((seen, out_dry['title_sync']), ([], None))
			out_live = ConflictStepRestorer(root, sc['tk'], self._RESP_RU, {'journal_directory': sc['jdir'], 'sync_title': True}).run()
		self.assertEqual((seen, out_live['title_sync']['title']), ([(self._CID, 'C:/be-a6')], '2, 3, 4'))
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		root = self._mk_root('t8')
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		sc = self._SC['t8']
		raw_st = json.loads(sc['sf'].read_text(encoding='utf-8'))
		raw_st.update({'admission_failure': {'detail': 'old'}, 'readiness_check': {'verified': False}})
		sc['sf'].write_text(json.dumps(raw_st, ensure_ascii=False, indent=2), encoding='utf-8')
		ConflictStepRestorer(root, sc['tk'], self._RESP_RU, {'journal_directory': sc['jdir']}).run()
		st2 = json.loads(sc['sf'].read_text(encoding='utf-8'))
		self.assertTrue('admission_failure' not in st2 and 'completion_provenance' not in st2 and st2['readiness_check']['verified'] and 'conflict_step_restoration' == st2['delivery']['completion_provenance'])
		t0 = {'aborted': False, 'completed': True, 'completion_step': 520, 'final_step': 520, 'owned': True, 'requests': raw_st['requests'], 'response': 'Let me inspect the repo first.', 'start_step': 0, 'turn_id': f'ag-{self._CID}-0'}
		for adopt in (False, True):
			jr = self._run_jr(root, sc['jdir'], [t0], adopt_conflict=adopt)
			self.assertEqual((jr['valid'], jr['turns'][0]['status'], jr['turns'][0]['completion_provenance']), (True, 'delivered', 'conflict_step_restoration'))
		res2 = dfh_step_file(dfh_journal_pair_dirs(sc['jdir'])[1], 2, directory=sc['jdir'])
		res2.write_bytes(res2.read_bytes() + b'tampered')
		jr_bad = self._run_jr(root, sc['jdir'], [t0])
		self.assertEqual((jr_bad['valid'], jr_bad['turns'][0]['status']), (False, 'conflict'))
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		root, locks, other_tk = (self._mk_root('t9'), [], '3' * 40)
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		sc, orig_lk, orig_run, calls = (self._SC['t9'], _REST_MOD.dfh_locked, Publisher.run, [0])
		# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
		# @used-by :meth:`T64.t9()`
		def _rec_lk(p):
			locks.append(Path(p).name)
			return orig_lk(p)
		# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
		# @used-by :meth:`T64.t9()`
		def _race_rb(pub_self):
			calls[0] += 1
			if 2 == calls[0]:
				self._inject_res(sc['jdir'], other_tk, 'o-9', [5])
				raise RuntimeError('mid-commit failure')
			return orig_run(pub_self)
		with patch.object(_REST_MOD, 'dfh_locked', _rec_lk), patch.object(Publisher, 'run', _race_rb), self.assertRaisesRegex(RuntimeError, 'mid-commit failure'):
			ConflictStepRestorer(root, sc['tk'], self._RESP_RU, {'journal_directory': sc['jdir']}).run()
		self.assertEqual(locks[:3], ['journal.lock', f"turn-{min(sc['tk'], sc['sib_tk'])}.lock", f"turn-{max(sc['tk'], sc['sib_tk'])}.lock"])
		live_res = dfh_iter_turn_reservations(sc['jdir'], include_released=True)
		self.assertTrue(sc['tk'] in live_res and other_tk in live_res and [5] == live_res[other_tk]['steps'])
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		root, crlf_body = (self._mk_root('t10'), '# 1. Итог\r\n\r\nЗавершено полностью.  \r\n')
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		sc = self._SC['t10']
		_, res_dir = dfh_journal_pair_dirs(sc['jdir'])
		sib_full = self._hdr_text(root, [3, 4], '3, 4', crlf_body)
		for st_n in (3, 4):
			dfh_step_file(res_dir, st_n, directory=sc['jdir']).write_bytes(sib_full.encode('utf-8'))
		g_doc = {**json.loads(sc['sib_gf'].read_text(encoding='utf-8')), 'response_sha256': dfh_hash(sib_full.encode('utf-8'))}
		sc['sib_gf'].write_bytes(json.dumps(g_doc, ensure_ascii=False, indent=2).encode('utf-8'))
		sib_st = json.loads(sc['sib_sf'].read_text(encoding='utf-8'))
		upd = {'body_sha256': dfh_hash(crlf_body.encode('utf-8')), 'group_file': str(sc['j_state'] / 'answer-groups' / 'legacy-alias.json'), 'group_sha256': dfh_hash(sc['sib_gf'].read_bytes()), 'response_sha256': g_doc['response_sha256']}
		for slot in ('prepared', 'delivery', 'journal_record'):
			sib_st[slot].update(upd)
		AnswerPrepareReceipt.stamp_prepared(sib_st)
		sc['sib_sf'].write_bytes(json.dumps(sib_st, ensure_ascii=False, indent=2).encode('utf-8'))
		ConflictStepRestorer(root, sc['tk'], self._RESP_RU, {'journal_directory': sc['jdir']}).run()
		disk_s3, upd_sib = (dfh_step_file(res_dir, 3, directory=sc['jdir']).read_bytes().decode('utf-8'), json.loads(sc['sib_sf'].read_text(encoding='utf-8')))
		self.assertEqual((HeaderRenderer.extract_leading(disk_s3)[1], 'answer_prepare_receipt' in upd_sib['prepared'], AnswerPrepareReceipt.verify(upd_sib)['reason'], upd_sib['journal_record']['group_file']), (crlf_body, False, None, str(sc['sib_gf'])))
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		root, other_tk, orig_run = (self._mk_root('t11'), '3' * 40, Publisher.run)
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		sc = self._SC['t11']
		# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
		# @used-by :meth:`T64.t11()`
		def _steal(pub_self):
			self._inject_res(sc['jdir'], other_tk, 'o-2', [2])
			return orig_run(pub_self)
		with patch.object(Publisher, 'run', _steal), self.assertRaises(ValueError):
			ConflictStepRestorer(root, sc['tk'], self._RESP_RU, {'journal_directory': sc['jdir']}).run()
		self.assertTrue(other_tk in dfh_iter_turn_reservations(sc['jdir']) and (not dfh_step_file(dfh_journal_pair_dirs(sc['jdir'])[1], 2, directory=sc['jdir']).exists()))
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		root, other_tk, orig_run = (self._mk_root('t12'), '4' * 40, Publisher.run)
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		sc = self._SC['t12']
		req_d, res_d = dfh_journal_pair_dirs(sc['jdir'])
		req2, res2, other_gf = (dfh_step_file(req_d, 2, directory=sc['jdir']), dfh_step_file(res_d, 2, directory=sc['jdir']), sc['j_state'] / 'answer-groups' / f'native-{other_tk}.json')
		# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
		# @used-by :meth:`T64.t12()`
		def _commit_other(pub_self):
			for p, b in ((req2, b'other-req'), (res2, b'other-res'), (other_gf, json.dumps({'journal': str(sc['jdir']), 'request_ids': ['o-2'], 'requests': ['other-req'], 'response_sha256': dfh_hash(b'other-res'), 'status': 'complete', 'steps': [2], 'tokens': ['tok-o'], 'turn': f'native-{other_tk}', 'version': 1}).encode('utf-8'))):
				p.write_bytes(b)
			(sc['j_state'] / TURN_RESERVATIONS_FILE).unlink(missing_ok=True)
			return orig_run(pub_self)
		with patch.object(Publisher, 'run', _commit_other), self.assertRaises(ValueError):
			ConflictStepRestorer(root, sc['tk'], self._RESP_RU, {'journal_directory': sc['jdir']}).run()
		self.assertEqual((req2.read_bytes(), res2.read_bytes(), other_gf.is_file(), sc['tk'] in dfh_iter_turn_reservations(sc['jdir'], include_released=True)), (b'other-req', b'other-res', True, False))
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`T64._mk_root()`
	@staticmethod
	def _fast_aw(aw) -> None:
		p, data, mode = (aw._AtomicWriter__path, aw._AtomicWriter__data, aw._AtomicWriter__mode)
		p.parent.mkdir(parents=True, exist_ok=True)
		if 'create' == mode:
			with p.open('xb') as fh:
				fh.write(data)
		elif (not p.is_file()) or p.read_bytes() != data:
			p.write_bytes(data)
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`T64._mk_root()`
	@staticmethod
	def _fast_cjdi(d) -> Path:
		p = d if isinstance(d, Path) else Path(str(d))
		return p if p in _PP_CACHE else _ORIG_CJDI(d)
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`T64._mk_root()`
	@staticmethod
	def _fast_pp(p, *a, **kw):
		hit = _PP_CACHE.get(p if isinstance(p, Path) else Path(str(p)))
		return hit if None is not hit else _ORIG_PP(p, *a, **kw)
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`T64._mk_root()`
	@staticmethod
	def _fast_resolve(p: Path, strict: bool=False) -> Path:
		s = str(p)
		return p if (not strict) and s.startswith(_TD_PREFIX) and '..' not in p.parts else _ORIG_RES(p, strict=strict)
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`T64._mk_root()`
	@staticmethod
	def _fast_rjdd(eff: Path) -> Path:
		hit = _PP_CACHE.get(eff)
		return hit.data_dir if None is not hit else _ORIG_RJDD(eff)
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`T64._seed_delivered_group()`
	# @used-by :meth:`T64.t10()`
	@staticmethod
	def _hdr_text(root: Path, steps: list[int], conv: str, body: str) -> str:
		hdr = {'Journal': {'Conversation': conv, 'Step': steps[0] if 1 == len(steps) else steps}, 'Project': {'Name': 'Demo', 'Path': root.as_posix()}, 'Time': {'Response': '2026-12-26 12:00:00 UTC+3'}}
		return HeaderRenderer(hdr).render() + body
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`T64.t11()`
	# @used-by :meth:`T64.t9()`
	@classmethod
	def _inject_res(cls, jdir: Path, tk: str, rid: str, steps: list[int]) -> None:
		rf = dfh_state_dir(jdir) / TURN_RESERVATIONS_FILE
		doc = json.loads(rf.read_text(encoding='utf-8')) if rf.is_file() else {'journal': str(jdir), 'reservations': {}, 'version': 1}
		doc['reservations'][tk] = {'conversation_id': cls._OTHER, 'request_ids': [rid], 'steps': steps}
		rf.write_bytes((json.dumps(doc, indent=2) + '\n').encode('utf-8'))
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`T64.t8()`
	@classmethod
	def _run_jr(cls, root: Path, jdir: Path, turns: list[dict], *, adopt_conflict: bool=False) -> dict:
		native = {'active_turn_id': None, 'conversation_id': cls._CID, 'native_backend': 'C:/be-a6', 'platform': 'antigravity', 'primary': True, 'source_file': 'C:/be-a6/t.jsonl', 'turns': turns}
		ops = {'directory': lambda _r, _d=None: jdir, 'folder': lambda _r: root / 'ꘖ/data/turns', 'locked': lambda _p: nullcontext(), 'title_sync_fn': lambda cid, title, backend=None: {'changed': False, 'conversation_id': cid, 'synced': True, 'title': title}}
		return JournalReconciler(root, cls._CID, journal_directory=jdir, adopt_conflict=adopt_conflict, preloaded_native=native, _ops=ops).run()
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`T64._seed_scenario()`
	@classmethod
	def _seed_conflict_turn(cls, root: Path, jdir: Path, tk: str, res_status: str=RELEASED_CONFLICT_STATUS) -> Path:
		state_f = root / 'ꘖ/data/turns' / f'{tk}.json'
		req = {'id': f'{cls._CID}-0', 'native_step': 0, 'text': 'Реализуй ꙮ.555'}
		state = {'applicable_rules': {}, 'budget_check': {'verified': True}, 'compaction_check': {'occurred': False, 'verified': True}, 'conversation_id': cls._CID, 'created_at': '2026-12-26T08:07:18+00:00', 'delegation_check': {'verified': True}, 'delivery': {'conflict_evidence': 'c.txt', 'detail': 'TEXT-1 mismatch', 'final_step': 520, 'retryable': False, 'source_file': '', 'verified': False}, 'exec5_check': {'verified': True, 'violations': []}, 'http_fetch_check': {'verified': True, 'violations': []}, 'journal': str(jdir), 'key': tk, 'native_backend': 'C:/be-a6', 'native_start_step': 0, 'native_turn_id': f'ag-{cls._CID}-0', 'platform': 'antigravity', 'prepared': None, 'project_root': str(root), 'recovered_after_delivery': False, 'requests': [req], 'role': 'primary', 'status': 'conflict'}
		state_f.write_bytes(json.dumps(state, ensure_ascii=False, indent=2).encode('utf-8'))
		entry = {'conversation_id': cls._CID, 'request_ids': [req['id']], 'steps': [2], **({'status': res_status} if res_status else {})}
		res_p = dfh_state_dir(jdir) / TURN_RESERVATIONS_FILE
		res_p.write_bytes((json.dumps({'journal': str(jdir), 'reservations': {tk: entry}, 'version': 1}, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
		return state_f
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`T64._seed_scenario()`
	@classmethod
	def _seed_delivered_group(cls, root: Path, jdir: Path, cid: str, cfg: dict) -> tuple[str, Path, Path, str]:
		reqs, steps, start, j_state = (cfg['reqs'], cfg['steps'], cfg['start'], cfg['j_state'])
		tk = dfh_turn_key({'conversation_id': cid, 'native_backend': 'C:/be-a6', 'platform': 'antigravity'}, {'turn_id': f'ag-{cid}-{start}'})
		r_texts, r_ids, full = ([r['text'] for r in reqs], [r['id'] for r in reqs], cls._hdr_text(root, steps, cfg['conv'], cfg['body']))
		req_b, res_b = (jdir / '≻/1–20', jdir / '≺/1–20')
		for st, txt in zip(steps, r_texts):
			(req_b / f'{st}.md').write_bytes(txt.encode('utf-8'))
			(res_b / f'{st}.md').write_bytes(full.encode('utf-8'))
		g_file = j_state / 'answer-groups' / f'native-{tk}.json'
		g_file.write_bytes(json.dumps({'journal': str(jdir), 'request_ids': r_ids, 'requests': r_texts, 'response_sha256': dfh_hash(full.encode('utf-8')), 'status': 'complete', 'steps': list(steps), 'tokens': [f'tok-{st}' for st in steps], 'turn': f'native-{tk}', 'version': 1}, ensure_ascii=False, indent=2).encode('utf-8'))
		rec = {'body_sha256': dfh_hash(cfg['body'].encode('utf-8')), 'group_file': str(g_file), 'group_sha256': dfh_hash(g_file.read_bytes()), 'journal_steps': list(steps), 'response_file': str(res_b / f'{steps[0]}.md'), 'response_sha256': dfh_hash(full.encode('utf-8'))}
		st_f = root / 'ꘖ/data/turns' / f'{tk}.json'
		st_f.write_bytes(json.dumps({'conversation_id': cid, 'delivery': dict(rec), 'journal': str(jdir), 'journal_record': dict(rec), 'key': tk, 'native_backend': 'C:/be-a6', 'native_start_step': start, 'native_turn_id': f'ag-{cid}-{start}', 'platform': 'antigravity', 'prepared': dict(rec), 'project_root': str(root), 'requests': reqs, 'status': 'delivered'}, ensure_ascii=False, indent=2).encode('utf-8'))
		return (tk, st_f, g_file, rec['body_sha256'])
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`T64.t4()`
	# @used-by tests/61–80/64.py
	@classmethod
	def _seed_scenario(cls, root: Path, res_status: str=RELEASED_CONFLICT_STATUS) -> dict:
		jdir, j_state = (root / 'ꙮ', dfh_state_dir(root / 'ꙮ'))
		cls._seed_delivered_group(root, jdir, cls._OTHER, {'body': '# 1. Другой диалог\n\nГотово.  \n', 'conv': '1', 'j_state': j_state, 'reqs': [{'id': f'{cls._OTHER}-0', 'native_step': 0, 'text': 'Привет'}], 'start': 0, 'steps': [1]})
		sib_tk, sib_sf, sib_gf, sib_bsha = cls._seed_delivered_group(root, jdir, cls._CID, {'body': '# 1. Итог\n\nЗавершено полностью.  \n', 'conv': '3, 4', 'j_state': j_state, 'reqs': [{'id': f'{cls._CID}-521', 'native_step': 521, 'text': 'Пункт 1'}, {'id': f'{cls._CID}-588', 'native_step': 588, 'text': 'Пункт 2'}], 'start': 521, 'steps': [3, 4]})
		tk = dfh_turn_key({'conversation_id': cls._CID, 'native_backend': 'C:/be-a6', 'platform': 'antigravity'}, {'turn_id': f'ag-{cls._CID}-0'})
		return {'j_state': j_state, 'jdir': jdir, 'sib_bsha': sib_bsha, 'sib_gf': sib_gf, 'sib_sf': sib_sf, 'sib_tk': sib_tk, 'sf': cls._seed_conflict_turn(root, jdir, tk, res_status=res_status), 'tk': tk}
# 2026-12-27
# "Pre-seed module fixtures for slow unit test cases":
# https://github.com/dmitry-ai/harness/issues/1128
T64._SC = {n: T64._seed_scenario(_TD_ROOT / n) for n in ('t1', 't2', 't3', 't5', 't6', 't7', 't8', 't9', 't10', 't11', 't12')}
(_TD_ROOT / 't6/ꘖ/data/scratch/restore-2.md').write_text(T64._RESP_RU, encoding='utf-8')