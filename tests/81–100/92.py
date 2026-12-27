# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from Df.Apps.Magento.Verify.PhpUnitDurationGate import PhpUnitDurationGate
from Df.Harness.App.AppRegistry import AppRegistry
from Df.Harness.lib import cli_registry_defs, cli_registry_handlers
import argparse
import tempfile
import unittest
# 2026-12-27
# "Implement PhpUnitDurationGate CLI verifier":
# https://github.com/dmitry-ai/harness/issues/1090
class T92(unittest.TestCase):
	_WT = Path(__file__).resolve().parents[2]
	# 2026-12-27
	# "Implement PhpUnitDurationGate CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1090
	# @used-by :meth:`T92.t4()`
	# @used-by :meth:`T92.t5()`
	# @used-by :meth:`T92.t6()`
	# @used-by :meth:`T92.t7()`
	# @used-by :meth:`T92.t9()`
	@staticmethod
	def _seed_store(root: Path) -> tuple[Path, Path]:
		(root / 'vendor/bin').mkdir(parents=True, exist_ok=True)
		(root / 'vendor/bin/phpunit').write_text('#!/usr/bin/env php\n', encoding='utf-8')
		(root / 'vendor/autoload.php').write_text('<?php\n', encoding='utf-8')
		tf = root / 'vendor/mage2pro/core/Payment/Test/Method.php'
		tf.parent.mkdir(parents=True, exist_ok=True)
		tf.write_text('<?php\n', encoding='utf-8')
		return (root, tf)
	# 2026-12-27
	# "Implement PhpUnitDurationGate CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1090
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertIs(PhpUnitDurationGate, AppRegistry.load_symbol('magento', 'phpunit_duration_gate', primary=self._WT))
		p = argparse.ArgumentParser(prog='harness')
		sub = p.add_subparsers(dest='cmd')
		self.assertTrue(cli_registry_defs.dfh_add_registered_parsers(sub, target_cmd='magento-phpunit-check'))
		with tempfile.TemporaryDirectory() as td:
			jx = Path(td) / 'ok.xml'
			jx.write_text("<testsuite><testcase classname='Df\\P\\Method' name='t01' time='0.012'/></testsuite>", encoding='utf-8')
			ns = p.parse_args(['magento-phpunit-check', '--junit-xml', str(jx), '--format', 'text'])
			res = cli_registry_handlers.dfh_exec_magento_phpunit_check(ns)
			txt = cli_registry_handlers.dfh_format_magento_phpunit_check(res, ns)
			self.assertTrue(res['valid'] and 1 == res['test_count'] and None is not txt and 'PASS' in txt)
	# 2026-12-27
	# "Implement PhpUnitDurationGate CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1090
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		ok_xml = "<testsuites><testsuite name='outer'><testsuite name='inner'><testcase classname='A' name='t00' time='0.000'/><testcase classname='A' name='t01' time='0.100'/></testsuite></testsuite></testsuites>"
		res_ok = PhpUnitDurationGate.evaluate_junit_xml(ok_xml)
		self.assertTrue(res_ok['valid'] and 2 == res_ok['test_count'] and 0.1 == res_ok['max_duration_seconds'])
		slow_xml = "<testsuite><testcase classname='A' name='t01' time='0.101'/></testsuite>"
		res_slow = PhpUnitDurationGate.evaluate_junit_xml(slow_xml)
		self.assertFalse(res_slow['valid'])
		self.assertEqual(['A::t01'], [s['name'] for s in res_slow['slow_tests']])
		with self.assertRaises(ValueError):
			PhpUnitDurationGate.evaluate_junit_xml(ok_xml, max_seconds=0.25)
	# 2026-12-27
	# "Implement PhpUnitDurationGate CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1090
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		self.assertFalse(PhpUnitDurationGate.evaluate_junit_xml('<testsuites></testsuites>')['valid'])
		self.assertFalse(PhpUnitDurationGate.evaluate_junit_xml('<bad')['valid'])
		bad_cases = (
			"<testsuite><testcase classname='A' name='t01' time='0.01'><failure>boom</failure></testcase></testsuite>",
			"<testsuite><testcase classname='A' name='t01' time='0.01'><error>err</error></testcase></testsuite>",
			"<testsuite><testcase classname='A' name='t01' time='0.01'><skipped/></testcase></testsuite>",
			"<testsuite><testcase classname='A' name='t01' time='NaN'/></testsuite>",
			"<testsuite><testcase classname='A' name='t01' time='-0.01'/></testsuite>",
			"<testsuite><testcase classname='A' name='t01'/></testsuite>",
		)
		for xml_s in bad_cases:
			self.assertFalse(PhpUnitDurationGate.evaluate_junit_xml(xml_s)['valid'], xml_s)
	# 2026-12-27
	# "Implement PhpUnitDurationGate CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1090
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			store, tf = self._seed_store(Path(td).resolve())
			seen: dict[str, object] = {}
			# @used-by :meth:`T92.t4()`
			def _run(cmd, **_kw):
				jpath = Path(cmd[cmd.index('--log-junit') + 1])
				seen['cmd'], seen['jpath'] = (list(cmd), jpath)
				jpath.write_text("<testsuite><testcase classname='Df\\P\\Method' name='t00' time='0.001'/><testcase classname='Df\\P\\Method' name='t01' time='0.025'/></testsuite>", encoding='utf-8')
				return SimpleNamespace(returncode=0, stdout='OK (2 tests)', stderr='')
			res = PhpUnitDurationGate(runner_fn=_run).run_target(tf, php_exe='php')
			self.assertTrue(res['valid'] and 2 == res['test_count'] and 0 == res['exit_code'])
			self.assertIn('--bootstrap', seen['cmd'])
			self.assertEqual(str((store / 'vendor/autoload.php').resolve()), seen['cmd'][seen['cmd'].index('--bootstrap') + 1])
			self.assertFalse(Path(str(seen['jpath'])).exists())
	# 2026-12-27
	# "Implement PhpUnitDurationGate CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1090
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			_, tf = self._seed_store(root / 'ok')
			res_nz = PhpUnitDurationGate(runner_fn=lambda cmd, **_kw: SimpleNamespace(returncode=1, stdout='', stderr='Fatal error')).run_target(tf, php_exe='php')
			self.assertTrue((not res_nz['valid']) and 1 == res_nz['exit_code'] and any(('Fatal error' in e or 'exited' in e for e in res_nz['errors'])))
			# @used-by :meth:`T92.t5()`
			def _timeout(_cmd, **_kw):
				raise TimeoutError('phpunit timed out')
			res_to = PhpUnitDurationGate(runner_fn=_timeout).run_target(tf, php_exe='php', timeout=5.0)
			self.assertTrue((not res_to['valid']) and any(('timed out' in e.lower() for e in res_to['errors'])))
			orphan = root / 'orphan/Test.php'
			orphan.parent.mkdir(parents=True)
			orphan.write_text('<?php\n', encoding='utf-8')
			res_no = PhpUnitDurationGate(runner_fn=lambda *_a, **_k: self.fail('unexpected runner call')).run_target(orphan)
			self.assertTrue((not res_no['valid']) and any(('phpunit' in e.lower() for e in res_no['errors'])))
	# 2026-12-27
	# "Implement PhpUnitDurationGate CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1090
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			store, tf = self._seed_store(Path(td).resolve())
			cfg = store / 'phpunit.xml'
			cfg.write_text('<phpunit/>', encoding='utf-8')
			seen_cmd: list[str] = []
			# @used-by :meth:`T92.t6()`
			def _run(cmd, **_kw):
				seen_cmd.extend(cmd)
				Path(cmd[cmd.index('--log-junit') + 1]).write_text("<testsuite><testcase classname='C' name='t01' time='0.250'/></testsuite>", encoding='utf-8')
				return SimpleNamespace(returncode=0, stdout='', stderr='')
			res = PhpUnitDurationGate(runner_fn=_run).run_target(tf, config_xml=cfg, php_exe='php')
			self.assertIn('-c', seen_cmd)
			self.assertNotIn('--bootstrap', seen_cmd)
			txt = PhpUnitDurationGate.format_text(res)
			self.assertTrue((not res['valid']) and 'FAIL' in txt and 'C::t01' in txt and '0.250s' in txt)
	# 2026-12-27
	# "Implement PhpUnitDurationGate CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1090
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		warn_xml = "<testsuite warnings='1'><testcase name='Warning' class='PHPUnit\\Framework\\WarningTestCase' time='0.001'><warning type='PHPUnit\\Framework\\Warning'>No tests found</warning></testcase></testsuite>"
		synth_xml = "<testsuite><testcase name='Warning' class='PHPUnit\\Framework\\WarningTestCase' time='0.001'/></testsuite>"
		cnt_xml = "<testsuite warnings='1'><testcase classname='A' name='t01' time='0.001'/></testsuite>"
		for xml_s in (warn_xml, synth_xml, cnt_xml):
			res = PhpUnitDurationGate.evaluate_junit_xml(xml_s)
			self.assertTrue((not res['valid']) and 2 == res['exit_code'], xml_s)
		with tempfile.TemporaryDirectory() as td:
			_, tf = self._seed_store(Path(td).resolve())
			res_empty = PhpUnitDurationGate(runner_fn=lambda _c, **_k: SimpleNamespace(returncode=0, stdout='', stderr='')).run_target(tf, php_exe='php')
			self.assertTrue((not res_empty['valid']) and 2 == res_empty['exit_code'] and 0 == res_empty['phpunit_exit_code'])
	# 2026-12-27
	# "Implement PhpUnitDurationGate CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1090
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			pref = root / 'vendor/phpunit/phpunit/phpunit'
			pref.parent.mkdir(parents=True)
			pref.write_text('<?php\n', encoding='utf-8')
			(root / 'vendor/bin').mkdir(parents=True)
			(root / 'vendor/bin/phpunit').write_text('#!/bin/sh\n', encoding='utf-8')
			tf = root / 'T.php'
			tf.write_text('<?php\n', encoding='utf-8')
			cmds: list[list[str]] = []
			# @used-by :meth:`T92.t8()`
			def _run(cmd, **_kw):
				cmds.append(list(cmd))
				Path(cmd[cmd.index('--log-junit') + 1]).write_text("<testsuite><testcase classname='T' name='t01' time='0.01'/></testsuite>", encoding='utf-8')
				return SimpleNamespace(returncode=0, stdout='', stderr='')
			self.assertTrue(PhpUnitDurationGate(runner_fn=_run).run_target(tf, php_exe='php')['valid'])
			self.assertEqual(str(pref), cmds[0][1])
			self.assertIn('--no-configuration', cmds[0])
	# 2026-12-27
	# "Implement PhpUnitDurationGate CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1090
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			store, tf = self._seed_store(Path(td).resolve())
			cfg, boot = (store / 'phpunit.xml', store / 'boot.php')
			cfg.write_text('<phpunit/>', encoding='utf-8')
			boot.write_text('<?php\n', encoding='utf-8')
			cmds: list[list[str]] = []
			# @used-by :meth:`T92.t9()`
			def _run(cmd, **_kw):
				cmds.append(list(cmd))
				Path(cmd[cmd.index('--log-junit') + 1]).write_text("<testsuite><testcase classname='T' name='t01' time='0.01'/></testsuite>", encoding='utf-8')
				return SimpleNamespace(returncode=0, stdout='', stderr='')
			self.assertTrue(PhpUnitDurationGate(opts={'bootstrap': boot}, runner_fn=_run).run_target(tf, config_xml=cfg, php_exe='php')['valid'])
			self.assertTrue('-c' in cmds[0] and '--bootstrap' in cmds[0] and '--no-configuration' not in cmds[0])
			both = PhpUnitDurationGate.exec_cli(SimpleNamespace(target=tf, junit_xml=cfg, max_seconds=0.1))
			self.assertTrue((not both['valid']) and any(('combine' in e.lower() for e in both['errors'])))