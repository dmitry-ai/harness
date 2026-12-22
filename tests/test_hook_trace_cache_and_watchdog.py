# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Add incremental transcript event cache and single-process hook watchdog":
# https://github.com/dmitry-ai/harness/issues/356
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from unittest.mock import patch
import builtins
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
import uuid
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
from agent_tools import hook_runtime, issue_first_gate, tdd_gate
from agent_tools.gates import run_pre_tool_gates
# 2026-12-01 "Use LazyTranscriptRowProxy with byte-range content loading for trace-index": https://github.com/dmitry-ai/harness/issues/490
# @used-by :meth:`HookTraceCacheAndWatchdogTests.test_large_multi_megabyte_transcript_bounded_index_and_fast_append()`
def _build_large_transcript(tpath: Path, repo: Path, target_bytes: int) -> int:
	issue_out = 'Command exited with code 0.\n' + json.dumps({'ok': True, 'action': 'fetch', 'repo': 'acme/demo', 'number': 9, 'state': 'open', 'html_url': 'https://github.com/acme/demo/issues/9', 'verified': True}) + '\n'
	lines = [
		json.dumps({'step_index': 0, 'type': 'USER_INPUT', 'content': 'Fix https://github.com/acme/demo/issues/9'}, ensure_ascii=False) + '\n',
		json.dumps({'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python scripts/df_github_issue.py fetch --repo acme/demo --issue 9'}}]}, ensure_ascii=False) + '\n',
		json.dumps({'step_index': 2, 'type': 'GENERIC', 'content': issue_out}, ensure_ascii=False) + '\n',
	]
	blob = ('read output line ' + ('z' * 120) + '\n') * 120
	total = sum((len(x.encode('utf-8')) for x in lines))
	step = 3
	while total < target_bytes:
		p_ln = json.dumps({'step_index': step, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'read_file', 'args': {'Path': str(repo / 'app.py')}}]}, ensure_ascii=False) + '\n'
		g_ln = json.dumps({'step_index': step + 1, 'type': 'GENERIC', 'content': blob}, ensure_ascii=False) + '\n'
		lines.extend((p_ln, g_ln))
		total += len(p_ln.encode('utf-8')) + len(g_ln.encode('utf-8'))
		step += 2
	tpath.parent.mkdir(parents=True, exist_ok=True)
	tpath.write_text(''.join(lines), encoding='utf-8')
	return len(lines)
# 2026-12-01 "Use LazyTranscriptRowProxy with byte-range content loading for trace-index": https://github.com/dmitry-ai/harness/issues/490
# @used-by :meth:`HookTraceCacheAndWatchdogTests.test_lazy_proxy_clients_accept_mapping_and_skip_read_file_hydration()`
def _build_multiturn_lazy_rows(repo: Path) -> list[dict]:
	sub_cid = '11111111-2222-3333-4444-555555555555'
	issue_json = json.dumps({'ok': True, 'action': 'create', 'repo': 'acme/demo', 'number': 7, 'state': 'open', 'html_url': 'https://github.com/acme/demo/issues/7', 'verified': True})
	test_file = repo / 'tests/test_x.py'
	rows = [
		{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Turn 1 check'},
		{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'invoke_subagent', 'args': {'Role': 'Audit'}}]},
		{'step_index': 2, 'type': 'GENERIC', 'content': f'<SYSTEM_MESSAGE>[Message] timestamp=2026-12-01T00:00:00Z sender={sub_cid} content=done</SYSTEM_MESSAGE>'},
		{'step_index': 3, 'type': 'PLANNER_RESPONSE', 'content': 'Turn 1 finished cleanly.'},
		{'step_index': 4, 'type': 'USER_INPUT', 'content': 'Fix app now'},
		{'step_index': 5, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python scripts/df_github_issue.py create --repo acme/demo --title "Bug" --body-file b.md'}}]},
		{'step_index': 6, 'type': 'GENERIC', 'content': f'Command exited with code 0.\n\nCommand output:\n{issue_json}\n'},
	]
	step = 7
	for idx in range(8):
		rows.append({'step_index': step, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'read_file', 'args': {'Path': str(repo / f'src/f{idx}.py')}}]})
		rows.append({'step_index': step + 1, 'type': 'GENERIC', 'content': f'file-body-{idx}-' + ('q' * 2048)})
		step += 2
	rows.extend([
		{'step_index': step, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(test_file), 'Content': 'def test_x(): assert False\n'}}]},
		{'step_index': step + 1, 'type': 'GENERIC', 'content': 'Created file.'},
		{'step_index': step + 2, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': f'python -m unittest "{test_file}"'}}]},
		{'step_index': step + 3, 'type': 'GENERIC', 'content': 'Command exited with code 1.\nFAIL\n'},
	])
	return rows
# @used-by :meth:`HookTraceCacheAndWatchdogTests.test_in_process_cache_shares_single_disk_read_across_pre_tool_gates()`
# @used-by :meth:`HookTraceCacheAndWatchdogTests.test_large_multi_megabyte_transcript_bounded_index_and_fast_append()`
# @used-by :meth:`HookTraceCacheAndWatchdogTests.test_lazy_proxy_clients_accept_mapping_and_skip_read_file_hydration()`
def _init_github_repo(repo: Path) -> None:
	repo.mkdir(parents=True, exist_ok=True)
	subprocess.run(['git', '--no-optional-locks', 'init', str(repo)], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
	subprocess.run(['git', '--no-optional-locks', '-C', str(repo), 'remote', 'add', 'origin', 'https://github.com/acme/demo.git'], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
# @used-by :meth:`HookTraceCacheAndWatchdogTests.test_single_process_watchdog_and_hung_timeout_lkg_fallback()`
def _is_pid_alive(pid: int) -> bool:
	r = False
	if 0 < pid:
		if 'nt' == os.name:
			import ctypes
			h = ctypes.windll.kernel32.OpenProcess(0x100000, False, pid)
			if h:
				code = ctypes.windll.kernel32.WaitForSingleObject(h, 0)
				ctypes.windll.kernel32.CloseHandle(h)
				r = 0 != code
		else:
			try:
				os.kill(pid, 0)
				r = True
			except OSError:
				r = False
	return r
# @used-by :meth:`HookTraceCacheAndWatchdogTests.test_concurrent_save_disk_index_balks_when_sidecar_lock_busy()`
# @used-by :meth:`HookTraceCacheAndWatchdogTests.test_concurrent_subprocesses_trace_event_cache_share_lock_cleanly()`
# @used-by :meth:`HookTraceCacheAndWatchdogTests.test_in_process_cache_shares_single_disk_read_across_pre_tool_gates()`
# @used-by :meth:`HookTraceCacheAndWatchdogTests.test_incremental_disk_cache_appends_and_invalidation()`
# @used-by :meth:`HookTraceCacheAndWatchdogTests.test_lazy_proxy_clients_accept_mapping_and_skip_read_file_hydration()`
# @used-by :meth:`HookTraceCacheAndWatchdogTests.test_lazy_proxy_truncation_safety_and_legacy_v1_invalidation()`
# @used-by :meth:`HookTraceCacheAndWatchdogTests.test_lazy_proxy_v2_index_memoization_and_null_content()`
# @used-by :meth:`HookTraceCacheAndWatchdogTests.test_untracked_dir_skips_disk_index_and_stays_in_process_only()`
def _write_jsonl(path: Path, rows: list[dict]) -> None:
	path.parent.mkdir(parents=True, exist_ok=True)
	path.write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in rows)), encoding='utf-8')
# @used-by :mod:`unittest`
class HookTraceCacheAndWatchdogTests(unittest.TestCase):
	# 2026-12-01 "Protect trace-index writes with non-blocking try-lock balking": https://github.com/dmitry-ai/harness/issues/489
	# @used-by :mod:`unittest`
	def test_concurrent_save_disk_index_balks_when_sidecar_lock_busy(self) -> None:
		from Df.Harness.lib import hook_trace_cache as htc
		from Df.Harness.lib.storage import dfh_locked
		from agent_tools import trace_event_cache
		trace_event_cache.clear_in_process_trace_cache()
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'proj'
			turns_dir = proj / '\ua616/data/turns'
			turns_dir.mkdir(parents=True)
			cid = str(uuid.uuid4())
			tpath = base / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
			row0 = {'step_index': 0, 'type': 'USER_INPUT', 'content': 'Fix lock'}
			row1 = {'step_index': 1, 'type': 'GENERIC', 'content': 'Step 1'}
			_write_jsonl(tpath, [row0, row1])
			rows_init = trace_event_cache.load_transcript_rows_cached(tpath, cwd=proj)
			self.assertEqual([row0, row1], rows_init)
			idx_path = turns_dir / f'{cid}-trace-index.json'
			lock_path = idx_path.with_suffix('.lock')
			before_bytes = idx_path.read_bytes()
			row2 = {'step_index': 2, 'type': 'GENERIC', 'content': 'Step 2'}
			with tpath.open('a', encoding='utf-8') as fh:
				fh.write(json.dumps(row2, ensure_ascii=False) + '\n')
			trace_event_cache.clear_in_process_trace_cache()
			with dfh_locked(lock_path):
				with patch.object(htc, '_read_slice_sha256', wraps=htc._read_slice_sha256) as spy_hash, patch.object(htc, 'dfh_replace_bytes', side_effect=AssertionError('must balk on busy lock')):
					t0 = time.perf_counter()
					rows_busy, st_busy = trace_event_cache.load_transcript_rows_cached(tpath, cwd=proj, return_stats=True)
					elapsed = time.perf_counter() - t0
			self.assertLess(elapsed, 0.5)
			self.assertTrue(st_busy['cache_hit'])
			self.assertEqual([row0, row1, row2], rows_busy)
			self.assertEqual(2, spy_hash.call_count)
			self.assertEqual(before_bytes, idx_path.read_bytes())
			trace_event_cache.clear_in_process_trace_cache()
			rows_after = trace_event_cache.load_transcript_rows_cached(tpath, cwd=proj)
			self.assertEqual([row0, row1, row2], rows_after)
			# 2026-12-22 "Eliminate quadratic PreToolUse trace indexing via append-only journal and shared span reader": https://github.com/dmitry-ai/harness/issues/835
			from Df.Harness.Hook.TraceStepJournal import TraceStepJournal
			self.assertTrue(TraceStepJournal.journal_path(idx_path).is_file())
			self.assertEqual([], hook_runtime.iter_turn_state_files(turns_dir))
	# 2026-12-01 "Protect trace-index writes with non-blocking try-lock balking": https://github.com/dmitry-ai/harness/issues/489
	# @used-by :mod:`unittest`
	def test_concurrent_subprocesses_trace_event_cache_share_lock_cleanly(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'proj'
			turns_dir = proj / '\ua616/data/turns'
			turns_dir.mkdir(parents=True)
			cid = str(uuid.uuid4())
			tpath = base / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
			rows = [{'step_index': i, 'type': 'USER_INPUT' if 0 == i else 'GENERIC', 'content': f'payload-{i}-' + ('x' * 512)} for i in range(120)]
			_write_jsonl(tpath, rows)
			worker = (
				'import json, pathlib, sys\n'
				'sys.path.insert(0, sys.argv[1])\n'
				'from Df.Harness.Hook.TraceEventCache import TraceEventCache\n'
				'res = TraceEventCache(pathlib.Path(sys.argv[2]), cwd=pathlib.Path(sys.argv[3])).run()\n'
				'print(json.dumps({"count": len(res), "last": res[-1]["step_index"]}))\n'
			)
			cmd = [sys.executable, '-I', '-c', worker, str(SCRIPTS), str(tpath), str(proj)]
			procs = [subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8') for _ in range(3)]
			for proc in procs:
				out, err = proc.communicate(timeout=15)
				self.assertEqual(0, proc.returncode, err)
				parsed = json.loads(out)
				self.assertEqual(120, parsed['count'])
				self.assertEqual(119, parsed['last'])
			idx_path = turns_dir / f'{cid}-trace-index.json'
			self.assertTrue(idx_path.is_file())
			self.assertEqual(120, len(json.loads(idx_path.read_text(encoding='utf-8'))['rows']))
	# @used-by :mod:`unittest`
	def test_in_process_cache_shares_single_disk_read_across_pre_tool_gates(self) -> None:
		from agent_tools import trace_event_cache
		trace_event_cache.clear_in_process_trace_cache()
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'proj'
			(proj / '\ua616/data/turns').mkdir(parents=True)
			repo = proj / 'code'
			_init_github_repo(repo)
			(repo / 'tests').mkdir()
			(repo / 'tests/test_x.py').write_text('def test_x(): assert True\n', encoding='utf-8')
			cid = str(uuid.uuid4())
			tpath = base / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
			rows = [
				{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Fix app'},
				{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python scripts/df_github_issue.py create --repo acme/demo --title "Bug" --body-file b.md'}}]},
				{'step_index': 2, 'type': 'GENERIC', 'content': 'Command exited with code 0.\n\nCommand output:\n' + json.dumps({'ok': True, 'action': 'create', 'repo': 'acme/demo', 'number': 7, 'state': 'open', 'html_url': 'https://github.com/acme/demo/issues/7', 'verified': True}) + '\n'},
			]
			_write_jsonl(tpath, rows)
			target_key = os.path.normcase(str(tpath.resolve()))
			opens = {'count': 0}
			real_open = builtins.open
			# @used-by :meth:`HookTraceCacheAndWatchdogTests.test_in_process_cache_shares_single_disk_read_across_pre_tool_gates()`
			def _counting_open(file, *args, **kwargs):
				try:
					if os.path.normcase(str(Path(file).resolve())) == target_key:
						opens['count'] += 1
				except (OSError, TypeError, ValueError):
					pass
				return real_open(file, *args, **kwargs)
			with patch('builtins.open', side_effect=_counting_open):
				dec = run_pre_tool_gates('write_file', {'Path': str(repo / 'tests/test_new.py'), 'Content': '# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# "Bug": https://github.com/acme/demo/issues/7\n# @used-by :mod:`unittest`\ndef test_ok() -> None:\n\tassert True\n'}, {'cwd': str(proj), 'transcriptPath': str(tpath)})
				issue_first_gate.extract_antigravity_issue_first_events(tpath, cwd=proj)
				tdd_gate.extract_antigravity_tdd_events(tpath, cwd=proj)
			self.assertEqual('allow', dec['decision'], dec)
			self.assertEqual(1, opens['count'])
	# @used-by :mod:`unittest`
	def test_incremental_disk_cache_appends_and_invalidation(self) -> None:
		from agent_tools import trace_event_cache
		trace_event_cache.clear_in_process_trace_cache()
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'proj'
			turns_dir = proj / '\ua616/data/turns'
			turns_dir.mkdir(parents=True)
			cid = str(uuid.uuid4())
			tpath = base / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
			row0 = {'step_index': 0, 'type': 'USER_INPUT', 'content': 'Fix issue #10'}
			row1 = {'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(proj / 'tests/test_a.py')}}]}
			_write_jsonl(tpath, [row0, row1])
			rows1, st1 = trace_event_cache.load_transcript_rows_cached(tpath, cwd=proj, return_stats=True)
			self.assertTrue((turns_dir / f'{cid}-trace-index.json').is_file())
			self.assertFalse(st1['cache_hit'])
			self.assertEqual([row0, row1], rows1)
			self.assertEqual([], hook_runtime.iter_turn_state_files(turns_dir))
			row2 = {'step_index': 2, 'type': 'GENERIC', 'content': 'Created file.'}
			with tpath.open('a', encoding='utf-8') as fh:
				fh.write(json.dumps(row2, ensure_ascii=False) + '\n')
			trace_event_cache.clear_in_process_trace_cache()
			rows2, st2 = trace_event_cache.load_transcript_rows_cached(tpath, cwd=proj, return_stats=True)
			self.assertTrue(st2['cache_hit'])
			self.assertGreater(st2['parsed_bytes'], 0)
			self.assertLess(st2['parsed_bytes'], st2['total_bytes'])
			self.assertEqual([row0, row1, row2], rows2)
			row_rw = {'step_index': 0, 'type': 'USER_INPUT', 'content': 'Fix issue #99'}
			_write_jsonl(tpath, [row_rw, row1, row2])
			trace_event_cache.clear_in_process_trace_cache()
			rows_rw, st_rw = trace_event_cache.load_transcript_rows_cached(tpath, cwd=proj, return_stats=True)
			self.assertFalse(st_rw['cache_hit'])
			self.assertEqual([row_rw, row1, row2], rows_rw)
			row_trunc = {'step_index': 0, 'type': 'USER_INPUT', 'content': 'Reset'}
			_write_jsonl(tpath, [row_trunc])
			trace_event_cache.clear_in_process_trace_cache()
			rows3, st3 = trace_event_cache.load_transcript_rows_cached(tpath, cwd=proj, return_stats=True)
			self.assertFalse(st3['cache_hit'])
			self.assertEqual([row_trunc], rows3)
	# 2026-12-01 "Use LazyTranscriptRowProxy with byte-range content loading for trace-index": https://github.com/dmitry-ai/harness/issues/490
	# @used-by :mod:`unittest`
	def test_large_multi_megabyte_transcript_bounded_index_and_fast_append(self) -> None:
		from agent_tools import trace_event_cache
		trace_event_cache.clear_in_process_trace_cache()
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'proj'
			turns_dir = proj / '\ua616/data/turns'
			turns_dir.mkdir(parents=True)
			repo = proj / 'code'
			_init_github_repo(repo)
			cid = str(uuid.uuid4())
			tpath = base / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
			n_init = _build_large_transcript(tpath, repo, 8_200_000)
			self.assertGreaterEqual(tpath.stat().st_size, 8_200_000)
			rows1, st1 = trace_event_cache.load_transcript_rows_cached(tpath, cwd=proj, return_stats=True)
			self.assertFalse(st1['cache_hit'])
			self.assertEqual(n_init, len(rows1))
			idx_path = turns_dir / f'{cid}-trace-index.json'
			self.assertLess(idx_path.stat().st_size, 512_000)
			added = [
				{'step_index': n_init, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(repo / 'tests/test_a.py')}}]},
				{'step_index': n_init + 1, 'type': 'GENERIC', 'content': 'Created file.'},
			]
			with tpath.open('a', encoding='utf-8') as fh:
				for row in added:
					fh.write(json.dumps(row, ensure_ascii=False) + '\n')
			trace_event_cache.clear_in_process_trace_cache()
			t0 = time.perf_counter()
			rows2, st2 = trace_event_cache.load_transcript_rows_cached(tpath, cwd=proj, return_stats=True)
			if_events, reqs = issue_first_gate.extract_antigravity_issue_first_events(tpath, cwd=proj)
			tdd_events = tdd_gate.extract_antigravity_tdd_events(tpath, cwd=proj)
			elapsed = time.perf_counter() - t0
			self.assertTrue(st2['cache_hit'])
			self.assertLess(st2['parsed_bytes'], 4096)
			self.assertEqual(n_init + 2, len(rows2))
			self.assertLess(elapsed, 2.0)
			self.assertEqual(1, len(reqs))
			self.assertTrue(any(('issue_action' == e.get('kind') for e in if_events)))
			self.assertTrue(any(('file_write' == e.get('kind') for e in tdd_events)))
	# 2026-12-01 "Use LazyTranscriptRowProxy with byte-range content loading for trace-index": https://github.com/dmitry-ai/harness/issues/490
	# @used-by :mod:`unittest`
	def test_lazy_proxy_clients_accept_mapping_and_skip_read_file_hydration(self) -> None:
		from Df.Harness.Hook.LazyTranscriptRowProxy import LazyTranscriptRowProxy
		from agent_tools import trace_event_cache
		trace_event_cache.clear_in_process_trace_cache()
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'proj'
			(proj / '\ua616/data/turns').mkdir(parents=True)
			repo = proj / 'code'
			_init_github_repo(repo)
			(repo / 'tests').mkdir()
			(repo / 'tests/test_x.py').write_text('def test_x(): assert False\n', encoding='utf-8')
			cid = str(uuid.uuid4())
			tpath = base / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
			_write_jsonl(tpath, _build_multiturn_lazy_rows(repo))
			trace_event_cache.load_transcript_rows_cached(tpath, cwd=proj)
			trace_event_cache.clear_in_process_trace_cache()
			dec = run_pre_tool_gates('write_file', {'Path': str(repo / 'src/app.py'), 'Content': '# 2026-12-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# "Bug": https://github.com/acme/demo/issues/7\nX = 1\n'}, {'cwd': str(proj), 'transcriptPath': str(tpath)})
			self.assertEqual('allow', dec['decision'], dec)
			if_events, reqs = issue_first_gate.extract_antigravity_issue_first_events(tpath, cwd=proj)
			tdd_events = tdd_gate.extract_antigravity_tdd_events(tpath, cwd=proj)
			self.assertEqual('Fix app now', reqs[0]['text'])
			self.assertTrue(any(('issue_action' == e.get('kind') and 7 == e.get('number') for e in if_events)))
			self.assertEqual(['command', 'file_write', 'command'], [e['kind'] for e in tdd_events])
			cached_rows = trace_event_cache.load_transcript_rows_cached(tpath, cwd=proj)
			read_generics = [cached_rows[i] for i in range(8, 24, 2)]
			self.assertTrue(all((isinstance(r, LazyTranscriptRowProxy) for r in read_generics)))
			self.assertTrue(all((not r.is_hydrated for r in read_generics)))
	# 2026-12-01 "Use LazyTranscriptRowProxy with byte-range content loading for trace-index": https://github.com/dmitry-ai/harness/issues/490
	# @used-by :mod:`unittest`
	def test_lazy_proxy_truncation_safety_and_legacy_v1_invalidation(self) -> None:
		from agent_tools import trace_event_cache
		trace_event_cache.clear_in_process_trace_cache()
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'proj'
			turns_dir = proj / '\ua616/data/turns'
			turns_dir.mkdir(parents=True)
			cid = str(uuid.uuid4())
			tpath = base / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
			row0 = {'step_index': 0, 'type': 'USER_INPUT', 'content': 'Keep safe'}
			row1 = {'step_index': 1, 'type': 'GENERIC', 'content': 'Z' * 4096}
			_write_jsonl(tpath, [row0, row1])
			trace_event_cache.load_transcript_rows_cached(tpath, cwd=proj)
			idx_path = turns_dir / f'{cid}-trace-index.json'
			saved = json.loads(idx_path.read_text(encoding='utf-8'))
			trace_event_cache.clear_in_process_trace_cache()
			rows_hit, st_hit = trace_event_cache.load_transcript_rows_cached(tpath, cwd=proj, return_stats=True)
			self.assertTrue(st_hit['cache_hit'])
			tpath.write_bytes(b'{broken')
			self.assertIsNone(rows_hit[1]['content'])
			_write_jsonl(tpath, [row0])
			idx_path.write_text(json.dumps({**saved, 'version': 1}), encoding='utf-8')
			trace_event_cache.clear_in_process_trace_cache()
			rows_v1, st_v1 = trace_event_cache.load_transcript_rows_cached(tpath, cwd=proj, return_stats=True)
			self.assertFalse(st_v1['cache_hit'])
			self.assertEqual([row0], rows_v1)
			self.assertEqual(2, json.loads(idx_path.read_text(encoding='utf-8'))['version'])
	# 2026-12-01 "Use LazyTranscriptRowProxy with byte-range content loading for trace-index": https://github.com/dmitry-ai/harness/issues/490
	# @used-by :mod:`unittest`
	def test_lazy_proxy_v2_index_memoization_and_null_content(self) -> None:
		from Df.Harness.Hook.LazyTranscriptRowProxy import LazyTranscriptRowProxy
		from agent_tools import trace_event_cache
		trace_event_cache.clear_in_process_trace_cache()
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'proj'
			turns_dir = proj / '\ua616/data/turns'
			turns_dir.mkdir(parents=True)
			cid = str(uuid.uuid4())
			tpath = base / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
			row0 = {'step_index': 0, 'type': 'USER_INPUT', 'content': 'Привет \ua616'}
			row1 = {'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'read_file', 'args': {'Path': 'a.py'}}]}
			row2 = {'step_index': 2, 'type': 'GENERIC', 'content': None}
			row3 = {'step_index': 3, 'type': 'GENERIC', 'content': 'X' * 4096}
			_write_jsonl(tpath, [row0, row1, row2, row3])
			rows1, st1 = trace_event_cache.load_transcript_rows_cached(tpath, cwd=proj, return_stats=True)
			self.assertFalse(st1['cache_hit'])
			self.assertTrue(all((isinstance(r, (LazyTranscriptRowProxy, Mapping)) and r.is_hydrated for r in rows1)))
			self.assertEqual([row0, row1, row2, row3], rows1)
			saved = json.loads((turns_dir / f'{cid}-trace-index.json').read_text(encoding='utf-8'))
			self.assertEqual(2, saved['version'])
			self.assertTrue(all(('content' not in e and 'line_offset' in e and 'line_len' in e for e in saved['rows'])))
			trace_event_cache.clear_in_process_trace_cache()
			rows2, st2 = trace_event_cache.load_transcript_rows_cached(tpath, cwd=proj, return_stats=True)
			self.assertTrue(st2['cache_hit'])
			self.assertTrue(rows2[1].is_hydrated and ('content' not in rows2[1]) and (None is rows2[1].get('content')))
			self.assertEqual((3, 3), (len(rows2[1]), len(rows2[3])))
			self.assertTrue(('content' in rows2[3]) and (not rows2[3].is_hydrated))
			target_key = os.path.normcase(str(tpath.resolve()))
			opens = {'count': 0}
			real_open = builtins.open
			# @used-by :meth:`HookTraceCacheAndWatchdogTests.test_lazy_proxy_v2_index_memoization_and_null_content()`
			def _count_open(file, *args, **kwargs):
				if os.path.normcase(str(Path(file).resolve())) == target_key:
					opens['count'] += 1
				return real_open(file, *args, **kwargs)
			with patch('builtins.open', side_effect=_count_open):
				self.assertIsNone(rows2[2]['content'])
				self.assertIsNone(rows2[2]['content'])
				self.assertEqual('Привет \ua616', rows2[0]['content'])
			self.assertEqual(2, opens['count'])
	# @used-by :mod:`unittest`
	def test_single_process_watchdog_and_hung_timeout_lkg_fallback(self) -> None:
		from test_hook_runner_watchdog import _seed_two_releases
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			_, store, runner, sha1, sha2 = _seed_two_releases(base)
			info_file = base / 'fast_pid.json'
			fast_src = f'import json, os, pathlib, sys\nsys.stdin.read()\npathlib.Path({str(info_file)!r}).write_text(json.dumps({{"pid": os.getpid(), "ppid": os.getppid()}}), encoding="utf-8")\nsys.stdout.write(json.dumps({{"decision": "allow"}}))\n'
			(store / 'releases' / sha2 / 'scripts/check_markdown_slop.py').write_text(fast_src, encoding='utf-8')
			proc = subprocess.Popen([sys.executable, str(runner), 'check_markdown_slop.py'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8')
			out, err = proc.communicate(input='{}', timeout=10)
			self.assertEqual(0, proc.returncode, err)
			self.assertEqual('allow', json.loads(out)['decision'])
			info = json.loads(info_file.read_text(encoding='utf-8'))
			self.assertEqual(proc.pid, info['pid'])
			self.assertEqual(os.getpid(), info['ppid'])
			hung_file = base / 'hung.pid'
			(store / 'releases' / sha2 / 'scripts/check_markdown_slop.py').write_text(f'import os, pathlib, time\npathlib.Path({str(hung_file)!r}).write_text(str(os.getpid()), encoding="utf-8")\ntime.sleep(30.0)\n', encoding='utf-8')
			env = {**os.environ, 'HARNESS_HOOK_WATCHDOG_SECONDS': '0.5'}
			hproc = subprocess.run([sys.executable, str(runner), 'check_markdown_slop.py'], input='{}', text=True, encoding='utf-8', capture_output=True, env=env, timeout=10, check=False)
			# 2026-12-21 "Stage runtime snapshot before ff-merge and unify launcher watchdog": https://github.com/dmitry-ai/harness/issues/801
			# 2026-12-22 "Implement event-typed fail-closed watchdog timeout policy in hook runner": https://github.com/dmitry-ai/harness/issues/837
			self.assertEqual(0, hproc.returncode, hproc.stderr)
			self.assertEqual('deny', json.loads(hproc.stdout)['decision'])
			hung_pid = int(hung_file.read_text(encoding='utf-8').strip())
			time.sleep(0.1)
			self.assertFalse(_is_pid_alive(hung_pid))
			fb_text = (store / 'fallback.log').read_text(encoding='utf-8')
			self.assertIn('TimeoutError', fb_text)
			self.assertIn(sha1, fb_text)
	# @used-by :mod:`unittest`
	def test_untracked_dir_skips_disk_index_and_stays_in_process_only(self) -> None:
		from agent_tools import trace_event_cache
		trace_event_cache.clear_in_process_trace_cache()
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			untracked = base / 'plain_workspace'
			untracked.mkdir()
			tpath = base / 'transcript.jsonl'
			full_sib = base / 'transcript_full.jsonl'
			row0 = {'step_index': 0, 'type': 'USER_INPUT', 'content': 'Hello'}
			_write_jsonl(tpath, [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Compact'}])
			_write_jsonl(full_sib, [row0])
			rows, stats = trace_event_cache.load_transcript_rows_cached(tpath, cwd=untracked, return_stats=True)
			self.assertIsNone(stats['index_path'])
			self.assertEqual([row0], rows)
			self.assertEqual([], list(untracked.rglob('*')))
	# @used-by :mod:`unittest`
	def test_origin_repo_slug_skips_git_subprocess_for_local_repo_without_origin(self) -> None:
		from agent_tools.issues import repo_locator
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve() / 'local_only'
			(repo / '.git').mkdir(parents=True)
			(repo / '.git/config').write_text('[core]\n\trepositoryformatversion = 0\n\tfilemode = false\n[user]\n\tname = T\n', encoding='utf-8')
			with patch.object(repo_locator, 'run_git_read', side_effect=AssertionError('git remote spawn should be skipped')):
				self.assertIsNone(repo_locator.origin_repo_slug(repo))
if '__main__' == __name__:
	unittest.main()
