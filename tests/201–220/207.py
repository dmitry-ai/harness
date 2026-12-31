# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Cli.AtomicityAuditCli import AtomicityAuditCli
from Df.Harness.lib import cli_registry_defs as crd
import argparse
import atexit
import shutil
import tempfile
import unittest
# 2026-12-31
# "Add lazy atomicity-audit CLI via AtomicityAuditCli": https://github.com/dmitry-ai/harness/issues/1482
class T207(unittest.TestCase):
	_TMP = Path(tempfile.mkdtemp(prefix='df_t207_')).resolve()
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-31
	# "Add lazy atomicity-audit CLI via AtomicityAuditCli":
	# https://github.com/dmitry-ai/harness/issues/1482
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertEqual(frozenset({'atomicity-audit'}), crd.ATOMICITY_COMMANDS)
		saved_reg, saved_loaded = (dict(crd.REGISTRY), set(crd._LOADED_GROUPS))
		try:
			crd.REGISTRY.clear()
			crd._LOADED_GROUPS.clear()
			crd.dfh_ensure_builtin_plugins(target_cmd='atomicity-audit')
			self.assertEqual({'atomicity'}, set(crd._LOADED_GROUPS))
			self.assertIn('atomicity-audit', crd.REGISTRY)
			self.assertNotIn('idea-audit', crd.REGISTRY)
			parser = argparse.ArgumentParser()
			self.assertTrue(crd.dfh_add_registered_parsers(parser.add_subparsers(dest='cmd'), target_cmd='atomicity-audit'))
			parsed = parser.parse_args(['atomicity-audit', str(self._TMP), '--format', 'text'])
			self.assertEqual(([self._TMP], 'text'), (parsed.repos, parsed.format))
		finally:
			crd.REGISTRY.clear()
			crd.REGISTRY.update(saved_reg)
			crd._LOADED_GROUPS.clear()
			crd._LOADED_GROUPS.update(saved_loaded)
	# 2026-12-31
	# "Add lazy atomicity-audit CLI via AtomicityAuditCli":
	# https://github.com/dmitry-ai/harness/issues/1482
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		ok_repo, bad_repo, no_git = (self._TMP / 'ok', self._TMP / 'bad', self._TMP / 'nogit')
		(ok_repo / '.git').mkdir(parents=True, exist_ok=True)
		(ok_repo / 'clean.py').write_text('def ok():\n\treturn 1\n', encoding='utf-8', newline='\n')
		(bad_repo / '.git').mkdir(parents=True, exist_ok=True)
		(bad_repo / 'state').mkdir(parents=True, exist_ok=True)
		(bad_repo / 'bad.py').write_text("def f(p):\n\tp.write_text('x', encoding='utf-8')\n", encoding='utf-8', newline='\n')
		(bad_repo / 'state/app.lock').write_text('1\n', encoding='utf-8', newline='\n')
		(bad_repo / 'cfg.json').write_bytes(b'\x00')
		no_git.mkdir(parents=True, exist_ok=True)
		ok_cp = SimpleNamespace(returncode=0, stdout='clean.py\x00', stderr='')
		bad_cp = SimpleNamespace(returncode=0, stdout='bad.py\x00state/app.lock\x00cfg.json\x00', stderr='')
		with patch('Df.Harness.Cli.AtomicityAuditCli.subprocess.run', side_effect=[ok_cp, bad_cp]):
			r_ok = AtomicityAuditCli.exec_cli(SimpleNamespace(repos=[ok_repo], format='json'))
			r_bad = AtomicityAuditCli.exec_cli(SimpleNamespace(repos=[bad_repo, no_git, self._TMP / 'missing'], format='json'))
		self.assertTrue(r_ok['valid'] and 0 == r_ok['violation_count'])
		self.assertTrue((not r_bad['valid']) and 3 <= r_bad['violation_count'])
		self.assertTrue(bool(r_bad['repos'][1].get('error')) and bool(r_bad['repos'][2].get('error')))
	# 2026-12-31
	# "Add lazy atomicity-audit CLI via AtomicityAuditCli":
	# https://github.com/dmitry-ai/harness/issues/1482
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		repo = self._TMP / 't3'
		(repo / '.git').mkdir(parents=True, exist_ok=True)
		(repo / 'bad.py').write_text("def f(p):\n\tp.write_text('x', encoding='utf-8')\n", encoding='utf-8', newline='\n')
		cp = SimpleNamespace(returncode=0, stdout='bad.py\x00', stderr='')
		with patch('Df.Harness.Cli.AtomicityAuditCli.subprocess.run', return_value=cp) as m_run:
			res = AtomicityAuditCli.exec_cli(SimpleNamespace(repos=[repo], format='text'))
		cmd = m_run.call_args.args[0]
		self.assertTrue('--no-optional-locks' in cmd and 'ls-files' in cmd and '-z' in cmd)
		self.assertIsNotNone(m_run.call_args.kwargs.get('stdin'))
		self.assertIsNone(AtomicityAuditCli.format_result(res, SimpleNamespace(format='json')))
		txt = AtomicityAuditCli.format_result(res, SimpleNamespace(format='text')) or ''
		self.assertTrue('FAIL' in txt and 'ATOMICITY_DIRECT_WRITE' in txt)
		crd.dfh_ensure_builtin_plugins(target_cmd='atomicity-audit')
		self.assertEqual(2, crd.REGISTRY['atomicity-audit']['exit_code_fn'](res))
		self.assertEqual(0, crd.REGISTRY['atomicity-audit']['exit_code_fn']({'valid': True}))