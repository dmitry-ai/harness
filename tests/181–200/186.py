# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Analysis.CodeOutlineCli import CodeOutlineCli
from Df.Harness.lib import cli_registry_defs, cli_registry_handlers
import argparse
import unittest
# 2026-12-30 "Fix single-target limitation in code-outline CLI":
# https://github.com/dmitry-ai/harness/issues/1413
class T186(unittest.TestCase):
	_A = Path(__file__).resolve().parents[2] / 'scripts/Df/Harness/Analysis/CodeOutlineCli.py'
	_B = Path(__file__).resolve().parents[2] / 'scripts/Df/Harness/Git/TestModuleRelocator.py'
	# 2026-12-30 "Fix single-target limitation in code-outline CLI":
	# https://github.com/dmitry-ai/harness/issues/1413
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		single = CodeOutlineCli.code_outline_batch((str(self._A),))
		self.assertTrue(single['valid'] and ('results' not in single) and ('classes' in single))
		self.assertIn('class CodeOutlineCli', CodeOutlineCli.format_outline(single))
		multi = CodeOutlineCli.code_outline_batch((str(self._A), str(self._B)))
		self.assertEqual((True, 2, 2), (multi['valid'], multi['count'], len(multi['results'])))
		txt = CodeOutlineCli.format_outline(multi)
		self.assertTrue(('class CodeOutlineCli' in txt) and ('class TestModuleRelocator' in txt))
		mixed = CodeOutlineCli.code_outline_batch((str(self._A), 'does_not_exist_1413.py'))
		self.assertEqual((False, 2, True, False), (mixed['valid'], mixed['count'], mixed['results'][0]['valid'], mixed['results'][1]['valid']))
		self.assertIn('Target module not found', CodeOutlineCli.format_outline(mixed))
		empty = CodeOutlineCli.code_outline_batch(())
		self.assertEqual((False, 0, []), (empty['valid'], empty['count'], empty['results']))
	# 2026-12-30 "Fix single-target limitation in code-outline CLI":
	# https://github.com/dmitry-ai/harness/issues/1413
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		p = argparse.ArgumentParser()
		sub = p.add_subparsers(dest='cmd')
		self.assertTrue(cli_registry_defs.dfh_add_registered_parsers(sub, target_cmd='code-outline'))
		ns1 = p.parse_args(['code-outline', str(self._A)])
		res1 = cli_registry_handlers.dfh_exec_code_outline(ns1)
		self.assertTrue(res1['valid'] and ('results' not in res1))
		self.assertIsNone(cli_registry_handlers.dfh_format_code_outline(res1, ns1))
		ns2 = p.parse_args(['code-outline', str(self._A), str(self._B), '--format', 'text'])
		res2 = cli_registry_handlers.dfh_exec_code_outline(ns2)
		self.assertEqual((True, 2), (res2['valid'], res2['count']))
		out2 = cli_registry_handlers.dfh_format_code_outline(res2, ns2)
		self.assertTrue(isinstance(out2, str) and ('class CodeOutlineCli' in out2) and ('class TestModuleRelocator' in out2))