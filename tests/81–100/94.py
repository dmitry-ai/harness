# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Apps.Magento.Verify.IdeaInspectionReportParser import IdeaInspectionReportParser
from Df.Apps.Magento.Verify.IdeaPhpInspectionRunner import IdeaPhpInspectionRunner
from Df.Harness.App.AppRegistry import AppRegistry
from Df.Harness.Idea.JvmMacroVerifier import JvmMacroVerifier
from Df.Harness.TestRunner.WorkerSemaphore import WorkerSemaphore
from Df.Harness.lib import cli_registry_defs, cli_registry_handlers
import argparse
# 2026-12-27
# "Use native idea.exe launcher with isolated vmoptions in IdeaPhpInspectionRunner":
# https://github.com/dmitry-ai/harness/issues/1124
import atexit
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
# 2026-12-27
# "Implement IdeaPhpInspectionRunner CLI verifier":
# https://github.com/dmitry-ai/harness/issues/1094
class T94(unittest.TestCase):
	_PROFILE_XML = "<profile version='1.0'><option name='myName' value='dfediuk'/><inspection_tool class='PhpUndefinedMethodInspection' enabled='true' level='WARNING' enabled_by_default='true'/><inspection_tool class='AnnotationNamingConvention' enabled='true' level='WARNING' enabled_by_default='true'/><inspection_tool class='PhpUnusedLocalVariableInspection' enabled='false' level='WARNING' enabled_by_default='false'/></profile>"
	_SHARED: dict[str, Path] | None = None
	_WT = Path(__file__).resolve().parents[2]
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertIs(IdeaPhpInspectionRunner, AppRegistry.load_symbol('magento', 'idea_php_inspection_runner', primary=self._WT))
		p = argparse.ArgumentParser(prog='harness')
		sub = p.add_subparsers(dest='cmd')
		self.assertTrue(cli_registry_defs.dfh_add_registered_parsers(sub, target_cmd='magento-idea-inspect'))
		self.assertEqual(124, cli_registry_defs.REGISTRY['magento-idea-inspect']['exit_code_fn']({'exit_code': 124, 'valid': False}))
		# 2026-12-27
		# "Use native idea.exe launcher with isolated vmoptions in IdeaPhpInspectionRunner":
		# https://github.com/dmitry-ai/harness/issues/1124
		env = self._env()
		ns = p.parse_args(['magento-idea-inspect', str(env['ml_core'] / 'Method.php'), '--inspect-bat', str(env['jb'] / 'IntelliJ IDEA 2026.3/bin/inspect.bat'), '--profile-xml', str(env['appdata'] / 'JetBrains/IntelliJIdea2026.3/inspection/dfediuk.xml'), '--plugins-dir', str(env['appdata'] / 'JetBrains/IntelliJIdea2026.3/plugins'), '--df-idea-jar', str(env['jar']), '--m-latest', str(env['ml']), '--format', 'text'])
		# @used-by :meth:`T94.t1()`
		def _ok(cmd, **kw):
			(Path(cmd[3]) / '.descriptions.xml').write_text('<inspections/>', encoding='utf-8')
			self._mark_php_log(kw)
			return SimpleNamespace(returncode=0, stdout='', stderr='')
		with patch.object(IdeaPhpInspectionRunner, 'DEFAULT_RUNNER', staticmethod(_ok)):
			res = cli_registry_handlers.dfh_exec_magento_idea_inspect(ns)
		txt = cli_registry_handlers.dfh_format_magento_idea_inspect(res, ns)
		self.assertTrue(res['valid'] and 0 == res['problem_count'] and None is not txt and 'PASS' in txt)
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			src, dst = (root / 'dfediuk.xml', root / 'out/dfediuk-php-only.xml')
			src.write_text(self._PROFILE_XML, encoding='utf-8')
			cnt, errs = IdeaPhpInspectionRunner.build_php_only_profile(src, dst)
			self.assertEqual((1, []), (cnt, errs))
			tree = ET.parse(dst).getroot()
			self.assertEqual('true', tree.attrib.get('is_locked'))
			states = {e.attrib['class']: e.attrib.get('enabled') for e in tree.findall('inspection_tool')}
			self.assertEqual({'AnnotationNamingConvention': 'false', 'PhpUndefinedMethodInspection': 'true', 'PhpUnusedLocalVariableInspection': 'false'}, states)
			empty_src = root / 'empty.xml'
			empty_src.write_text("<profile version='1.0'><inspection_tool class='AnnotationNamingConvention' enabled='true'/></profile>", encoding='utf-8')
			self.assertEqual(0, IdeaPhpInspectionRunner.build_php_only_profile(empty_src, dst)[0])
			self.assertTrue(bool(IdeaPhpInspectionRunner.build_php_only_profile(empty_src, dst)[1]))
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		self.assertEqual(JvmMacroVerifier.DEFAULT_DF_IDEA_JAR, IdeaPhpInspectionRunner.DEFAULT_DF_IDEA_JAR)
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			iso, plug, jar = (root / '\ua616/data/idea-inspect/m-latest', root / 'plugins', root / 'df-idea.jar')
			plug.mkdir(parents=True)
			jar.write_bytes(b'x')
			prop = IdeaPhpInspectionRunner.write_isolated_properties(iso, plug, jar)
			txt = prop.read_text(encoding='utf-8')
			self.assertTrue((iso / 'config').is_dir() and (iso / 'system').is_dir() and (iso / 'log').is_dir())
			self.assertIn(f"idea.system.path={(iso / 'system').as_posix()}", txt)
			self.assertIn(f'idea.plugins.path={plug.as_posix()}', txt)
			self.assertIn(f'plugin.path={jar.as_posix()}', txt)
			self.assertIn('idea.max.intellisense.filesize=999999', txt)
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		# 2026-12-27
		# "Use native idea.exe launcher with isolated vmoptions in IdeaPhpInspectionRunner":
		# https://github.com/dmitry-ai/harness/issues/1124
		root = self._env()['ml'].parent / 't4_uni'
		env = self._seed_env(root, v2_unicode=True)
		sa, cl = (root / 'sa/core', root / 'acme')
		sa.mkdir(parents=True, exist_ok=True)
		(sa / 'composer.json').write_text('{"name":"mage2pro/core","type":"magento2-module"}', encoding='utf-8')
		(sa / 'Method.php').write_text('<?php\n', encoding='utf-8')
		ctx_sa, e1 = IdeaPhpInspectionRunner.resolve_context(sa / 'Method.php', m_latest_root=env['ml'])
		self.assertTrue((not e1) and None is not ctx_sa and 'm-latest--1' == ctx_sa['instance_dir'].name and (env['ml_core'] / 'Method.php').resolve() == ctx_sa['target_files'][0])
		(cl / '.idea/acme--1/.idea').mkdir(parents=True, exist_ok=True)
		(cl / 'Mod.php').write_text('<?php\n', encoding='utf-8')
		ctx_cl, e2 = IdeaPhpInspectionRunner.resolve_context(cl / 'Mod.php', m_latest_root=env['ml'])
		self.assertTrue((not e2) and None is not ctx_cl and 'acme--1' == ctx_cl['instance_dir'].name)
		(env['jb'] / 'IntelliJ IDEA 2026.10/bin').mkdir(parents=True, exist_ok=True)
		(env['jb'] / 'IntelliJ IDEA 2026.10/bin/inspect.bat').write_bytes(b'')
		self.assertIn('2026.10', str(IdeaPhpInspectionRunner.find_inspect_bat(env['jb'])))
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		# 2026-12-27
		# "Use native idea.exe launcher with isolated vmoptions in IdeaPhpInspectionRunner":
		# https://github.com/dmitry-ai/harness/issues/1124
		env = self._env()
		seen: dict[str, object] = {}
		# @used-by :meth:`T94.t5()`
		def _run(cmd, **kw):
			seen['cmd'], seen['env'] = (list(cmd), dict(kw.get('env') or {}))
			out_d = Path(cmd[3])
			(out_d / '.descriptions.xml').write_text('<inspections/>', encoding='utf-8')
			(out_d / 'PhpUndefinedMethodInspection.xml').write_text("<problems><problem><file>file://$df.m$/vendor/mage2pro/core/Method.php</file><line>12</line><problem_class severity='WARNING'>Undefined method</problem_class><description>Method foo not found</description></problem><problem><file>file://$df.m$/vendor/mage2pro/core/Method.php</file><line>14</line><problem_class severity='WEAK_WARNING'>Weak</problem_class><description>Ignore weak</description></problem><problem><file>file://$df.m$/vendor/mage2pro/core/Other.php</file><line>9</line><problem_class severity='ERROR'>Other</problem_class><description>Other file</description></problem></problems>", encoding='utf-8')
			self._mark_php_log(kw)
			return SimpleNamespace(returncode=0, stdout='', stderr='')
		opts = {'appdata': env['appdata'], 'df_idea_jar': env['jar'], 'jb_base': env['jb'], 'm_latest_root': env['ml']}
		res = IdeaPhpInspectionRunner(opts=opts, runner_fn=_run).run_target(env['ml_core'] / 'Method.php')
		self.assertTrue((not res['valid']) and 2 == res['exit_code'] and 0 == res['idea_exit_code'] and 1 == res['problem_count'])
		self.assertIn('idea-inspect', str(seen['env'].get('IDEA_PROPERTIES', '')))
		self.assertEqual(12, res['problems'][0]['line'])
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		# 2026-12-27
		# "Use native idea.exe launcher with isolated vmoptions in IdeaPhpInspectionRunner":
		# https://github.com/dmitry-ai/harness/issues/1124
		env = self._env()
		opts = {'appdata': env['appdata'], 'df_idea_jar': env['jar'], 'jb_base': env['jb'], 'm_latest_root': env['ml']}
		# @used-by :meth:`T94.t6()`
		def _run_json(cmd, **kw):
			Path(cmd[3], '.descriptions.json').write_text('{}', encoding='utf-8')
			Path(cmd[3], 'php.json').write_text(json.dumps({'problems': [{'description': 'Static call', 'file': 'file://$df.m$/vendor/mage2pro/core/Method.php', 'line': 5, 'problem_class': {'id': 'PhpStatic', 'severity': 'ERROR'}}]}), encoding='utf-8')
			self._mark_php_log(kw)
			return SimpleNamespace(returncode=0, stdout='', stderr='')
		res_j = IdeaPhpInspectionRunner(opts=opts, runner_fn=_run_json).run_target(env['ml_core'] / 'Method.php')
		txt = IdeaPhpInspectionRunner.format_text(res_j)
		self.assertTrue((not res_j['valid']) and 'FAIL' in txt and 'Static call' in txt)
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		# 2026-12-27
		# "Use native idea.exe launcher with isolated vmoptions in IdeaPhpInspectionRunner":
		# https://github.com/dmitry-ai/harness/issues/1124
		env = self._env()
		opts = {'appdata': env['appdata'], 'df_idea_jar': env['jar'], 'jb_base': env['jb'], 'm_latest_root': env['ml']}
		# @used-by :meth:`T94.t7()`
		def _to(_cmd, **_kw):
			raise TimeoutError('idea timed out')
		res_to = IdeaPhpInspectionRunner(opts=opts, runner_fn=_to).run_target(env['ml_core'] / 'Method.php', timeout=5.0)
		self.assertTrue((not res_to['valid']) and 124 == res_to['exit_code'])
		res_missing = IdeaPhpInspectionRunner(opts={**opts, 'jb_base': env['jb'].parent / 'empty_jb'}).run_target(env['ml_core'] / 'Method.php')
		self.assertTrue((not res_missing['valid']) and any(('inspect.bat' in e for e in res_missing['errors'])))
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		# 2026-12-27
		# "Use native idea.exe launcher with isolated vmoptions in IdeaPhpInspectionRunner":
		# https://github.com/dmitry-ai/harness/issues/1124
		env = self._env()
		root = env['ml'].parent / 't8_cl'
		cl_core, cl_al = (root / 'acme/vendor/mage2pro/core', root / 'acme/vendor/mage2pro/alignet')
		(root / 'acme/.idea/acme--1/.idea').mkdir(parents=True, exist_ok=True)
		cl_core.mkdir(parents=True, exist_ok=True)
		cl_al.mkdir(parents=True, exist_ok=True)
		(cl_core / 'composer.json').write_text('{"name":"mage2pro/core"}', encoding='utf-8')
		(cl_core / 'Method.php').write_text('<?php\n', encoding='utf-8')
		(cl_al / 'composer.json').write_text('{"name":"mage2pro/alignet"}', encoding='utf-8')
		(cl_al / 'Resp.php').write_text('<?php\n', encoding='utf-8')
		ctx_c, e1 = IdeaPhpInspectionRunner.resolve_context(cl_core, m_latest_root=env['ml'], file_filters=('Method.php',))
		self.assertTrue((not e1) and None is not ctx_c and 'm-latest--1' == ctx_c['instance_dir'].name and (env['ml_core'] / 'Method.php').resolve() == ctx_c['target_files'][0])
		ctx_a, e2 = IdeaPhpInspectionRunner.resolve_context(cl_al / 'Resp.php', m_latest_root=env['ml'])
		self.assertTrue((not e2) and None is not ctx_a and 'acme--1' == ctx_a['instance_dir'].name)
		(cl_core / 'Method.php').write_text('<?php // changed\n', encoding='utf-8')
		# 2026-12-31
		# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
		# https://github.com/dmitry-ai/harness/issues/1442
		ctx_diff, e_diff = IdeaPhpInspectionRunner.resolve_context(cl_core / 'Method.php', m_latest_root=env['ml'])
		self.assertTrue((not e_diff) and None is not ctx_diff and (cl_core / 'Method.php').resolve() == ctx_diff['target_files'][0] and 'mage2pro/core' == (ctx_diff.get('worktree_overlay') or {}).get('package_name'))
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		self.assertIsNone(IdeaPhpInspectionRunner.find_appdata_idea_dir(''))
		# 2026-12-27
		# "Use native idea.exe launcher with isolated vmoptions in IdeaPhpInspectionRunner":
		# https://github.com/dmitry-ai/harness/issues/1124
		env = self._env()
		acme = env['ml'].parent / 'acme_t9'
		(acme / '.idea/acme--1/.idea').mkdir(parents=True, exist_ok=True)
		(acme / 'Mod.php').write_text('<?php\n', encoding='utf-8')
		opts = {'appdata': env['appdata'], 'df_idea_jar': env['jar'], 'jb_base': env['jb'], 'm_latest_root': env['ml']}
		# @used-by :meth:`T94.t9()`
		def _xml(cmd, **kw):
			Path(cmd[3], '.descriptions.xml').write_text('<inspections/>', encoding='utf-8')
			Path(cmd[3], 'P.xml').write_text('<problems><problem><file>file://$MODULE_DIR$/Mod.php</file><line>3</line><problem_class>NoSev</problem_class><description>Warn</description></problem><problem><file>file://$MODULE_DIR$/composer.json</file><line>1</line><problem_class severity="ERROR">J</problem_class><description>Skip</description></problem><problem><file>file://$BAD$/x.php</file><line>1</line><problem_class severity="ERROR">B</problem_class><description>Bad</description></problem></problems>', encoding='utf-8')
			self._mark_php_log(kw)
			return SimpleNamespace(returncode=0, stdout='', stderr='')
		r1 = IdeaPhpInspectionRunner(opts=opts, runner_fn=_xml).run_target(acme)
		self.assertTrue((not r1['valid']) and 1 == r1['problem_count'] and 'WARNING' == r1['problems'][0]['severity'] and any(('Unresolvable' in e for e in r1['errors'])))
		r2 = IdeaPhpInspectionRunner(opts=opts, runner_fn=lambda *_a, **_k: SimpleNamespace(returncode=0, stdout='', stderr='')).run_target(env['ml_core'] / 'Method.php')
		self.assertTrue((not r2['valid']) and any(('.descriptions' in e for e in r2['errors'])))
		r3 = IdeaPhpInspectionRunner(opts={**opts, 'df_idea_jar': env['ml'].parent / 'missing.jar'}).run_target(env['ml_core'] / 'Method.php')
		self.assertTrue((not r3['valid']) and any(('df-idea.jar' in e for e in r3['errors'])))
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		# 2026-12-27
		# "Use native idea.exe launcher with isolated vmoptions in IdeaPhpInspectionRunner":
		# https://github.com/dmitry-ai/harness/issues/1124
		env = self._env()
		sa = env['ml'].parent / 't10_sa/core'
		sa.mkdir(parents=True, exist_ok=True)
		(sa / 'composer.json').write_text('{"name":"mage2pro/core"}', encoding='utf-8')
		(sa / 'Method.php').write_text('<?php\n', encoding='utf-8')
		ctx_ok, e_ok = IdeaPhpInspectionRunner.resolve_context(sa, m_latest_root=env['ml'])
		self.assertTrue((not e_ok) and None is not ctx_ok and 'm-latest--1' == ctx_ok['instance_dir'].name)
		(sa / 'Extra.php').write_text('<?php\n', encoding='utf-8')
		# 2026-12-31
		# "Add MagentoWorktreeAnalysisSandbox for isolated IDEA worktree inspections":
		# https://github.com/dmitry-ai/harness/issues/1442
		ctx_ov, e_ov = IdeaPhpInspectionRunner.resolve_context(sa, m_latest_root=env['ml'])
		self.assertTrue((not e_ov) and None is not ctx_ov and sa.resolve() == ctx_ov['scope_dir'] and sa.resolve() == (ctx_ov.get('worktree_overlay') or {}).get('worktree_root'))
	# 2026-12-27
	# "Use native idea.exe launcher with isolated vmoptions in IdeaPhpInspectionRunner":
	# https://github.com/dmitry-ai/harness/issues/1124
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		env = self._env()
		idea_exe = env['jb'] / 'IntelliJ IDEA 2026.3/bin/idea.exe'
		idea_exe.write_bytes(b'')
		try:
			self.assertEqual(idea_exe.resolve(), IdeaPhpInspectionRunner.find_inspect_bat(env['jb']))
			seen: dict[str, object] = {}
			# @used-by :meth:`T94.t11()`
			def _run(cmd, **kw):
				seen['cmd'], seen['env'] = (list(cmd), dict(kw.get('env') or {}))
				Path(cmd[4], '.descriptions.xml').write_text('<inspections/>', encoding='utf-8')
				self._mark_php_log(kw)
				return SimpleNamespace(returncode=0, stdout='', stderr='')
			opts = {'appdata': env['appdata'], 'df_idea_jar': env['jar'], 'jb_base': env['jb'], 'm_latest_root': env['ml']}
			res = IdeaPhpInspectionRunner(opts=opts, runner_fn=_run).run_target(env['ml_core'] / 'Method.php')
			vm_p = Path(str(seen['env'].get('IDEA_VM_OPTIONS', '')))
			self.assertTrue(res['valid'] and 'inspect' == seen['cmd'][1] and vm_p.is_file() and '-Xmx4096m' in vm_p.read_text(encoding='utf-8'))
			# 2026-12-28
			# "Update IdeaPhpInspectionRunner DEFAULT_M_LATEST to C:/work/m":
			# https://github.com/dmitry-ai/harness/issues/1191
			self.assertEqual(Path('C:/work/m'), IdeaPhpInspectionRunner.DEFAULT_M_LATEST)
		finally:
			idea_exe.unlink(missing_ok=True)
	# 2026-12-29
	# "Serialize headless IdeaPhpInspectionRunner via WorkerSemaphore.full_suite_slot":
	# https://github.com/dmitry-ai/harness/issues/1269
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		env, events = (self._env(), [])
		opts = {'appdata': env['appdata'], 'df_idea_jar': env['jar'], 'jb_base': env['jb'], 'm_latest_root': env['ml']}
		r_ok = IdeaPhpInspectionRunner(opts=opts, runner_fn=self._ok_runner(events), slot_ctx_fn=lambda t: self._trace_slot(events, t)).run_target(env['ml_core'] / 'Method.php', timeout=15.0)
		self.assertTrue(r_ok['valid'] and ['enter', 'run', 'exit'] == [e[0] for e in events] and 0.0 < events[0][1] <= 15.0)
		r_to = IdeaPhpInspectionRunner(opts=opts, runner_fn=self._ok_runner(events), slot_ctx_fn=lambda t: self._trace_slot(events, t, busy=True)).run_target(env['ml_core'] / 'Method.php', timeout=5.0)
		self.assertTrue((not r_to['valid']) and 124 == r_to['exit_code'] and 3 == len(events) and any(('Full-suite slot busy' in e for e in r_to['errors'])))
	# 2026-12-29
	# "Serialize headless IdeaPhpInspectionRunner via WorkerSemaphore.full_suite_slot":
	# https://github.com/dmitry-ai/harness/issues/1269
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		env, called = (self._env(), [])
		opts = {'appdata': env['appdata'], 'df_idea_jar': env['jar'], 'jb_base': env['jb'], 'm_latest_root': env['ml']}
		# @used-by :meth:`T94.t13()`
		@contextmanager
		def _fake_fs(*, timeout: float=180.0, **_kw):
			called.append(timeout)
			yield {'reserved': True}
		with patch.object(WorkerSemaphore, 'full_suite_slot', side_effect=_fake_fs):
			res = IdeaPhpInspectionRunner(opts=opts, runner_fn=self._ok_runner()).run_target(env['ml_core'] / 'Method.php', timeout=25.0)
		self.assertTrue(res['valid'] and 1 == len(called) and 0.0 < called[0] <= 25.0)
		with tempfile.TemporaryDirectory() as td:
			out_d = Path(td)
			(out_d / '.descriptions.json').write_text('{}', encoding='utf-8')
			(out_d / 'p.json').write_text(json.dumps({'problems': [{'description': 'Bad', 'file': 'file://$df.m$/vendor/mage2pro/core/Method.php', 'line': 7, 'problem_class': {'id': 'PhpBad', 'severity': 'ERROR'}}]}), encoding='utf-8')
			ctx = IdeaPhpInspectionRunner.resolve_context(env['ml_core'] / 'Method.php', m_latest_root=env['ml'])[0]
			probs, errs, has_desc = IdeaInspectionReportParser.collect_outputs(out_d, ctx, IdeaInspectionReportParser.SEVERITY_RANK['WARNING'])
		self.assertTrue(has_desc and (not errs) and 1 == len(probs) and 7 == probs[0]['line'])
	# 2026-12-27
	# "Use native idea.exe launcher with isolated vmoptions in IdeaPhpInspectionRunner":
	# https://github.com/dmitry-ai/harness/issues/1124
	# @used-by :meth:`T94.t1()`
	# @used-by :meth:`T94.t10()`
	# @used-by :meth:`T94.t11()`
	# @used-by :meth:`T94.t12()`
	# @used-by :meth:`T94.t13()`
	# @used-by :meth:`T94.t4()`
	# @used-by :meth:`T94.t5()`
	# @used-by :meth:`T94.t6()`
	# @used-by :meth:`T94.t7()`
	# @used-by :meth:`T94.t8()`
	# @used-by :meth:`T94.t9()`
	@classmethod
	def _env(cls) -> dict[str, Path]:
		if None is cls._SHARED:
			td = tempfile.TemporaryDirectory()
			atexit.register(td.cleanup)
			cls._SHARED = cls._seed_env(Path(td.name).resolve())
		return cls._SHARED
	# 2026-12-29
	# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
	# https://github.com/dmitry-ai/harness/issues/1264
	# @used-by :meth:`T94._ok_runner()`
	# @used-by :meth:`T94.t1()`
	# @used-by :meth:`T94.t11()`
	# @used-by :meth:`T94.t5()`
	# @used-by :meth:`T94.t6()`
	# @used-by :meth:`T94.t9()`
	@staticmethod
	def _mark_php_log(kw: dict[str, object]) -> None:
		props = Path(str((kw.get('env') or {}).get('IDEA_PROPERTIES', ''))).read_text(encoding='utf-8')
		ldir = Path(next((ln.split('=', 1)[1].strip() for ln in props.splitlines() if ln.startswith('idea.log.path='))))
		(ldir / 'idea.log').write_text('INFO - Loaded custom plugins: PHP (com.jetbrains.php, 263.8311.111)\n', encoding='utf-8')
	# 2026-12-29
	# "Serialize headless IdeaPhpInspectionRunner via WorkerSemaphore.full_suite_slot":
	# https://github.com/dmitry-ai/harness/issues/1269
	# @used-by :meth:`T94.t12()`
	# @used-by :meth:`T94.t13()`
	@classmethod
	def _ok_runner(cls, events: list[tuple[str, float]] | None=None):
		# @used-by :meth:`T94._ok_runner()`
		def _run(cmd, **kw):
			if None is not events:
				events.append(('run', float(len(cmd))))
			Path(cmd[3], '.descriptions.xml').write_text('<inspections/>', encoding='utf-8')
			cls._mark_php_log(kw)
			return SimpleNamespace(returncode=0, stdout='', stderr='')
		return _run
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	# @used-by :meth:`T94._env()`
	# @used-by :meth:`T94.t4()`
	@classmethod
	def _seed_env(cls, root: Path, *, v2_unicode: bool=False) -> dict[str, Path]:
		ml = root / 'm_latest'
		rel_m = '\u2c0f/\u227b/\u2655/\u26ef/\U0001d416/\u26ef' if v2_unicode else 'm'
		(ml / '.idea/m-latest--1/.idea').mkdir(parents=True)
		(ml / '.idea/.properties').write_text(f'df.m=../{rel_m}\n', encoding='utf-8')
		ml_core = ml / rel_m / 'vendor/mage2pro/core'
		ml_core.mkdir(parents=True)
		(ml_core / 'composer.json').write_text('{"name":"mage2pro/core","type":"magento2-module"}', encoding='utf-8')
		(ml_core / 'Method.php').write_text('<?php\n', encoding='utf-8')
		jb, appd, jar = (root / 'jb/IntelliJ IDEA 2026.3/bin', root / 'appdata/JetBrains/IntelliJIdea2026.3', root / 'df-idea.jar')
		jb.mkdir(parents=True)
		(jb / 'inspect.bat').write_bytes(b'')
		(appd / 'inspection').mkdir(parents=True)
		(appd / 'plugins/php-impl/lib').mkdir(parents=True)
		# 2026-12-29
		# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
		# https://github.com/dmitry-ai/harness/issues/1264
		with zipfile.ZipFile(appd / 'plugins/php-impl/lib/php.jar', 'w') as zf:
			# 2026-12-31
			# "Filter IDEA inspection profiles by com.jetbrains.php and SQL descriptors":
			# https://github.com/dmitry-ai/harness/issues/1449
			zf.writestr('META-INF/plugin.xml', '<idea-plugin><id>com.jetbrains.php</id><extensions defaultExtensionNs="com.intellij"><localInspection shortName="PhpUndefinedMethodInspection"/></extensions></idea-plugin>')
		(appd / 'inspection/dfediuk.xml').write_text(cls._PROFILE_XML, encoding='utf-8')
		jar.write_bytes(b'x')
		return {'appdata': root / 'appdata', 'jar': jar, 'jb': root / 'jb', 'ml': ml, 'ml_core': ml_core}
	# 2026-12-29
	# "Serialize headless IdeaPhpInspectionRunner via WorkerSemaphore.full_suite_slot":
	# https://github.com/dmitry-ai/harness/issues/1269
	# @used-by :meth:`T94.t12()`
	@staticmethod
	@contextmanager
	def _trace_slot(events: list[tuple[str, float]], timeout: float, *, busy: bool=False):
		if busy:
			raise TimeoutError('Full-suite slot busy')
		events.append(('enter', timeout))
		try:
			yield {'reserved': True}
		finally:
			events.append(('exit', timeout))