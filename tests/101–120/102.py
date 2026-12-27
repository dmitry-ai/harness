# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-28
# "Migrate Codex and checkpoint JSONL readers to JsonlLineCodec":
# https://github.com/dmitry-ai/harness/issues/1142
from Df.Harness.Codec.JsonlLineCodec import JsonlLineCodec
from Df.Harness.Issue.IssueFirstCheckpointStore import IssueFirstCheckpointStore
from Df.Harness.Platform.Codex.TokenSummarizer import TokenSummarizer
from Df.Harness.Platform.Codex.TurnScanner import TurnScanner
from Df.Harness.Tdd.TddCheckpointProjection import TddCheckpointProjection
from Df.Harness.lib.codex_trace import SUBAGENT_PARENT_CACHE, _parse_codex_rollout_rows
from pathlib import Path
import hashlib
import json
import tempfile
import unittest
# 2026-12-28
# "Migrate Codex and checkpoint JSONL readers to JsonlLineCodec":
# https://github.com/dmitry-ai/harness/issues/1142
class T102(unittest.TestCase):
	_TRICKY = 'a\x85b\x1ec\u2028d\u2029e\rf'
	# 2026-12-28
	# "Migrate Codex and checkpoint JSONL readers to JsonlLineCodec":
	# https://github.com/dmitry-ai/harness/issues/1142
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		r1 = json.dumps({'content': self._TRICKY, 'step_index': 1, 'type': 'PLANNER_RESPONSE'}, ensure_ascii=False)
		r2 = json.dumps({'content': 'ok', 'step_index': 2, 'type': 'GENERIC'}, ensure_ascii=False)
		raw = f'\ufeff{r1}\r\n{r2}\n'.encode('utf-8')
		self.assertEqual([(0, r1), (1, r2)], list(JsonlLineCodec.iter_indexed_lines(raw)))
		with tempfile.TemporaryDirectory() as td:
			fp = Path(td) / 'idx.jsonl'
			fp.write_bytes(raw)
			self.assertEqual([(0, r1), (1, r2)], list(JsonlLineCodec.iter_indexed_lines(fp)))
		parsed = JsonlLineCodec.parse_step_tail_lines(raw, 0)
		self.assertIsNotNone(parsed)
		rows, offs = parsed
		self.assertEqual([self._TRICKY, 'ok'], [r['content'] for r in rows])
		self.assertEqual(len(raw), offs[-1])
		self.assertIsNone(JsonlLineCodec.parse_step_tail_lines((json.dumps({'step_index': 3, 'type': 'USER_INPUT'}) + '\n').encode('utf-8'), 10))
		self.assertIsNone(JsonlLineCodec.parse_step_tail_lines(b'{bad}\n', 0))
	# 2026-12-28
	# "Migrate Codex and checkpoint JSONL readers to JsonlLineCodec":
	# https://github.com/dmitry-ai/harness/issues/1142
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		c_rows = [{'payload': {'id': 'cid-1', 'note': self._TRICKY}, 'type': 'session_meta'}, {'payload': {'model': 'gpt-5', 'note': self._TRICKY, 'turn_id': 't1'}, 'type': 'turn_context'}, {'payload': {'thread_id': 'cid-1', 'turn_id': 't1', 'usage': {'cached_input_tokens': 2, 'input_tokens': 10, 'output_tokens': 5}}, 'type': 'token_usage_record'}]
		raw = ('\ufeff' + '\n'.join((json.dumps(r, ensure_ascii=False) for r in c_rows)) + '\n').encode('utf-8')
		parsed = _parse_codex_rollout_rows(raw, 'cid-1')
		self.assertEqual([(0, 'session_meta'), (1, 'turn_context')], [(i, obj['type']) for i, obj in parsed])
		self.assertEqual(self._TRICKY, parsed[0][1]['payload']['note'])
		with self.assertRaisesRegex(ValueError, 'partial record'):
			_parse_codex_rollout_rows(b'\xff\xfe\n', 'cid-1')
		with tempfile.TemporaryDirectory() as td:
			rp = Path(td) / 'rollout.jsonl'
			rp.write_bytes(raw)
			summary = TokenSummarizer([rp]).run()
			self.assertEqual(10, summary['tokens']['input_tokens']['known_sum'])
	# 2026-12-28
	# "Migrate Codex and checkpoint JSONL readers to JsonlLineCodec":
	# https://github.com/dmitry-ai/harness/issues/1142
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		SUBAGENT_PARENT_CACHE.clear()
		with tempfile.TemporaryDirectory() as td:
			rp = Path(td) / 'child.jsonl'
			meta = {'payload': {'note': self._TRICKY, 'source': {'subagent': {'thread_spawn': {'parent_thread_id': 'parent-1142'}}}}, 'type': 'session_meta'}
			rp.write_bytes(('\ufeff' + json.dumps(meta, ensure_ascii=False) + '\n{corrupt-second-line\n').encode('utf-8'))
			scanner = TurnScanner.__new__(TurnScanner)
			self.assertEqual('parent-1142', scanner._TurnScanner__read_rollout_parent(rp))
	# 2026-12-28
	# "Migrate Codex and checkpoint JSONL readers to JsonlLineCodec":
	# https://github.com/dmitry-ai/harness/issues/1142
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			tx = Path(td) / 'tx.jsonl'
			head = (json.dumps({'content': 'hi', 'step_index': 0, 'type': 'USER_INPUT'}, ensure_ascii=False) + '\n').encode('utf-8')
			tail = (json.dumps({'content': self._TRICKY, 'step_index': 1, 'type': 'PLANNER_RESPONSE'}, ensure_ascii=False) + '\n').encode('utf-8')
			tx.write_bytes(head + tail)
			h_sha = hashlib.sha256(head).hexdigest()
			cp = {'prefix_sha256': h_sha, 'requests': [], 'safe_byte_offset': len(head), 'tail_sha256': h_sha, 'transcript_mtime_ns': -1}
			tdd_tail = TddCheckpointProjection._TddCheckpointProjection__read_byte_tail(tx, cp)
			iss_tail = IssueFirstCheckpointStore._IssueFirstCheckpointStore__read_byte_tail(tx, cp)
			self.assertIsNotNone(tdd_tail)
			self.assertIsNotNone(iss_tail)
			self.assertEqual(([self._TRICKY], [len(head + tail)]), ([r['content'] for r in tdd_tail[0]], tdd_tail[1]))
			self.assertEqual(([self._TRICKY], [len(head + tail)]), ([r['content'] for r in iss_tail[0]], iss_tail[1]))