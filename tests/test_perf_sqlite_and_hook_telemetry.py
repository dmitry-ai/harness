# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_ALLOW_STUB = 'import json, sys\nsys.stdin.read()\nsys.stdout.write(json.dumps({"decision": "allow"}))\n'
_INJECT_STUB = 'import json, sys\nsys.stdin.read()\nsys.stdout.write(json.dumps({"injectSteps": [{"text": "ok"}]}))\n'
_RULES_STUB = 'import json, sys\ndata = json.loads(sys.stdin.read() or "{}")\nact = "deny" if "BAD" in json.dumps(data) else "allow"\nsys.stdout.write(json.dumps({"decision": act}))\n'
# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
# @used-by :func:`_pb_step_meta()`
def _pb_hook_decision(decision: str, reason: str='') -> bytes:
	raw = _pb_len_field(4, decision.encode('utf-8'))
	if reason:
		raw += _pb_len_field(5, reason.encode('utf-8'))
	return raw
# @used-by :func:`_pb_hook_decision()`
# @used-by :func:`_pb_status_entry()`
# @used-by :func:`_pb_step_meta()`
# @used-by :func:`_seed_sandbox_like_db()`
def _pb_len_field(field_no: int, payload: bytes) -> bytes:
	return _pb_varint((field_no << 3) | 2) + _pb_varint(len(payload)) + payload
# @used-by :func:`_pb_step_meta()`
def _pb_status_entry(status_code: int, secs: int, nanos: int) -> bytes:
	inner = _pb_varint_field(1, status_code) + _pb_len_field(2, _pb_ts(secs, nanos))
	return _pb_len_field(1, inner)
# @used-by :func:`_seed_sandbox_like_db()`
def _pb_step_meta(*, created: tuple[int, int] | None=None, started: tuple[int, int] | None=None, completed: tuple[int, int] | None=None, done_status_ts: tuple[int, int] | None=None, hook_decisions: list[tuple[str, str]] | None=None) -> bytes:
	chunks: list[bytes] = []
	if None is not created:
		chunks.append(_pb_len_field(1, _pb_ts(*created)))
	if None is not started:
		chunks.append(_pb_len_field(6, _pb_ts(*started)))
	if None is not completed:
		chunks.append(_pb_len_field(8, _pb_ts(*completed)))
	if None is not done_status_ts:
		chunks.append(_pb_len_field(26, _pb_status_entry(3, *done_status_ts)))
	for dec, reason in hook_decisions or ():
		chunks.append(_pb_len_field(34, _pb_hook_decision(dec, reason)))
	return b''.join(chunks)
# @used-by :func:`_pb_status_entry()`
# @used-by :func:`_pb_step_meta()`
def _pb_ts(secs: int, nanos: int) -> bytes:
	return _pb_varint_field(1, secs) + _pb_varint_field(2, nanos)
# @used-by :func:`_pb_len_field()`
# @used-by :func:`_pb_varint_field()`
def _pb_varint(val: int) -> bytes:
	out = bytearray()
	n = int(val)
	while True:
		b = n & 0x7F
		n >>= 7
		if n:
			out.append(b | 0x80)
		else:
			out.append(b)
			break
	return bytes(out)
# @used-by :func:`_pb_status_entry()`
# @used-by :func:`_pb_ts()`
def _pb_varint_field(field_no: int, val: int) -> bytes:
	return _pb_varint((field_no << 3) | 0) + _pb_varint(val)
# @used-by :meth:`PerfSqliteAndHookTelemetryTests.test_04_timesheet_builder_joins_sqlite_milliseconds_and_hook_timings_including_post_reply_stop()`
# @used-by :meth:`PerfSqliteAndHookTelemetryTests.test_05_journal_reconciler_records_delivery_timing_without_mutating_journal_markdown()`
def _seed_ag_backend(base: Path, cid: str, proj: Path | None=None) -> tuple[Path, Path, Path, Path]:
	backend = base / 'ag_backend'
	summary_db = backend / 'conversation_summaries.db'
	summary_db.parent.mkdir(parents=True, exist_ok=True)
	ws_uri = proj.resolve().as_uri() if None is not proj else 'file:///C:/work/sandbox'
	with closing(sqlite3.connect(str(summary_db))) as conn:
		conn.execute('CREATE TABLE conversation_summaries (conversation_id TEXT PRIMARY KEY, parent_conversation_id TEXT, status TEXT, not_fully_idle INTEGER, killed INTEGER, last_user_input_step_index INTEGER, last_user_input_time TEXT, last_modified_time TEXT, workspace_uris TEXT)')
		conn.execute('INSERT INTO conversation_summaries VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)', (cid, '', 'CASCADE_RUN_STATUS_IDLE', 0, 0, 0, '2026-12-06 15:51:37.5549484+00:00', '2026-12-06 15:52:15.5270094+00:00', json.dumps([ws_uri])))
		conn.commit()
	conv_db = _seed_sandbox_like_db(backend / 'conversations' / f'{cid}.db')
	trace_path = backend / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
	trace_path.parent.mkdir(parents=True, exist_ok=True)
	t_rows = [
		{'step_index': 0, 'type': 'USER_INPUT', 'created_at': '2026-12-06T15:51:37Z', 'content': '4879 * 3589 = ?'},
		{'step_index': 2, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-06T15:51:39Z', 'model': 'gemini-4-hydrogen-low', 'input_tokens': 1000, 'cache_read_tokens': 0, 'output_tokens': 50, 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python -c "print(4879 * 3589)"'}}]},
		{'step_index': 3, 'type': 'GENERIC', 'created_at': '2026-12-06T15:51:41Z', 'content': 'Created At: 2026-12-06T18:51:42+03:00\nCompleted At: 2026-12-06T18:51:43+03:00\n17510731'},
		{'step_index': 5, 'type': 'GENERIC', 'created_at': '2026-12-06T15:51:46Z', 'content': 'Created At: 2026-12-06T18:51:47+03:00\nCompleted At: 2026-12-06T18:51:48+03:00\nWrote file.'},
		{'step_index': 12, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-06T15:52:10Z', 'model': 'gemini-4-hydrogen-low', 'input_tokens': 100, 'cache_read_tokens': 1000, 'output_tokens': 20, 'content': '`4879 * 3589 = 17510731`'},
	]
	trace_path.write_text('\n'.join((json.dumps(r) for r in t_rows)) + '\n', encoding='utf-8')
	return (backend, summary_db, conv_db, trace_path)
# @used-by :func:`_seed_ag_backend()`
# @used-by :meth:`PerfSqliteAndHookTelemetryTests.test_03_sqlite_timeline_adapter_decodes_milliseconds_hook_decisions_and_degrades_cleanly()`
def _seed_sandbox_like_db(db_path: Path) -> Path:
	db_path.parent.mkdir(parents=True, exist_ok=True)
	req_payload = _pb_len_field(19, _pb_len_field(2, b'4879 * 3589 = ?'))
	rows = [
		(0, 14, 3, _pb_step_meta(created=(1796572297, 554948400), done_status_ts=(1796572297, 657404400)), req_payload),
		(2, 15, 3, _pb_step_meta(created=(1796572299, 173306200), started=(1796572301, 921289600), completed=(1796572302, 411140500)), b''),
		(3, 132, 3, _pb_step_meta(created=(1796572301, 921816500), started=(1796572302, 414359500), completed=(1796572303, 157176300), hook_decisions=[('allow', '')]), b''),
		(5, 132, 3, _pb_step_meta(created=(1796572306, 982136800), started=(1796572307, 345255800), completed=(1796572308, 553021000), hook_decisions=[('allow', ''), ('allow', '')]), b''),
		(12, 15, 3, _pb_step_meta(created=(1796572330, 195289300), started=(1796572335, 421518900), completed=(1796572335, 527009400)), b''),
	]
	with closing(sqlite3.connect(str(db_path))) as conn:
		conn.execute('CREATE TABLE steps (idx INTEGER PRIMARY KEY, step_type INTEGER, status INTEGER, metadata BLOB, step_payload BLOB, step_format INTEGER NOT NULL DEFAULT 0)')
		conn.executemany('INSERT INTO steps (idx, step_type, status, metadata, step_payload) VALUES (?, ?, ?, ?, ?)', rows)
		conn.commit()
	return db_path
# @used-by :meth:`PerfSqliteAndHookTelemetryTests.test_02_launcher_runner_logs_hook_timings_fail_open_rotates_and_handles_concurrency()`
# @used-by :meth:`PerfSqliteAndHookTelemetryTests.test_06_launcher_runner_rotates_log_and_fails_open_on_unwritable_target()`
def _stage_minimal_hook_store(base: Path, *, store_name: str='runtime-snapshots') -> tuple[Path, Path, str]:
	from Df.Harness.Runtime.LauncherRenderer import LauncherRenderer
	sha = 'deadbeef1234'
	store = base / store_name
	sdir = store / 'releases' / sha / 'scripts'
	sdir.mkdir(parents=True, exist_ok=True)
	(sdir / 'check_pre_invocation.py').write_text(_INJECT_STUB, encoding='utf-8')
	(sdir / 'check_rules_and_server_gate.py').write_text(_RULES_STUB, encoding='utf-8')
	(sdir / 'check_stop_gate.py').write_text(_ALLOW_STUB, encoding='utf-8')
	(store / 'current.json').write_text(json.dumps({'current': sha, 'previous': None, 'version': 1}), encoding='utf-8')
	runner = base / f'{store_name}_runner.py'
	runner.write_text(LauncherRenderer(WT_ROOT, store_dir=store, kind='hook_runner').run(), encoding='utf-8')
	return (store, runner, sha)
# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
class PerfSqliteAndHookTelemetryTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_hook_timing_repository_append_rotate_query_and_summarize(self) -> None:
		from Df.Harness.Perf.HookTimingLogRepository import HookTimingLogRepository
		self.assertEqual('hook-timings.jsonl', HookTimingLogRepository.LOG_FILENAME)
		self.assertEqual('hook-timings.jsonl.1', HookTimingLogRepository.BACKUP_FILENAME)
		self.assertGreater(HookTimingLogRepository.MAX_BYTES, 0)
		self.assertEqual(('ts', 'script', 'event', 'conversation_id', 'elapsed_ms', 'decision', 'snapshot_sha'), HookTimingLogRepository.SCHEMA_FIELDS)
		with tempfile.TemporaryDirectory() as td:
			store = Path(td).resolve()
			repo = HookTimingLogRepository(store, max_bytes=220)
			cid1 = '11111111-2222-4333-8444-555555555555'
			cid2 = '99999999-8888-4777-8666-555555555555'
			r1 = {'ts': '2026-12-06T15:51:38.000Z', 'script': 'check_pre_invocation.py', 'event': 'PreInvocation', 'conversation_id': cid1, 'elapsed_ms': 120.5, 'decision': 'inject', 'snapshot_sha': 'abc123', 'ignored_extra': 'drop'}
			r2 = {'ts': '2026-12-06T15:51:42.500Z', 'script': 'check_rules_and_server_gate.py', 'event': 'PreToolUse', 'conversation_id': cid1, 'elapsed_ms': 240.25, 'decision': 'allow', 'snapshot_sha': 'abc123'}
			r3 = {'ts': '2026-12-06T15:51:50.000Z', 'script': 'check_stop_gate.py', 'event': 'Stop', 'conversation_id': cid2, 'elapsed_ms': 300.0, 'decision': 'allow', 'snapshot_sha': 'abc123'}
			self.assertTrue(repo.append_record(r1))
			self.assertTrue(repo.append_record(r2))
			self.assertTrue(repo.append_record(r3))
			self.assertTrue(repo.backup_path().is_file())
			with repo.log_path().open('a', encoding='utf-8') as fh:
				fh.write('{corrupt json line\n')
			matched = repo.query(conversation_id=cid1)
			self.assertEqual(2, len(matched))
			self.assertEqual(HookTimingLogRepository.SCHEMA_FIELDS, tuple(matched[0].keys()))
			self.assertEqual(['PreInvocation', 'PreToolUse'], [item['event'] for item in matched])
			summary = HookTimingLogRepository.summarize(matched)
			self.assertEqual(2, summary['total_count'])
			self.assertAlmostEqual(360.75, summary['total_ms'], places=2)
			self.assertAlmostEqual(0.361, summary['total_s'], places=3)
			self.assertEqual(1, summary['by_event']['PreInvocation']['count'])
			self.assertEqual(1, summary['by_event']['PreToolUse']['count'])
			self.assertEqual(1, summary['by_script']['check_pre_invocation.py']['count'])
	# @used-by :mod:`unittest`
	def test_02_launcher_runner_logs_hook_timings_fail_open_rotates_and_handles_concurrency(self) -> None:
		from Df.Harness.Perf.HookTimingLogRepository import HookTimingLogRepository
		from Df.Harness.Runtime.LauncherRenderer import LauncherRenderer
		cid = '22222222-3333-4444-8555-666666666666'
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			store, runner, sha = _stage_minimal_hook_store(base)
			src = LauncherRenderer(WT_ROOT, store_dir=store, kind='hook_runner').run()
			self.assertTrue(src.isascii())
			self.assertIn(HookTimingLogRepository.LOG_FILENAME, src)
			self.assertIn('TIMING_SCHEMA_FIELDS', src)
			env = {**os.environ, 'HARNESS_RUNTIME_STORE': str(store)}
			env.pop('HARNESS_DEV_LIVE_HOOKS', None)
			cases = (
				('check_pre_invocation.py', {'conversationId': cid}),
				('check_rules_and_server_gate.py', {'conversationId': cid, 'toolCall': {'name': 'run_command', 'args': {'CommandLine': 'echo ok'}}}),
				('check_rules_and_server_gate.py', {'conversationId': cid, 'toolCall': {'name': 'write_file', 'args': {'Path': 'x.md', 'Content': 'BAD'}}}),
				('check_stop_gate.py', {'sessionId': cid, 'terminationReason': 'NO_TOOL_CALL'}),
			)
			# @used-by :meth:`PerfSqliteAndHookTelemetryTests.test_02_launcher_runner_logs_hook_timings_fail_open_rotates_and_handles_concurrency()`
			def _invoke(item: tuple[str, dict]) -> tuple[int, dict]:
				sc, pay = item
				p = subprocess.run([sys.executable, str(runner), sc], input=json.dumps(pay), text=True, encoding='utf-8', capture_output=True, env=env, timeout=15, check=False)
				return (p.returncode, json.loads(p.stdout))
			with ThreadPoolExecutor(max_workers=4) as pool:
				results = list(pool.map(_invoke, cases))
			for rc, out in results:
				self.assertEqual(0, rc)
				self.assertIsInstance(out, dict)
			recs = HookTimingLogRepository(store).query(conversation_id=cid)
			self.assertEqual(4, len(recs))
			self.assertTrue(all((HookTimingLogRepository.SCHEMA_FIELDS == tuple(r.keys()) for r in recs)))
			self.assertEqual({'PreInvocation', 'PreToolUse', 'Stop'}, {r['event'] for r in recs})
			self.assertEqual({'inject', 'allow', 'deny'}, {r['decision'] for r in recs})
			self.assertTrue(all((sha == r['snapshot_sha'] and 0.0 <= float(r['elapsed_ms']) for r in recs)))
	# @used-by :mod:`unittest`
	def test_03_sqlite_timeline_adapter_decodes_milliseconds_hook_decisions_and_degrades_cleanly(self) -> None:
		from Df.Harness.Perf.AntigravitySqliteTimelineAdapter import AntigravitySqliteTimelineAdapter
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			db = _seed_sandbox_like_db(base / 'conversations/b563c6e7-02d8-4218-8299-7631159071e5.db')
			steps = AntigravitySqliteTimelineAdapter(db).read_steps()
			self.assertEqual(5, len(steps))
			self.assertEqual('2026-12-06T15:51:37.554Z', steps[0]['created_at'])
			self.assertEqual('2026-12-06T15:51:37.657Z', steps[0]['completed_at'])
			self.assertEqual('2026-12-06T15:52:15.527Z', steps[12]['completed_at'])
			self.assertEqual([{'decision': 'allow'}, {'decision': 'allow'}], steps[5]['hook_decisions'])
			bounds = AntigravitySqliteTimelineAdapter(db).turn_bounds(0, 12)
			self.assertIsNotNone(bounds)
			self.assertAlmostEqual(37.972, bounds['duration_s'], places=3)
			self.assertEqual({}, AntigravitySqliteTimelineAdapter(base / 'missing.db').read_steps())
			legacy_db = base / 'legacy.db'
			with closing(sqlite3.connect(str(legacy_db))) as conn:
				conn.execute('CREATE TABLE steps (idx INTEGER PRIMARY KEY, step_type INTEGER, status INTEGER)')
				conn.execute('INSERT INTO steps VALUES (0, 14, 3)')
				conn.commit()
			self.assertEqual({}, AntigravitySqliteTimelineAdapter(legacy_db).read_steps())
	# @used-by :mod:`unittest`
	def test_04_timesheet_builder_joins_sqlite_milliseconds_and_hook_timings_including_post_reply_stop(self) -> None:
		from Df.Harness.Perf.HookTimingLogRepository import HookTimingLogRepository
		from Df.Harness.Perf.TimesheetBuilder import TimesheetBuilder
		from Df.Harness.Perf.TimesheetCommon import TimesheetCommon
		cid = 'b563c6e7-02d8-4218-8299-7631159071e5'
		other_cid = 'aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee'
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			_, summary_db, conv_db, trace_path = _seed_ag_backend(base, cid)
			store = base / 'timing_store'
			repo = HookTimingLogRepository(store)
			repo.append_record({'ts': '2026-12-06T15:51:39.100Z', 'script': 'check_pre_invocation.py', 'event': 'PreInvocation', 'conversation_id': cid, 'elapsed_ms': 1516.0, 'decision': 'inject', 'snapshot_sha': 's1'})
			repo.append_record({'ts': '2026-12-06T15:51:42.800Z', 'script': 'check_rules_and_server_gate.py', 'event': 'PreToolUse', 'conversation_id': cid, 'elapsed_ms': 435.0, 'decision': 'allow', 'snapshot_sha': 's1'})
			repo.append_record({'ts': '2026-12-06T15:52:15.827Z', 'script': 'check_stop_gate.py', 'event': 'Stop', 'conversation_id': cid, 'elapsed_ms': 287.5, 'decision': 'allow', 'snapshot_sha': 's1'})
			repo.append_record({'ts': '2026-12-06T15:51:40.000Z', 'script': 'check_stop_gate.py', 'event': 'Stop', 'conversation_id': other_cid, 'elapsed_ms': 999.0, 'decision': 'allow', 'snapshot_sha': 's1'})
			rep = TimesheetBuilder(trace_path, conversation_id=cid, summary_db=summary_db, conversation_db=conv_db, timing_store_dir=store).build()
			self.assertEqual('sqlite_steps_metadata', rep['timestamps']['source'])
			self.assertAlmostEqual(37.972, rep['timestamps']['exact_span_s'], places=3)
			self.assertAlmostEqual(37.972, rep['timestamps']['total_span_to_last_modified_s'], places=3)
			self.assertEqual('2026-12-06T15:51:37.554Z', rep['timestamps']['start_utc'])
			self.assertEqual('2026-12-06T15:52:15.527Z', rep['timestamps']['last_step_completed_utc'])
			self.assertEqual(3, rep['hooks']['total_count'])
			self.assertAlmostEqual(2238.5, rep['hooks']['total_ms'], places=1)
			self.assertEqual(1, rep['hooks']['by_event']['PreInvocation']['count'])
			self.assertEqual(1, rep['hooks']['by_event']['PreToolUse']['count'])
			self.assertEqual(1, rep['hooks']['by_event']['Stop']['count'])
			self.assertEqual(3, rep['hooks']['sqlite_hook_decisions_total'])
			txt = TimesheetCommon.format_text(rep)
			self.assertIn('37.972', txt)
			self.assertIn('Hooks:', txt)
	# @used-by :mod:`unittest`
	def test_05_journal_reconciler_records_delivery_timing_without_mutating_journal_markdown(self) -> None:
		from Df.Harness.Completion.JournalReconciler import JournalReconciler
		from Df.Harness.lib.completion_core import dfh_turns_folder
		cid = 'b563c6e7-02d8-4218-8299-7631159071e5'
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'sandbox_proj'
			(proj / '\ua616/data').mkdir(parents=True)
			backend, _, _, _ = _seed_ag_backend(base, cid, proj=proj)
			res1 = JournalReconciler(proj, cid, platform='antigravity', backend=backend).run()
			self.assertTrue(res1['valid'], res1)
			self.assertEqual(1, len(res1['turns']))
			tinfo = res1['turns'][0]
			self.assertEqual('delivered', tinfo['status'])
			self.assertEqual('2026-12-06T15:52:15.527Z', tinfo['delivered_completed_at'])
			self.assertAlmostEqual(37.972, tinfo['delivered_duration_s'], places=3)
			state_file = dfh_turns_folder(proj) / f"{tinfo['turn_key']}.json"
			state = json.loads(state_file.read_text(encoding='utf-8'))
			self.assertEqual('2026-12-06T15:52:15.527Z', state['delivery']['delivered_completed_at'])
			self.assertAlmostEqual(37.972, state['delivery']['delivered_duration_s'], places=3)
			md_path = Path(state['delivery']['response_file'])
			before_sha = hashlib.sha256(md_path.read_bytes()).hexdigest()
			verified_at_1 = state['delivery']['verified_at']
			res2 = JournalReconciler(proj, cid, platform='antigravity', backend=backend).run()
			self.assertTrue(res2['valid'], res2)
			after_sha = hashlib.sha256(md_path.read_bytes()).hexdigest()
			self.assertEqual(before_sha, after_sha)
			state2 = json.loads(state_file.read_text(encoding='utf-8'))
			self.assertEqual(verified_at_1, state2['delivery']['verified_at'])
			self.assertAlmostEqual(37.972, state2['delivery']['delivered_duration_s'], places=3)
	# @used-by :mod:`unittest`
	def test_06_launcher_runner_rotates_log_and_fails_open_on_unwritable_target(self) -> None:
		from Df.Harness.Perf.HookTimingLogRepository import HookTimingLogRepository
		cid = '33333333-4444-4555-8666-777777777777'
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			store, runner, _ = _stage_minimal_hook_store(base, store_name='rot_store')
			log_p = store / HookTimingLogRepository.LOG_FILENAME
			seed_line = json.dumps({'ts': '2026-12-06T15:00:00.000Z', 'script': 'check_stop_gate.py', 'event': 'Stop', 'conversation_id': cid, 'elapsed_ms': 10.0, 'decision': 'allow', 'snapshot_sha': 'old'}) + '\n'
			log_p.write_bytes(seed_line.encode('utf-8') * ((HookTimingLogRepository.MAX_BYTES // len(seed_line)) + 2))
			env = {**os.environ, 'HARNESS_RUNTIME_STORE': str(store)}
			env.pop('HARNESS_DEV_LIVE_HOOKS', None)
			p_rot = subprocess.run([sys.executable, str(runner), 'check_stop_gate.py'], input=json.dumps({'sessionId': cid}), text=True, encoding='utf-8', capture_output=True, env=env, timeout=15, check=False)
			self.assertEqual(0, p_rot.returncode)
			self.assertEqual({'decision': 'allow'}, json.loads(p_rot.stdout))
			self.assertTrue((store / HookTimingLogRepository.BACKUP_FILENAME).is_file())
			self.assertLess(log_p.stat().st_size, 1024)
			bad_store, bad_runner, _ = _stage_minimal_hook_store(base, store_name='bad_store')
			(bad_store / HookTimingLogRepository.LOG_FILENAME).mkdir()
			bad_env = {**env, 'HARNESS_RUNTIME_STORE': str(bad_store)}
			p_fo = subprocess.run([sys.executable, str(bad_runner), 'check_stop_gate.py'], input=json.dumps({'sessionId': cid}), text=True, encoding='utf-8', capture_output=True, env=bad_env, timeout=15, check=False)
			self.assertEqual(0, p_fo.returncode)
			self.assertEqual({'decision': 'allow'}, json.loads(p_fo.stdout))
	# @used-by :mod:`unittest`
	def test_07_journal_reconciler_omits_none_delivery_timing_keys_when_timestamps_absent(self) -> None:
		from Df.Harness.Completion.JournalReconciler import JournalReconciler
		cid = '44444444-5555-4666-8777-888888888888'
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'no_ts_proj'
			(proj / '\ua616/data').mkdir(parents=True)
			native = {'platform': 'codex', 'native_backend': str(base), 'conversation_id': cid, 'source_file': str(base / 'rollout.jsonl'), 'primary': True, 'active_turn_id': None, 'turns': [{'turn_id': f'cx-{cid}-0', 'requests': [{'id': f'{cid}-0', 'text': 'Hello', 'native_step': 0}], 'owned': True, 'completed': True, 'aborted': False, 'response': 'Hi there.', 'start_step': 0, 'final_step': 1, 'completion_step': 1, 'tool_steps': [], 'exec5_violations': [], 'http_violations': [], 'checkpoint_steps': [], 'file_reads': [], 'subagent_steps': [], 'aa_subagent_steps': [], 'kb_writes': [], 'aa_partial_read_violations': [], 'tool_records': [], 'issue_actions': []}]}
			res = JournalReconciler(proj, cid, platform='codex', preloaded_native=native).run()
			self.assertTrue(res['valid'], res)
			self.assertNotIn('delivered_completed_at', res['turns'][0])
			self.assertNotIn('delivered_duration_s', res['turns'][0])
if '__main__' == __name__:
	unittest.main()
