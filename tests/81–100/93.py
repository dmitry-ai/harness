# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.lib.trace_common import dfh_read_jsonl_objects
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
# 2026-12-27
# "Split JSONL records strictly on LF in dfh_read_jsonl_objects":
# https://github.com/dmitry-ai/harness/issues/1082
class T93(unittest.TestCase):
	# 2026-12-27
	# "Split JSONL records strictly on LF in dfh_read_jsonl_objects":
	# https://github.com/dmitry-ai/harness/issues/1082
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		payload = (json.dumps({'text': 'a\x85b\u2028c\u2029d\x1ee\x1cf\x1dg\x0bh\x0ci'}, ensure_ascii=False) + '\n' + json.dumps({'ok': True}) + '\n').encode('utf-8')
		rows = dfh_read_jsonl_objects(payload)
		self.assertEqual(2, len(rows))
		self.assertEqual('a\x85b\u2028c\u2029d\x1ee\x1cf\x1dg\x0bh\x0ci', rows[0]['text'])
		self.assertEqual(True, rows[1]['ok'])
	# 2026-12-27
	# "Split JSONL records strictly on LF in dfh_read_jsonl_objects":
	# https://github.com/dmitry-ai/harness/issues/1082
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		payload = b'{"a": 1}\r\n{"b": 2}\r\n'
		self.assertEqual([{'a': 1}, {'b': 2}], dfh_read_jsonl_objects(payload))
		with self.assertRaisesRegex(ValueError, 'truncated'):
			dfh_read_jsonl_objects(b'{"a": 1}\n{"b": ', partial_error='truncated')
	# 2026-12-27
	# "Split JSONL records strictly on LF in dfh_read_jsonl_objects":
	# https://github.com/dmitry-ai/harness/issues/1082
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with TemporaryDirectory() as tmp:
			p_ok = Path(tmp) / 'cr_ws.jsonl'
			p_ok.write_bytes(b'{"a":\r1}\n{"text":"x\xc2\x85y"}\r\n')
			self.assertEqual([{'a': 1}, {'text': 'x\x85y'}], dfh_read_jsonl_objects(p_ok))
			p_bad = Path(tmp) / 'cr_split.jsonl'
			p_bad.write_bytes(b'{"a": 1}\r{"b": 2}\n')
			with self.assertRaises(ValueError):
				dfh_read_jsonl_objects(p_bad)
