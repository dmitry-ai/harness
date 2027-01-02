# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Completion.JournalReconciler import JournalReconciler
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.LiteOverrideStore import LiteOverrideStore
# 2027-01-02
# "Delete retired TurnSidecarCleaner module and warm-import references (Slice S5)":
# https://github.com/dmitry-ai/harness/issues/1685
from Df.Harness.Gc.RecyclableGcService import RecyclableGcService
from Df.Harness.Git.ActiveWorktreeLocator import ActiveWorktreeLocator
from Df.Harness.Hook.PreInvocationGate import PreInvocationGate
from Df.Harness.Hook.WorkspaceContextFacade import WorkspaceContextFacade
from Df.Harness.Journal.ForeignSyncQuarantine import ForeignSyncQuarantine
from Df.Harness.Journal.LivenessProbe import LivenessProbe
from Df.Harness.Journal.PendingIndex import PendingIndex
from Df.Harness.Perf.AntigravitySqliteTimelineAdapter import AntigravitySqliteTimelineAdapter
from Df.Harness.Perf.TelemetryDigestWriter import TelemetryDigestWriter
from Df.Harness.lib import hook_addon_ops as _warm_ha, hook_opencode_ops as _warm_ho
from Df.Harness.lib.journal_reservations import dfh_reserve_turn_steps
from Df.Harness.lib.journal_sync_ops import dfh_reconcile_foreign_open_reservations, dfh_run_all_open_sweep
from Df.Harness.lib.path_resolve import dfh_load_registry
import atexit
import json
import os
import tempfile
import time
import unittest
_REG = dfh_load_registry()
_WARM = (ActiveTurnPointer, ActiveWorktreeLocator, AntigravitySqliteTimelineAdapter, ForeignSyncQuarantine, LiteOverrideStore, PendingIndex, RecyclableGcService, TelemetryDigestWriter, WorkspaceContextFacade, _warm_ha, _warm_ho)
_TD = tempfile.TemporaryDirectory()
atexit.register(_TD.cleanup)
_TD_ROOT = Path(_TD.name).resolve()
# 2027-01-01
# "Quarantine crash-prone foreign turns via ForeignSyncQuarantine":
# https://github.com/dmitry-ai/harness/issues/1630
# @used-by pytest
class T245(unittest.TestCase):
	# 2027-01-01
	# "Quarantine crash-prone foreign turns via ForeignSyncQuarantine":
	# https://github.com/dmitry-ai/harness/issues/1630
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t1(self) -> None:
		from Df.Harness.Journal.ForeignSyncQuarantine import ForeignSyncQuarantine
		tdir = _TD_ROOT / 't1/ꘖ/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		mp = ForeignSyncQuarantine.enter(tdir, 'k_crash', now_ts=1000.0)
		self.assertIsNotNone(mp)
		self.assertTrue(mp.is_file())
		self.assertEqual(tdir.parent / 'caches' / ForeignSyncQuarantine.CACHE_SUBDIR / 'k_crash.json', mp)
		self.assertTrue(ForeignSyncQuarantine.is_quarantined(tdir, 'k_crash', now_ts=1200.0))
		self.assertFalse(ForeignSyncQuarantine.is_quarantined(tdir, 'k_crash', now_ts=1301.0))
		self.assertFalse(mp.exists())
		with ForeignSyncQuarantine.guard(tdir, 'k_ok', now_ts=2000.0):
			self.assertTrue(ForeignSyncQuarantine.is_quarantined(tdir, 'k_ok', now_ts=2001.0))
		self.assertFalse(ForeignSyncQuarantine.is_quarantined(tdir, 'k_ok', now_ts=2001.0))
		with self.assertRaises(RuntimeError):
			with ForeignSyncQuarantine.guard(tdir, 'k_err', now_ts=2000.0):
				raise RuntimeError('transient')
		self.assertFalse(ForeignSyncQuarantine.is_quarantined(tdir, 'k_err', now_ts=2001.0))
		self.assertIsNone(ForeignSyncQuarantine.enter(tdir, '../escape', now_ts=2000.0))
	# 2027-01-01
	# "Quarantine crash-prone foreign turns via ForeignSyncQuarantine":
	# https://github.com/dmitry-ai/harness/issues/1630
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t2(self) -> None:
		from Df.Harness.Journal.ForeignSyncQuarantine import ForeignSyncQuarantine
		root, tdir, jdir, cid_f, cid_c = T245._seed_foreign('t2')
		(tdir / 'k_f2.json').write_text(json.dumps({'conversation_id': cid_f, 'journal': str(jdir), 'key': 'k_f2', 'native_start_step': 10, 'platform': 'antigravity', 'status': 'open', 'updated_at': '2027-01-02T00:00:00+00:00'}), encoding='utf-8')
		dfh_reserve_turn_steps(jdir, 'k_f2', cid_f, [f'{cid_f}-10'])
		ForeignSyncQuarantine.enter(tdir, 'k_f1', now_ts=time.time())
		calls: list[str] = []
		with patch.object(LivenessProbe, 'classify_platform_liveness', return_value=LivenessProbe.STATE_IDLE_HAS_COMPLETED):
			synced_int = dfh_reconcile_foreign_open_reservations(root, cid_c, journal_directory=jdir, folder_fn=lambda _r: tdir, dir_fn=lambda _r, _j: jdir, read_fn=T245._read_json, sync_fn=lambda _r, c, **_kw: calls.append(f'int:{c}') or {'turns': [{'turn_key': 'k_f1'}], 'valid': True})
			synced_cli, _ = dfh_run_all_open_sweep(root, jdir, jdir, adopt_conflict=False, from_step=0, folder_fn=lambda _r: tdir, read_fn=T245._read_json, sync_fn=lambda _r, c, **_kw: calls.append(f'cli:{c}') or {'turns': [{'turn_key': 'k_f1'}], 'valid': True})
		self.assertEqual([], synced_int)
		self.assertEqual(1, len(synced_cli))
		self.assertEqual([f'cli:{cid_f}'], calls)
	# 2027-01-01
	# "Quarantine crash-prone foreign turns via ForeignSyncQuarantine":
	# https://github.com/dmitry-ai/harness/issues/1630
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t3(self) -> None:
		from Df.Harness.Journal.ForeignSyncQuarantine import ForeignSyncQuarantine
		root, tdir, jdir, cid_f, cid_c = T245._seed_foreign('t3')
		calls: list[str] = []
		dir_hits: list[int] = []
		with patch.object(LivenessProbe, 'classify_platform_liveness', return_value=LivenessProbe.STATE_IDLE_HAS_COMPLETED):
			with ForeignSyncQuarantine.interactive_budget_scope(time.monotonic() + 2.0):
				dfh_reconcile_foreign_open_reservations(root, cid_c, journal_directory=jdir, folder_fn=lambda _r: tdir, dir_fn=lambda _r, _j: dir_hits.append(1) or jdir, read_fn=T245._read_json, sync_fn=lambda _r, c, **_kw: calls.append(f'low:{c}') or {'turns': [{'turn_key': 'k_f1'}], 'valid': True})
			with ForeignSyncQuarantine.interactive_budget_scope(time.monotonic() + 15.0):
				dfh_reconcile_foreign_open_reservations(root, cid_c, journal_directory=jdir, folder_fn=lambda _r: tdir, dir_fn=lambda _r, _j: jdir, read_fn=T245._read_json, sync_fn=lambda _r, c, **_kw: calls.append(f'ok:{c}') or {'turns': [{'turn_key': 'k_f1'}], 'valid': True})
		self.assertEqual([f'ok:{cid_f}'], calls)
		self.assertEqual([], dir_hits)
		ag_ctx = {'backend': root / 'be', 'brain_dir': root, 'canon_root': root, 'conversation_id': cid_c, 'conversations_dir': root, 'platform': 'opencode', 't_path': None}
		seen_budget: list[bool] = []
		clk = iter((100.0, 121.0, 121.0, 121.0))
		with patch('Df.Harness.Hook.WorkspaceContextFacade.WorkspaceContextFacade.resolve_pre_invocation', return_value=(None, ag_ctx)), patch('Df.Harness.lib.hook_opencode_ops.dfh_oc_latest_user_turn', return_value=(1, 'hi')), patch('Df.Harness.lib.hook_pre_invocation_ops.dfh_resolve_opencode_pre_invocation_target', return_value=root), patch('Df.Harness.Git.ActiveWorktreeLocator.ActiveWorktreeLocator.list_active_worktrees', return_value=[]), patch('Df.Harness.lib.hook_addon_ops.dfh_format_pre_invocation_companion_warning', return_value=''), patch('time.monotonic', side_effect=lambda: next(clk)), patch('Df.Harness.lib.journal_sync_ops.dfh_reconcile_foreign_open_reservations', side_effect=lambda *_a, **_k: seen_budget.append(ForeignSyncQuarantine.has_interactive_budget()) or []):
			PreInvocationGate({'cwd': str(root)}, begin_fn=lambda _r, _c, **_kw: {'role': 'primary', 'status': 'open', 'turn_key': 'tk3'}).run()
		self.assertEqual([False], seen_budget)
	# 2027-01-01
	# "Quarantine crash-prone foreign turns via ForeignSyncQuarantine":
	# https://github.com/dmitry-ai/harness/issues/1630
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t4(self) -> None:
		from Df.Harness.Journal.ForeignSyncQuarantine import ForeignSyncQuarantine
		root, tdir, jdir, cid_f, _ = T245._seed_foreign('t4')
		mp = ForeignSyncQuarantine.enter(tdir, 'k_f1', now_ts=time.time())
		self.assertTrue(None is not mp and mp.is_file())
		native = {'active_turn_id': None, 'conversation_id': cid_f, 'native_backend': str(root / 'be'), 'platform': 'antigravity', 'primary': True, 'source_file': str(root / 'tx.jsonl'), 'turns': [{'aborted': False, 'completed': True, 'completion_step': 2, 'final_step': 2, 'owned': True, 'requests': [{'id': f'{cid_f}-0', 'native_step': 0, 'text': 'hi'}], 'response': 'Done', 'start_step': 0, 'turn_id': f'ag-{cid_f}-0'}]}
		st = {'conversation_id': cid_f, 'exec5_check': {'verified': True}, 'journal': str(jdir), 'key': 'k_f1', 'prepared': None, 'requests': native['turns'][0]['requests'], 'status': 'open'}
		(tdir / 'k_f1.json').write_text(json.dumps(st), encoding='utf-8')
		ops = {'directory': lambda _r, _j=None: jdir, 'folder': lambda _r: tdir, 'persist': lambda p, v: Path(p).write_text(json.dumps(v), encoding='utf-8'), 'read': T245._read_json, 'record': lambda *_a, **_kw: ({'body_sha256': 'a' * 64, 'journal_steps': [1], 'reused_complete_journal_group': False}, {'status': 'verified'}), 'state': lambda *_a, **_kw: (tdir / 'k_f1.json', dict(st)), 'title_sync_fn': lambda *_a, **_kw: {'synced': True}}
		# 2027-01-02
		# "Remove dfh_ensure_project_journal_upgraded call sites across completion and workflow modules (Slice A2)":
		# https://github.com/dmitry-ai/harness/issues/1704
		with patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '1'}), patch('Df.Harness.Completion.JournalReconciler.dfh_load_registry', return_value=_REG), patch('Df.Harness.Perf.TelemetryDigestWriter.TelemetryDigestWriter.record_delivered'):
			res = JournalReconciler(root, cid_f, platform='antigravity', journal_directory=jdir, preloaded_native=native, _ops=ops).run()
		self.assertEqual('delivered', res['turns'][0]['status'])
		self.assertFalse(mp.exists())
	# 2027-01-01
	# "Quarantine crash-prone foreign turns via ForeignSyncQuarantine":
	# https://github.com/dmitry-ai/harness/issues/1630
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t5(self) -> None:
		from Df.Harness.Journal.ForeignSyncQuarantine import ForeignSyncQuarantine
		root, tdir, jdir, cid_f, cid_c = T245._seed_foreign('t5')
		ForeignSyncQuarantine.enter(tdir, 'k_other', now_ts=time.time(), conversation_id=cid_f)
		calls: list[str] = []
		with patch.object(LivenessProbe, 'classify_platform_liveness', return_value=LivenessProbe.STATE_IDLE_HAS_COMPLETED):
			synced = dfh_reconcile_foreign_open_reservations(root, cid_c, journal_directory=jdir, folder_fn=lambda _r: tdir, dir_fn=lambda _r, _j: jdir, read_fn=T245._read_json, sync_fn=lambda _r, c, **_kw: calls.append(c) or {'turns': [{'turn_key': 'k_f1'}], 'valid': True})
		self.assertEqual([], synced)
		self.assertEqual([], calls)
	# 2027-01-01
	# "Quarantine crash-prone foreign turns via ForeignSyncQuarantine":
	# https://github.com/dmitry-ai/harness/issues/1630
	# @used-by :meth:`T245.t2()`
	# @used-by :meth:`T245.t3()`
	# @used-by :meth:`T245.t4()`
	# @used-by :meth:`T245.t5()`
	@staticmethod
	def _read_json(path: Path) -> dict:
		return json.loads(path.read_text(encoding='utf-8'))
	# 2027-01-01
	# "Quarantine crash-prone foreign turns via ForeignSyncQuarantine":
	# https://github.com/dmitry-ai/harness/issues/1630
	# @used-by :meth:`T245.t2()`
	# @used-by :meth:`T245.t3()`
	# @used-by :meth:`T245.t4()`
	# @used-by :meth:`T245.t5()`
	@staticmethod
	def _seed_foreign(tag: str) -> tuple[Path, Path, Path, str, str]:
		root = _TD_ROOT / tag
		tdir, jdir = (root / 'ꘖ/data/turns', root / 'ꙮ')
		tdir.mkdir(parents=True, exist_ok=True)
		jdir.mkdir(parents=True, exist_ok=True)
		cid_f, cid_c = ('11111111-1111-4111-8111-111111111111', '22222222-2222-4222-8222-222222222222')
		(tdir / 'k_f1.json').write_text(json.dumps({'conversation_id': cid_f, 'journal': str(jdir), 'key': 'k_f1', 'native_start_step': 0, 'platform': 'antigravity', 'status': 'open', 'updated_at': '2027-01-01T00:00:00+00:00'}), encoding='utf-8')
		with patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '1'}):
			dfh_reserve_turn_steps(jdir, 'k_f1', cid_f, [f'{cid_f}-0'])
		return (root, tdir, jdir, cid_f, cid_c)
