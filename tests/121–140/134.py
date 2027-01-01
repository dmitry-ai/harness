# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Apps.Magento.Common.MagentoWorkspaceRouter import MagentoWorkspaceRouter
from Df.Apps.Magento.Verify.PhpStanRunner import PhpStanRunner
from Df.Harness.App.AppRegistry import AppRegistry
from Df.Harness.lib import cli_registry_defs, cli_registry_handlers
import argparse
import atexit
import json
import os
import tempfile
import unittest
# 2026-12-29
# "Implement fast cached magento-phpstan-check CLI adapter":
# https://github.com/dmitry-ai/harness/issues/1262
class T134(unittest.TestCase):
	_TMP: Path | None = None
	# 2026-12-29
	# "Implement fast cached magento-phpstan-check CLI adapter":
	# https://github.com/dmitry-ai/harness/issues/1262
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		wt = Path(__file__).resolve().parents[2]
		self.assertIs(PhpStanRunner, AppRegistry.load_symbol('magento', 'phpstan_runner', primary=wt))
		p = argparse.ArgumentParser(prog='harness')
		sub = p.add_subparsers(dest='cmd')
		self.assertTrue(cli_registry_defs.dfh_add_registered_parsers(sub, target_cmd='magento-phpstan-check'))
		self.assertEqual(124, cli_registry_defs.REGISTRY['magento-phpstan-check']['exit_code_fn']({'exit_code': 124, 'valid': False}))
		env = self._seed_store(self._base() / 't1')
		ns = p.parse_args(['magento-phpstan-check', str(env['core'] / 'Info.php'), '--m-latest', str(env['ml']), '--php', 'php', '--format', 'text'])
		ok_out = json.dumps({'errors': [], 'files': [], 'totals': {'errors': 0, 'file_errors': 0}})
		with patch.object(PhpStanRunner, 'DEFAULT_RUNNER', staticmethod(lambda *_a, **_k: SimpleNamespace(returncode=0, stderr='', stdout=ok_out))):
			res = cli_registry_handlers.dfh_exec_magento_phpstan_check(ns)
		txt = cli_registry_handlers.dfh_format_magento_phpstan_check(res, ns)
		self.assertTrue(res['valid'] and '5' == res['level'] and 0 == res['problem_count'] and None is not txt and 'PASS' in txt)
	# 2026-12-29
	# "Implement fast cached magento-phpstan-check CLI adapter":
	# https://github.com/dmitry-ai/harness/issues/1262
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		env = self._seed_store(self._base() / 't2', full_static=True)
		cache = env['ml'] / 'ꘖ/data/phpstan-cache/test-slug'
		neon1 = PhpStanRunner.write_neon_config(cache, env['m_dir'])
		txt = neon1.read_text(encoding='utf-8')
		self.assertTrue('dev/tests/static/framework/autoload.php' in txt and 'Magento/PhpStan/autoload.php' in txt and 'DataObjectClassReflectionExtension' in txt and 'generated/code' in txt)
		old_mt = neon1.stat().st_mtime_ns - 10_000_000_000
		os.utime(neon1, ns=(old_mt, old_mt))
		neon2 = PhpStanRunner.write_neon_config(cache, env['m_dir'])
		self.assertEqual((neon1, old_mt), (neon2, neon2.stat().st_mtime_ns))
		env_min = self._seed_store(self._base() / 't2_min', full_static=False)
		neon_min = PhpStanRunner.write_neon_config(env_min['ml'] / 'ꘖ/data/phpstan-cache/min', env_min['m_dir']).read_text(encoding='utf-8')
		self.assertTrue('dev/tests/static/framework/autoload.php' not in neon_min and 'DataObjectClassReflectionExtension' not in neon_min)
	# 2026-12-29
	# "Implement fast cached magento-phpstan-check CLI adapter":
	# https://github.com/dmitry-ai/harness/issues/1262
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		env = self._seed_store(self._base() / 't3')
		sa = env['root'] / 'sa/core'
		sa.mkdir(parents=True)
		(sa / 'composer.json').write_text('{"name":"mage2pro/core"}', encoding='utf-8')
		(sa / 'Info.php').write_text('<?php\n', encoding='utf-8')
		seen: list[list[str]] = []
		ok_out = json.dumps({'errors': [], 'files': [], 'totals': {'errors': 0, 'file_errors': 0}})
		res = PhpStanRunner(opts={'m_latest_root': env['ml'], 'php_exe': 'php'}, runner_fn=lambda cmd, **_k: (seen.append(list(cmd)) or SimpleNamespace(returncode=0, stderr='', stdout=ok_out))).run_targets((sa / 'Info.php',), level='4', memory_limit='1G')
		self.assertTrue(res['valid'] and 1 == len(seen) and '--level' in seen[0] and '4' in seen[0] and '--memory-limit' in seen[0] and '1G' in seen[0])
		self.assertEqual(str((env['core'] / 'Info.php').resolve()), seen[0][-1])
		(sa / 'Info.php').write_text('<?php // drift\n', encoding='utf-8')
		# 2026-12-31
		# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
		# https://github.com/dmitry-ai/harness/issues/1442
		seen_wt: list[list[str]] = []
		res_wt = PhpStanRunner(opts={'m_latest_root': env['ml'], 'php_exe': 'php'}, runner_fn=lambda cmd, **_k: (seen_wt.append(list(cmd)) or SimpleNamespace(returncode=0, stderr='', stdout=ok_out))).run_targets((sa / 'Info.php',))
		self.assertTrue(res_wt['valid'] and 1 == len(seen_wt) and str((sa / 'Info.php').resolve()) == seen_wt[0][-1] and MagentoWorkspaceRouter.DEFAULT_M_LATEST == PhpStanRunner.DEFAULT_M_LATEST)
	# 2026-12-29
	# "Implement fast cached magento-phpstan-check CLI adapter":
	# https://github.com/dmitry-ai/harness/issues/1262
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		env = self._seed_store(self._base() / 't4')
		f_php = (env['core'] / 'Info.php').resolve()
		err_out = json.dumps({'errors': ['General bootstrap notice'], 'files': {str(f_php): {'errors': 1, 'messages': [{'ignorable': True, 'line': 42, 'message': 'Call to an undefined method foo().'}]}}, 'totals': {'errors': 1, 'file_errors': 1}})
		res = PhpStanRunner(opts={'m_latest_root': env['ml'], 'php_exe': 'php'}, runner_fn=lambda *_a, **_k: SimpleNamespace(returncode=1, stderr='', stdout=err_out)).run_targets((f_php,))
		txt = PhpStanRunner.format_text(res)
		self.assertTrue((not res['valid']) and 2 == res['exit_code'] and 1 == res['phpstan_exit_code'] and 1 == res['problem_count'] and 42 == res['problems'][0]['line'])
		self.assertTrue('FAIL' in txt and 'undefined method foo()' in txt and 'General bootstrap notice' in txt)
	# 2026-12-29
	# "Implement fast cached magento-phpstan-check CLI adapter":
	# https://github.com/dmitry-ai/harness/issues/1262
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		env = self._seed_store(self._base() / 't5')
		f_php = env['core'] / 'Info.php'
		res_oom = PhpStanRunner(opts={'m_latest_root': env['ml'], 'php_exe': 'php'}, runner_fn=lambda *_a, **_k: SimpleNamespace(returncode=255, stderr='Allowed memory size exhausted', stdout='Fatal error: OOM')).run_targets((f_php,))
		self.assertTrue((not res_oom['valid']) and 255 == res_oom['exit_code'] and any(('non-JSON' in e or 'Invalid JSON' in e for e in res_oom['errors'])))
		res_to = PhpStanRunner(opts={'m_latest_root': env['ml'], 'php_exe': 'php'}, runner_fn=lambda *_a, **_k: (_ for _ in ()).throw(TimeoutError('slow'))).run_targets((f_php,), timeout=3.0)
		self.assertTrue((not res_to['valid']) and 124 == res_to['exit_code'] and any(('timed out' in e for e in res_to['errors'])))
		res_bad = PhpStanRunner(opts={'m_latest_root': env['ml'], 'php_exe': 'php'}, runner_fn=lambda *_a, **_k: SimpleNamespace(returncode=0, stderr='', stdout='not json')).run_targets((f_php,))
		self.assertTrue((not res_bad['valid']) and 2 == res_bad['exit_code'])
	# 2026-12-29
	# "Implement fast cached magento-phpstan-check CLI adapter":
	# https://github.com/dmitry-ai/harness/issues/1262
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		root = self._base() / 't6'
		m2 = root / 'bare_store'
		(m2 / 'app/etc').mkdir(parents=True)
		(m2 / 'vendor/acme/mod').mkdir(parents=True)
		(m2 / 'vendor/autoload.php').write_text('<?php\n', encoding='utf-8')
		f_php = m2 / 'vendor/acme/mod/A.php'
		f_php.write_text('<?php\n', encoding='utf-8')
		res_no_bin = PhpStanRunner(opts={'m_latest_root': root / 'no_ml', 'php_exe': 'php'}).run_targets((f_php,))
		self.assertTrue((not res_no_bin['valid']) and any(('PHPStan binary not found' in e for e in res_no_bin['errors'])))
		(m2 / 'vendor/bin').mkdir(parents=True)
		(m2 / 'vendor/bin/phpstan').write_text('#!/usr/bin/env php\n', encoding='utf-8')
		ok_out = json.dumps({'errors': [], 'files': [], 'totals': {'errors': 0, 'file_errors': 0}})
		res_ok = PhpStanRunner(opts={'m_latest_root': root / 'no_ml', 'php_exe': 'php'}, runner_fn=lambda *_a, **_k: SimpleNamespace(returncode=0, stderr='', stdout=ok_out)).run_targets((f_php,))
		self.assertTrue(res_ok['valid'] and m2.resolve().as_posix() == res_ok['magento_root'])
	# 2026-12-29
	# "Implement fast cached magento-phpstan-check CLI adapter":
	# https://github.com/dmitry-ai/harness/issues/1262
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		env = self._seed_store(self._base() / 't7')
		f_php = env['core'] / 'Info.php'
		seen: list[list[str]] = []
		gen_err = json.dumps({'errors': ['Autoload failed'], 'files': [], 'totals': {'errors': 1, 'file_errors': 0}})
		r_gen = PhpStanRunner(opts={'m_latest_root': env['ml'], 'php_exe': 'php'}, runner_fn=lambda cmd, **_k: (seen.append(list(cmd)) or SimpleNamespace(returncode=1, stderr='', stdout=gen_err))).run_targets((f_php,), memory_limit='3G')
		self.assertTrue((not r_gen['valid']) and 'Autoload failed' in r_gen['errors'] and ['-d', 'memory_limit=3G'] == seen[0][1:3])
		bad_f = json.dumps({'errors': [], 'files': ['bad'], 'totals': {'errors': 0, 'file_errors': 0}})
		r_bad = PhpStanRunner(opts={'m_latest_root': env['ml'], 'php_exe': 'php'}, runner_fn=lambda *_a, **_k: SimpleNamespace(returncode=0, stderr='', stdout=bad_f)).run_targets((f_php,))
		self.assertTrue((not r_bad['valid']) and any(('Unexpected PHPStan JSON' in e for e in r_bad['errors'])))
	# 2026-12-31
	# "Adapt PhpStanRunner for isolated mage2pro worktree analysis":
	# https://github.com/dmitry-ai/harness/issues/1451
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		from Df.Apps.Magento.Verify.MagentoWorktreeAnalysisSandbox import MagentoWorktreeAnalysisSandbox
		self.assertEqual('5', PhpStanRunner.DEFAULT_LEVEL)
		env = self._seed_store(self._base() / 't8', full_static=True)
		neon_txt = PhpStanRunner.write_neon_config(env['ml'] / 'ꘖ/data/phpstan-cache/t8', env['m_dir']).read_text(encoding='utf-8')
		# 2027-01-01
		# "Split PHPStan bootstrap and stub into one-class PascalCase files":
		# https://github.com/dmitry-ai/harness/issues/1638
		self.assertTrue('PhpStanAutoloader.php' in neon_txt and 'Mage2ProPhpDocNodeVisitor' in neon_txt and 'phpstan.parser.richParserNodeVisitor' in neon_txt)
		wt, empty_d = (env['root'] / 'wt-core', env['root'] / 'wt-core/docs')
		empty_d.mkdir(parents=True)
		(wt / 'composer.json').write_text('{"name":"mage2pro/core","type":"magento2-module"}', encoding='utf-8')
		(wt / 'Info.php').write_text('<?php // edited\n', encoding='utf-8')
		(empty_d / 'README.md').write_text('# doc\n', encoding='utf-8')
		seen_cmd, ok_out = ([], json.dumps({'errors': [], 'files': [], 'totals': {'errors': 0, 'file_errors': 0}}))
		runner = PhpStanRunner(opts={'m_latest_root': env['ml'], 'php_exe': 'php'}, runner_fn=lambda c, **_kw: (seen_cmd.append(list(c)) or SimpleNamespace(returncode=0, stderr='', stdout=ok_out)))
		r_empty, r_host, r_wt = (runner.run_targets((empty_d,)), runner.run_targets((env['core'],)), runner.run_targets((wt,)))
		wt_neon = Path(r_wt['config_neon']).read_text(encoding='utf-8')
		self.assertTrue((not r_empty['valid']) and r_host['valid'] and r_wt['valid'] and r_host['cache_dir'] != r_wt['cache_dir'] and '--autoload-file' in seen_cmd[1])
		self.assertTrue(wt.resolve().as_posix() in wt_neon and wt_neon.index(wt.resolve().as_posix()) < wt_neon.index('generated/code'))
		self.assertTrue(MagentoWorktreeAnalysisSandbox.is_receipt_fresh(env['ml'], 'magento_phpstan', wt))
		# 2027-01-01
		# "Split PHPStan bootstrap and stub into one-class PascalCase files":
		# https://github.com/dmitry-ai/harness/issues/1638
		self.assertEqual(str(PhpStanRunner.BOOTSTRAP_FILE), seen_cmd[1][seen_cmd[1].index('--autoload-file') + 1])
		self.assertTrue((PhpStanRunner.BOOTSTRAP_FILE.parent / 'Test/PhpStanBootstrap.php').is_file() and 'Df/Apps/Magento/Php/PhpStanAutoloader.php' == PhpStanRunner.BOOTSTRAP_FILE.relative_to(Path(__file__).resolve().parents[2] / 'scripts').as_posix())
	# 2026-12-31
	# "Support per-file Magento verification receipts in release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1472
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		from Df.Apps.Magento.Verify.MagentoWorktreeAnalysisSandbox import MagentoWorktreeAnalysisSandbox
		env = self._seed_store(self._base() / 't9')
		wt = env['root'] / 'wt-core'
		(wt / 'Sub').mkdir(parents=True)
		(wt / 'composer.json').write_text('{"name":"mage2pro/core","type":"magento2-module"}', encoding='utf-8')
		f1, f2 = (wt / 'Info.php', wt / 'Sub/Extra.php')
		f1.write_text('<?php // edited\n', encoding='utf-8')
		f2.write_text('<?php // sub\n', encoding='utf-8')
		ok_out = json.dumps({'errors': [], 'files': [], 'totals': {'errors': 0, 'file_errors': 0}})
		runner = PhpStanRunner(opts={'m_latest_root': env['ml'], 'php_exe': 'php'}, runner_fn=lambda *_a, **_kw: SimpleNamespace(returncode=0, stderr='', stdout=ok_out))
		self.assertTrue(runner.run_targets((f1,))['valid'] and runner.run_targets((wt / 'Sub',))['valid'])
		self.assertFalse(MagentoWorktreeAnalysisSandbox.is_receipt_fresh(env['ml'], 'magento_phpstan', wt))
		d1 = json.loads(MagentoWorktreeAnalysisSandbox.file_receipt_path(env['ml'], 'magento_phpstan', f1).read_text(encoding='utf-8'))
		d2 = json.loads(MagentoWorktreeAnalysisSandbox.file_receipt_path(env['ml'], 'magento_phpstan', f2).read_text(encoding='utf-8'))
		self.assertEqual((MagentoWorktreeAnalysisSandbox.file_sha256(f1), '5', True), (d1['file_sha256'], d1['payload']['level'], d1['valid']))
		self.assertEqual((MagentoWorktreeAnalysisSandbox.file_sha256(f2), 'magento_phpstan'), (d2['file_sha256'], d2['tool']))
	# 2026-12-31
	# "Stub PHPUnit 12 Test attribute in PhpStanRunner for PHPUnit 9 stores":
	# https://github.com/dmitry-ai/harness/issues/1480
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		env = self._seed_store(self._base() / 't10')
		stub = PhpStanRunner.PHPUNIT_ATTR_STUB
		# 2027-01-01
		# "Split PHPStan bootstrap and stub into one-class PascalCase files":
		# https://github.com/dmitry-ai/harness/issues/1638
		self.assertTrue(stub.is_file() and stub.as_posix().endswith('/Stub/PHPUnit/Framework/Attributes/Test.php') and (not (PhpStanRunner.BOOTSTRAP_FILE.parent / 'phpstan_phpunit_attributes_stub.php').exists()))
		neon_pu9 = PhpStanRunner.write_neon_config(env['ml'] / 'ꘖ/data/phpstan-cache/t10-pu9', env['m_dir']).read_text(encoding='utf-8')
		self.assertTrue('scanFiles:' in neon_pu9 and stub.resolve().as_posix() in neon_pu9)
		attr_f = env['m_dir'] / 'vendor/phpunit/phpunit/src/Framework/Attributes/Test.php'
		attr_f.parent.mkdir(parents=True, exist_ok=True)
		attr_f.write_text('<?php\n', encoding='utf-8')
		neon_pu12 = PhpStanRunner.write_neon_config(env['ml'] / 'ꘖ/data/phpstan-cache/t10-pu12', env['m_dir']).read_text(encoding='utf-8')
		self.assertTrue('scanFiles:' not in neon_pu12 and 'Stub/PHPUnit/Framework/Attributes/Test.php' not in neon_pu12)
	# 2027-01-01
	# "Preserve Interface|Concrete unions in PhpStanRunner via BenevolentUnionType resolver":
	# https://github.com/dmitry-ai/harness/issues/1618
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		env = self._seed_store(self._base() / 't11', full_static=True)
		neon_txt = PhpStanRunner.write_neon_config(env['ml'] / 'ꘖ/data/phpstan-cache/t11', env['m_dir']).read_text(encoding='utf-8')
		self.assertIn('Df\\Harness\\PhpStan\\Mage2ProUnionTypeNodeResolverExtension', neon_txt)
		self.assertIn('tags: [phpstan.phpDoc.typeNodeResolverExtension]', neon_txt)
		# 2027-01-01
		# "Extend Mage2ProPhpDocNodeVisitor for block-opening and scoped @var tags":
		# https://github.com/dmitry-ai/harness/issues/1647
		self.assertIn('Df\\Harness\\PhpStan\\Mage2ProPhpDocNodeVisitor', neon_txt)
		self.assertIn('tags: [phpstan.parser.richParserNodeVisitor]', neon_txt)
	# 2027-01-01
	# "Split PHPStan bootstrap and stub into one-class PascalCase files":
	# https://github.com/dmitry-ai/harness/issues/1638
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		env = self._seed_store(self._base() / 't12')
		pdir = env['root'] / 'php-helpers'
		pdir.mkdir(parents=True)
		boot = pdir / 'PhpStanAutoloader.php'
		vis = pdir / 'Mage2ProPhpDocNodeVisitor.php'
		boot.write_text('<?php // v1\n', encoding='utf-8')
		vis.write_text('<?php // vis-v1\n', encoding='utf-8')
		probe_out = json.dumps({'errors': ['probe'], 'files': [], 'totals': {'errors': 1, 'file_errors': 0}})
		runner = PhpStanRunner(opts={'m_latest_root': env['ml'], 'php_exe': 'php'}, runner_fn=lambda *_a, **_k: SimpleNamespace(returncode=1, stderr='', stdout=probe_out))
		with patch.object(PhpStanRunner, 'BOOTSTRAP_FILE', boot):
			r1 = runner.run_targets((env['core'] / 'Info.php',))
			vis.write_text('<?php // vis-v2\n', encoding='utf-8')
			r2 = runner.run_targets((env['core'] / 'Info.php',))
		self.assertTrue(r1['cache_dir'] and r2['cache_dir'] and r1['cache_dir'] != r2['cache_dir'])
		pd = PhpStanRunner.BOOTSTRAP_FILE.parent
		self.assertTrue((pd / 'Mage2ProPhpDocNodeVisitor.php').is_file() and (pd / 'Mage2ProUnionTypeNodeResolverExtension.php').is_file() and (not (pd / 'phpstan_mage2pro_bootstrap.php').exists()))
	# 2027-01-01
	# "Add Mage2ProCodegenFinalRule PHPStan rule for Magento di.xml interception":
	# https://github.com/dmitry-ai/harness/issues/1649
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		env = self._seed_store(self._base() / 't13')
		neon = PhpStanRunner.write_neon_config(env['ml'] / 'ꘖ/data/phpstan-cache/t13', env['m_dir']).read_text(encoding='utf-8')
		self.assertTrue('Df\\Harness\\PhpStan\\Mage2ProCodegenFinalRule' in neon and 'tags: [phpstan.rules.rule]' in neon and 'magentoRoot:' in neon)
		di = env['core'] / 'etc/di.xml'
		di.parent.mkdir(parents=True, exist_ok=True)
		di.write_text('<config><type name="A"><plugin name="p" type="P"/></type></config>', encoding='utf-8')
		probe_out = json.dumps({'errors': ['probe'], 'files': [], 'totals': {'errors': 1, 'file_errors': 0}})
		runner = PhpStanRunner(opts={'m_latest_root': env['ml'], 'php_exe': 'php'}, runner_fn=lambda *_a, **_k: SimpleNamespace(returncode=1, stderr='', stdout=probe_out))
		r1 = runner.run_targets((env['core'] / 'Info.php',))
		di.write_text('<config><type name="A"><plugin name="p" type="P2"/></type></config>', encoding='utf-8')
		r2 = runner.run_targets((env['core'] / 'Info.php',))
		self.assertTrue(r1['cache_dir'] and r2['cache_dir'] and r1['cache_dir'] != r2['cache_dir'])
	# 2026-12-29
	# "Implement fast cached magento-phpstan-check CLI adapter":
	# https://github.com/dmitry-ai/harness/issues/1262
	# @used-by :meth:`T134.t1()`
	# @used-by :meth:`T134.t10()`
	# @used-by :meth:`T134.t11()`
	# @used-by :meth:`T134.t12()`
	# @used-by :meth:`T134.t13()`
	# @used-by :meth:`T134.t2()`
	# @used-by :meth:`T134.t3()`
	# @used-by :meth:`T134.t4()`
	# @used-by :meth:`T134.t5()`
	# @used-by :meth:`T134.t6()`
	# @used-by :meth:`T134.t7()`
	# @used-by :meth:`T134.t8()`
	# @used-by :meth:`T134.t9()`
	@classmethod
	def _base(cls) -> Path:
		if None is cls._TMP:
			td = tempfile.TemporaryDirectory()
			atexit.register(td.cleanup)
			cls._TMP = Path(td.name).resolve()
		return cls._TMP
	# 2026-12-29
	# "Implement fast cached magento-phpstan-check CLI adapter":
	# https://github.com/dmitry-ai/harness/issues/1262
	# @used-by :meth:`T134.t1()`
	# @used-by :meth:`T134.t10()`
	# @used-by :meth:`T134.t11()`
	# @used-by :meth:`T134.t12()`
	# @used-by :meth:`T134.t13()`
	# @used-by :meth:`T134.t2()`
	# @used-by :meth:`T134.t3()`
	# @used-by :meth:`T134.t4()`
	# @used-by :meth:`T134.t5()`
	# @used-by :meth:`T134.t7()`
	# @used-by :meth:`T134.t8()`
	# @used-by :meth:`T134.t9()`
	@staticmethod
	def _seed_store(root: Path, *, full_static: bool=False) -> dict[str, Path]:
		ml, m_dir = (root / 'ml', root / 'ml/m')
		(ml / '.idea/ml--1/.idea').mkdir(parents=True)
		(ml / '.idea/.properties').write_text('df.m=../m\n', encoding='utf-8')
		for rel in ('app/etc', 'vendor/mage2pro/core', 'vendor/phpstan/phpstan'):
			(m_dir / rel).mkdir(parents=True, exist_ok=True)
		(m_dir / 'vendor/autoload.php').write_text('<?php\n', encoding='utf-8')
		(m_dir / 'vendor/phpstan/phpstan/phpstan').write_text('#!/usr/bin/env php\n', encoding='utf-8')
		(m_dir / 'vendor/mage2pro/core/composer.json').write_text('{"name":"mage2pro/core"}', encoding='utf-8')
		(m_dir / 'vendor/mage2pro/core/Info.php').write_text('<?php\n', encoding='utf-8')
		if full_static:
			for rel in ('app/autoload.php', 'vendor/squizlabs/php_codesniffer/autoload.php', 'dev/tests/static/framework/autoload.php', 'dev/tests/static/framework/Magento/PhpStan/autoload.php', 'dev/tests/static/framework/Magento/PhpStan/Reflection/Php/DataObjectClassReflectionExtension.php'):
				(p := m_dir / rel).parent.mkdir(parents=True, exist_ok=True)
				p.write_text('<?php\n', encoding='utf-8')
			(m_dir / 'generated/code').mkdir(parents=True, exist_ok=True)
		return {'core': m_dir / 'vendor/mage2pro/core', 'm_dir': m_dir, 'ml': ml, 'root': root}
if '__main__' == __name__:
	unittest.main()