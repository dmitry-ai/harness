# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Arch.RoundProofSliceSpecification import RoundProofSliceSpecification
from Df.Harness.Codec.JsonlLineCodec import JsonlLineCodec
# 2026-12-28
# "Migrate hook and ledger JSONL readers to JsonlLineCodec":
# https://github.com/dmitry-ai/harness/issues/1139
from Df.Harness.Gate.ScheduleGate import ScheduleGate
from Df.Harness.Git.LandAttemptLedger import LandAttemptLedger
from Df.Harness.Grounding.CommandHygieneAuditSpecification import CommandHygieneAuditSpecification
from Df.Harness.Hook.TraceEventCache import TraceEventCache
from Df.Harness.Hook.TraceStepJournal import TraceStepJournal
# 2026-12-28
# "Migrate hook and ledger JSONL readers to JsonlLineCodec":
# https://github.com/dmitry-ai/harness/issues/1139
from Df.Harness.Issue.IssueFirstInheritor import IssueFirstInheritor
# 2026-12-28
# "Migrate transcript and rollout JSONL readers to JsonlLineCodec":
# https://github.com/dmitry-ai/harness/issues/1141
from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
from Df.Harness.Meta.TranscriptReader import TranscriptReader
# 2026-12-30
# "Register timeout_analytical_allow decision in hook timing telemetry consumers":
# https://github.com/dmitry-ai/harness/issues/1361
from Df.Harness.Perf.CommandIncidentClassifier import CommandIncidentClassifier
from Df.Harness.Perf.HookTimingLogRepository import HookTimingLogRepository
# 2026-12-28
# "Migrate transcript and rollout JSONL readers to JsonlLineCodec":
# https://github.com/dmitry-ai/harness/issues/1141
from Df.Harness.Perf.TimesheetCommon import TimesheetCommon
from Df.Harness.Receipt.AtomicJsonlAppender import AtomicJsonlAppender
# 2026-12-28
# "Migrate hook and ledger JSONL readers to JsonlLineCodec":
# https://github.com/dmitry-ai/harness/issues/1139
from Df.Harness.lib.hook_crash_ops import dfh_load_turn_rows
from Df.Harness.lib.hook_runtime_ops import dfh_read_jsonl_dicts
from Df.Harness.lib.hook_subagent_ops import dfh_evaluate_schedule_subagent_block
from Df.Harness.lib.hook_trace_cache import MEM_CACHE, dfh_clear_in_process_trace_cache, dfh_load_disk_index, dfh_read_from_disk
# 2026-12-28
# "Migrate transcript and rollout JSONL readers to JsonlLineCodec":
# https://github.com/dmitry-ai/harness/issues/1141
from Df.Harness.lib.shadow_clone import dfh_build_stop_transcript
from Df.Harness.lib.trace import dfh_read_ag_rows
from Df.Harness.lib.trace_common import dfh_read_jsonl_objects
from pathlib import Path
import json
import tempfile
import unittest
# 2026-12-27
# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
# https://github.com/dmitry-ai/harness/issues/1102
class T99(unittest.TestCase):
	_TRICKY = 'a\x85b\x1ec\u2028d\u2029e\rf'
	# 2026-12-27
	# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
	# https://github.com/dmitry-ai/harness/issues/1102
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		row1 = json.dumps({'k': self._TRICKY, 'n': 1}, ensure_ascii=False)
		row2 = json.dumps({'k': 'ok', 'n': 2}, ensure_ascii=False)
		raw_txt = f'\ufeff{row1}\r\n{row2}\n'
		lines = JsonlLineCodec.split_lines(raw_txt)
		self.assertEqual([row1, row2], lines)
		b_lines = JsonlLineCodec.split_bytes_keepends(raw_txt.encode('utf-8'))
		self.assertEqual(2, len(b_lines))
		self.assertEqual(raw_txt.encode('utf-8'), b''.join(b_lines))
		self.assertTrue(b_lines[0].endswith(b'\r\n'))
		self.assertTrue(b_lines[1].endswith(b'\n'))
	# 2026-12-27
	# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
	# https://github.com/dmitry-ai/harness/issues/1102
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		l1 = (json.dumps({'content': self._TRICKY, 'step_index': 1}, ensure_ascii=False) + '\n').encode('utf-8')
		bom_l1 = b'\xef\xbb\xbf' + l1
		partial = b'{"step_index":2,"content":"unterminated'
		entries, consumed, trunc = JsonlLineCodec.parse_bytes_prefix(bom_l1 + partial, base_offset=0)
		self.assertTrue(trunc)
		self.assertEqual(len(bom_l1), consumed)
		self.assertEqual(1, len(entries))
		self.assertEqual((3, len(l1), 1), (entries[0][0], entries[0][1], entries[0][2]['step_index']))
		self.assertEqual(self._TRICKY, entries[0][2]['content'])
		entries2, consumed2, trunc2 = JsonlLineCodec.parse_bytes_prefix(l1, base_offset=40)
		self.assertFalse(trunc2)
		self.assertEqual((40, len(l1), len(l1)), (entries2[0][0], entries2[0][1], consumed2))
		with self.assertRaises(ValueError):
			JsonlLineCodec.parse_bytes_prefix(b'{bad}\n{"step_index":2}\n', base_offset=0)
	# 2026-12-27
	# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
	# https://github.com/dmitry-ai/harness/issues/1102
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			fp = Path(td) / 'sample.jsonl'
			p1 = json.dumps({'content': self._TRICKY, 'type': 'PLANNER_RESPONSE'}, ensure_ascii=False)
			fp.write_bytes(('\ufeff' + p1 + '\n').encode('utf-8'))
			self.assertEqual([{'content': self._TRICKY, 'type': 'PLANNER_RESPONSE'}], dfh_read_jsonl_objects(fp))
			self.assertEqual([{'content': self._TRICKY, 'type': 'PLANNER_RESPONSE'}], dfh_read_jsonl_dicts(fp))
			bad = Path(td) / 'bad.jsonl'
			bad.write_bytes(b'{"a":1}\n{bad}\n')
			self.assertEqual([], dfh_read_jsonl_dicts(bad))
			with self.assertRaisesRegex(ValueError, 'partial-msg'):
				dfh_read_jsonl_objects(bad, partial_error='partial-msg')
			with self.assertRaises(ValueError):
				JsonlLineCodec.read_jsonl_dicts(bad, strict=True)
	# 2026-12-27
	# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
	# https://github.com/dmitry-ai/harness/issues/1102
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		dfh_clear_in_process_trace_cache()
		with tempfile.TemporaryDirectory() as td:
			root = Path(td)
			(root / '\ua616/data/turns').mkdir(parents=True)
			tx = root / 'transcript_full.jsonl'
			l1 = (json.dumps({'content': self._TRICKY, 'step_index': 1, 'type': 'USER_INPUT'}, ensure_ascii=False) + '\n').encode('utf-8')
			l2 = (json.dumps({'content': 'done', 'step_index': 2, 'type': 'PLANNER_RESPONSE'}, ensure_ascii=False) + '\n').encode('utf-8')
			tx.write_bytes(l1 + l2[:12])
			rows1 = TraceEventCache(tx, cwd=root).run()
			self.assertEqual([1], [r['step_index'] for r in rows1])
			self.assertEqual(0, len(MEM_CACHE))
			idx_files = list((root / '\ua616/data/turns').glob('*-trace-index.json'))
			self.assertEqual(len(l1), dfh_load_disk_index(idx_files[0])['offset'])
			tx.write_bytes(l1 + l2)
			rows2 = TraceEventCache(tx, cwd=root).run()
			self.assertEqual([1, 2], [r['step_index'] for r in rows2])
			self.assertEqual(1, len(MEM_CACHE))
	# 2026-12-27
	# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
	# https://github.com/dmitry-ai/harness/issues/1102
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		dfh_clear_in_process_trace_cache()
		with tempfile.TemporaryDirectory() as td:
			root = Path(td)
			(root / '\ua616/data/turns').mkdir(parents=True)
			corrupt = root / 'corrupt.jsonl'
			corrupt.write_bytes(b'{bad}\n{"step_index":2}\n')
			rows, hit, parsed, trunc = dfh_read_from_disk(corrupt, str(corrupt), corrupt.stat().st_size, None)
			self.assertEqual(([], False, 0, True), (rows, hit, parsed, trunc))
			self.assertEqual([], TraceEventCache(corrupt, cwd=root).run())
			self.assertEqual(0, len(MEM_CACHE))
			good = root / 'good.jsonl'
			good.write_bytes(b'\xef\xbb\xbf' + (json.dumps({'content': self._TRICKY, 'step_index': 1, 'type': 'PLANNER_RESPONSE'}, ensure_ascii=False) + '\n').encode('utf-8'))
			TraceEventCache(good, cwd=root).run()
			dfh_clear_in_process_trace_cache()
			hydrated = TraceEventCache(good, cwd=root).run()
			self.assertEqual(self._TRICKY, hydrated[0]['content'])
	# 2026-12-27
	# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
	# https://github.com/dmitry-ai/harness/issues/1102
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td)
			app = AtomicJsonlAppender(root / 'rec.jsonl')
			self.assertTrue(app.append_line({'msg': self._TRICKY, 'ok': True}))
			self.assertEqual([{'msg': self._TRICKY, 'ok': True}], app.read_records())
			raw = (json.dumps({'content': self._TRICKY, 'step_index': 1}, ensure_ascii=False) + '\n' + json.dumps({'content': 'second', 'step_index': 2}, ensure_ascii=False) + '\n').encode('utf-8')
			self.assertEqual(raw.split(b'\n')[1] + b'\n', RoundProofSliceSpecification.slice_ag_raw_bytes(b'\xef\xbb\xbf' + raw, round_start_step=1, final_step=2))
			self.assertEqual(raw.split(b'\n')[1] + b'\n', RoundProofSliceSpecification.slice_codex_raw_bytes(raw, round_start_step=0, final_step=1))
			idx = root / 'sample-trace-index.json'
			TraceStepJournal.journal_path(idx).write_bytes((json.dumps({'offset': 20, 'prev_offset': 10, 'rows': [{'content': self._TRICKY, 'step_index': 2}], 'tail_len': 5, 'tail_sha256': 'abc'}, ensure_ascii=False) + '\n').encode('utf-8'))
			comb, dcnt = TraceStepJournal.load_combined(idx, {'offset': 10, 'rows': [], 'tail_len': 0, 'tail_sha256': ''})
			self.assertEqual((1, 20, self._TRICKY), (dcnt, comb['offset'], comb['rows'][0]['content']))
	# 2026-12-28
	# "Migrate hook and ledger JSONL readers to JsonlLineCodec":
	# https://github.com/dmitry-ai/harness/issues/1139
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			fp = Path(td) / 'mixed.jsonl'
			ok1 = json.dumps({'msg': self._TRICKY, 'n': 1}, ensure_ascii=False)
			ok2 = json.dumps({'msg': 'two', 'n': 2}, ensure_ascii=False)
			fp.write_bytes(f'\ufeff{ok1}\r\n{{bad}}\n[1,2]\n{ok2}\n'.encode('utf-8'))
			self.assertEqual([ok1, '{bad}', '[1,2]', ok2], JsonlLineCodec.read_lines(fp))
			self.assertEqual([{'msg': self._TRICKY, 'n': 1}, {'msg': 'two', 'n': 2}], JsonlLineCodec.read_file_dicts(fp))
			self.assertEqual([], JsonlLineCodec.read_file_dicts(fp, skip_invalid=False))
			self.assertEqual([], JsonlLineCodec.read_lines(Path(td) / 'missing.jsonl'))
	# 2026-12-28
	# "Migrate hook and ledger JSONL readers to JsonlLineCodec":
	# https://github.com/dmitry-ai/harness/issues/1139
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			tx_bg = Path(td) / 'bg.jsonl'
			bg_rows = [{'content': self._TRICKY, 'type': 'USER_INPUT'}, {'tool_calls': [{'args': {'CommandLine': 'pytest'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'Tool is running as a background task with task id: abc/task-1', 'type': 'GENERIC'}]
			tx_bg.write_bytes(('\n'.join((json.dumps(r, ensure_ascii=False) for r in bg_rows)) + '\n').encode('utf-8'))
			self.assertIn('abc/task-1', str(ScheduleGate().check('schedule', {'DurationSeconds': 5}, {'transcriptPath': str(tx_bg)}) or ''))
			tx_sub = Path(td) / 'sub.jsonl'
			sid = '11111111-2222-3333-4444-555555555555'
			sub_rows = [{'content': self._TRICKY, 'type': 'USER_INPUT'}, {'tool_calls': [{'args': {'Prompt': 'work'}, 'name': 'invoke_subagent'}], 'type': 'PLANNER_RESPONSE'}, {'content': f'{{"conversationId": "{sid}"}}', 'type': 'GENERIC'}]
			tx_sub.write_bytes(('\n'.join((json.dumps(r, ensure_ascii=False) for r in sub_rows)) + '\n').encode('utf-8'))
			self.assertIn(sid, str(dfh_evaluate_schedule_subagent_block(str(tx_sub), {'DurationSeconds': 5}, {}) or ''))
	# 2026-12-28
	# "Migrate hook and ledger JSONL readers to JsonlLineCodec":
	# https://github.com/dmitry-ai/harness/issues/1139
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td)
			tx = root / 'child.jsonl'
			parent_id = 'aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee'
			rows = [{'content': f'sender={parent_id} {self._TRICKY}', 'step_index': 0, 'type': 'SYSTEM_MESSAGE'}, {'content': self._TRICKY, 'step_index': 1, 'type': 'PLANNER_RESPONSE'}]
			tx.write_bytes(('\n'.join((json.dumps(r, ensure_ascii=False) for r in rows)) + '\n').encode('utf-8'))
			self.assertEqual((True, parent_id), IssueFirstInheritor._IssueFirstInheritor__find_parent_from_tx(tx))
			loaded = dfh_load_turn_rows({'source_file': str(tx)}, {'start_step': 0})
			self.assertEqual(2, len(loaded))
			self.assertEqual(self._TRICKY, loaded[1]['content'])
			inc_f = root / '\ua616/data/telemetry/turn-incidents.jsonl'
			inc_f.parent.mkdir(parents=True)
			inc_f.write_bytes((json.dumps({'detail': self._TRICKY, 'kind': 'exit_nonzero', 'turn_key': 'tk1'}, ensure_ascii=False) + '\n{bad}\n').encode('utf-8'))
			fails = CommandHygieneAuditSpecification.detect_cli_failures({'root': str(root), 'turn_state': {'key': 'tk1'}})
			self.assertEqual([self._TRICKY], [f['detail'] for f in fails])
	# 2026-12-28
	# "Migrate hook and ledger JSONL readers to JsonlLineCodec":
	# https://github.com/dmitry-ai/harness/issues/1139
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td)
			lp = root / 'land-attempts.jsonl'
			lp.write_bytes((json.dumps({'detail': self._TRICKY, 'ts': '2026-12-28T00:00:00+00:00', 'turn_key': 'tk1'}, ensure_ascii=False) + '\n{bad}\n').encode('utf-8'))
			recent = LandAttemptLedger.read_recent(root, ledger_path=lp, turn_key='tk1')
			self.assertEqual([self._TRICKY], [r['detail'] for r in recent])
			store = root / 'timings'
			store.mkdir()
			(store / HookTimingLogRepository.LOG_FILENAME).write_bytes((json.dumps({'conversation_id': 'c1', 'decision': 'allow', 'detail': self._TRICKY, 'elapsed_ms': 5.0, 'event': 'PreToolUse', 'script': 's.py', 'ts': '2026-12-28T00:00:00+00:00'}, ensure_ascii=False) + '\n{bad}\n').encode('utf-8'))
			q_rows = HookTimingLogRepository(store).query(conversation_id='c1')
			self.assertEqual([self._TRICKY], [r['detail'] for r in q_rows])
	# 2026-12-28
	# "Migrate transcript and rollout JSONL readers to JsonlLineCodec":
	# https://github.com/dmitry-ai/harness/issues/1141
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			fp = Path(td) / 'stream.jsonl'
			r1 = json.dumps({'msg': self._TRICKY, 'n': 1}, ensure_ascii=False)
			r2 = json.dumps({'msg': 'second', 'n': 2}, ensure_ascii=False)
			fp.write_bytes(f'\ufeff{r1}\r\n{r2}\n'.encode('utf-8'))
			self.assertEqual([r1, r2], list(JsonlLineCodec.iter_lines(fp)))
			self.assertEqual(r1, JsonlLineCodec.read_first_line(fp))
			self.assertEqual([], list(JsonlLineCodec.iter_lines(Path(td) / 'missing.jsonl')))
			self.assertEqual('', JsonlLineCodec.read_first_line(Path(td) / 'missing.jsonl'))
	# 2026-12-28
	# "Migrate transcript and rollout JSONL readers to JsonlLineCodec":
	# https://github.com/dmitry-ai/harness/issues/1141
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			rp = Path(td) / 'rollout.jsonl'
			c_rows = [{'payload': {'id': 'c1', 'note': self._TRICKY}, 'timestamp': '2026-12-28T00:00:00Z', 'type': 'session_meta'}, {'payload': {'turn_id': 't1', 'type': 'task_started'}, 'timestamp': '2026-12-28T00:00:01Z', 'type': 'event_msg'}, {'payload': {'effort': 'high', 'model': 'gpt-5', 'note': self._TRICKY, 'turn_id': 't1'}, 'type': 'turn_context'}, {'payload': {'turn_id': 't1', 'type': 'task_complete'}, 'timestamp': '2026-12-28T00:00:09Z', 'type': 'event_msg'}]
			rp.write_bytes(('\n'.join((json.dumps(r, ensure_ascii=False) for r in c_rows)) + '\n').encode('utf-8'))
			info = TranscriptReader.extract_codex_info(rp, turn_id='t1')
			self.assertEqual(('gpt-5', 'high', 1), (info['model'], info['effort'], info['turn_index']))
			_, ts_rows = TimesheetCommon(rp).load_jsonl_rows()
			self.assertEqual(4, len(ts_rows))
			self.assertEqual(self._TRICKY, ts_rows[0]['payload']['note'])
			ag_rows = dfh_read_ag_rows(rp)
			self.assertEqual(4, len(ag_rows))
			self.assertEqual(self._TRICKY, ag_rows[2]['payload']['note'])
	# 2026-12-28
	# "Migrate transcript and rollout JSONL readers to JsonlLineCodec":
	# https://github.com/dmitry-ai/harness/issues/1141
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td)
			rp = root / 'codex.jsonl'
			meta = {'payload': {'note': self._TRICKY, 'source': {'subagent': {'thread_spawn': {'parent_thread_id': 'parent-uuid-1'}}}}, 'type': 'session_meta'}
			rp.write_bytes((json.dumps(meta, ensure_ascii=False) + '\n{not-json-second-line\n').encode('utf-8'))
			self.assertEqual('parent-uuid-1', TurnScopeResolver._TurnScopeResolver__read_codex_parent_from_rollout(rp))
			tx = root / 'ag.jsonl'
			tx.write_bytes(('\ufeff' + json.dumps({'content': self._TRICKY, 'step_index': 1, 'type': 'USER_INPUT'}, ensure_ascii=False) + '\n').encode('utf-8'))
			out_tx = dfh_build_stop_transcript(tx, 'done-body', root / 'out')
			out_rows = JsonlLineCodec.parse_jsonl_objects(out_tx)
			self.assertEqual([self._TRICKY, 'done-body'], [r['content'] for r in out_rows])
	# 2026-12-30
	# "Register timeout_analytical_allow decision in hook timing telemetry consumers":
	# https://github.com/dmitry-ai/harness/issues/1361
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = HookTimingLogRepository(Path(td))
			rec = {'conversation_id': 'c2', 'cwd': 'C:/proj', 'decision': 'timeout_analytical_allow', 'detail': 'Hook watchdog timeout after 25s', 'elapsed_ms': 25001.0, 'event': 'PreToolUse', 'script': 'check_rules_and_server_gate.py', 'snapshot_sha': 's1', 'ts': '2026-12-30T09:00:00+00:00'}
			self.assertTrue(repo.append_record(rec) and repo.append_record({**rec, 'ts': '2026-12-30T09:00:05+00:00'}))
			rows = repo.query(conversation_id='c2')
			self.assertEqual(('C:/proj', 'Hook watchdog timeout after 25s'), (rows[0].get('cwd'), rows[0].get('detail')))
			tc = {'conversation_id': 'c2', 'start_step': 1, 'start_ts': '2026-12-30T08:59:00+00:00'}
			hits = CommandIncidentClassifier.collect_turn_timeout_incidents(tc, store_dir=td)
			self.assertEqual(['timeout_analytical_allow', 'timeout_analytical_allow'], [h['kind'] for h in hits])
			self.assertEqual([], CommandIncidentClassifier.detect_repeated_infra_incidents([], tc, store_dir=td))