# 2026-12-16 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-16 "Implement SQLite PLANNER_RESPONSE fallback for Antigravity review proof": https://github.com/dmitry-ai/harness/issues/753
from __future__ import annotations
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
_WT_ROOT = Path(__file__).resolve().parents[1]
if str(_WT_ROOT / 'scripts') not in sys.path:
	sys.path.insert(0, str(_WT_ROOT / 'scripts'))
from Df.Harness.lib.ag_review_wait import dfh_wait_for_reviewer_final_step
# @used-by :func:`_planner_payload()`
def _pb_field(number: int, wire_type: int, raw: bytes) -> bytes:
	return _varint_bytes((number << 3) | wire_type) + raw
# @used-by :meth:`AgReviewSqliteFallbackTests.test_01_sqlite_planner_fallback_recovers_lagging_transcript()`
# @used-by :meth:`AgReviewSqliteFallbackTests.test_02_sqlite_planner_ignores_step_with_tool_calls()`
# @used-by :meth:`AgReviewSqliteFallbackTests.test_03_sqlite_planner_rejects_later_non_planner_step()`
def _planner_payload(text: str, *, with_tool_call: bool=False) -> bytes:
	inner = bytearray()
	if with_tool_call:
		inner.extend(_pb_field(7, 2, _varint_bytes(4) + b'call'))
	if text:
		encoded = text.encode('utf-8')
		inner.extend(_pb_field(1, 2, _varint_bytes(len(encoded)) + encoded))
		inner.extend(_pb_field(8, 2, _varint_bytes(len(encoded)) + encoded))
	body = bytes(inner)
	return _pb_field(1, 0, _varint_bytes(15)) + _pb_field(4, 0, _varint_bytes(3)) + _pb_field(20, 2, _varint_bytes(len(body)) + body)
# @used-by :func:`_pb_field()`
# @used-by :func:`_planner_payload()`
def _varint_bytes(value: int) -> bytes:
	out = bytearray()
	cur = value
	while True:
		part = cur & 127
		cur >>= 7
		if cur:
			out.append(part | 128)
		else:
			out.append(part)
			break
	return bytes(out)
class AgReviewSqliteFallbackTests(unittest.TestCase):
	# @used-by :meth:`AgReviewSqliteFallbackTests.test_01_sqlite_planner_fallback_recovers_lagging_transcript()`
	# @used-by :meth:`AgReviewSqliteFallbackTests.test_02_sqlite_planner_ignores_step_with_tool_calls()`
	# @used-by :meth:`AgReviewSqliteFallbackTests.test_03_sqlite_planner_rejects_later_non_planner_step()`
	def _setup_trace(self, tmp: Path, rows_db: list[tuple[int, int, int, int, bytes | None]]) -> tuple[dict, Path, str]:
		cid = '11111111-1111-1111-1111-111111111111'
		brain = tmp / 'brain'
		conv_db = tmp / 'conversations.db'
		sqlite3.connect(conv_db).close()
		t_path = brain / cid / '.system_generated' / 'logs' / 'transcript.jsonl'
		t_path.parent.mkdir(parents=True, exist_ok=True)
		t_path.write_text('{"step_index":0,"type":"USER_INPUT","content":"audit"}\n{"step_index":1,"type":"GENERIC","status":"DONE","content":"ok"}\n', encoding='utf-8')
		db_path = tmp / f'{cid}.db'
		conn = sqlite3.connect(db_path)
		conn.execute('CREATE TABLE steps (idx INTEGER PRIMARY KEY, step_type INTEGER, status INTEGER, step_format INTEGER, step_payload BLOB)')
		conn.executemany('INSERT INTO steps VALUES (?,?,?,?,?)', rows_db)
		conn.commit()
		conn.close()
		return ({'brain_dir': brain, 'conversations_db': conv_db}, tmp, cid)
	# @used-by :mod:`unittest`
	def test_01_sqlite_planner_fallback_recovers_lagging_transcript(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			expected = '{"schema_version": 2, "result": "approved"}'
			paths, backend, cid = self._setup_trace(Path(td), [(2, 15, 3, 0, _planner_payload(expected))])
			t_path = paths['brain_dir'] / cid / '.system_generated' / 'logs' / 'transcript.jsonl'
			raw_disk = t_path.read_bytes()
			_, raw, rows, last = dfh_wait_for_reviewer_final_step(paths, backend, cid, transcript_path_fn=lambda b, c: Path(b) / c / '.system_generated' / 'logs' / 'transcript.jsonl', db_path_fn=lambda b, c, paths=None: Path(b) / f'{c}.db', completed_statuses=(3,))
			self.assertEqual(raw, raw_disk)
			self.assertEqual(2, last['step_index'])
			self.assertEqual('PLANNER_RESPONSE', last['type'])
			self.assertEqual(expected, last['content'])
			self.assertEqual(3, len(rows))
	# @used-by :mod:`unittest`
	def test_02_sqlite_planner_ignores_step_with_tool_calls(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			paths, backend, cid = self._setup_trace(Path(td), [(2, 15, 3, 0, _planner_payload('text', with_tool_call=True))])
			with self.assertRaises(ValueError) as ctx:
				dfh_wait_for_reviewer_final_step(paths, backend, cid, transcript_path_fn=lambda b, c: Path(b) / c / '.system_generated' / 'logs' / 'transcript.jsonl', db_path_fn=lambda b, c, paths=None: Path(b) / f'{c}.db', completed_statuses=(3,))
			self.assertIn('no successful final response', str(ctx.exception))
	# @used-by :mod:`unittest`
	def test_03_sqlite_planner_rejects_later_non_planner_step(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			paths, backend, cid = self._setup_trace(Path(td), [(2, 15, 3, 0, _planner_payload('done')), (3, 132, 3, 0, b'')])
			with self.assertRaises(ValueError):
				dfh_wait_for_reviewer_final_step(paths, backend, cid, transcript_path_fn=lambda b, c: Path(b) / c / '.system_generated' / 'logs' / 'transcript.jsonl', db_path_fn=lambda b, c, paths=None: Path(b) / f'{c}.db', completed_statuses=(3,))
if '__main__' == __name__:
	unittest.main()
