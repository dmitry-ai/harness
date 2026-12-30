# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest import mock
import io
import json
import os
import tempfile
import unittest
# 2026-12-31
# "Truncate NUL tails and fsync durable JSONL appenders": https://github.com/dmitry-ai/harness/issues/1436
class T197(unittest.TestCase):
	# 2026-12-31
	# "Truncate NUL tails and fsync durable JSONL appenders":
	# https://github.com/dmitry-ai/harness/issues/1436
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t1(self) -> None:
		from Df.Harness.Receipt.AtomicJsonlAppender import AtomicJsonlAppender
		with tempfile.TemporaryDirectory() as td:
			fp = Path(td) / 'executions.jsonl'
			fp.write_bytes(b'{"id":1}\n' + b'\x00' * 2900)
			calls: list[int] = []
			app = AtomicJsonlAppender(fp)
			with mock.patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '0'}, clear=False), mock.patch('os.fsync', side_effect=calls.append):
				self.assertTrue(app.append_line({'id': 2}))
			self.assertEqual(1, len(calls))
			self.assertNotIn(b'\x00', fp.read_bytes())
			self.assertEqual([{'id': 1}, {'id': 2}], app.read_records())
	# 2026-12-31
	# "Truncate NUL tails and fsync durable JSONL appenders":
	# https://github.com/dmitry-ai/harness/issues/1436
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t2(self) -> None:
		from Df.Harness.Perf.HookTimingLogRepository import HookTimingLogRepository
		with tempfile.TemporaryDirectory() as td:
			repo = HookTimingLogRepository(Path(td))
			base = {'conversation_id': 'c1', 'decision': 'allow', 'elapsed_ms': 1.0, 'event': 'PreToolUse', 'script': 's.py', 'snapshot_sha': 'a', 'ts': '2026-12-31T00:00:00Z'}
			repo.log_path().write_bytes((json.dumps(base) + '\n').encode('utf-8') + b'\x00' * 2900)
			calls: list[int] = []
			with mock.patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '0'}, clear=False), mock.patch('os.fsync', side_effect=calls.append):
				self.assertTrue(repo.append_record({**base, 'ts': '2026-12-31T00:00:01Z'}))
			self.assertEqual(1, len(calls))
			self.assertNotIn(b'\x00', repo.log_path().read_bytes())
			self.assertEqual(2, len(repo.query(conversation_id='c1')))
	# 2026-12-31
	# "Truncate NUL tails and fsync durable JSONL appenders":
	# https://github.com/dmitry-ai/harness/issues/1436
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t3(self) -> None:
		from Df.Harness.Hook.TraceStepJournal import TraceStepJournal
		with tempfile.TemporaryDirectory() as td:
			idx = Path(td) / 'trace.idx.json'
			base = {'offset': 10, 'rows': [{'s': 1}], 'tail_len': 2, 'tail_sha256': 'aa', 'version': 2}
			idx.write_text(json.dumps(base), encoding='utf-8')
			jpath = TraceStepJournal.journal_path(idx)
			jpath.write_bytes(b'{"offset":20,"prev_offset":10,"rows":[{"s":2}],"tail_len":2,"tail_sha256":"bb"}\n' + b'\x00' * 2900)
			calls: list[int] = []
			with mock.patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '0'}, clear=False), mock.patch('os.fsync', side_effect=calls.append):
				TraceStepJournal.append_delta(idx, io.BytesIO(b'x' * 30), 'src', 20, 30, [{'s': 1}, {'s': 2}, {'s': 3}], [{'s': 3}], 1, to_entry=lambda r, **_kw: dict(r), read_slice_sha256=lambda *_a: 'cc', replace_bytes=lambda p, b: p.write_bytes(b))
			self.assertEqual(1, len(calls))
			self.assertNotIn(b'\x00', jpath.read_bytes())
			comb, count = TraceStepJournal.load_combined(idx, base)
			self.assertEqual(2, count)
			self.assertEqual([{'s': 1}, {'s': 2}, {'s': 3}], comb['rows'])
	# 2026-12-31
	# "Truncate NUL tails and fsync durable JSONL appenders":
	# https://github.com/dmitry-ai/harness/issues/1436
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t4(self) -> None:
		from Df.Harness.Codec.JsonlLineCodec import JsonlLineCodec
		with tempfile.TemporaryDirectory() as td:
			fp = Path(td) / 'mixed.jsonl'
			raw = b'{"a":1}\n' + b'\x00' * 16 + b'{"b":2}\n' + b'\x00' * 32 + b'\n{"c":3}' + b'\x00' * 8 + b'\n'
			fp.write_bytes(raw)
			want = [{'a': 1}, {'b': 2}, {'c': 3}]
			self.assertEqual(want, JsonlLineCodec.read_file_dicts(fp))
			self.assertEqual(want, list(JsonlLineCodec.iter_file_dicts(fp)))
			self.assertEqual(want, [row for _, row in JsonlLineCodec.read_indexed_dicts(fp)])
			self.assertEqual(want, JsonlLineCodec.read_jsonl_dicts(fp, strict=False))
			entries, _, trunc = JsonlLineCodec.parse_bytes_prefix(raw)
			self.assertFalse(trunc)
			self.assertEqual(want, [row for _, _, row in entries])
			self.assertEqual(want, [json.loads(raw[lo:lo + ll].decode('utf-8')) for lo, ll, _ in entries])
			with self.assertRaises(ValueError):
				JsonlLineCodec.read_jsonl_dicts(fp, strict=True)
	# 2026-12-31
	# "Truncate NUL tails and fsync durable JSONL appenders":
	# https://github.com/dmitry-ai/harness/issues/1436
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t5(self) -> None:
		from Df.Harness.Perf.HookTimingLogRepository import HookTimingLogRepository
		from Df.Harness.Receipt.AtomicJsonlAppender import AtomicJsonlAppender
		with tempfile.TemporaryDirectory() as td:
			fp = Path(td) / 'concurrent.jsonl'
			fp.write_bytes(b'{"id":1}\n')
			app, seen_during_fsync = (AtomicJsonlAppender(fp), [])
			with mock.patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '0'}, clear=False), mock.patch('os.fsync', side_effect=lambda _fd: seen_during_fsync.extend(app.read_records())):
				self.assertTrue(app.append_line({'id': 2}))
			self.assertTrue(AtomicJsonlAppender.lock_path(fp).is_file())
			self.assertEqual([{'id': 1}, {'id': 2}], seen_during_fsync)
			repo = HookTimingLogRepository(Path(td), max_bytes=10)
			repo.log_path().write_bytes(b'{"ts":"2026-12-31T00:00:00Z"}\n')
			self.assertTrue(repo.rotate_if_needed())
			self.assertTrue(repo.backup_path().is_file())
	# 2026-12-31
	# "Truncate NUL tails and fsync durable JSONL appenders":
	# https://github.com/dmitry-ai/harness/issues/1436
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t6(self) -> None:
		from Df.Harness.Receipt.AtomicJsonlAppender import AtomicJsonlAppender
		with tempfile.TemporaryDirectory() as td:
			fp = Path(td) / 'chunk-boundary.jsonl'
			fp.write_bytes(b'{"id":1}' + b'\x00' * 8192)
			app = AtomicJsonlAppender(fp)
			self.assertEqual([{'id': 1}], app.read_records())
			with mock.patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '1'}, clear=False):
				self.assertTrue(app.append_line({'id': 2}))
			self.assertEqual(b'{"id":1}\n{"id":2}\n', fp.read_bytes())
			self.assertEqual([{'id': 1}, {'id': 2}], app.read_records())
	# 2026-12-31
	# "Route ActiveTurnPointer writes through AtomicWriter":
	# https://github.com/dmitry-ai/harness/issues/1439
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t7(self) -> None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		with tempfile.TemporaryDirectory() as td:
			tdir, orig_rep, tries, synced = (Path(td), os.replace, [0], [])
			# 2026-12-31
			# "Route ActiveTurnPointer writes through AtomicWriter":
			# https://github.com/dmitry-ai/harness/issues/1439
			# @used-by :meth:`T197.t7()`
			def _flaky(src: Path, tgt: Path) -> None:
				tries[0] += 1
				if 1 == tries[0]:
					raise PermissionError('locked')
				orig_rep(src, tgt)
			with mock.patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '0'}, clear=False), mock.patch('os.fsync', side_effect=synced.append), mock.patch('os.replace', side_effect=_flaky), mock.patch('time.sleep'):
				written = ActiveTurnPointer.write(tdir, '11111111-1111-4111-8111-111111111111', {'role': 'primary', 'turn_key': 'tk1'})
			self.assertIsNotNone(written)
			self.assertEqual((1, 2, []), (len(synced), tries[0], [p for p in tdir.iterdir() if p.name.startswith('.')]))
			with mock.patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '1'}, clear=False), mock.patch('os.replace', side_effect=OSError('disk full')):
				self.assertIsNone(ActiveTurnPointer.write(tdir, '22222222-2222-4222-8222-222222222222', {'role': 'primary', 'turn_key': 'tk2'}))
			self.assertEqual([], [p for p in tdir.iterdir() if p.name.startswith('.')])
	# 2026-12-31
	# "Route PerTestDurationPlugin shards through AtomicWriter":
	# https://github.com/dmitry-ai/harness/issues/1443
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t8(self) -> None:
		from Df.Harness.Receipt.PerTestDurationPlugin import PerTestDurationPlugin
		with tempfile.TemporaryDirectory() as td:
			sdir, orig_rep, tries, synced = (Path(td), os.replace, [0], [])
			# 2026-12-31
			# "Route PerTestDurationPlugin shards through AtomicWriter":
			# https://github.com/dmitry-ai/harness/issues/1443
			# @used-by :meth:`T197.t8()`
			def _flaky(src: Path, tgt: Path) -> None:
				tries[0] += 1
				if 1 == tries[0]:
					raise PermissionError('locked')
				orig_rep(src, tgt)
			rec = {'tests/1–20/1.py::T1::t1': {'call': 0.01, 'passed': True, 'setup': 0.0, 'teardown': 0.0, 'total': 0.01}}
			with mock.patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '0'}, clear=False), mock.patch('os.fsync', side_effect=synced.append), mock.patch('os.replace', side_effect=_flaky), mock.patch('time.sleep'):
				written = PerTestDurationPlugin.write_records_shard(sdir, rec, worker='gw0')
			self.assertIsNotNone(written)
			self.assertEqual((1, 2, []), (len(synced), tries[0], [p for p in sdir.iterdir() if p.name.startswith('.') or '.tmp' == p.suffix]))
			with mock.patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '1'}, clear=False), mock.patch('os.replace', side_effect=OSError('disk full')):
				with self.assertRaises(OSError):
					PerTestDurationPlugin.write_records_shard(sdir, rec, worker='gw1')
			self.assertEqual([], [p for p in sdir.iterdir() if p.name.startswith('.') or '.tmp' == p.suffix])
	# 2026-12-31
	# "Harden check_pre_invocation fast context writes with stdlib fsync":
	# https://github.com/dmitry-ai/harness/issues/1444
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t9(self) -> None:
		import check_pre_invocation
		with tempfile.TemporaryDirectory() as td:
			tdir, orig_rep, tries, synced = (Path(td), os.replace, [0], [])
			# 2026-12-31
			# "Harden check_pre_invocation fast context writes with stdlib fsync":
			# https://github.com/dmitry-ai/harness/issues/1444
			# @used-by :meth:`T197.t9()`
			def _flaky(src: Path, tgt: Path) -> None:
				tries[0] += 1
				if 1 == tries[0]:
					raise PermissionError('locked')
				orig_rep(src, tgt)
			cid = '11111111-1111-4111-8111-111111111111'
			with mock.patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '0'}, clear=False), mock.patch('os.fsync', side_effect=synced.append), mock.patch('os.replace', side_effect=_flaky), mock.patch('time.sleep'):
				check_pre_invocation._fast_write_active_context(tdir, cid, {'role': 'primary', 'turn_key': 'tk1'})
			self.assertTrue((tdir / f'{cid}-active-context.json').is_file())
			self.assertEqual((1, 2, []), (len(synced), tries[0], [p for p in tdir.iterdir() if p.name.startswith('.')]))
			with mock.patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '1'}, clear=False), mock.patch('os.replace', side_effect=OSError('disk full')):
				check_pre_invocation._fast_write_active_context(tdir, '22222222-2222-4222-8222-222222222222', {'role': 'primary'})
			self.assertEqual([], [p for p in tdir.iterdir() if p.name.startswith('.')])