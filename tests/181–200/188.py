# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from Df.Harness.Journal.JournalCli import JournalCli
from Df.Harness.lib import cli_registry_defs as crd
import argparse
import atexit
import shutil
import tempfile
import unittest
# 2026-12-30
# "Add lazy journal-resolve and journal-read CLI commands":
# https://github.com/dmitry-ai/harness/issues/1416
class T188(unittest.TestCase):
	_TMP = Path(tempfile.mkdtemp(prefix='df_t187_')).resolve()
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-30
	# "Add lazy journal-resolve and journal-read CLI commands":
	# https://github.com/dmitry-ai/harness/issues/1416
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		# 2027-01-01
		# "Implement transactional journal-reunite-turn command for split turns":
		# https://github.com/dmitry-ai/harness/issues/1613
		self.assertEqual(frozenset({'journal-read', 'journal-resolve', 'journal-reunite-turn'}), crd.JOURNAL_COMMANDS)
		saved_reg, saved_loaded = (dict(crd.REGISTRY), set(crd._LOADED_GROUPS))
		try:
			crd.REGISTRY.clear()
			crd._LOADED_GROUPS.clear()
			crd.dfh_ensure_builtin_plugins(target_cmd='journal-read')
			self.assertEqual({'journal'}, set(crd._LOADED_GROUPS))
			self.assertIn('journal-read', crd.REGISTRY)
			self.assertIn('journal-resolve', crd.REGISTRY)
			self.assertNotIn('idea-audit', crd.REGISTRY)
		finally:
			crd.REGISTRY.clear()
			crd.REGISTRY.update(saved_reg)
			crd._LOADED_GROUPS.clear()
			crd._LOADED_GROUPS.update(saved_loaded)
	# 2026-12-30
	# "Add lazy journal-resolve and journal-read CLI commands":
	# https://github.com/dmitry-ai/harness/issues/1416
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		root, ngp = self._seed_projects('t2')
		args = SimpleNamespace(coords=['{ꙮM.2, ꙮ.25}', 'NGP.ꙮM.49', 'ꙮ'], format='json', map=[f'NGP={ngp}'], project=root)
		res = JournalCli.exec_resolve(args)
		self.assertTrue(res['valid'])
		self.assertEqual(4, len(res['items']))
		self.assertEqual(('entry', 'entry', 'entry', 'root'), tuple((it['kind'] for it in res['items'])))
		self.assertEqual(1, res['items'][3]['res_steps']['count'])
		bad_map = JournalCli.exec_resolve(SimpleNamespace(coords=['NGP.ꙮM.49'], format='json', map=[], project=root))
		self.assertFalse(bad_map['valid'])
		self.assertEqual('unresolved_dynamic_project', bad_map['items'][0]['error'])
		bad_fmt = JournalCli.exec_resolve(SimpleNamespace(coords=['ꙮ.25'], format='json', map=['BROKEN'], project=root))
		self.assertFalse(bad_fmt['valid'])
		self.assertEqual('invalid_project_map', bad_fmt['error'])
	# 2026-12-30
	# "Add lazy journal-resolve and journal-read CLI commands":
	# https://github.com/dmitry-ai/harness/issues/1416
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		root, ngp = self._seed_projects('t3')
		args = SimpleNamespace(coords=['ꙮ.25.1.2', 'NGP.ꙮM.49', 'ꙮ'], format='text', include_request=True, map=[f'NGP={ngp}'], project=root, raw_header=False)
		res = JournalCli.exec_read(args)
		self.assertTrue(res['valid'])
		self.assertIn('Detail text', res['items'][0]['text'])
		self.assertEqual('User prompt 25', res['items'][0]['request_text'])
		self.assertIn('NGP body 49', res['items'][1]['text'])
		txt = JournalCli.format_result(res, args)
		self.assertIsNotNone(txt)
		self.assertIn('Detail text', txt or '')
		self.assertIn('User prompt 25', txt or '')
		self.assertIn('res=1', txt or '')
		self.assertIsNone(JournalCli.format_result(res, SimpleNamespace(format='json')))
		raw_res = JournalCli.exec_read(SimpleNamespace(coords=['ꙮ.25'], format='json', include_request=False, map=[], project=root, raw_header=True))
		self.assertTrue(raw_res['valid'] and raw_res['items'][0]['text'].startswith('```json'))
	# 2026-12-30
	# "Add lazy journal-resolve and journal-read CLI commands":
	# https://github.com/dmitry-ai/harness/issues/1416
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		root, ngp = self._seed_projects('t4')
		parser = argparse.ArgumentParser()
		sub = parser.add_subparsers(dest='cmd')
		self.assertTrue(crd.dfh_add_registered_parsers(sub, target_cmd='journal-read'))
		parsed = parser.parse_args(['journal-read', '{ꙮM.2, ꙮ.25}', 'NGP.ꙮM.49', '--project', str(root), '--map', f'NGP={ngp}', '--include-request', '--format', 'text'])
		entry = crd.REGISTRY['journal-read']
		res = entry['handler'](parsed)
		self.assertEqual(0, entry['exit_code_fn'](res))
		bad_coord = JournalCli.exec_read(SimpleNamespace(coords=['bad-coord'], format='json', include_request=False, map=[], project=root, raw_header=False))
		self.assertEqual(2, entry['exit_code_fn'](bad_coord))
		self.assertEqual('invalid_coordinate', bad_coord['items'][0]['error'])
	# 2026-12-30
	# "Add lazy journal-resolve and journal-read CLI commands":
	# https://github.com/dmitry-ai/harness/issues/1416
	# @used-by :meth:`T188.t2()`
	# @used-by :meth:`T188.t3()`
	# @used-by :meth:`T188.t4()`
	@classmethod
	def _seed_projects(cls, name: str) -> tuple[Path, Path]:
		root, ngp = (cls._TMP / f'{name}_p', cls._TMP / f'{name}_ngp')
		for d in (root / 'ꙮ/≺/21–40', root / 'ꙮ/≻/21–40', root / '🕮/ꙮM/≺/1–20', ngp / '🕮/ꙮM/≺/41–60'):
			d.mkdir(parents=True, exist_ok=True)
		hdr = '```json\n{\n\t"Time": "2026-12-30",\n\t"Project": {"Name": "P", "Path": "C:/p"},\n\t"Journal": "ꙮ"\n}\n```\n\n'
		(root / 'ꙮ/≺/21–40/25.md').write_text(f'{hdr}# 1. Title\nIntro\n## 1.2 Sub\nDetail text\n', encoding='utf-8')
		(root / 'ꙮ/≻/21–40/25.md').write_text('User prompt 25', encoding='utf-8')
		(root / '🕮/ꙮM/≺/1–20/2.md').write_text('Manual 2', encoding='utf-8')
		(ngp / '🕮/ꙮM/≺/41–60/49.md').write_text('NGP body 49', encoding='utf-8')
		return (root, ngp)
if '__main__' == __name__:
	unittest.main()