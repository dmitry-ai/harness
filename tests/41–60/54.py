# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Completion.JournalReconciler import JournalReconciler
# 2027-01-02
# "Delete retired TurnSidecarCleaner module and warm-import references (Slice S5)":
# https://github.com/dmitry-ai/harness/issues/1685
from Df.Harness.Gc import RecyclableGcService as _warm_rgs
from Df.Harness.lib.completion_core import dfh_hash, dfh_turn_key
from Df.Harness.lib.journal_core import TURN_RESERVATIONS_FILE, dfh_journal_pair_dirs, dfh_same_journal_identity, dfh_state_dir, dfh_step_file
from Df.Harness.lib.journal_integrity_ops import SEQUENCE_RECOVERY_FILE, dfh_check_project_journal_problems, dfh_collect_conversation_journal_steps
from Df.Harness.lib.journal_records import dfh_iter_answer_group_records
from Df.Harness.lib.journal_reservations import dfh_iter_turn_reservations
from Df.Harness.lib.path_resolve import dfh_load_registry
import atexit
import importlib
import json
import tempfile
import unittest
# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
# 2027-01-02
# "Delete journal_upgrade module, CLI subcommand, and legacy-v1-compatibility doc (Slice A3)":
# https://github.com/dmitry-ai/harness/issues/1705
for _mod in ('Df.Harness.Completion.NarrowReconciler', 'Df.Harness.Gate.ActiveTurnPointer', 'Df.Harness.Gate.LiteOverrideStore', 'Df.Harness.Journal.ConflictReconcileCompatibility', 'Df.Harness.Journal.IntegrityAuditor', 'Df.Harness.Journal.Publisher', 'Df.Harness.Meta.HeaderRenderer', 'Df.Harness.Perf.AntigravitySqliteTimelineAdapter', 'Df.Harness.Perf.TelemetryDigestWriter', 'Df.Harness.Perf.TimesheetCommon', 'Df.Harness.Runtime.SettingsLoader', 'Df.Harness.lib.admission_ops', 'Df.Harness.lib.artifact_envelope_ops', 'Df.Harness.lib.completion_checks', 'Df.Harness.lib.completion_compaction', 'Df.Harness.lib.completion_record', 'Df.Harness.lib.completion_state', 'Df.Harness.lib.journal_sync_ops', 'Df.Harness.lib.request_binding', 'Df.Harness.lib.runtime_instances', 'agent_tools.diagnostics', 'agent_tools.issue_lifecycle', 'agent_tools.metadata', 'agent_tools.text_workflow'):
	importlib.import_module(_mod)
importlib.import_module('Df.Harness.lib.path_resolve').dfh_project_paths(Path(__file__).resolve().parents[2])
importlib.import_module('Df.Harness.Runtime.SettingsLoader').SettingsLoader().run()
_REG = dfh_load_registry()
# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
class T54(unittest.TestCase):
	_CID = 'dc74ef1d-283f-42ae-9d9c-164bf87948ed'
	_OTHER = 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'
	# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in duration-gate tests": https://github.com/dmitry-ai/harness/issues/1021
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in duration-gate tests": https://github.com/dmitry-ai/harness/issues/1021
		root = self._tmp_root('t1')
		tdir, jdir = self._seed_dirs(root)
		self._write_group(jdir, 'native-k2', [(560, f'{self._CID}-521', 'Запрос 560'), (561, f'{self._CID}-588', 'Запрос 561')])
		(tdir / 'k1.json').write_text(json.dumps({'conversation_id': self._CID, 'journal': str(jdir), 'key': 'k1', 'native_start_step': 0, 'prepared': None, 'status': 'conflict'}), encoding='utf-8')
		(tdir / 'k2.json').write_text(json.dumps({'conversation_id': self._CID, 'journal': str(jdir), 'key': 'k2', 'native_start_step': 521, 'prepared': {'journal_steps': [560, 561]}, 'status': 'delivered'}), encoding='utf-8')
		self._write_res(jdir, {'k1': {'conversation_id': self._CID, 'request_ids': [f'{self._CID}-0'], 'status': 'released_conflict', 'steps': [558]}})
		steps = dfh_collect_conversation_journal_steps(tdir, jdir, self._CID, iter_groups_fn=dfh_iter_answer_group_records, iter_res_fn=dfh_iter_turn_reservations, read_fn=lambda p: json.loads(p.read_text(encoding='utf-8')), same_j_fn=dfh_same_journal_identity)
		self.assertEqual([558, 560, 561], steps)
	# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in duration-gate tests": https://github.com/dmitry-ai/harness/issues/1021
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		tdir, jdir = self._T2_DIRS
		steps = dfh_collect_conversation_journal_steps(tdir, jdir, self._CID, iter_groups_fn=dfh_iter_answer_group_records, iter_res_fn=dfh_iter_turn_reservations, read_fn=lambda p: json.loads(p.read_text(encoding='utf-8')), same_j_fn=dfh_same_journal_identity)
		self.assertEqual([554, 557], steps)
	# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in duration-gate tests": https://github.com/dmitry-ai/harness/issues/1021
		root = self._tmp_root('t3')
		tdir, jdir = self._seed_dirs(root)
		stub = lambda _d: {'k1': {'conversation_id': self._CID, 'request_ids': [f'{self._CID}-0'], 'status': 'released_conflict', 'steps': [12]}}
		steps = dfh_collect_conversation_journal_steps(tdir, jdir, self._CID, iter_groups_fn=dfh_iter_answer_group_records, iter_res_fn=stub, read_fn=lambda p: json.loads(p.read_text(encoding='utf-8')), same_j_fn=dfh_same_journal_identity)
		self.assertEqual([12], steps)
	# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in duration-gate tests": https://github.com/dmitry-ai/harness/issues/1021
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		root, resp = (self._tmp_root('t4'), 'Итоговый ответ по задачам.')
		tdir, jdir, meta, k0, ks = self._SFX['t4']
		merged = self._mk_turn(self._CID, 0, meta['reqs'], resp)
		synced_titles: list[str] = []
		res = self._run_rec(root, self._mk_native(self._CID, [merged]), jdir, self._mk_ops(tdir, jdir, synced_titles))
		self.assertTrue(res['valid'])
		self.assertEqual([(ks, 'delivered', [560, 561])], [(t['turn_key'], t['status'], t['journal_steps']) for t in res['turns']])
		self.assertEqual('conflict', json.loads((tdir / f'{k0}.json').read_text(encoding='utf-8'))['status'])
		self.assertEqual(['558, 560, 561'], synced_titles)
	# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in duration-gate tests": https://github.com/dmitry-ai/harness/issues/1021
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		root = self._tmp_root('t5')
		tdir, jdir, meta, _, ks = self._SFX['t5']
		tampered = self._mk_turn(self._CID, 0, meta['reqs'], 'Подменённый ответ.')
		res_t = self._run_rec(root, self._mk_native(self._CID, [tampered]), jdir, self._mk_ops(tdir, jdir))
		self.assertFalse(res_t['valid'])
		self.assertEqual('conflict', res_t['turns'][0]['status'])
		self.assertEqual('delivered', json.loads((tdir / f'{ks}.json').read_text(encoding='utf-8'))['status'])
	# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in duration-gate tests": https://github.com/dmitry-ai/harness/issues/1021
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		root, body = (self._tmp_root('t6'), 'Итоговый ответ с шапкой.')
		tdir, jdir, meta, _, ks = self._SFX['t6']
		merged = self._mk_turn(self._CID, 0, meta['reqs'], body)
		res = self._run_rec(root, self._mk_native(self._CID, [merged]), jdir, self._mk_ops(tdir, jdir))
		self.assertTrue(res['valid'])
		self.assertEqual([(ks, 'delivered', [560, 561])], [(t['turn_key'], t['status'], t['journal_steps']) for t in res['turns']])
	# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in duration-gate tests": https://github.com/dmitry-ai/harness/issues/1021
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		root = self._tmp_root('t7')
		tdir, jdir, meta, _, _ = self._SFX['t7']
		uncov_reqs = [*meta['reqs'][1:], {'id': f'{self._CID}-700', 'native_step': 700, 'text': 'Новый запрос'}]
		uncov = self._mk_turn(self._CID, 521, uncov_reqs, 'Исходный ответ.')
		res_u = self._run_rec(root, self._mk_native(self._CID, [uncov]), jdir, self._mk_ops(tdir, jdir))
		self.assertFalse(res_u['valid'])
		self.assertEqual('conflict', res_u['turns'][0]['status'])
	# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in duration-gate tests": https://github.com/dmitry-ai/harness/issues/1021
		root = self._tmp_root('t8')
		tdir, jdir = self._seed_dirs(root)
		p = dfh_step_file(dfh_journal_pair_dirs(jdir)[0], 553, directory=jdir)
		p.parent.mkdir(parents=True, exist_ok=True)
		p.write_bytes(b'x')
		bad_g = dfh_state_dir(jdir) / 'answer-groups' / 'broken.json'
		bad_g.parent.mkdir(parents=True, exist_ok=True)
		bad_g.write_text('{bad json', encoding='utf-8')
		(tdir / 'k-open.json').write_text(json.dumps({'conversation_id': self._CID, 'journal': str(jdir), 'key': 'k-open', 'native_start_step': 10, 'status': 'open'}), encoding='utf-8')
		for tk in ('k-multi', 'k-own'):
			(tdir / f'{tk}.json').write_text(json.dumps({'conversation_id': self._CID, 'journal': str(jdir), 'key': tk, 'status': 'conflict'}), encoding='utf-8')
		self._write_res(jdir, {'k-multi': {'conversation_id': self._CID, 'request_ids': [f'{self._CID}-1'], 'status': 'released_conflict', 'steps': [562, 553]}, 'k-open': {'conversation_id': self._CID, 'request_ids': [f'{self._CID}-2'], 'steps': [563]}, 'k-orphan': {'conversation_id': self._CID, 'request_ids': [f'{self._CID}-3'], 'status': 'released_conflict', 'steps': [559]}, 'k-own': {'conversation_id': self._CID, 'request_ids': [f'{self._CID}-4'], 'status': 'released_conflict', 'steps': [563, 564]}})
		steps = dfh_collect_conversation_journal_steps(tdir, jdir, self._CID, iter_groups_fn=dfh_iter_answer_group_records, iter_res_fn=dfh_iter_turn_reservations, read_fn=lambda f: json.loads(f.read_text(encoding='utf-8')), same_j_fn=dfh_same_journal_identity)
		self.assertEqual([563], steps)
	# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in duration-gate tests": https://github.com/dmitry-ai/harness/issues/1021
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		root, resp = (self._tmp_root('t9'), 'Подготовленный ответ.')
		tdir, jdir, meta, _, ks = self._SFX['t9']
		st_p = tdir / f'{ks}.json'
		st = json.loads(st_p.read_text(encoding='utf-8'))
		st['status'], st['delivery'] = ('prepared', None)
		st_p.write_text(json.dumps(st), encoding='utf-8')
		merged = self._mk_turn(self._CID, 0, meta['reqs'], resp)
		res = self._run_rec(root, self._mk_native(self._CID, [merged]), jdir, self._mk_ops(tdir, jdir))
		self.assertTrue(res['valid'])
		self.assertEqual([(ks, 'delivered', [560, 561])], [(t['turn_key'], t['status'], t['journal_steps']) for t in res['turns']])
	# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in duration-gate tests": https://github.com/dmitry-ai/harness/issues/1021
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		root = self._tmp_root('t10')
		tdir, jdir, meta, k0, _ = self._SFX['t10']
		k0_p = tdir / f'{k0}.json'
		st0 = json.loads(k0_p.read_text(encoding='utf-8'))
		st0['status'], st0['handed_off_to'] = ('handed_off', {'project_root': str(root / 'other')})
		k0_p.write_text(json.dumps(st0), encoding='utf-8')
		tampered = self._mk_turn(self._CID, 0, meta['reqs'], 'Другой ответ.')
		res = self._run_rec(root, self._mk_native(self._CID, [tampered]), jdir, self._mk_ops(tdir, jdir))
		self.assertTrue(res['valid'])
		self.assertEqual('handed_off', res['turns'][0]['status'])
		self.assertEqual('handed_off', json.loads(k0_p.read_text(encoding='utf-8'))['status'])
	# 2026-12-27
	# "Exclude active parallel reservations from check-project journal step gaps":
	# https://github.com/dmitry-ai/harness/issues/1123
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		root = self._tmp_root('t11')
		tdir, jdir = self._seed_dirs(root)
		for st in (1, 3):
			(jdir / f'≻/1–20/{st}.md').write_bytes(b'q')
			(jdir / f'≺/1–20/{st}.md').write_bytes(b'a')
		(tdir / 'k_live.json').write_text(json.dumps({'conversation_id': self._OTHER, 'journal': str(jdir), 'key': 'k_live', 'native_start_step': 0, 'platform': 'antigravity', 'status': 'open'}), encoding='utf-8')
		pp = SimpleNamespace(journal_dir=jdir, rel_to_root=lambda p: Path(p).as_posix(), root=root)
		with patch('Df.Harness.lib.journal_core.dfh_journal_data_dir_for', return_value=root / 'ꘖ/data'), patch('Df.Harness.lib.journal_core.dfh_canonicalize_journal_dir_identity', return_value=jdir):
			self._write_res(jdir, {'k_live': {'conversation_id': self._OTHER, 'request_ids': [f'{self._OTHER}-1'], 'steps': [2]}})
			with patch('Df.Harness.Journal.LivenessProbe.LivenessProbe.classify_platform_liveness', return_value='running_live'):
				self.assertEqual([], dfh_check_project_journal_problems(pp))
				(jdir / '≻/1–20/5.md').write_bytes(b'q')
				(jdir / '≺/1–20/5.md').write_bytes(b'a')
				probs = dfh_check_project_journal_problems(pp)
			self.assertTrue(['journal.step_gap'] == [p['code'] for p in probs] and ': 4 (' in probs[0]['message'] and '2' not in probs[0]['message'])
			# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
			# https://github.com/dmitry-ai/harness/issues/1602
			with patch('Df.Harness.Journal.LivenessProbe.LivenessProbe.classify_platform_liveness', return_value='idle_no_completed_turns'):
				self.assertEqual(probs, dfh_check_project_journal_problems(pp))
			with patch('Df.Harness.Journal.LivenessProbe.LivenessProbe.classify_platform_liveness', return_value='conversation_missing_or_killed'):
				self.assertEqual(['journal.orphaned_reservation', 'journal.step_gap'], sorted((p['code'] for p in dfh_check_project_journal_problems(pp))))
	# 2026-12-27
	# "Exclude active parallel reservations from check-project journal step gaps":
	# https://github.com/dmitry-ai/harness/issues/1123
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		root = self._tmp_root('t12')
		tdir, jdir = self._seed_dirs(root)
		for st in (1, 3):
			(jdir / f'≻/1–20/{st}.md').write_bytes(b'q')
			(jdir / f'≺/1–20/{st}.md').write_bytes(b'a')
		for tk in ('k_live', 'k_hi'):
			(tdir / f'{tk}.json').write_text(json.dumps({'conversation_id': self._OTHER, 'journal': str(jdir), 'key': tk, 'native_start_step': 0, 'platform': 'antigravity', 'status': 'open'}), encoding='utf-8')
		pp = SimpleNamespace(journal_dir=jdir, rel_to_root=lambda p: Path(p).as_posix(), root=root)
		# @used-by :meth:`T54.t12()`
		def _commit_5(*_a):
			(jdir / '≻/1–20/5.md').write_bytes(b'q')
			(jdir / '≺/1–20/5.md').write_bytes(b'a')
			return 'running_live'
		with patch('Df.Harness.lib.journal_core.dfh_journal_data_dir_for', return_value=root / 'ꘖ/data'), patch('Df.Harness.lib.journal_core.dfh_canonicalize_journal_dir_identity', return_value=jdir):
			self._write_res(jdir, {'k_live': {'conversation_id': self._OTHER, 'request_ids': [f'{self._OTHER}-1'], 'steps': [2]}, 'k_hi': {'conversation_id': self._OTHER, 'request_ids': [f'{self._OTHER}-2'], 'steps': [4]}})
			with patch('Df.Harness.Journal.LivenessProbe.LivenessProbe.classify_platform_liveness', return_value='summary_db_unavailable'):
				probs_u = dfh_check_project_journal_problems(pp)
			with patch('Df.Harness.Journal.LivenessProbe.LivenessProbe.classify_platform_liveness', side_effect=_commit_5):
				probs_race = dfh_check_project_journal_problems(pp)
		self.assertTrue(['journal.step_gap'] == [p['code'] for p in probs_u] and ': 2 (' in probs_u[0]['message'] and [] == probs_race)
	# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
	# @used-by :meth:`T54._seed_delivered_suffix()`
	# @used-by :meth:`T54.t10()`
	# @used-by :meth:`T54.t4()`
	# @used-by :meth:`T54.t5()`
	# @used-by :meth:`T54.t6()`
	# @used-by :meth:`T54.t7()`
	# @used-by :meth:`T54.t9()`
	@staticmethod
	def _mk_native(cid: str, turns: list[dict], backend: str='C:/be') -> dict:
		return {'active_turn_id': None, 'conversation_id': cid, 'native_backend': backend, 'platform': 'antigravity', 'primary': True, 'source_file': f'{backend}/t.jsonl', 'turns': turns}
	# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
	# @used-by :meth:`T54.t10()`
	# @used-by :meth:`T54.t4()`
	# @used-by :meth:`T54.t5()`
	# @used-by :meth:`T54.t6()`
	# @used-by :meth:`T54.t7()`
	# @used-by :meth:`T54.t9()`
	@staticmethod
	def _mk_ops(tdir: Path, jdir: Path, titles: list[str] | None=None) -> dict:
		ts = (lambda cid, title, backend=None: (titles.append(title) or {'changed': True, 'conversation_id': cid, 'synced': True, 'title': title})) if None is not titles else (lambda cid, title, backend=None: {'synced': True})
		return {'directory': lambda _r, _d=None: jdir, 'folder': lambda _r: tdir, 'locked': lambda _p: nullcontext(), 'model_pricing': {}, 'quota_query': lambda: None, 'title_sync_fn': ts}
	# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
	# @used-by :meth:`T54._seed_delivered_suffix()`
	# @used-by :meth:`T54.t10()`
	# @used-by :meth:`T54.t4()`
	# @used-by :meth:`T54.t5()`
	# @used-by :meth:`T54.t6()`
	# @used-by :meth:`T54.t7()`
	# @used-by :meth:`T54.t9()`
	@staticmethod
	def _mk_turn(cid: str, start: int, reqs: list[dict], resp: str) -> dict:
		return {'aborted': False, 'completed': True, 'completion_step': 900, 'final_step': 900, 'owned': True, 'requests': reqs, 'response': resp, 'start_step': start, 'turn_id': f'ag-{cid}-{start}'}
	# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
	# @used-by :meth:`T54.t10()`
	# @used-by :meth:`T54.t4()`
	# @used-by :meth:`T54.t5()`
	# @used-by :meth:`T54.t6()`
	# @used-by :meth:`T54.t7()`
	# @used-by :meth:`T54.t9()`
	@classmethod
	def _run_rec(cls, root: Path, native: dict, jdir: Path, ops: dict) -> dict:
		# 2027-01-02
		# "Remove dfh_ensure_project_journal_upgraded call sites across completion and workflow modules (Slice A2)":
		# https://github.com/dmitry-ai/harness/issues/1704
		with patch('Df.Harness.Completion.JournalReconciler.dfh_load_registry', return_value=_REG), patch('Df.Harness.Perf.TelemetryDigestWriter.TelemetryDigestWriter.record_delivered', return_value=None):
			return JournalReconciler(root, cls._CID, journal_directory=jdir, preloaded_native=native, _ops=ops).run()
	# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
	# @used-by :meth:`T54._seed_delivered_suffix()`
	# @used-by :meth:`T54._seed_t2()`
	# @used-by :meth:`T54.t1()`
	# @used-by :meth:`T54.t11()`
	# @used-by :meth:`T54.t12()`
	# @used-by :meth:`T54.t3()`
	# @used-by :meth:`T54.t8()`
	@staticmethod
	def _seed_dirs(root: Path) -> tuple[Path, Path]:
		tdir, jdir = (root / 'ꘖ/data/turns', root / 'ꙮ')
		tdir.mkdir(parents=True, exist_ok=True)
		(jdir / '≻/1–20').mkdir(parents=True, exist_ok=True)
		(jdir / '≺/1–20').mkdir(parents=True, exist_ok=True)
		return (tdir, jdir)
	# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
	# @used-by tests/41–60/54.py
	@classmethod
	def _seed_delivered_suffix(cls, root: Path, disk_resp: str) -> tuple[Path, Path, dict, str, str]:
		tdir, jdir = cls._seed_dirs(root)
		reqs = [{'id': f'{cls._CID}-0', 'native_step': 0, 'text': 'Запрос 0'}, {'id': f'{cls._CID}-521', 'native_step': 521, 'text': 'Запрос 1'}, {'id': f'{cls._CID}-588', 'native_step': 588, 'text': 'Запрос 2'}]
		suf_turn = cls._mk_turn(cls._CID, 521, reqs[1:], disk_resp)
		base_nat = cls._mk_native(cls._CID, [suf_turn])
		k0, ks = (dfh_turn_key(base_nat, cls._mk_turn(cls._CID, 0, reqs[:1], 'wait')), dfh_turn_key(base_nat, suf_turn))
		cls._write_group(jdir, f'native-{ks}', [(560, reqs[1]['id'], reqs[1]['text']), (561, reqs[2]['id'], reqs[2]['text'])], disk_resp)
		res_f = str(dfh_step_file(dfh_journal_pair_dirs(jdir)[1], 560, directory=jdir))
		rec = {'body_sha256': dfh_hash(disk_resp.encode('utf-8')), 'group_file': str(dfh_state_dir(jdir) / 'answer-groups' / f'native-{ks}.json'), 'journal_steps': [560, 561], 'response_file': res_f, 'response_sha256': dfh_hash(disk_resp.encode('utf-8'))}
		base_chk = {'applicable_rules': {}, 'budget_check': {'verified': True}, 'compaction_check': {'occurred': False, 'verified': True}, 'delegation_check': {'verified': True}, 'exec5_check': {'verified': True, 'violations': []}, 'http_fetch_check': {'verified': True, 'violations': []}}
		(tdir / f'{k0}.json').write_text(json.dumps({**base_chk, 'conversation_id': cls._CID, 'delivery': {'conflict_evidence': 'c.txt', 'retryable': False, 'verified': False}, 'journal': str(jdir), 'key': k0, 'native_backend': 'C:/be', 'native_start_step': 0, 'native_turn_id': f'ag-{cls._CID}-0', 'platform': 'antigravity', 'prepared': None, 'project_root': str(root), 'requests': reqs[:1], 'status': 'conflict'}), encoding='utf-8')
		(tdir / f'{ks}.json').write_text(json.dumps({**base_chk, 'conversation_id': cls._CID, 'delivery': {**rec, 'completion_provenance': 'prepared', 'completion_step': 900, 'exec5_check': {'verified': True, 'violations': []}, 'final_step': 900, 'native_response_sha256': dfh_hash(disk_resp.encode('utf-8')), 'preparation_verified': True, 'source_file': 'C:/be/t.jsonl', 'verified': True}, 'journal': str(jdir), 'journal_record': rec, 'key': ks, 'native_backend': 'C:/be', 'native_start_step': 521, 'native_turn_id': f'ag-{cls._CID}-521', 'platform': 'antigravity', 'prepared': rec, 'project_root': str(root), 'recovered_after_delivery': False, 'requests': reqs[1:], 'status': 'delivered'}), encoding='utf-8')
		cls._write_res(jdir, {k0: {'conversation_id': cls._CID, 'request_ids': [reqs[0]['id']], 'status': 'released_conflict', 'steps': [558]}})
		return (tdir, jdir, {'reqs': reqs}, k0, ks)
	# 2026-12-27
	# "Pre-seed module fixtures for slow unit test cases":
	# https://github.com/dmitry-ai/harness/issues/1128
	# @used-by tests/41–60/54.py
	@classmethod
	def _seed_t2(cls) -> tuple[Path, Path]:
		tdir, jdir = cls._seed_dirs(cls._tmp_root('t2'))
		cls._write_group(jdir, 'native-other', [(551, f'{cls._OTHER}-0', 'Чужой')])
		cls._write_group(jdir, 'native-comm', [(554, f'{cls._CID}-10', 'Свой')])
		req_dir, res_dir = dfh_journal_pair_dirs(jdir)
		for side in (req_dir, res_dir):
			p = dfh_step_file(side, 553, directory=jdir)
			p.parent.mkdir(parents=True, exist_ok=True)
			p.write_text('x', encoding='utf-8')
		(dfh_state_dir(jdir) / SEQUENCE_RECOVERY_FILE).write_text(json.dumps({'acknowledged_gaps': [550], 'reason': 'gap'}), encoding='utf-8')
		for tk in ('k-ack', 'k-grp', 'k-act', 'k-disk', 'k-rid', 'k-ok'):
			(tdir / f'{tk}.json').write_text(json.dumps({'conversation_id': cls._CID, 'journal': str(jdir), 'key': tk, 'status': 'conflict'}), encoding='utf-8')
		(tdir / 'k-ab.json').write_text(json.dumps({'conversation_id': cls._CID, 'journal': str(jdir), 'key': 'k-ab', 'status': 'abandoned'}), encoding='utf-8')
		cls._write_res(jdir, {'k-ack': {'conversation_id': cls._CID, 'request_ids': [f'{cls._CID}-1'], 'status': 'released_conflict', 'steps': [550]}, 'k-grp': {'conversation_id': cls._CID, 'request_ids': [f'{cls._CID}-2'], 'status': 'released_conflict', 'steps': [551]}, 'k-act': {'conversation_id': cls._CID, 'request_ids': [f'{cls._CID}-3'], 'status': 'released_conflict', 'steps': [552]}, 'k-other-act': {'conversation_id': cls._OTHER, 'request_ids': [f'{cls._OTHER}-1'], 'steps': [552]}, 'k-disk': {'conversation_id': cls._CID, 'request_ids': [f'{cls._CID}-4'], 'status': 'released_conflict', 'steps': [553]}, 'k-rid': {'conversation_id': cls._CID, 'request_ids': [f'{cls._CID}-10'], 'status': 'released_conflict', 'steps': [555]}, 'k-ab': {'conversation_id': cls._CID, 'request_ids': [f'{cls._CID}-5'], 'status': 'released_conflict', 'steps': [556]}, 'k-ok': {'conversation_id': cls._CID, 'request_ids': [f'{cls._CID}-6'], 'status': 'released_conflict', 'steps': [557]}})
		return (tdir, jdir)
	# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in duration-gate tests": https://github.com/dmitry-ai/harness/issues/1021
	# @used-by :meth:`T54._seed_t2()`
	# @used-by :meth:`T54.t1()`
	# @used-by :meth:`T54.t10()`
	# @used-by :meth:`T54.t11()`
	# @used-by :meth:`T54.t12()`
	# @used-by :meth:`T54.t3()`
	# @used-by :meth:`T54.t4()`
	# @used-by :meth:`T54.t5()`
	# @used-by :meth:`T54.t6()`
	# @used-by :meth:`T54.t7()`
	# @used-by :meth:`T54.t8()`
	# @used-by :meth:`T54.t9()`
	# @used-by tests/41–60/54.py
	@classmethod
	def _tmp_root(cls, name: str) -> Path:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / name
		root.mkdir(parents=True, exist_ok=True)
		return root
	# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
	# @used-by :meth:`T54._seed_delivered_suffix()`
	# @used-by :meth:`T54._seed_t2()`
	# @used-by :meth:`T54.t1()`
	@staticmethod
	def _write_group(jdir: Path, turn_name: str, entries: list[tuple[int, str, str]], resp: str='Ответ готов.') -> Path:
		req_dir, res_dir = dfh_journal_pair_dirs(jdir)
		for st, _, r_txt in entries:
			p_req, p_res = (dfh_step_file(req_dir, st, directory=jdir), dfh_step_file(res_dir, st, directory=jdir))
			p_req.parent.mkdir(parents=True, exist_ok=True)
			p_res.parent.mkdir(parents=True, exist_ok=True)
			p_req.write_bytes(r_txt.encode('utf-8'))
			p_res.write_bytes(resp.encode('utf-8'))
		gp = dfh_state_dir(jdir) / 'answer-groups' / f'{turn_name}.json'
		gp.parent.mkdir(parents=True, exist_ok=True)
		gp.write_text(json.dumps({'journal': str(jdir), 'request_ids': [e[1] for e in entries], 'requests': [e[2] for e in entries], 'response_sha256': dfh_hash(resp.encode('utf-8')), 'status': 'complete', 'steps': [e[0] for e in entries], 'tokens': [f't-{e[0]}' for e in entries], 'turn': turn_name}), encoding='utf-8')
		return gp
	# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
	# @used-by :meth:`T54._seed_delivered_suffix()`
	# @used-by :meth:`T54._seed_t2()`
	# @used-by :meth:`T54.t1()`
	# @used-by :meth:`T54.t11()`
	# @used-by :meth:`T54.t12()`
	# @used-by :meth:`T54.t8()`
	@staticmethod
	def _write_res(jdir: Path, entries: dict) -> Path:
		rp = dfh_state_dir(jdir) / TURN_RESERVATIONS_FILE
		rp.parent.mkdir(parents=True, exist_ok=True)
		rp.write_text(json.dumps({'journal': str(jdir), 'reservations': entries, 'version': 1}, indent=2), encoding='utf-8')
		return rp
# 2026-12-27
# "Pre-seed module fixtures for slow unit test cases":
# https://github.com/dmitry-ai/harness/issues/1128
T54._T2_DIRS = T54._seed_t2()
T54._SFX = {k: T54._seed_delivered_suffix(T54._tmp_root(k), v) for k, v in (('t4', 'Итоговый ответ по задачам.'), ('t5', 'Исходный ответ.'), ('t6', '```json\n' + json.dumps({'Journal': {'Step': '560, 561'}, 'Project': {'Path': str(T54._tmp_root('t6'))}}, indent='\t') + '\n```\n\nИтоговый ответ с шапкой.'), ('t7', 'Исходный ответ.'), ('t9', 'Подготовленный ответ.'), ('t10', 'Исходный ответ.'))}