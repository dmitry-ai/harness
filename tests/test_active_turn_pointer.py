# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Implement stdlib ActiveTurnPointer and hook sidecar lifecycle": https://github.com/dmitry-ai/harness/issues/631
from __future__ import annotations
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
import hashlib
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
CID = '63100000-1111-4222-8333-444444444441'
CHILD_CID = '63100000-1111-4222-8333-444444444442'
# @used-by :func:`_seed_ag_env()`
# @used-by :meth:`ActiveTurnPointerTests.test_05_stale_step_cache_miss_and_overlay_fail_closed_to_lazy_fallback()`
# @used-by :meth:`ActiveTurnPointerTests.test_09_r2_preflush_unmatched_step_nested_boundary_worktree_fallback_and_value_cache()`
def _expected_key(backend: Path, cid: str, step: int) -> str:
	ident = ['antigravity', str(backend.resolve()), cid, f'ag-{cid}-{step}']
	return hashlib.sha256((json.dumps(ident, ensure_ascii=False, indent=2) + '\n').encode('utf-8')).hexdigest()[:40]
# @used-by :meth:`ActiveTurnPointerTests.test_03_fast_cache_hit_primary_child_worktree_and_subrepo_zero_heavy_imports()`
# @used-by :meth:`ActiveTurnPointerTests.test_08_turn_budget_counter_lazy_trace_event_cache_and_reconciler_cleanup()`
def _run_probe(code: str, *extra_args: str) -> dict:
	proc = subprocess.run([sys.executable, '-I', '-c', code, str(SCRIPTS.resolve()), *extra_args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=True)
	return json.loads(proc.stdout)
# @used-by :meth:`ActiveTurnPointerTests.test_03_fast_cache_hit_primary_child_worktree_and_subrepo_zero_heavy_imports()`
# @used-by :meth:`ActiveTurnPointerTests.test_04_dual_repo_handoff_and_scoped_turn_context_cache()`
# @used-by :meth:`ActiveTurnPointerTests.test_05_stale_step_cache_miss_and_overlay_fail_closed_to_lazy_fallback()`
# @used-by :meth:`ActiveTurnPointerTests.test_06_pre_invocation_fast_exit_and_gate_write_primary_and_child_pointers()`
# @used-by :meth:`ActiveTurnPointerTests.test_07_handoff_fast_exit_and_replay_pipeline_zero_launcher_orphans()`
# @used-by :meth:`ActiveTurnPointerTests.test_09_r2_preflush_unmatched_step_nested_boundary_worktree_fallback_and_value_cache()`
# @used-by :meth:`ActiveTurnPointerTests.test_10_r2_fail_closed_backend_missing_step_and_delivered_fast_exit_no_resurrect()`
# @used-by :meth:`ActiveTurnPointerTests.test_11_r2_same_step_handoff_invalidates_stale_launcher_pointer_and_cleans_on_delivery()`
# @used-by :meth:`ActiveTurnPointerTests.test_12_r3_handed_off_delivered_no_resurrect_and_missing_target_pointer_backfill()`
# @used-by :meth:`ActiveTurnPointerTests.test_13_r3_dual_repo_nested_agents_opt_out_never_unwraps_to_parent()`
def _seed_ag_env(base: Path, *, prompt: str='Implement ActiveTurnPointer.') -> dict:
	proj = base / 'proj'
	for rel in ('\ua616/data/turns', '\ua616/data/scratch', '\ua66e/\u227a', '\ua66e/\u227b'):
		(proj / rel).mkdir(parents=True, exist_ok=True)
	backend = base / 'ag_backend'
	(backend / 'conversations').mkdir(parents=True, exist_ok=True)
	log_file = backend / 'brain' / CID / '.system_generated/logs/transcript_full.jsonl'
	log_file.parent.mkdir(parents=True, exist_ok=True)
	log_file.write_text(json.dumps({'step_index': 0, 'type': 'USER_INPUT', 'content': prompt, 'created_at': '2026-12-08T10:00:00Z'}) + '\n', encoding='utf-8')
	with closing(sqlite3.connect(backend / 'conversation_summaries.db')) as conn:
		conn.execute('CREATE TABLE conversation_summaries(conversation_id TEXT, parent_conversation_id TEXT, workspace_uris TEXT, status TEXT, not_fully_idle INTEGER, killed INTEGER, last_user_input_step_index INTEGER, agent_name TEXT)')
		conn.execute('INSERT INTO conversation_summaries VALUES(?,?,?,?,?,?,?,?)', (CID, '', json.dumps([proj.as_uri()]), 'CASCADE_RUN_STATUS_RUNNING', 1, 0, 0, 'primary'))
		conn.execute('INSERT INTO conversation_summaries VALUES(?,?,?,?,?,?,?,?)', (CHILD_CID, CID, json.dumps([proj.as_uri()]), 'CASCADE_RUN_STATUS_RUNNING', 1, 0, 0, 'child'))
		conn.commit()
	with closing(sqlite3.connect(backend / 'conversations' / f'{CID}.db')) as conn:
		conn.execute('CREATE TABLE steps(idx INTEGER, step_type INTEGER, status INTEGER, step_format INTEGER, step_payload BLOB)')
		conn.execute('INSERT INTO steps VALUES(0, 14, 3, 0, ?)', (_wire(19, _wire(2, prompt.encode('utf-8'))),))
		conn.commit()
	key = _expected_key(backend, CID, 0)
	return {'backend': backend, 'key': key, 'log_file': log_file, 'proj': proj, 'turns_dir': proj / '\ua616/data/turns'}
# @used-by :func:`_seed_ag_env()`
# @used-by :meth:`ActiveTurnPointerTests.test_05_stale_step_cache_miss_and_overlay_fail_closed_to_lazy_fallback()`
# @used-by :meth:`ActiveTurnPointerTests.test_07_handoff_fast_exit_and_replay_pipeline_zero_launcher_orphans()`
# @used-by :meth:`ActiveTurnPointerTests.test_09_r2_preflush_unmatched_step_nested_boundary_worktree_fallback_and_value_cache()`
def _wire(field: int, payload: bytes) -> bytes:
	out = bytearray()
	for val in ((field << 3) | 2, len(payload)):
		while True:
			b = val & 127
			val >>= 7
			out.append(b | 128 if val else b)
			if not val:
				break
	return bytes(out) + payload
class ActiveTurnPointerTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_aux_turn_suffixes_and_non_turn_state_suffixes_exclude_active_context(self) -> None:
		from Df.Harness.lib.completion_core import NON_TURN_STATE_SUFFIXES
		from Df.Harness.lib.hook_runtime_ops import AUX_TURN_SUFFIXES, dfh_iter_turn_state_files
		from Df.Harness.lib.journal_integrity_ops import dfh_turn_index_for_project
		self.assertIn('-active-context.json', AUX_TURN_SUFFIXES)
		self.assertIs(AUX_TURN_SUFFIXES, NON_TURN_STATE_SUFFIXES)
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			tdir = proj / '\ua616/data/turns'
			tdir.mkdir(parents=True)
			(tdir / 'turn01.json').write_text(json.dumps({'conversation_id': CID, 'key': 'turn01', 'status': 'open'}), encoding='utf-8')
			(tdir / f'{CID}-active-context.json').write_text(json.dumps({'conversation_id': CID, 'role': 'primary', 'turn_key': 'turn01'}), encoding='utf-8')
			loaded = dfh_iter_turn_state_files(tdir)
			self.assertEqual(['turn01.json'], [p.name for p, _ in loaded])
			by_key, _ = dfh_turn_index_for_project(proj)
			self.assertEqual({'turn01'}, set(by_key.keys()))
	# @used-by :mod:`unittest`
	def test_02_pointer_write_read_atomic_and_turn_key_checked_cleanup_with_launcher(self) -> None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			tdir, ldir = (base / 'target/\ua616/data/turns', base / 'launcher/\ua616/data/turns')
			tdir.mkdir(parents=True)
			ldir.mkdir(parents=True)
			with self.assertRaises(ValueError):
				ActiveTurnPointer.pointer_path(tdir, '')
			p = ActiveTurnPointer.write(tdir, CID, {'canon_root': str(base / 'target'), 'launcher_turns_dir': str(ldir), 'native_start_step': 0, 'role': 'primary', 'turn_key': 'tk-1', 'turns_dir': str(tdir)})
			self.assertEqual(ActiveTurnPointer.pointer_path(tdir, CID), p)
			ActiveTurnPointer.write(ldir, CID, {'canon_root': str(base / 'target'), 'handoff_target_root': str(base / 'target'), 'launcher_turns_dir': str(ldir), 'native_start_step': 0, 'role': 'primary', 'turn_key': 'tk-1', 'turns_dir': str(tdir)})
			loaded = ActiveTurnPointer.read(tdir, CID)
			self.assertIsNotNone(loaded)
			self.assertEqual('tk-1', loaded['turn_key'])
			self.assertFalse(ActiveTurnPointer.clear_if_turn_key(tdir, CID, 'tk-other'))
			self.assertTrue(ActiveTurnPointer.pointer_path(tdir, CID).is_file())
			ActiveTurnPointer.write(ldir, CID, {'canon_root': str(base / 'launcher'), 'native_start_step': 5, 'role': 'primary', 'turn_key': 'tk-next', 'turns_dir': str(ldir)})
			self.assertTrue(ActiveTurnPointer.clear_if_turn_key(tdir, CID, 'tk-1'))
			self.assertFalse(ActiveTurnPointer.pointer_path(tdir, CID).is_file())
			self.assertEqual('tk-next', ActiveTurnPointer.read(ldir, CID)['turn_key'])
			ActiveTurnPointer.write(tdir, CID, {'canon_root': str(base / 'target'), 'launcher_turns_dir': str(ldir), 'native_start_step': 5, 'role': 'primary', 'turn_key': 'tk-next', 'turns_dir': str(tdir)})
			self.assertTrue(ActiveTurnPointer.clear_if_turn_key(tdir, CID, 'tk-next'))
			self.assertFalse(ActiveTurnPointer.pointer_path(tdir, CID).is_file())
			self.assertFalse(ActiveTurnPointer.pointer_path(ldir, CID).is_file())
	# @used-by :mod:`unittest`
	def test_03_fast_cache_hit_primary_child_worktree_and_subrepo_zero_heavy_imports(self) -> None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			env = _seed_ag_env(base)
			proj, backend, log_file, tdir, key = (env['proj'], env['backend'], env['log_file'], env['turns_dir'], env['key'])
			ActiveTurnPointer.write(tdir, CID, {'backend': str(backend), 'canon_root': str(proj), 'native_start_step': 0, 'role': 'primary', 'turn_key': key, 'turns_dir': str(tdir)})
			ActiveTurnPointer.write(tdir, CHILD_CID, {'backend': str(backend), 'canon_root': str(proj), 'role': 'child'})
			wt_sub = proj / '\ua616/data/worktrees/feat-x/scripts'
			subrepo = proj / '\u2c0f/\u227b/\u2655/\u26ef/scripts'
			wt_sub.mkdir(parents=True)
			subrepo.mkdir(parents=True)
			probe = (
				'import json, sys\n'
				'sys.path.insert(0, sys.argv[1])\n'
				'from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer\n'
				'p_prim, p_child = (json.loads(sys.argv[2]), json.loads(sys.argv[3]))\n'
				'with ActiveTurnPointer.scoped_turn_context():\n'
				'\tres_p = ActiveTurnPointer.resolve_turn_context(p_prim)\n'
				'\tres_c = ActiveTurnPointer.resolve_turn_context(p_child)\n'
				'heavy = [m for m in sys.modules if m.startswith(("Df.Harness.Analysis", "Df.Harness.Completion", "Df.Harness.Path", "Df.Harness.Hook.WorkspaceContextFacade", "agent_tools"))]\n'
				'print(json.dumps({"tk": res_p["turn_key"] if res_p else None, "canon": str(res_p["canon_root"]) if res_p else None, "child": res_c, "heavy": sorted(heavy)}))\n'
			)
			out = _run_probe(probe, json.dumps({'conversationId': CID, 'cwd': str(wt_sub), 'transcriptPath': str(log_file)}), json.dumps({'conversationId': CHILD_CID, 'cwd': str(subrepo), 'transcriptPath': str(log_file)}))
			self.assertEqual(key, out['tk'])
			self.assertEqual(str(proj), out['canon'])
			self.assertIsNone(out['child'])
			self.assertEqual([], out['heavy'])
	# @used-by :mod:`unittest`
	def test_04_dual_repo_handoff_and_scoped_turn_context_cache(self) -> None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			env = _seed_ag_env(base)
			proj, backend, log_file, tdir, key = (env['proj'], env['backend'], env['log_file'], env['turns_dir'], env['key'])
			dual = base / 'dual_proj'
			dual_turns = dual / '_/\ua616/data/turns'
			(dual / 'code/src').mkdir(parents=True)
			dual_turns.mkdir(parents=True)
			ActiveTurnPointer.write(dual_turns, CID, {'backend': str(backend), 'canon_root': str(dual), 'native_start_step': 0, 'role': 'primary', 'turn_key': 'dual-tk', 'turns_dir': str(dual_turns)})
			dual_res = ActiveTurnPointer.resolve_turn_context({'conversationId': CID, 'cwd': str(dual / 'code/src'), 'transcriptPath': str(log_file)})
			self.assertIsNotNone(dual_res)
			self.assertEqual(dual_turns, dual_res['turns_dir'])
			target = base / 'handoff_target'
			target_turns = target / '\ua616/data/turns'
			target_turns.mkdir(parents=True)
			ActiveTurnPointer.write(tdir, CID, {'backend': str(backend), 'canon_root': str(proj), 'handoff_target_root': str(target), 'launcher_turns_dir': str(tdir), 'native_start_step': 0, 'role': 'primary', 'turn_key': key, 'turns_dir': str(tdir)})
			pay = {'conversationId': CID, 'cwd': str(proj), 'transcriptPath': str(log_file)}
			with ActiveTurnPointer.scoped_turn_context():
				h_res = ActiveTurnPointer.resolve_turn_context(pay)
				self.assertIsNotNone(h_res)
				self.assertEqual(target_turns, h_res['turns_dir'])
				self.assertEqual(target, h_res['canon_root'])
				ActiveTurnPointer.pointer_path(tdir, CID).unlink()
				cached = ActiveTurnPointer.resolve_turn_context(pay)
				self.assertEqual(h_res, cached)
	# @used-by :mod:`unittest`
	def test_05_stale_step_cache_miss_and_overlay_fail_closed_to_lazy_fallback(self) -> None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			env = _seed_ag_env(base)
			proj, backend, log_file, tdir, key0 = (env['proj'], env['backend'], env['log_file'], env['turns_dir'], env['key'])
			(tdir / f'{key0}.json').write_text(json.dumps({'conversation_id': CID, 'key': key0, 'native_start_step': 0, 'native_turn_id': f'ag-{CID}-0', 'status': 'open'}), encoding='utf-8')
			pay = {'conversationId': CID, 'cwd': str(proj), 'transcriptPath': str(log_file)}
			miss_res = ActiveTurnPointer.resolve_turn_context(pay, backend_override=backend)
			self.assertIsNotNone(miss_res)
			self.assertEqual(key0, miss_res['turn_key'])
			for req_k in ('backend', 'canon_root', 'log_file', 'rows', 'session_id', 't_path', 'turn_id', 'turn_key', 'turns_dir'):
				self.assertIn(req_k, miss_res)
			self.assertEqual(key0, ActiveTurnPointer.read(tdir, CID)['turn_key'])
			key4 = _expected_key(backend, CID, 4)
			(tdir / f'{key4}.json').write_text(json.dumps({'conversation_id': CID, 'key': key4, 'native_start_step': 4, 'native_turn_id': f'ag-{CID}-4', 'status': 'open'}), encoding='utf-8')
			log_file.write_text(log_file.read_text(encoding='utf-8') + json.dumps({'step_index': 4, 'type': 'USER_INPUT', 'content': 'Second turn.'}) + '\n', encoding='utf-8')
			with closing(sqlite3.connect(backend / 'conversations' / f'{CID}.db')) as conn:
				conn.execute('INSERT INTO steps VALUES(4, 14, 3, 0, ?)', (_wire(19, _wire(2, b'Second turn.')),))
				conn.commit()
			stale_res = ActiveTurnPointer.resolve_turn_context(pay, backend_override=backend)
			self.assertIsNotNone(stale_res)
			self.assertEqual(key4, stale_res['turn_key'])
			self.assertEqual(4, ActiveTurnPointer.read(tdir, CID)['native_start_step'])
			(proj / '\ua616/paths.json').write_text(json.dumps({'version': 1, 'paths': {'turns_dir': '${DATA_DIR}/custom_turns'}}), encoding='utf-8')
			with patch.object(ActiveTurnPointer, '_ActiveTurnPointer__resolve_fallback', return_value={'turn_key': 'via-fallback'}) as fb_mock:
				self.assertEqual({'turn_key': 'via-fallback'}, ActiveTurnPointer.resolve_turn_context(pay, backend_override=backend))
			self.assertEqual(1, fb_mock.call_count)
			(proj / '\ua616/paths.json').unlink()
			with patch.dict('os.environ', {'HARNESS_PATHS_FILE': str(base / 'custom.json')}), patch.object(ActiveTurnPointer, '_ActiveTurnPointer__resolve_fallback', return_value={'turn_key': 'via-env'}) as env_mock:
				self.assertEqual({'turn_key': 'via-env'}, ActiveTurnPointer.resolve_turn_context(pay, backend_override=backend))
			self.assertEqual(1, env_mock.call_count)
	# @used-by :mod:`unittest`
	def test_06_pre_invocation_fast_exit_and_gate_write_primary_and_child_pointers(self) -> None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		import check_pre_invocation
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			env = _seed_ag_env(base)
			proj, backend, log_file, tdir, key = (env['proj'], env['backend'], env['log_file'], env['turns_dir'], env['key'])
			pay = {'conversationId': CID, 'cwd': str(proj), 'transcriptPath': str(log_file)}
			first = check_pre_invocation.evaluate_pre_invocation_payload(pay, backend_override=backend)
			self.assertIn('injectSteps', first)
			ptr1 = ActiveTurnPointer.read(tdir, CID)
			self.assertIsNotNone(ptr1)
			self.assertEqual(('primary', key, 0), (ptr1['role'], ptr1['turn_key'], ptr1['native_start_step']))
			ActiveTurnPointer.pointer_path(tdir, CID).unlink()
			self.assertEqual({}, check_pre_invocation._try_fast_exit(pay, backend_override=backend))
			self.assertEqual(key, ActiveTurnPointer.read(tdir, CID)['turn_key'])
			child_pay = {'conversationId': CHILD_CID, 'cwd': str(proj), 'transcriptPath': str(log_file)}
			self.assertEqual({}, check_pre_invocation._try_fast_exit(child_pay, backend_override=backend))
			self.assertEqual('child', ActiveTurnPointer.read(tdir, CHILD_CID)['role'])
			ActiveTurnPointer.pointer_path(tdir, CHILD_CID).unlink()
			(proj / '_/\ua616').mkdir(parents=True)
			self.assertEqual({}, check_pre_invocation._try_fast_exit(child_pay, backend_override=backend))
			self.assertIsNone(ActiveTurnPointer.read(tdir, CHILD_CID))
	# @used-by :mod:`unittest`
	def test_07_handoff_fast_exit_and_replay_pipeline_zero_launcher_orphans(self) -> None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.Shadow.ReplayPipeline import ReplayPipeline
		import check_pre_invocation
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			env = _seed_ag_env(base, prompt='/upwork-init https://upwork.com/jobs/~123')
			proj, backend, log_file, tdir, key = (env['proj'], env['backend'], env['log_file'], env['turns_dir'], env['key'])
			pay = {'conversationId': CID, 'cwd': str(proj), 'transcriptPath': str(log_file)}
			check_pre_invocation.evaluate_pre_invocation_payload(pay, backend_override=backend)
			daily = base / 'daily'
			for rel in ('\ua616/data/turns', '\ua66e/\u227a', '\ua66e/\u227b'):
				(daily / rel).mkdir(parents=True)
			(daily / '\ua616/project.json').write_text(json.dumps({'job_id': '~123'}), encoding='utf-8')
			st_p = tdir / f'{key}.json'
			st_data = json.loads(st_p.read_text(encoding='utf-8'))
			st_data['status'] = 'handed_off'
			st_data['handed_off_to'] = {'job_id': '123', 'project_root': str(daily)}
			st_p.write_text(json.dumps(st_data), encoding='utf-8')
			self.assertEqual({}, check_pre_invocation._try_fast_exit(pay, backend_override=backend))
			self.assertEqual(str(daily), ActiveTurnPointer.read(tdir, CID)['handoff_target_root'])
			log_file.write_text(log_file.read_text(encoding='utf-8') + json.dumps({'step_index': 2, 'type': 'PLANNER_RESPONSE', 'content': 'Done 1.', 'tool_calls': []}) + '\n' + json.dumps({'step_index': 4, 'type': 'USER_INPUT', 'content': 'Continue work.'}) + '\n', encoding='utf-8')
			with closing(sqlite3.connect(backend / 'conversations' / f'{CID}.db')) as conn:
				conn.execute('INSERT INTO steps VALUES(2, 15, 3, 0, NULL)')
				conn.execute('INSERT INTO steps VALUES(4, 14, 3, 0, ?)', (_wire(19, _wire(2, b'Continue work.')),))
				conn.commit()
			ActiveTurnPointer.pointer_path(tdir, CID).unlink()
			checks, verified, errors = ({}, [], [])
			pipe = ReplayPipeline(daily, proj, base / 'shadow', CID, 'antigravity', backend, log_file, None, checks, verified, errors)
			pipe._ReplayPipeline__run_pre_invocation()
			self.assertEqual(0, checks['pre_invocation']['launcher_orphans_created'], errors)
			self.assertIn('pre_invocation', verified)
			self.assertEqual(str(tdir.resolve()), ActiveTurnPointer.read(daily / '\ua616/data/turns', CID)['launcher_turns_dir'])
	# @used-by :mod:`unittest`
	def test_08_turn_budget_counter_lazy_trace_event_cache_and_reconciler_cleanup(self) -> None:
		from Df.Harness.Completion.JournalReconciler import JournalReconciler
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'proj_ctr'
			tdir, ldir = (proj / '\ua616/data/turns', base / 'launcher_ctr/\ua616/data/turns')
			tdir.mkdir(parents=True)
			ldir.mkdir(parents=True)
			probe = (
				'import json, sys\n'
				'from pathlib import Path\n'
				'sys.path.insert(0, sys.argv[1])\n'
				'from Df.Harness.Gate.TurnBudgetCounter import TurnBudgetCounter\n'
				'root, tdir = Path(sys.argv[2]), Path(sys.argv[3])\n'
				'ctr = TurnBudgetCounter(root, tdir, "tk-lazy", "cid-1", transcript_path=root / "tx.jsonl")\n'
				'ctr.increment(rows=())\n'
				'tel = ctr.record_write_telemetry("scripts/app.py", is_production=True, is_tracked=True)\n'
				'loaded = "Df.Harness.Hook.TraceEventCache" in sys.modules\n'
				'print(json.dumps({"loaded": loaded, "steps": tel["tool_step_count"], "prod": tel["production_write_count"], "tracked": tel["tracked_code_write_count"]}))\n'
			)
			out = _run_probe(probe, str(proj), str(tdir))
			self.assertFalse(out['loaded'])
			self.assertEqual((1, 1, 1), (out['steps'], out['prod'], out['tracked']))
			native = {'active_turn_id': None, 'conversation_id': CID, 'native_backend': str(base), 'platform': 'antigravity', 'primary': True, 'source_file': str(base / 'tx.jsonl'), 'turns': []}
			rec = JournalReconciler(proj, CID, preloaded_native=native, _ops={'folder': lambda _r: tdir})
			ActiveTurnPointer.write(tdir, CID, {'canon_root': str(proj), 'launcher_turns_dir': str(ldir), 'native_start_step': 0, 'role': 'primary', 'turn_key': 'tk-delivered', 'turns_dir': str(tdir)})
			ActiveTurnPointer.write(ldir, CID, {'canon_root': str(proj), 'handoff_target_root': str(proj), 'launcher_turns_dir': str(ldir), 'native_start_step': 0, 'role': 'primary', 'turn_key': 'tk-delivered', 'turns_dir': str(tdir)})
			rec._JournalReconciler__finalize_delivered_sidecars({'conversation_id': CID, 'key': 'tk-delivered'})
			self.assertIsNone(ActiveTurnPointer.read(tdir, CID))
			self.assertIsNone(ActiveTurnPointer.read(ldir, CID))
			ActiveTurnPointer.write(tdir, CID, {'canon_root': str(proj), 'native_start_step': 4, 'role': 'primary', 'turn_key': 'tk-next', 'turns_dir': str(tdir)})
			rec._JournalReconciler__finalize_delivered_sidecars({'conversation_id': CID, 'key': 'tk-delivered'})
			self.assertEqual('tk-next', ActiveTurnPointer.read(tdir, CID)['turn_key'])
	# @used-by :mod:`unittest`
	def test_09_r2_preflush_unmatched_step_nested_boundary_worktree_fallback_and_value_cache(self) -> None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			env = _seed_ag_env(base)
			proj, backend, log_file, tdir, key0 = (env['proj'], env['backend'], env['log_file'], env['turns_dir'], env['key'])
			(tdir / f'{key0}.json').write_text(json.dumps({'conversation_id': CID, 'key': key0, 'native_start_step': 0, 'native_turn_id': f'ag-{CID}-0', 'status': 'open'}), encoding='utf-8')
			wt_sub = proj / '\ua616/data/worktrees/feat-x/scripts'
			nested_unreg = proj / 'Vendor/Unregistered'
			wt_sub.mkdir(parents=True)
			nested_unreg.mkdir(parents=True)
			wt_res = ActiveTurnPointer.resolve_turn_context({'conversationId': CID, 'cwd': str(wt_sub), 'transcriptPath': str(log_file)}, backend_override=backend)
			self.assertIsNotNone(wt_res)
			self.assertEqual((proj, key0), (wt_res['canon_root'], wt_res['turn_key']))
			self.assertIsNone(ActiveTurnPointer.resolve_turn_context({'conversationId': CID, 'cwd': str(nested_unreg), 'transcriptPath': str(log_file)}, backend_override=backend))
			with ActiveTurnPointer.scoped_turn_context():
				copy1 = ActiveTurnPointer.resolve_turn_context({'conversationId': CID, 'cwd': str(proj), 'transcriptPath': str(log_file)}, backend_override=backend)
				ActiveTurnPointer.pointer_path(tdir, CID).unlink()
				copy2 = ActiveTurnPointer.resolve_turn_context({'conversationId': CID, 'cwd': str(proj), 'transcriptPath': str(log_file)}, backend_override=backend)
				self.assertEqual(copy1, copy2)
				self.assertIsNone(ActiveTurnPointer.resolve_turn_context({'conversationId': CID, 'cwd': str(nested_unreg), 'transcriptPath': str(log_file)}, backend_override=backend))
			with closing(sqlite3.connect(backend / 'conversations' / f'{CID}.db')) as conn:
				conn.execute('INSERT INTO steps VALUES(4, 14, 3, 0, ?)', (_wire(19, _wire(2, b'Unflushed Turn 2.')),))
				conn.commit()
			pf_res = ActiveTurnPointer.resolve_turn_context({'conversationId': CID, 'cwd': str(proj), 'transcriptPath': str(log_file)}, backend_override=backend)
			self.assertIsNotNone(pf_res)
			self.assertEqual((4, _expected_key(backend, CID, 4)), (pf_res['native_start_step'], pf_res['turn_key']))
			self.assertIsNone(ActiveTurnPointer.read(tdir, CID))
	# @used-by :mod:`unittest`
	def test_10_r2_fail_closed_backend_missing_step_and_delivered_fast_exit_no_resurrect(self) -> None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		import check_pre_invocation
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			env = _seed_ag_env(base)
			proj, backend, log_file, tdir, key0 = (env['proj'], env['backend'], env['log_file'], env['turns_dir'], env['key'])
			pay = {'conversationId': CID, 'cwd': str(proj), 'transcriptPath': str(log_file)}
			check_pre_invocation.evaluate_pre_invocation_payload(pay, backend_override=backend)
			ActiveTurnPointer.write(tdir, CID, {'backend': str(base / 'other_backend'), 'canon_root': str(proj), 'native_start_step': 0, 'role': 'primary', 'turn_key': 'wrong-be-tk', 'turns_dir': str(tdir)})
			with patch.object(ActiveTurnPointer, '_ActiveTurnPointer__resolve_fallback', return_value={'turn_key': 'be-mismatch-fb'}) as be_mock:
				self.assertEqual({'turn_key': 'be-mismatch-fb'}, ActiveTurnPointer.resolve_turn_context(pay, backend_override=backend))
			self.assertEqual(1, be_mock.call_count)
			ActiveTurnPointer.write(tdir, CID, {'backend': str(backend), 'canon_root': str(proj), 'native_start_step': None, 'role': 'primary', 'turn_key': key0, 'turns_dir': str(tdir)})
			with patch.object(ActiveTurnPointer, '_ActiveTurnPointer__resolve_fallback', return_value={'turn_key': 'none-step-fb'}) as st_mock:
				self.assertEqual({'turn_key': 'none-step-fb'}, ActiveTurnPointer.resolve_turn_context(pay, backend_override=backend))
			self.assertEqual(1, st_mock.call_count)
			self.assertEqual({}, check_pre_invocation._try_fast_exit(pay, backend_override=backend))
			fast_ptr = ActiveTurnPointer.read(tdir, CID)
			self.assertEqual((str(log_file.resolve()), f'ag-{CID}-0'), (fast_ptr['t_path'], fast_ptr['turn_id']))
			self.assertTrue(fast_ptr.get('updated_at'))
			ActiveTurnPointer.pointer_path(tdir, CID).unlink()
			st_p = tdir / f'{key0}.json'
			st_data = json.loads(st_p.read_text(encoding='utf-8'))
			st_data['status'] = 'delivered'
			st_p.write_text(json.dumps(st_data), encoding='utf-8')
			self.assertEqual({}, check_pre_invocation._try_fast_exit(pay, backend_override=backend))
			self.assertIsNone(ActiveTurnPointer.read(tdir, CID))
	# @used-by :mod:`unittest`
	def test_11_r2_same_step_handoff_invalidates_stale_launcher_pointer_and_cleans_on_delivery(self) -> None:
		from Df.Harness.Completion.JournalReconciler import JournalReconciler
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.Hook.PreInvocationGate import PreInvocationGate
		import check_pre_invocation
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			env = _seed_ag_env(base, prompt='/upwork-init https://upwork.com/jobs/~123')
			proj, backend, log_file, tdir, key0 = (env['proj'], env['backend'], env['log_file'], env['turns_dir'], env['key'])
			pay = {'conversationId': CID, 'cwd': str(proj), 'transcriptPath': str(log_file)}
			check_pre_invocation.evaluate_pre_invocation_payload(pay, backend_override=backend)
			daily = base / 'daily_same_step'
			for rel in ('\ua616/data/turns', '\ua66e/\u227a', '\ua66e/\u227b'):
				(daily / rel).mkdir(parents=True)
			(daily / '\ua616/project.json').write_text(json.dumps({'job_id': '~123'}), encoding='utf-8')
			st_p = tdir / f'{key0}.json'
			st_data = json.loads(st_p.read_text(encoding='utf-8'))
			st_data.update({'handed_off_to': {'job_id': '123', 'project_root': str(daily)}, 'status': 'handed_off'})
			st_p.write_text(json.dumps(st_data), encoding='utf-8')
			(daily / f'\ua616/data/turns/{key0}.json').write_text(json.dumps({'conversation_id': CID, 'key': key0, 'native_start_step': 0, 'native_turn_id': f'ag-{CID}-0', 'status': 'open'}), encoding='utf-8')
			routed = ActiveTurnPointer.resolve_turn_context(pay, backend_override=backend)
			self.assertIsNotNone(routed)
			self.assertEqual((daily, daily / '\ua616/data/turns', tdir), (routed['canon_root'], routed['turns_dir'], routed['launcher_turns_dir']))
			ActiveTurnPointer.pointer_path(tdir, CID).unlink()
			ActiveTurnPointer.pointer_path(daily / '\ua616/data/turns', CID).unlink()
			self.assertEqual({}, PreInvocationGate(pay, backend_override=backend).run())
			self.assertEqual(str(daily), ActiveTurnPointer.read(tdir, CID)['handoff_target_root'])
			self.assertEqual(str(tdir), ActiveTurnPointer.read(daily / '\ua616/data/turns', CID)['launcher_turns_dir'])
			rec = JournalReconciler(daily, CID, preloaded_native={'active_turn_id': None, 'conversation_id': CID, 'native_backend': str(backend), 'platform': 'antigravity', 'primary': True, 'source_file': str(log_file), 'turns': []}, _ops={'folder': lambda _r: daily / '\ua616/data/turns'})
			rec._JournalReconciler__finalize_delivered_sidecars({'conversation_id': CID, 'key': key0})
			self.assertIsNone(ActiveTurnPointer.read(daily / '\ua616/data/turns', CID))
			self.assertIsNone(ActiveTurnPointer.read(tdir, CID))
	# @used-by :mod:`unittest`
	def test_12_r3_handed_off_delivered_no_resurrect_and_missing_target_pointer_backfill(self) -> None:
		from Df.Harness.Completion.JournalReconciler import JournalReconciler
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		import check_pre_invocation
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			env = _seed_ag_env(base, prompt='/upwork-init https://upwork.com/jobs/~123')
			proj, backend, log_file, tdir, key0 = (env['proj'], env['backend'], env['log_file'], env['turns_dir'], env['key'])
			pay = {'conversationId': CID, 'cwd': str(proj), 'transcriptPath': str(log_file)}
			check_pre_invocation.evaluate_pre_invocation_payload(pay, backend_override=backend)
			daily = base / 'daily_r3'
			d_turns = daily / '\ua616/data/turns'
			for rel in ('\ua616/data/turns', '\ua66e/\u227a', '\ua66e/\u227b'):
				(daily / rel).mkdir(parents=True)
			(daily / '\ua616/project.json').write_text(json.dumps({'job_id': '~123'}), encoding='utf-8')
			st_p = tdir / f'{key0}.json'
			st_data = json.loads(st_p.read_text(encoding='utf-8'))
			st_data.update({'handed_off_to': {'job_id': '123', 'project_root': str(daily)}, 'status': 'handed_off'})
			st_p.write_text(json.dumps(st_data), encoding='utf-8')
			self.assertEqual({}, check_pre_invocation._try_fast_exit(pay, backend_override=backend))
			self.assertIsNone(ActiveTurnPointer.read(d_turns, CID))
			t_state_p = d_turns / f'{key0}.json'
			t_state_p.write_text(json.dumps({'conversation_id': CID, 'key': key0, 'native_start_step': 0, 'native_turn_id': f'ag-{CID}-0', 'status': 'open'}), encoding='utf-8')
			routed = ActiveTurnPointer.resolve_turn_context(pay, backend_override=backend)
			self.assertIsNotNone(routed)
			self.assertEqual(str(tdir), ActiveTurnPointer.read(d_turns, CID)['launcher_turns_dir'])
			self.assertEqual({}, check_pre_invocation._try_fast_exit(pay, backend_override=backend))
			t_stat = t_state_p.stat()
			self.assertEqual([t_stat.st_mtime_ns, t_stat.st_size], ActiveTurnPointer.read(tdir, CID)['state_sig'])
			self.assertEqual(str(daily), ActiveTurnPointer.read(tdir, CID)['canon_root'])
			t_state_p.write_text(json.dumps({'conversation_id': CID, 'key': key0, 'native_start_step': 0, 'native_turn_id': f'ag-{CID}-0', 'status': 'delivered'}), encoding='utf-8')
			rec = JournalReconciler(daily, CID, preloaded_native={'active_turn_id': None, 'conversation_id': CID, 'native_backend': str(backend), 'platform': 'antigravity', 'primary': True, 'source_file': str(log_file), 'turns': []}, _ops={'folder': lambda _r: d_turns})
			rec._JournalReconciler__finalize_delivered_sidecars({'conversation_id': CID, 'key': key0})
			self.assertEqual({}, check_pre_invocation._try_fast_exit(pay, backend_override=backend))
			self.assertIsNone(ActiveTurnPointer.read(tdir, CID))
			self.assertIsNone(ActiveTurnPointer.read(d_turns, CID))
	# @used-by :mod:`unittest`
	def test_13_r3_dual_repo_nested_agents_opt_out_never_unwraps_to_parent(self) -> None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			env = _seed_ag_env(base)
			backend, log_file, key0 = (env['backend'], env['log_file'], env['key'])
			dual = base / 'dual_r3'
			dual_turns = dual / '_/\ua616/data/turns'
			nested_opt = dual / 'code/nested_opt_out'
			dual_turns.mkdir(parents=True)
			(nested_opt / '.agents').mkdir(parents=True)
			(nested_opt / '.agents/paths.json').write_text(json.dumps({'version': 1, 'tracked': False}), encoding='utf-8')
			ActiveTurnPointer.write(dual_turns, CID, {'backend': str(backend), 'canon_root': str(dual), 'native_start_step': 0, 'role': 'primary', 'turn_key': key0, 'turns_dir': str(dual_turns)})
			self.assertIsNone(ActiveTurnPointer.resolve_turn_context({'conversationId': CID, 'cwd': str(nested_opt), 'transcriptPath': str(log_file)}, backend_override=backend))
if '__main__' == __name__:
	unittest.main()