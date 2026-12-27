# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Arch.RoundProofSliceSpecification import RoundProofSliceSpecification
from Df.Harness.Codec.JsonlLineCodec import JsonlLineCodec
from Df.Harness.Hook.TraceEventCache import TraceEventCache
from Df.Harness.Hook.TraceStepJournal import TraceStepJournal
from Df.Harness.Receipt.AtomicJsonlAppender import AtomicJsonlAppender
from Df.Harness.lib.hook_runtime_ops import dfh_read_jsonl_dicts
from Df.Harness.lib.hook_trace_cache import MEM_CACHE, dfh_clear_in_process_trace_cache, dfh_load_disk_index, dfh_read_from_disk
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