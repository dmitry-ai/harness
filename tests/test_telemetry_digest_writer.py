# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-21 "Implement two-phase TelemetryDigestWriter under telemetry directory": https://github.com/dmitry-ai/harness/issues/812
from __future__ import annotations
from pathlib import Path
import hashlib
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :meth:`TelemetryDigestWriterTests.test_01_build_digest_extracts_timeline_incidents_tokens_heredoc_and_large_reads()`
# @used-by :meth:`TelemetryDigestWriterTests.test_03_turn_begin_captures_quota_start_once_with_fail_open_and_preserves_on_repeat()`
# @used-by :meth:`TelemetryDigestWriterTests.test_04_two_phase_answer_preparer_and_journal_reconciler_preserve_journal_sha_and_capture_final_planner()`
def _make_quota_payload(frac_5h: float, frac_wk: float) -> dict:
	return {
		'daemon_pid': 4242,
		'endpoint_port': 40001,
		'endpoint_scheme': 'http',
		'quota_summary': {
			'response': {
				'buckets': [
					{'bucketId': 'gemini-5h', 'remainingFraction': frac_5h, 'resetTime': '2026-12-22T00:00:00Z', 'window': '5h'},
					{'bucketId': 'gemini-weekly', 'remainingFraction': frac_wk, 'resetTime': '2026-12-27T00:00:00Z', 'window': 'weekly'},
				],
			},
		},
		'user_status': {'tier': 'ultra'},
	}
# @used-by :meth:`TelemetryDigestWriterTests.test_04_two_phase_answer_preparer_and_journal_reconciler_preserve_journal_sha_and_capture_final_planner()`
def _record_stub_journal(j_resp_path: Path, resp: str) -> tuple[dict, dict]:
	j_resp_path.write_text(resp, encoding='utf-8')
	sha = hashlib.sha256(resp.encode('utf-8')).hexdigest()
	return ({'journal_steps': [1], 'response_file': str(j_resp_path), 'response_sha256': sha, 'body_sha256': sha, 'reused_complete_journal_group': False}, {'status': 'verified'})
# @used-by :meth:`TelemetryDigestWriterTests.test_01_build_digest_extracts_timeline_incidents_tokens_heredoc_and_large_reads()`
# @used-by :meth:`TelemetryDigestWriterTests.test_02_concurrent_turns_overlap_detection_and_idempotent_bundle_write()`
# @used-by :meth:`TelemetryDigestWriterTests.test_04_two_phase_answer_preparer_and_journal_reconciler_preserve_journal_sha_and_capture_final_planner()`
# @used-by :meth:`TelemetryDigestWriterTests.test_06_r1_fixes_opencode_db_skip_codex_slice_bucket_window_and_abandoned_overlap()`
def _sample_trace_rows(*, include_final_planner: bool=False) -> list[dict]:
	big_read = 'A' * 22000
	big_err = ('X' * 5000) + '\nCommand exited with code 2.\nTAIL-MARKER-END'
	rows: list[dict] = [
		{'step_index': 0, 'type': 'USER_INPUT', 'created_at': '2026-12-21T10:00:00Z', 'content': 'Run task'},
		{
			'step_index': 1,
			'type': 'PLANNER_RESPONSE',
			'created_at': '2026-12-21T10:00:05Z',
			'model': 'gemini-4-carbon-high',
			'input_tokens': 100000,
			'cache_read_tokens': 500000,
			'output_tokens': 1000,
			'thinking_tokens': 500,
			'tool_calls': [
				{'name': 'read_file', 'args': {'Path': 'C:/work/big.py'}},
				{'name': 'run_command', 'args': {'CommandLine': "bash << 'EOF'\necho hi\nEOF"}},
			],
		},
		{'step_index': 2, 'type': 'GENERIC', 'created_at': '2026-12-21T10:00:06Z', 'content': big_read},
		{'step_index': 3, 'type': 'GENERIC', 'created_at': '2026-12-21T10:00:08Z', 'content': big_err},
	]
	if include_final_planner:
		rows.append({
			'step_index': 4,
			'type': 'PLANNER_RESPONSE',
			'created_at': '2026-12-21T10:01:00Z',
			'model': 'gemini-4-carbon-high',
			'input_tokens': 10000,
			'cache_read_tokens': 600000,
			'output_tokens': 12000,
			'content': 'Final reply',
		})
	return rows
# @used-by :meth:`TelemetryDigestWriterTests.test_02_concurrent_turns_overlap_detection_and_idempotent_bundle_write()`
# @used-by :meth:`TelemetryDigestWriterTests.test_03_turn_begin_captures_quota_start_once_with_fail_open_and_preserves_on_repeat()`
# @used-by :meth:`TelemetryDigestWriterTests.test_04_two_phase_answer_preparer_and_journal_reconciler_preserve_journal_sha_and_capture_final_planner()`
# @used-by :meth:`TelemetryDigestWriterTests.test_05_fail_open_on_missing_trace_and_pricing_edge_cases()`
# @used-by :meth:`TelemetryDigestWriterTests.test_06_r1_fixes_opencode_db_skip_codex_slice_bucket_window_and_abandoned_overlap()`
def _seed_project(base: Path) -> Path:
	proj = base / 'proj'
	(proj / '\ua616' / 'data' / 'turns').mkdir(parents=True, exist_ok=True)
	(proj / '\ua66e' / '\u227b' / '1\u201320').mkdir(parents=True, exist_ok=True)
	(proj / '\ua66e' / '\u227a' / '1\u201320').mkdir(parents=True, exist_ok=True)
	(proj / '\ua616' / 'project.json').write_text(json.dumps({'fs_version': 2, 'project_id': 'proj-test'}, indent='\t'), encoding='utf-8')
	return proj
# @used-by :meth:`TelemetryDigestWriterTests.test_04_two_phase_answer_preparer_and_journal_reconciler_preserve_journal_sha_and_capture_final_planner()`
def _seed_two_phase_state(proj: Path, cid: str, quota_start: dict | None) -> tuple[Path, dict]:
	st_path = proj / '\ua616' / 'data' / 'turns' / 'tk-two-phase.json'
	st_val = {
		'key': 'tk-two-phase', 'status': 'open', 'journal': '\ua66e', 'conversation_id': cid,
		'prepared': None, 'delivery': None, 'recovered_after_delivery': False, 'quota_start': quota_start,
		'exec5_check': {'verified': True, 'violations': []}, 'http_fetch_check': {'verified': True, 'violations': []},
		'compaction_check': {'verified': True, 'occurred': False, 'evicted_unreread_files': [], 'unreread_analysis_sources': []},
		'delegation_check': {'verified': True, 'aa_partial_read_violations': []}, 'issue_first_check': {'verified': True, 'repos': {}, 'violations': []},
		'code_lifecycle_check': {'verified': True, 'violations': []}, 'tdd_check': {'verified': True, 'scopes': {}, 'violations': []},
	}
	st_path.write_text(json.dumps(st_val), encoding='utf-8')
	return (st_path, st_val)
class TelemetryDigestWriterTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_build_digest_extracts_timeline_incidents_tokens_heredoc_and_large_reads(self) -> None:
		from Df.Harness.Perf.TelemetryDigestWriter import TelemetryDigestWriter
		pricing = {'gemini-4-carbon': {'cache_read': 0.2, 'input': 4.0, 'output': 20.0, 'thinking': 20.0}}
		q_start = TelemetryDigestWriter.normalize_quota_snapshot(_make_quota_payload(0.60, 0.80), captured_at='2026-12-21T10:00:00Z')
		q_end = TelemetryDigestWriter.normalize_quota_snapshot(_make_quota_payload(0.55, 0.79), captured_at='2026-12-21T10:01:00Z')
		metric, timeline, incidents = TelemetryDigestWriter.build_digest_from_rows(_sample_trace_rows(include_final_planner=True), turn_key='tk-001', conversation_id='cid-1', platform='antigravity', phase='delivered', started_at='2026-12-21T10:00:00Z', completed_at='2026-12-21T10:01:00Z', quota_start=q_start, quota_end=q_end, model_pricing=pricing)
		self.assertEqual('delivered', metric['phase'])
		self.assertEqual(5, metric['step_count'])
		self.assertEqual(110000, metric['tokens']['fresh_input_tokens'])
		self.assertEqual(1100000, metric['tokens']['cache_read_tokens'])
		self.assertEqual(13000, metric['tokens']['output_tokens'])
		self.assertEqual(500, metric['tokens']['thinking_tokens'])
		self.assertEqual(610000, metric['tokens']['peak_context_tokens'])
		self.assertEqual(1, metric['full_file_reads_over_20kb'])
		self.assertEqual(1, metric['bash_heredoc_calls'])
		self.assertEqual(5.0, metric['quota_delta']['gemini-5h_pct'])
		self.assertEqual(1.0, metric['quota_delta']['gemini-weekly_pct'])
		self.assertAlmostEqual(0.93, metric['api_usd_equivalent'], places=4)
		self.assertAlmostEqual(0.186, metric['usd_per_quota_pct'], places=4)
		self.assertEqual(5, len(timeline))
		self.assertEqual(['read_file', 'run_command'], timeline[1]['tools'])
		self.assertEqual(100000, timeline[1]['input_tokens'])
		self.assertEqual(2, timeline[3]['exit_code'])
		self.assertEqual(1, len(incidents))
		self.assertLessEqual(len(incidents[0]['tail'].encode('utf-8')), TelemetryDigestWriter.MAX_INCIDENT_BYTES)
		self.assertIn('TAIL-MARKER-END', incidents[0]['tail'])
	# @used-by :mod:`unittest`
	def test_02_concurrent_turns_overlap_detection_and_idempotent_bundle_write(self) -> None:
		from Df.Harness.Perf.TelemetryDigestWriter import TelemetryDigestWriter
		with tempfile.TemporaryDirectory() as td:
			proj = _seed_project(Path(td).resolve())
			t_dir = TelemetryDigestWriter.telemetry_dir(proj)
			m1_prep, tl1, inc1 = TelemetryDigestWriter.build_digest_from_rows(_sample_trace_rows(), turn_key='tk-a', conversation_id='cid-a', platform='antigravity', phase='prepared', started_at='2026-12-21T10:00:00Z', completed_at=None)
			TelemetryDigestWriter.write_bundle(t_dir, m1_prep, tl1, inc1)
			m1, tl1, inc1 = TelemetryDigestWriter.build_digest_from_rows(_sample_trace_rows(), turn_key='tk-a', conversation_id='cid-a', platform='antigravity', phase='delivered', started_at='2026-12-21T10:00:00Z', completed_at='2026-12-21T10:05:00Z')
			TelemetryDigestWriter.write_bundle(t_dir, m1, tl1, inc1)
			existing = TelemetryDigestWriter.read_metrics(t_dir)
			m2, tl2, inc2 = TelemetryDigestWriter.build_digest_from_rows(_sample_trace_rows(), turn_key='tk-b', conversation_id='cid-b', platform='antigravity', phase='delivered', started_at='2026-12-21T10:03:00Z', completed_at='2026-12-21T10:08:00Z', existing_metrics=existing)
			TelemetryDigestWriter.write_bundle(t_dir, m2, tl2, inc2)
			TelemetryDigestWriter.write_bundle(t_dir, m2, tl2, inc2)
			m3, tl3, inc3 = TelemetryDigestWriter.build_digest_from_rows(_sample_trace_rows(), turn_key='tk-c', conversation_id='cid-c', platform='antigravity', phase='delivered', started_at='2026-12-21T11:00:00Z', completed_at='2026-12-21T11:02:00Z', existing_metrics=TelemetryDigestWriter.read_metrics(t_dir))
			TelemetryDigestWriter.write_bundle(t_dir, m3, tl3, inc3)
			self.assertTrue(m2['concurrent_turns'])
			self.assertEqual(['tk-a'], m2['concurrent_turn_keys'])
			self.assertFalse(m3['concurrent_turns'])
			self.assertEqual([], m3['concurrent_turn_keys'])
			saved = TelemetryDigestWriter.read_metrics(t_dir)
			self.assertEqual(4, len(saved))
			self.assertTrue((t_dir / 'timelines' / 'tk-b.jsonl').is_file())
			inc_lines = [json.loads(ln) for ln in (t_dir / 'turn-incidents.jsonl').read_text(encoding='utf-8').splitlines() if ln.strip()]
			self.assertEqual(3, len(inc_lines))
	# @used-by :mod:`unittest`
	def test_03_turn_begin_captures_quota_start_once_with_fail_open_and_preserves_on_repeat(self) -> None:
		from Df.Harness.Perf.TelemetryDigestWriter import TelemetryDigestWriter
		from Df.Harness.lib.completion_commands import dfh_begin
		with tempfile.TemporaryDirectory() as td:
			proj = _seed_project(Path(td).resolve())
			calls: list[int] = []
			# @used-by :meth:`TelemetryDigestWriterTests.test_03_turn_begin_captures_quota_start_once_with_fail_open_and_preserves_on_repeat()`
			def _quota_fn() -> dict:
				calls.append(1)
				return _make_quota_payload(0.75 if 1 == len(calls) else 0.20, 0.90)
			native = {'platform': 'antigravity', 'native_backend': str(proj / 'ag'), 'conversation_id': '11111111-1111-1111-1111-111111111111', 'primary': True, 'active_turn_id': 'ag-t0', 'source_file': '', 'turns': [{'turn_id': 'ag-t0', 'owned': True, 'aborted': False, 'completed': False, 'start_step': 0, 'requests': [{'id': 'r0', 'text': 'hello'}], 'request_timestamp': '2026-12-21T10:00:00Z', 'touched_files': [], 'issue_actions': [], 'exec5_violations': [], 'http_fetch_violations': [], 'compaction': {}, 'delegation': {}}]}
			ops = {'native': lambda r, c, **kw: native, 'quota_query': _quota_fn}
			res1 = dfh_begin(proj, native['conversation_id'], ops=ops)
			res2 = dfh_begin(proj, native['conversation_id'], ops=ops)
			st_path = proj / '\ua616' / 'data' / 'turns' / f"{res1['turn_key']}.json"
			saved_st = json.loads(st_path.read_text(encoding='utf-8'))
			self.assertEqual(1, len(calls))
			self.assertEqual(res1['turn_key'], res2['turn_key'])
			self.assertEqual(0.75, saved_st['quota_start']['buckets']['gemini-5h']['remaining_fraction'])
			val_fail: dict = {'status': 'open'}
			self.assertIsNone(TelemetryDigestWriter.capture_begin_quota({'platform': 'antigravity'}, val_fail, ops={'quota_query': lambda: None}))
			self.assertIsNone(val_fail['quota_start'])
	# @used-by :mod:`unittest`
	def test_04_two_phase_answer_preparer_and_journal_reconciler_preserve_journal_sha_and_capture_final_planner(self) -> None:
		from Df.Harness.Completion.AnswerPreparer import AnswerPreparer
		from Df.Harness.Completion.JournalReconciler import JournalReconciler
		from Df.Harness.Perf.TelemetryDigestWriter import TelemetryDigestWriter
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, trace = (_seed_project(base), base / 'transcript_full.jsonl')
			trace.write_text('\n'.join((json.dumps(r) for r in _sample_trace_rows(include_final_planner=False))) + '\n', encoding='utf-8')
			cid, resp_text = ('22222222-2222-2222-2222-222222222222', 'Final reply')
			turn_prep = {'turn_id': 'ag-t2', 'owned': True, 'aborted': False, 'completed': False, 'start_step': 0, 'final_step': None, 'completion_step': None, 'requests': [{'id': 'r1', 'text': 'Run task'}], 'request_timestamp': '2026-12-21T10:00:00Z', 'response_timestamp': None, 'touched_files': [], 'issue_actions': [], 'exec5_violations': [], 'http_fetch_violations': [], 'compaction': {}, 'delegation': {}}
			native_prep = {'platform': 'antigravity', 'native_backend': str(base / 'ag'), 'conversation_id': cid, 'primary': True, 'active_turn_id': 'ag-t2', 'source_file': str(trace), 'turns': [turn_prep]}
			st_path, st_val = _seed_two_phase_state(proj, cid, TelemetryDigestWriter.normalize_quota_snapshot(_make_quota_payload(0.60, 0.80)))
			j_resp_path = proj / '\ua66e' / '\u227a' / '1\u201320' / '1.md'
			pricing = {'gemini-4-carbon': {'cache_read': 0.2, 'input': 4.0, 'output': 20.0, 'thinking': 20.0}}
			prep_ops = {'native': lambda r, c, **kw: native_prep, 'state': lambda r, n, t, **kw: (st_path, st_val), 'record': lambda r_p, n, t, resp, d, **kw: _record_stub_journal(j_resp_path, resp), 'lang_issues': lambda reqs, resp: [], 'issue_first_status': lambda *a, **kw: {'verified': True, 'repos': {}, 'violations': []}, 'code_lifecycle_status': lambda *a, **kw: {'verified': True, 'violations': []}, 'tdd_status': lambda *a, **kw: {'verified': True, 'scopes': {}, 'violations': []}, 'model_pricing': pricing}
			prep_res = AnswerPreparer(proj, resp_text, {'turn_key': 'tk-two-phase'}, native_prep, turn_prep, _ops=prep_ops).run()
			bytes_after_prep, sha_after_prep = (j_resp_path.read_bytes(), prep_res['response_sha256'])
			trace.write_text('\n'.join((json.dumps(r) for r in _sample_trace_rows(include_final_planner=True))) + '\n', encoding='utf-8')
			turn_deliv = {**turn_prep, 'completed': True, 'response': resp_text, 'final_step': 4, 'completion_step': 4, 'response_timestamp': '2026-12-21T10:01:00Z'}
			native_deliv = {**native_prep, 'active_turn_id': None, 'turns': [turn_deliv]}
			deliv_ops = {'state': lambda r, n, t, **kw: (st_path, json.loads(st_path.read_text(encoding='utf-8'))), 'record': lambda r_p, n, t, resp, d, **kw: (st_val['prepared'], {'status': 'verified'}), 'key': lambda n, t: 'tk-two-phase', 'quota_query': lambda: _make_quota_payload(0.55, 0.79), 'model_pricing': pricing}
			JournalReconciler(proj, cid, preloaded_native=native_deliv, _ops=deliv_ops).run()
			self.assertEqual(bytes_after_prep, j_resp_path.read_bytes())
			self.assertEqual(sha_after_prep, json.loads(st_path.read_text(encoding='utf-8'))['prepared']['response_sha256'])
			metrics = TelemetryDigestWriter.read_metrics(TelemetryDigestWriter.telemetry_dir(proj))
			self.assertEqual(['prepared', 'delivered'], [m['phase'] for m in metrics])
			self.assertEqual(1000, metrics[0]['tokens']['output_tokens'])
			self.assertEqual(13000, metrics[1]['tokens']['output_tokens'])
			self.assertEqual(5.0, metrics[1]['quota_delta']['gemini-5h_pct'])
			tl_lines = [json.loads(ln) for ln in (TelemetryDigestWriter.telemetry_dir(proj) / 'timelines' / 'tk-two-phase.jsonl').read_text(encoding='utf-8').splitlines() if ln.strip()]
			self.assertEqual(5, len(tl_lines))
			self.assertEqual(12000, tl_lines[-1]['output_tokens'])
			deliv_calls: list[int] = []
			deliv_ops_repeat = {**deliv_ops, 'quota_query': lambda: (deliv_calls.append(1) or _make_quota_payload(0.10, 0.10))}
			JournalReconciler(proj, cid, preloaded_native=native_deliv, _ops=deliv_ops_repeat).run()
			self.assertEqual(0, len(deliv_calls))
			metrics_after = TelemetryDigestWriter.read_metrics(TelemetryDigestWriter.telemetry_dir(proj))
			self.assertEqual(5.0, metrics_after[1]['quota_delta']['gemini-5h_pct'])
			JournalReconciler(proj, cid, preloaded_native=native_deliv, _ops=deliv_ops_repeat)._JournalReconciler__finalize_delivered_sidecars({'conversation_id': cid, 'key': 'tk-single-arg'})
	# @used-by :mod:`unittest`
	def test_05_fail_open_on_missing_trace_and_pricing_edge_cases(self) -> None:
		from Df.Harness.Perf.TelemetryDigestWriter import TelemetryDigestWriter
		with tempfile.TemporaryDirectory() as td:
			proj = _seed_project(Path(td).resolve())
			res = TelemetryDigestWriter.record_prepared(proj, {'platform': 'codex', 'conversation_id': 'c-x', 'source_file': str(proj / 'missing.jsonl')}, {'start_step': 0, 'request_timestamp': '2026-12-21T10:00:00Z'}, {'key': 'tk-miss'}, ops={'model_pricing': {}})
			self.assertIsNotNone(res)
			self.assertEqual(0, res['step_count'])
			self.assertIsNone(res['api_usd_equivalent'])
			self.assertIsNone(res['quota_delta'])
			res_def = TelemetryDigestWriter.record_prepared(proj, {'platform': 'codex', 'conversation_id': 'c-x', 'source_file': ''}, {'start_step': 0}, {'key': 'tk-def'})
			self.assertIsNotNone(res_def)
			val_q: dict = {}
			self.assertIsNone(TelemetryDigestWriter.capture_begin_quota({'platform': 'antigravity', 'native_backend': str(proj / 'no-ag')}, val_q))
			self.assertIsNone(val_q['quota_start'])
	# @used-by :mod:`unittest`
	def test_06_r1_fixes_opencode_db_skip_codex_slice_bucket_window_and_abandoned_overlap(self) -> None:
		from Df.Harness.Perf.TelemetryDigestWriter import TelemetryDigestWriter
		with tempfile.TemporaryDirectory() as td:
			proj = _seed_project(Path(td).resolve())
			oc_db = proj / 'opencode.db'
			oc_db.write_bytes(b'SQLite format 3\x00\xff\xfe')
			oc_res = TelemetryDigestWriter.record_prepared(proj, {'platform': 'opencode', 'conversation_id': 'oc-1', 'source_file': str(oc_db)}, {'start_step': 0}, {'key': 'tk-oc'}, ops={'model_pricing': {}})
			self.assertEqual(0, oc_res['step_count'])
			cx_trace = proj / 'codex.jsonl'
			cx_trace.write_text('\n'.join((json.dumps({'type': 'USER_INPUT', 'created_at': f'2026-12-21T10:0{i}:00Z'}) for i in range(4))) + '\n', encoding='utf-8')
			cx_res = TelemetryDigestWriter.record_delivered(proj, {'platform': 'codex', 'conversation_id': 'cx-1', 'source_file': str(cx_trace)}, {'start_step': 1, 'completion_step': 2}, {'key': 'tk-cx'}, ops={'model_pricing': {}})
			self.assertEqual(2, cx_res['step_count'])
			q0 = TelemetryDigestWriter.normalize_quota_snapshot({'quota_summary': {'response': {'buckets': [{'window': '5h', 'remainingFraction': 0.80}]}}})
			q1 = TelemetryDigestWriter.normalize_quota_snapshot({'quota_summary': {'response': {'buckets': [{'window': '5h', 'remainingFraction': 0.75}]}}})
			pricing = {'gemini-4-carbon': {'cache_read': 0.2, 'input': 4.0, 'output': 20.0, 'thinking': 20.0}}
			m_win, _, _ = TelemetryDigestWriter.build_digest_from_rows(_sample_trace_rows(include_final_planner=True), turn_key='tk-win', conversation_id='c-w', platform='antigravity', phase='delivered', quota_start=q0, quota_end=q1, model_pricing=pricing)
			self.assertAlmostEqual(0.186, m_win['usd_per_quota_pct'], places=4)
			abandoned = [{'turn_key': 'tk-abandoned', 'phase': 'prepared', 'started_at': '2026-12-21T08:00:00Z', 'completed_at': None}]
			m_later, _, _ = TelemetryDigestWriter.build_digest_from_rows([], turn_key='tk-later', conversation_id='c-l', platform='antigravity', phase='delivered', started_at='2026-12-21T11:00:00Z', completed_at='2026-12-21T11:05:00Z', existing_metrics=abandoned)
			self.assertFalse(m_later['concurrent_turns'])
if '__main__' == __name__:
	unittest.main()