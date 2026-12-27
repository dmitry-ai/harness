# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Codec.JsonControlCharEscaper import JsonControlCharEscaper
from Df.Harness.lib.cli_input import dfh_dump_json
import io
import json
import unittest
# 2026-12-27
# "Escape C1 and line-separator characters in CLI JSON output":
# https://github.com/dmitry-ai/harness/issues/1106
class T96(unittest.TestCase):
	# 2026-12-27
	# "Escape C1 and line-separator characters in CLI JSON output":
	# https://github.com/dmitry-ai/harness/issues/1106
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		c1_all = ''.join((chr(cp) for cp in range(0x80, 0xA0)))
		payload = {'c1': c1_all, 'cyr': 'Привет ꘖ Ⰿ ꙮ', 'ls': 'a\u2028b\u2029c'}
		dumped = JsonControlCharEscaper.dumps(payload, indent=2)
		self.assertIn('Привет ꘖ Ⰿ ꙮ', dumped)
		for cp in (*range(0x80, 0xA0), 0x2028, 0x2029):
			self.assertNotIn(chr(cp), dumped)
			self.assertIn(f'\\u{cp:04x}', dumped)
		self.assertEqual(payload, json.loads(dumped))
	# 2026-12-27
	# "Escape C1 and line-separator characters in CLI JSON output":
	# https://github.com/dmitry-ai/harness/issues/1106
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		buf = io.StringIO()
		payload = {'msg': 'line\x85next\u2028para\u2029тест', 'ok': True}
		dfh_dump_json(payload, stream=buf)
		out = buf.getvalue()
		self.assertIn('тест', out)
		self.assertNotIn('\x85', out)
		self.assertNotIn('\u2028', out)
		self.assertNotIn('\u2029', out)
		self.assertEqual(payload, json.loads(out))
		self.assertEqual('x\\u0085y\\u2028z\\u2029', JsonControlCharEscaper.escape_text('x\x85y\u2028z\u2029'))
	# 2026-12-27
	# "Escape C1 and line-separator characters in CLI JSON output":
	# https://github.com/dmitry-ai/harness/issues/1106
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		payload = {'b\u2028': '\\\x85', 'a': 'literal \\u0085'}
		dumped = JsonControlCharEscaper.dumps(payload, sort_keys=True, separators=(',', ':'))
		self.assertEqual('{"a":"literal \\\\u0085","b\\u2028":"\\\\\\u0085"}', dumped)
		self.assertEqual(payload, json.loads(dumped))