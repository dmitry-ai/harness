# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-21 "Implement turn sidecar cleanup with trace dedup and daemon quota client": https://github.com/dmitry-ai/harness/issues/809
from __future__ import annotations
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import uuid
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# 2026-12-25 "Short-circuit loose Git blobs in TracePayloadCompactor via O(1) filesystem lookup": https://github.com/dmitry-ai/harness/issues/921
from Df.Harness.Hook.TracePayloadCompactor import TracePayloadCompactor
# @used-by :func:`_seed_dedup_repo()`
def _git(repo: Path, *args: str) -> str:
	proc = subprocess.run([TracePayloadCompactor.system_git_exe(), '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=True)
	return (proc.stdout or '').strip()
# @used-by :meth:`SidecarGcAndQuotaClientTests.test_06_hook_trace_cache_dedups_only_git_committed_blobs_and_retains_bounded_diff()`
# @used-by :meth:`SidecarGcAndQuotaClientTests.test_09_hook_trace_cache_cold_vs_warm_consumer_parity_timeout_fail_open_and_target_dedup()`
def _seed_dedup_repo(base: Path) -> tuple[Path, Path, Path, str, str]:
	repo = base / 'repo'
	turns_dir = repo / '\ua616/data/turns'
	turns_dir.mkdir(parents=True)
	_git(repo, 'init', '-b', 'main')
	_git(repo, 'config', 'user.email', 'test@example.com')
	_git(repo, 'config', 'user.name', 'Test')
	committed_body = ''.join((f'line_{i:03d} = {i}\n' for i in range(60)))
	committed_path = repo / 'committed.py'
	committed_path.write_text(committed_body, encoding='utf-8')
	_git(repo, 'add', 'committed.py')
	_git(repo, 'commit', '--no-verify', '-m', 'seed')
	uncommitted_body = ''.join((f'draft_line_{i:03d} = "payload_" + "{i}"\n' for i in range(300)))
	cid = str(uuid.uuid4())
	tpath = base / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
	tpath.parent.mkdir(parents=True)
	edit_old = ''.join((f'old_{i:03d}\n' for i in range(80)))
	edit_new = ''.join((f'new_{i:03d}\n' for i in range(80)))
	rows = [
		{'step_index': 0, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(committed_path), 'Content': committed_body}}]},
		{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(repo / 'draft.py'), 'Content': uncommitted_body}}]},
		{'step_index': 2, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'edit_file', 'args': {'Path': str(committed_path), 'Target': committed_body[:300], 'Replacement': committed_body[300:]}}]},
		{'step_index': 3, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'edit_file', 'args': {'Path': str(repo / 'draft.py'), 'Target': edit_old, 'Replacement': edit_new}}]},
		{'step_index': 4, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(repo / 'tiny.py'), 'Content': 'x = 1\n'}}]},
	]
	tpath.write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
	return (repo, tpath, turns_dir / f'{cid}-trace-index.json', committed_body, uncommitted_body)
# @used-by :meth:`SidecarGcAndQuotaClientTests.test_07_daemon_quota_client_reuses_daemon_queries_both_rpcs_and_fails_open()`
def _start_quota_server(mode: dict[str, object]) -> tuple[ThreadingHTTPServer, int, list[tuple[str, str]]]:
	seen: list[tuple[str, str]] = []
	class _Handler(BaseHTTPRequestHandler):
		# @used-by :func:`_start_quota_server()`
		def do_POST(self) -> None:
			length = int(self.headers.get('Content-Length') or '0')
			if 0 < length:
				self.rfile.read(length)
			seen.append((self.path, str(self.headers.get('x-codeium-csrf-token') or '')))
			delay = float(mode.get('delay') or 0.0)
			if 0.0 < delay:
				time.sleep(delay)
			status = int(mode.get('status') or 200)
			if 'bad_json' == mode.get('kind'):
				body = b'{not-json'
			elif self.path.endswith('/RetrieveUserQuotaSummary'):
				body = json.dumps({'buckets': [{'remainingFraction': 0.84, 'window': '5h'}]}).encode('utf-8')
			else:
				body = json.dumps({'plan': 'ultra', 'userTier': '5x'}).encode('utf-8')
			self.send_response(status)
			self.send_header('Content-Type', 'application/json')
			self.send_header('Content-Length', str(len(body)))
			self.end_headers()
			self.wfile.write(body)
		# @used-by :func:`_start_quota_server()`
		def log_message(self, fmt: str, *args: object) -> None:
			pass
	server = ThreadingHTTPServer(('127.0.0.1', 0), _Handler)
	thread = threading.Thread(target=server.serve_forever, daemon=True)
	thread.start()
	return (server, int(server.server_address[1]), seen)
# @used-by :mod:`unittest`
class SidecarGcAndQuotaClientTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_turn_sidecar_cleaner_removes_recovery_checkpoint_and_tmp_and_skips_symlinks(self) -> None:
		from Df.Harness.Completion.TurnSidecarCleaner import TurnSidecarCleaner
		with tempfile.TemporaryDirectory() as td:
			turns_dir = Path(td).resolve()
			tk, other = ('a' * 40, 'b' * 40)
			rec_dir = turns_dir / f'{tk}-recovery'
			rec_dir.mkdir()
			(rec_dir / 'index.json').write_text('{}', encoding='utf-8')
			(turns_dir / f'{tk}-checkpoint-recovery.json').write_text('{}', encoding='utf-8')
			(turns_dir / f'{tk}-orphan.tmp').write_text('tmp', encoding='utf-8')
			(turns_dir / f'.{tk}.json.99.tmp').write_text('tmp2', encoding='utf-8')
			(turns_dir / f'{tk}.json').write_text('{"status":"delivered"}', encoding='utf-8')
			(turns_dir / f'{other}-recovery').mkdir()
			(turns_dir / f'{other}-orphan.tmp').write_text('keep', encoding='utf-8')
			res = TurnSidecarCleaner.cleanup_turn_sidecars(turns_dir, tk)
			self.assertEqual({'checkpoint_files': 1, 'recovery_dirs': 1, 'tmp_files': 2}, res)
			self.assertFalse(rec_dir.exists())
			self.assertFalse((turns_dir / f'{tk}-checkpoint-recovery.json').exists())
			self.assertFalse((turns_dir / f'{tk}-orphan.tmp').exists())
			self.assertFalse((turns_dir / f'.{tk}.json.99.tmp').exists())
			self.assertTrue((turns_dir / f'{tk}.json').is_file())
			self.assertTrue((turns_dir / f'{other}-recovery').is_dir())
			self.assertTrue((turns_dir / f'{other}-orphan.tmp').is_file())
			sym_rec = turns_dir / f'{other}-recovery'
			sym_chk = turns_dir / f'{other}-checkpoint-recovery.json'
			sym_chk.write_text('{}', encoding='utf-8')
			with patch('os.path.islink', side_effect=lambda p: Path(p).name in (sym_rec.name, sym_chk.name)):
				res_sym = TurnSidecarCleaner.cleanup_turn_sidecars(turns_dir, other)
			self.assertEqual({'checkpoint_files': 0, 'recovery_dirs': 0, 'tmp_files': 1}, res_sym)
			self.assertTrue(sym_rec.is_dir())
			self.assertTrue(sym_chk.is_file())
	# @used-by :mod:`unittest`
	def test_02_turn_sidecar_cleaner_prune_expired_respects_ttl_and_protects_open_turns(self) -> None:
		from Df.Harness.Completion.TurnSidecarCleaner import TurnSidecarCleaner
		with tempfile.TemporaryDirectory() as td:
			turns_dir = Path(td).resolve()
			now_ts = 1_800_000_000.0
			old_ts = now_ts - 73.0 * 3600.0
			fresh_ts = now_ts - 71.0 * 3600.0
			tk_open, tk_done, tk_fresh = ('1' * 40, '2' * 40, '3' * 40)
			(turns_dir / f'{tk_open}.json').write_text(json.dumps({'key': tk_open, 'status': 'open'}), encoding='utf-8')
			(turns_dir / f'{tk_done}.json').write_text(json.dumps({'key': tk_done, 'status': 'delivered'}), encoding='utf-8')
			targets = [
				(turns_dir / f'{tk_open}-recovery', True, old_ts),
				(turns_dir / f'{tk_open}-checkpoint-recovery.json', False, old_ts),
				(turns_dir / f'{tk_open}.tmp', False, old_ts),
				(turns_dir / f'{tk_done}-recovery', True, old_ts),
				(turns_dir / f'{tk_done}-checkpoint-recovery.json', False, old_ts),
				(turns_dir / '.stray-orphan.tmp', False, old_ts),
				(turns_dir / f'{tk_fresh}-recovery', True, fresh_ts),
				(turns_dir / 'fresh.tmp', False, fresh_ts),
			]
			for path, is_dir, mtime in targets:
				if is_dir:
					path.mkdir()
				else:
					path.write_text('x', encoding='utf-8')
				os.utime(path, (mtime, mtime))
			removed = TurnSidecarCleaner.prune_expired_sidecars(turns_dir, ttl_hours=72.0, now_ts=now_ts)
			self.assertEqual(sorted([f'{tk_done}-recovery', f'{tk_done}-checkpoint-recovery.json', '.stray-orphan.tmp']), removed)
			self.assertTrue((turns_dir / f'{tk_open}-recovery').is_dir())
			self.assertTrue((turns_dir / f'{tk_open}-checkpoint-recovery.json').is_file())
			self.assertTrue((turns_dir / f'{tk_open}.tmp').is_file())
			self.assertTrue((turns_dir / f'{tk_fresh}-recovery').is_dir())
			self.assertTrue((turns_dir / 'fresh.tmp').is_file())
			self.assertFalse((turns_dir / f'{tk_done}-recovery').exists())
			self.assertFalse((turns_dir / '.stray-orphan.tmp').exists())
	# @used-by :mod:`unittest`
	def test_03_liveness_probe_abandoned_transition_cleans_sidecars_and_keeps_pointer_invariant(self) -> None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.Journal.LivenessProbe import LivenessProbe
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve() / 'proj'
			turns_dir, jdir = (proj / '\ua616/data/turns', proj / '\ua66e')
			turns_dir.mkdir(parents=True)
			jdir.mkdir(parents=True)
			cid1, cid2 = ('22222222-2222-4222-8222-222222222222', '33333333-3333-4333-8333-333333333333')
			tk_ab, tk_old, tk_new = ('a' * 40, 'b' * 40, 'c' * 40)
			for tk, cid in ((tk_ab, cid1), (tk_old, cid2)):
				(turns_dir / f'{tk}.json').write_text(json.dumps({'conversation_id': cid, 'key': tk, 'platform': 'antigravity', 'status': 'open'}), encoding='utf-8')
				(turns_dir / f'{tk}-recovery').mkdir()
				(turns_dir / f'{tk}-checkpoint-recovery.json').write_text('{}', encoding='utf-8')
				(turns_dir / f'{tk}-stale.tmp').write_text('x', encoding='utf-8')
			ActiveTurnPointer.write(turns_dir, cid1, {'canon_root': str(proj), 'role': 'primary', 'turn_key': tk_ab, 'turns_dir': str(turns_dir)})
			ActiveTurnPointer.write(turns_dir, cid2, {'canon_root': str(proj), 'role': 'primary', 'turn_key': tk_new, 'turns_dir': str(turns_dir)})
			LivenessProbe.prune_stale_open_reservations(proj, jdir, folder_fn=lambda _: turns_dir, read_fn=lambda p: json.loads(Path(p).read_text(encoding='utf-8')), candidate_skips={tk_ab: 'idle_pending_uncompleted', tk_old: 'idle_superseded_uncompleted'})
			for tk in (tk_ab, tk_old):
				self.assertEqual('abandoned', json.loads((turns_dir / f'{tk}.json').read_text(encoding='utf-8'))['status'])
				self.assertFalse((turns_dir / f'{tk}-recovery').exists())
				self.assertFalse((turns_dir / f'{tk}-checkpoint-recovery.json').exists())
				self.assertFalse((turns_dir / f'{tk}-stale.tmp').exists())
			self.assertIsNone(ActiveTurnPointer.read(turns_dir, cid1))
			kept = ActiveTurnPointer.read(turns_dir, cid2)
			self.assertIsNotNone(kept)
			self.assertEqual(tk_new, kept['turn_key'])
	# @used-by :mod:`unittest`
	def test_04_journal_reconciler_delivery_cleans_recovery_checkpoint_and_tmp_sidecars(self) -> None:
		from Df.Harness.Completion.JournalReconciler import JournalReconciler
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve() / 'proj'
			turns_dir = proj / '\ua616/data/turns'
			turns_dir.mkdir(parents=True)
			tk = 'd' * 40
			(turns_dir / f'{tk}-recovery').mkdir()
			(turns_dir / f'{tk}-checkpoint-recovery.json').write_text('{}', encoding='utf-8')
			(turns_dir / f'{tk}-atomic.tmp').write_text('tmp', encoding='utf-8')
			native = {'active_turn_id': None, 'conversation_id': '44444444-4444-4444-8444-444444444444', 'platform': 'antigravity', 'primary': True, 'source_file': str(proj / 'tx.jsonl'), 'turns': []}
			rec = JournalReconciler(proj, preloaded_native=native, _ops={'folder': lambda _: turns_dir})
			rec._JournalReconciler__prune_delivered_checkpoint_recovery(tk)
			self.assertFalse((turns_dir / f'{tk}-recovery').exists())
			self.assertFalse((turns_dir / f'{tk}-checkpoint-recovery.json').exists())
			self.assertFalse((turns_dir / f'{tk}-atomic.tmp').exists())
	# @used-by :mod:`unittest`
	def test_05_hook_trace_cache_preserves_model_and_token_meta_without_inflating_plain_rows(self) -> None:
		from Df.Harness.Hook.TraceEventCache import TraceEventCache
		from Df.Harness.lib import hook_trace_cache as htc
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'proj'
			(proj / '\ua616/data/turns').mkdir(parents=True)
			cid = str(uuid.uuid4())
			tpath = base / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
			tpath.parent.mkdir(parents=True)
			rich = {'cache_read_tokens': 8192, 'content': 'Done.', 'created_at': '2026-12-21T10:00:00Z', 'input_tokens': 12000, 'model': 'gemini-4-neon', 'output_tokens': 640, 'step_index': 0, 'thinking_tokens': 320, 'type': 'PLANNER_RESPONSE'}
			plain = {'content': 'ok', 'step_index': 1, 'type': 'GENERIC'}
			tpath.write_text('\n'.join((json.dumps(r) for r in (rich, plain))) + '\n', encoding='utf-8')
			htc.dfh_clear_in_process_trace_cache()
			rows_cold = TraceEventCache(tpath, cwd=proj).run()
			htc.dfh_clear_in_process_trace_cache()
			rows_disk = TraceEventCache(tpath, cwd=proj).run()
			for rows in (rows_cold, rows_disk):
				self.assertEqual(3, len(rows[1]))
				self.assertEqual('Done.', rows[0]['content'])
				self.assertEqual(('gemini-4-neon', 12000, 8192, 640, 320), (rows[0]['model'], rows[0]['input_tokens'], rows[0]['cache_read_tokens'], rows[0]['output_tokens'], rows[0]['thinking_tokens']))
				for key in ('cache_read_tokens', 'input_tokens', 'model', 'output_tokens', 'thinking_tokens'):
					self.assertNotIn(key, rows[1])
	# @used-by :mod:`unittest`
	def test_06_hook_trace_cache_dedups_only_git_committed_blobs_and_retains_bounded_diff(self) -> None:
		from Df.Harness.Hook.TraceEventCache import TraceEventCache
		from Df.Harness.lib import hook_trace_cache as htc
		with tempfile.TemporaryDirectory() as td:
			repo, tpath, idx_path, committed_body, uncommitted_body = _seed_dedup_repo(Path(td).resolve())
			htc.dfh_clear_in_process_trace_cache()
			# 2026-12-25 "Eliminate TracePayloadCompactor git-dedup budget starvation under parallel xdist load": https://github.com/dmitry-ai/harness/issues/919
			clk, real_run = ([], subprocess.run)
			with patch('Df.Harness.Hook.TracePayloadCompactor.time.monotonic', side_effect=lambda: 1000.0 + sum(clk)), patch('subprocess.run', side_effect=lambda *a, **kw: (clk.append(0.14), real_run(*a, **kw))[1]):
				TraceEventCache(tpath, cwd=repo).run()
			saved = json.loads(idx_path.read_text(encoding='utf-8'))
			c0 = saved['rows'][0]['tool_calls'][0]['args']['Content']
			self.assertEqual({'bytes': len(committed_body.encode('utf-8')), 'git_committed': True, 'sha256': hashlib.sha256(committed_body.encode('utf-8')).hexdigest()}, c0)
			c1, c2, c3 = (saved['rows'][1]['tool_calls'][0]['args']['Content'], saved['rows'][2]['tool_calls'][0]['args']['Replacement'], saved['rows'][3]['tool_calls'][0]['args']['Replacement'])
			self.assertFalse(c1['git_committed'])
			self.assertEqual(len(uncommitted_body.encode('utf-8')), c1['bytes'])
			self.assertIn('draft_line_000', c1['unified_diff'])
			self.assertLessEqual(len(c1['unified_diff'].encode('utf-8')), 4096)
			self.assertTrue(c2['git_committed'])
			self.assertNotIn('unified_diff', c2)
			self.assertFalse(c3['git_committed'])
			self.assertIn('+new_000', c3['unified_diff'])
			self.assertLessEqual(len(c3['unified_diff'].encode('utf-8')), 4096)
			self.assertEqual('x = 1\n', saved['rows'][4]['tool_calls'][0]['args']['Content'])
	# @used-by :mod:`unittest`
	def test_07_daemon_quota_client_reuses_daemon_queries_both_rpcs_and_fails_open(self) -> None:
		from Df.Harness.Platform.Antigravity.DaemonQuotaClient import DaemonQuotaClient
		mode: dict[str, object] = {'delay': 0.0, 'kind': 'ok', 'status': 200}
		server, port, seen = _start_quota_server(mode)
		try:
			daemon = {'csrf_token': 'secret-tok', 'http_port': port, 'https_port': None, 'pid': 4242}
			disc_calls = [0]
			# @used-by :meth:`SidecarGcAndQuotaClientTests.test_07_daemon_quota_client_reuses_daemon_queries_both_rpcs_and_fails_open()`
			def _fake_disc(**kw: object) -> None:
				disc_calls[0] += 1
			res = DaemonQuotaClient(daemon=daemon, timeout=0.8, _ops={'discover_live_daemon': _fake_disc}).run()
			self.assertEqual(0, disc_calls[0])
			self.assertIsNotNone(res)
			self.assertEqual(0.84, res['quota_summary']['buckets'][0]['remainingFraction'])
			self.assertEqual('ultra', res['user_status']['plan'])
			self.assertEqual(2, len(seen))
			self.assertTrue(all(('secret-tok' == tok for _, tok in seen)))
			seen.clear()
			mode.update(delay=0.0, kind='bad_json', status=200)
			self.assertIsNone(DaemonQuotaClient(daemon=daemon, timeout=0.4).run())
			seen.clear()
			mode.update(delay=1.5, kind='ok', status=200)
			t0 = time.monotonic()
			slow_res = DaemonQuotaClient(daemon=daemon, timeout=0.3).run()
			elapsed = time.monotonic() - t0
			self.assertIsNone(slow_res)
			self.assertLess(elapsed, 0.75)
			self.assertLessEqual(len(seen), 1)
			self.assertIsNone(DaemonQuotaClient(daemon=None, _ops={'discover_live_daemon': lambda **kw: None}).run())
		finally:
			server.shutdown()
			server.server_close()
	# @used-by :mod:`unittest`
	def test_08_hot_pretool_hook_imports_neither_perf_nor_daemon_quota_client(self) -> None:
		# 2026-12-25 "Short-circuit loose Git blobs in TracePayloadCompactor via O(1) filesystem lookup": https://github.com/dmitry-ai/harness/issues/921
		code = 'import json, sys\nsys.path.insert(0, sys.argv[1])\nimport check_rules_and_server_gate as rg\ndec = rg._evaluate_payload({"toolCall": {"name": "read_file", "args": {"Path": "C:/tmp/demo.py"}}})\nbad = [m for m in sys.modules if m.startswith("Df.Harness.Perf") or "DaemonQuotaClient" in m]\nprint(json.dumps({"decision": dec.get("decision"), "bad": bad}))\n'
		proc = subprocess.run([sys.executable, '-I', '-c', code, str(SCRIPTS.resolve())], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', timeout=30, check=True)
		out = json.loads(proc.stdout)
		self.assertEqual('allow', out['decision'])
		self.assertEqual([], out['bad'])
	# @used-by :mod:`unittest`
	def test_09_hook_trace_cache_cold_vs_warm_consumer_parity_timeout_fail_open_and_target_dedup(self) -> None:
		from Df.Harness.Hook.TraceEventCache import TraceEventCache
		from Df.Harness.Issue.IssueFirstBgScanner import IssueFirstBgScanner
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		from Df.Harness.lib import hook_trace_cache as htc
		with tempfile.TemporaryDirectory() as td:
			repo, tpath, idx_path, _, _ = _seed_dedup_repo(Path(td).resolve())
			htc.dfh_clear_in_process_trace_cache()
			cold_rows = TraceEventCache(tpath, cwd=repo).run()
			cold_tdd = EventsExtractor(tpath, cwd=repo).extract()
			mk_write = lambda step, p, content=None, **kw: {'step': step, 'path': str(p), 'is_str': isinstance(content, str), 'len': len(content) if isinstance(content, str) else None}
			cold_bg = IssueFirstBgScanner(cold_rows, repo, mk_write, lambda *a, **kw: []).extract()
			saved = json.loads(idx_path.read_text(encoding='utf-8'))
			self.assertIsInstance(saved['rows'][3]['tool_calls'][0]['args']['Target'], dict)
			htc.dfh_clear_in_process_trace_cache()
			warm_rows = TraceEventCache(tpath, cwd=repo).run()
			self.assertIsInstance(warm_rows[0]['tool_calls'][0]['args']['Content'], str)
			self.assertIsInstance(warm_rows[3]['tool_calls'][0]['args']['Replacement'], str)
			self.assertIsInstance(warm_rows[3]['tool_calls'][0]['args']['Target'], str)
			self.assertEqual(cold_tdd, EventsExtractor(tpath, cwd=repo).extract())
			self.assertEqual(cold_bg, IssueFirstBgScanner(warm_rows, repo, mk_write, lambda *a, **kw: []).extract())
			idx_path.unlink()
			htc.dfh_clear_in_process_trace_cache()
			with patch('subprocess.run', side_effect=subprocess.TimeoutExpired(['git'], 0.25)):
				# 2026-12-25 "Short-circuit loose Git blobs in TracePayloadCompactor via O(1) filesystem lookup": https://github.com/dmitry-ai/harness/issues/921
				TraceEventCache(tpath, cwd=repo).run()
			self.assertTrue(json.loads(idx_path.read_text(encoding='utf-8'))['rows'][0]['tool_calls'][0]['args']['Content']['git_committed'])
			idx_path.unlink()
			htc.dfh_clear_in_process_trace_cache()
			with patch.object(TracePayloadCompactor, '_TracePayloadCompactor__resolve_objects_dir', return_value=None), patch('subprocess.run', side_effect=subprocess.TimeoutExpired(['git'], 0.25)):
				rows_to = TraceEventCache(tpath, cwd=repo).run()
			self.assertEqual(5, len(rows_to))
			saved_to = json.loads(idx_path.read_text(encoding='utf-8'))
			self.assertFalse(saved_to['rows'][0]['tool_calls'][0]['args']['Content']['git_committed'])
	# @used-by :mod:`unittest`
	def test_10_daemon_quota_client_http_exception_and_sidecar_cleaner_delimiter_and_reconciler_ttl(self) -> None:
		import http.client
		from Df.Harness.Completion.JournalReconciler import JournalReconciler
		from Df.Harness.Completion.TurnSidecarCleaner import TurnSidecarCleaner
		from Df.Harness.Platform.Antigravity.DaemonQuotaClient import DaemonQuotaClient
		with patch('urllib.request.OpenerDirector.open', side_effect=http.client.BadStatusLine('reset')):
			res = DaemonQuotaClient(daemon={'csrf_token': 'x', 'http_port': 12345, 'https_port': None, 'pid': 1}, timeout=0.4).run()
		self.assertIsNone(res)
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve() / 'proj'
			turns_dir = proj / '\ua616/data/turns'
			turns_dir.mkdir(parents=True)
			(turns_dir / 'abc-1.tmp').write_text('drop', encoding='utf-8')
			(turns_dir / 'abcd.tmp').write_text('keep', encoding='utf-8')
			self.assertEqual(1, TurnSidecarCleaner.cleanup_turn_sidecars(turns_dir, 'abc')['tmp_files'])
			self.assertTrue((turns_dir / 'abcd.tmp').is_file())
			expired = turns_dir / ('e' * 40 + '-recovery')
			expired.mkdir()
			old_ts = time.time() - 80.0 * 3600.0
			os.utime(expired, (old_ts, old_ts))
			turn_row = {'aborted': False, 'completed': True, 'completion_step': 2, 'final_step': 2, 'owned': True, 'requests': [{'id': 'r1', 'text': 'hi'}], 'response': 'ok', 'start_step': 1, 'turn_id': 't1'}
			native = {'active_turn_id': None, 'conversation_id': '44444444-4444-4444-8444-444444444444', 'native_backend': str(proj), 'platform': 'antigravity', 'primary': True, 'source_file': str(proj / 'tx.jsonl'), 'turns': [turn_row]}
			rec = JournalReconciler(proj, preloaded_native=native, _ops={'folder': lambda _: turns_dir})
			with patch.object(JournalReconciler, '_JournalReconciler__reconcile_turn', return_value={'status': 'delivered', 'turn_key': 'f' * 40}), patch('Df.Harness.Completion.JournalReconciler.dfh_sync_antigravity_conversation_title'), patch.object(TurnSidecarCleaner, 'prune_expired_sidecars', wraps=TurnSidecarCleaner.prune_expired_sidecars) as spy_prune:
				rec.run()
				self.assertEqual(1, spy_prune.call_count)
			self.assertFalse(expired.exists())
			(turns_dir / 'fresh-stall.json').write_text('{"status": "open"}', encoding='utf-8')
			with patch.object(TurnSidecarCleaner, '_TurnSidecarCleaner__open_turn_keys') as spy_open:
				self.assertEqual([], TurnSidecarCleaner.prune_expired_sidecars(turns_dir))
				self.assertEqual(0, spy_open.call_count)
			from Df.Harness.Hook.TracePayloadCompactor import TracePayloadCompactor
			from Df.Harness.lib import hook_trace_cache as htc
			from Df.Harness.lib.storage import dfh_locked
			idx_p = turns_dir / 'balk-trace-index.json'
			src_p = proj / 'tx.jsonl'
			src_p.write_text('{"step_index":1,"type":"PLANNER_RESPONSE","tool_calls":[{"name":"write_file","args":{"Path":"a.py","Content":"' + ('x' * 700) + '"}}]}\n', encoding='utf-8')
			with dfh_locked(idx_p.with_suffix('.lock'), timeout=1), open(src_p, 'rb') as fh, patch.object(TracePayloadCompactor, 'compact_tool_calls') as spy_cmp:
				htc._save_disk_index(idx_p, fh, str(src_p), src_p.stat().st_size, [{'step_index': 1, 'tool_calls': [{'args': {'Content': 'x' * 700, 'Path': 'a.py'}, 'name': 'write_file'}], 'type': 'PLANNER_RESPONSE'}])
				self.assertEqual(0, spy_cmp.call_count)
if '__main__' == __name__:
	unittest.main()