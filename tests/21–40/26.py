# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Hook.MarkdownSlopGate import MarkdownSlopGate
from Df.Harness.Hook.PreInvocationGate import PreInvocationGate
from Df.Harness.Hook.RulesServerGate import RulesServerGate
from Df.Harness.Hook.StopGate import StopGate
from Df.Harness.Journal.ArtifactBackfillReconciler import ArtifactBackfillReconciler
from Df.Harness.lib import hook_trace_cache as htc
from Df.Harness.lib.ag_review_wait import dfh_wait_for_reviewer_final_step
from Df.Harness.lib.hook_pre_invocation_ops import dfh_terminate_error
from agent_tools import hook_runtime, workflow
import check_markdown_slop
import io
import json
import sqlite3
import tempfile
import unittest
# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
class T26(unittest.TestCase):
	_PRE_INV_IN = frozenset({'conversationId', 'cwd', 'sessionId', 'transcriptPath', 'workspacePaths'})
	_PRE_INV_OUT = frozenset({'injectSteps', 'terminationBehavior'})
	_PRE_TOOL_IN = frozenset({'conversationId', 'cwd', 'sessionId', 'toolCall', 'transcriptPath'})
	_PRE_TOOL_OUT = frozenset({'decision', 'overwrite', 'reason'})
	_STOP_IN = frozenset({'continuationActive', 'conversationId', 'cwd', 'error', 'executionNum', 'fullyIdle', 'hookEventName', 'lastUserInput', 'sessionId', 'terminationReason', 'transcriptPath', 'workspacePaths'})
	_STOP_OUT = frozenset({'decision', 'reason'})
	_SYNTH_KEYS = frozenset({'compaction_count', 'turnKey', 'turn_key'})
	_TEST_KEYS = frozenset({'enforce_arch_audit'})
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :meth:`T26._planner_payload()`
	@staticmethod
	def _pb_field(number: int, wire_type: int, raw: bytes) -> bytes:
		return T26._varint_bytes((number << 3) | wire_type) + raw
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :meth:`T26.t5()`
	# @used-by :meth:`T26.t6()`
	@staticmethod
	def _planner_payload(text: str, *, with_tool_call: bool=False) -> bytes:
		inner = bytearray()
		if with_tool_call:
			inner.extend(T26._pb_field(7, 2, T26._varint_bytes(4) + b'call'))
		if text:
			enc = text.encode('utf-8')
			inner.extend(T26._pb_field(1, 2, T26._varint_bytes(len(enc)) + enc))
			inner.extend(T26._pb_field(8, 2, T26._varint_bytes(len(enc)) + enc))
		body = bytes(inner)
		return T26._pb_field(1, 0, T26._varint_bytes(15)) + T26._pb_field(4, 0, T26._varint_bytes(3)) + T26._pb_field(20, 2, T26._varint_bytes(len(body)) + body)
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :meth:`T26.t5()`
	# @used-by :meth:`T26.t6()`
	@staticmethod
	def _setup_trace(tmp: Path, rows_db: list[tuple[int, int, int, int, bytes | None]]) -> tuple[dict, Path, str]:
		tmp.mkdir(parents=True, exist_ok=True)
		cid, brain, conv_db = ('11111111-1111-1111-1111-111111111111', tmp / 'brain', tmp / 'conversations.db')
		sqlite3.connect(conv_db).close()
		t_path = brain / cid / '.system_generated' / 'logs' / 'transcript.jsonl'
		t_path.parent.mkdir(parents=True, exist_ok=True)
		t_path.write_text('{"step_index":0,"type":"USER_INPUT","content":"audit"}\n{"step_index":1,"type":"GENERIC","status":"DONE","content":"ok"}\n', encoding='utf-8')
		conn = sqlite3.connect(tmp / f'{cid}.db')
		conn.execute('CREATE TABLE steps (idx INTEGER PRIMARY KEY, step_type INTEGER, status INTEGER, step_format INTEGER, step_payload BLOB)')
		conn.executemany('INSERT INTO steps VALUES (?,?,?,?,?)', rows_db)
		conn.commit()
		conn.close()
		return ({'brain_dir': brain, 'conversations_db': conv_db}, tmp, cid)
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :meth:`T26._pb_field()`
	# @used-by :meth:`T26._planner_payload()`
	@staticmethod
	def _varint_bytes(value: int) -> bytes:
		out, cur = (bytearray(), value)
		while True:
			part, cur = (cur & 127, cur >> 7)
			if cur:
				out.append(part | 128)
			else:
				out.append(part)
				break
		return bytes(out)
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			hooks_fp = root / 'hooks.json'
			hooks_fp.write_text(json.dumps({'hooks': {'PreInvocation': [], 'PreToolUse': [], 'Stop': []}}), encoding='utf-8')
			cfg = json.loads(hooks_fp.read_text(encoding='utf-8'))
			events = {ev for grp in cfg.values() if isinstance(grp, dict) for ev in grp}
			self.assertEqual({'PreInvocation', 'PreToolUse', 'Stop'}, events)
			self.assertTrue('PostToolUse' not in events and 'SubagentStop' not in events)
			payload = {'conversationId': '11111111-1111-4111-8111-111111111111', 'cwd': str(root), 'workspacePaths': [str(root)]}
			self.assertTrue(set(payload).issubset(T26._PRE_INV_IN) and (not (set(payload) & T26._SYNTH_KEYS)))
			self.assertEqual({}, PreInvocationGate({}).run())
			out_term = dfh_terminate_error('Contract violation')
			self.assertTrue(set(out_term).issubset(T26._PRE_INV_OUT) and 'terminationReason' not in out_term)
			self.assertEqual('terminate', out_term['terminationBehavior'])
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			pt_in = {'conversationId': '11111111-1111-4111-8111-111111111111', 'cwd': td, 'toolCall': {'args': {'Path': str(Path(td) / 'a.txt')}, 'name': 'read_file'}}
			self.assertTrue(set(pt_in).issubset(T26._PRE_TOOL_IN) and (not (set(pt_in) & (T26._SYNTH_KEYS | T26._TEST_KEYS))))
			dec_r = RulesServerGate(pt_in).run()
			self.assertTrue(dec_r.get('decision') in ('allow', 'deny') and set(dec_r).issubset(T26._PRE_TOOL_OUT))
			dec_m = MarkdownSlopGate(pt_in).run()
			self.assertTrue(dec_m.get('decision') in ('allow', 'deny') and set(dec_m).issubset(T26._PRE_TOOL_OUT))
			st_in = {'continuationActive': False, 'conversationId': '11111111-1111-4111-8111-111111111111', 'cwd': td, 'error': False, 'executionNum': 0, 'fullyIdle': True, 'hookEventName': 'Stop', 'lastUserInput': 'hi', 'terminationReason': 'NO_TOOL_CALL'}
			self.assertTrue(set(st_in).issubset(T26._STOP_IN) and (not (set(st_in) & T26._SYNTH_KEYS)))
			dec_s = StopGate(st_in, backend_override=Path(td) / 'ag', settings_fn=lambda: {}).run()
			self.assertTrue(dec_s.get('decision') in ('allow', 'continue') and set(dec_s).issubset(T26._STOP_OUT))
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		hook_doc = '---\ntitle: Demo\n---\nFirst sentence here. Second sentence on same line.\nNext run-on line\n'
		hook_issues = hook_runtime.scan_doc4_sentence_issues(hook_doc, mode='hook')
		self.assertEqual(hook_issues, check_markdown_slop.markdown_slop_issues(hook_doc))
		self.assertTrue(any(('multiple sentences' in item for item in hook_issues)) and any(('hard line break' in item for item in hook_issues)))
		wf_doc = '- **Item**: First sentence here. Second sentence ends here.\nAlpha beta gamma delta. Epsilon zeta eta theta.\n'
		wf_issues = hook_runtime.scan_doc4_sentence_issues(wf_doc, mode='workflow')
		self.assertEqual(wf_issues, workflow.doc4_sentence_issues(wf_doc))
		self.assertEqual(2, len(wf_issues))
		with tempfile.TemporaryDirectory() as td:
			tdir = Path(td)
			(tdir / 'turn1.json').write_text(json.dumps({'id': 1, 'status': 'open'}), encoding='utf-8')
			(tdir / 'turn1-checkpoint-recovery.json').write_text(json.dumps({'status': 'open'}), encoding='utf-8')
			(tdir / 'turn1-similar-exemptions.json').write_text(json.dumps({'status': 'open'}), encoding='utf-8')
			(tdir / 'broken.json').write_text('{bad', encoding='utf-8')
			self.assertEqual([('turn1.json', 1)], [(p.name, d['id']) for p, d in hook_runtime.iter_turn_state_files(tdir)])
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			tfile = Path(td) / 'transcript_full.jsonl'
			rows = (
				{'content': 'old', 'step_index': 1, 'type': 'USER_INPUT'},
				{'content': 'old reply', 'step_index': 2, 'type': 'PLANNER_RESPONSE'},
				{'content': 'new', 'step_index': 3, 'type': 'USER_INPUT'},
				{'content': 'new reply', 'step_index': 4, 'type': 'PLANNER_RESPONSE'},
			)
			tfile.write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
			_, last_idx, seg_pos = hook_runtime.read_last_user_segment(tfile)
			self.assertEqual((2, [4]), (last_idx, [r['step_index'] for r in seg_pos]))
			_, last_step, seg_step = hook_runtime.read_last_user_segment(tfile, by_step_index=True)
			self.assertEqual((3, [4]), (last_step, [r['step_index'] for r in seg_step]))
		out_ok, out_err = (io.StringIO(), io.StringIO())
		res_ok = hook_runtime.run_json_hook(lambda p: {'decision': 'deny', 'reason': p['k']}, stdin=io.StringIO('{"k":"blocked"}'), stdout=out_ok)
		self.assertEqual({'decision': 'deny', 'reason': 'blocked'}, res_ok)
		self.assertEqual(res_ok, json.loads(out_ok.getvalue()))
		res_err = hook_runtime.run_json_hook(lambda _p: (_ for _ in ()).throw(RuntimeError('transient')), stdin=io.StringIO('{"k":"x"}'), stdout=out_err)
		self.assertEqual({'decision': 'allow'}, res_err)
		self.assertEqual({'decision': 'allow'}, json.loads(out_err.getvalue()))
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			expected = '{"schema_version": 2, "result": "approved"}'
			paths, backend, cid = T26._setup_trace(Path(td), [(2, 15, 3, 0, T26._planner_payload(expected))])
			raw_disk = (paths['brain_dir'] / cid / '.system_generated' / 'logs' / 'transcript.jsonl').read_bytes()
			_, raw, rows, last = dfh_wait_for_reviewer_final_step(paths, backend, cid, transcript_path_fn=lambda b, c: Path(b) / c / '.system_generated' / 'logs' / 'transcript.jsonl', db_path_fn=lambda b, c, paths=None: Path(b) / f'{c}.db', completed_statuses=(3,))
			self.assertEqual((raw_disk, 2, 'PLANNER_RESPONSE', expected, 3), (raw, last['step_index'], last['type'], last['content'], len(rows)))
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td)
			p1, b1, c1 = T26._setup_trace(root / 'one', [(2, 15, 3, 0, T26._planner_payload('text', with_tool_call=True))])
			with self.assertRaises(ValueError) as ctx:
				dfh_wait_for_reviewer_final_step(p1, b1, c1, transcript_path_fn=lambda b, c: Path(b) / c / '.system_generated' / 'logs' / 'transcript.jsonl', db_path_fn=lambda b, c, paths=None: Path(b) / f'{c}.db', completed_statuses=(3,))
			self.assertIn('no successful final response', str(ctx.exception))
			p2, b2, c2 = T26._setup_trace(root / 'two', [(2, 15, 3, 0, T26._planner_payload('done')), (3, 132, 3, 0, b'')])
			with self.assertRaises(ValueError):
				dfh_wait_for_reviewer_final_step(p2, b2, c2, transcript_path_fn=lambda b, c: Path(b) / c / '.system_generated' / 'logs' / 'transcript.jsonl', db_path_fn=lambda b, c, paths=None: Path(b) / f'{c}.db', completed_statuses=(3,))
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve() / 'proj'
			turns_dir = proj / '\ua616/data/turns'
			turns_dir.mkdir(parents=True)
			cid = '11111111-2222-4333-8444-555555555555'
			(turns_dir / f'{cid}-trace-index.json').write_text(json.dumps({'offset': 10, 'rows': [{'step_index': 0, 'type': 'USER_INPUT'}]}), encoding='utf-8')
			combined = {'offset': 20, 'rows': [{'step_index': 0, 'type': 'USER_INPUT'}, {'step_index': 1, 'type': 'PLANNER_RESPONSE'}]}
			rec = ArtifactBackfillReconciler(proj)
			with patch.object(htc, 'dfh_load_disk_index', return_value=combined) as spy_load:
				rows = rec._ArtifactBackfillReconciler__load_ag_rows(cid, None, None)
			self.assertEqual((1, [0, 1]), (spy_load.call_count, [int(r['step_index']) for r in rows]))