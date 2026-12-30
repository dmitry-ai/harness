# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from Df.Apps.Magento.Verify.IdeaPhpInspectionRunner import IdeaPhpInspectionRunner
from Df.Apps.Magento.Verify.IdeaPluginPruner import IdeaPluginPruner
import atexit
import json
import tempfile
import unittest
import zipfile
# 2026-12-29
# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
# https://github.com/dmitry-ai/harness/issues/1264
class T136(unittest.TestCase):
	_TMP: Path | None = None
	# 2026-12-29
	# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
	# https://github.com/dmitry-ai/harness/issues/1264
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		root = self._base() / 't1'
		jb, user_p, prof, df_jar = self._seed_idea(root, include_optional=False)
		res = IdeaPluginPruner.prepare_disabled_plugins(root / 'cfg', jb / 'bin/idea.exe', user_p, {'df_idea_jar': df_jar, 'profile_xml': prof})
		self.assertTrue(res['active'] and (not res['errors']))
		self.assertTrue({'com.intellij', 'com.intellij.modules.ultimate', 'com.intellij.xml', 'com.jetbrains.php', 'df.idea'}.issubset(set(res['kept'])))
		self.assertEqual(['Docker', 'org.jetbrains.kotlin'], res['disabled'])
		self.assertEqual('Docker\norg.jetbrains.kotlin\n', (root / 'cfg/disabled_plugins.txt').read_text(encoding='utf-8'))
	# 2026-12-29
	# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
	# https://github.com/dmitry-ai/harness/issues/1264
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		root = self._base() / 't2'
		jb, user_p, prof, df_jar = self._seed_idea(root, include_optional=True)
		res = IdeaPluginPruner.prepare_disabled_plugins(root / 'cfg', jb / 'bin/idea.exe', user_p, {'df_idea_jar': df_jar, 'profile_xml': prof})
		self.assertTrue(res['active'] and (not res['errors']))
		self.assertTrue({'com.vendor.php.extra', 'com.vendor.php.optdep'}.issubset(set(res['kept'])))
		self.assertIn('org.jetbrains.kotlin', res['disabled'])
		self.assertNotIn('com.vendor.php.extra', res['disabled'])
		self.assertNotIn('com.vendor.php.optdep', res['disabled'])
	# 2026-12-29
	# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
	# https://github.com/dmitry-ai/harness/issues/1264
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		root = self._base() / 't3'
		jb, user_p, prof, _ = self._seed_idea(root, include_optional=False)
		self._write_jar(user_p / 'php-impl/lib/php.jar', {'META-INF/plugin.xml': '<idea-plugin><id>com.jetbrains.php</id><dependencies><module name="intellij.missing.required"/></dependencies></idea-plugin>'})
		r_dep = IdeaPluginPruner.prepare_disabled_plugins(root / 'cfg1', jb / 'bin/idea.exe', user_p, {'profile_xml': prof})
		self.assertTrue((not r_dep['active']) and any(('intellij.missing.required' in e for e in r_dep['errors'])) and (not (root / 'cfg1/disabled_plugins.txt').exists()))
		(user_p / 'php-impl/lib/php.jar').unlink()
		r_no_php = IdeaPluginPruner.prepare_disabled_plugins(root / 'cfg2', jb / 'bin/idea.exe', user_p, {'profile_xml': prof})
		r_empty = IdeaPluginPruner.prepare_disabled_plugins(root / 'cfg3', root / 'empty/bin/idea.exe', root / 'empty/plugs', {'profile_xml': prof})
		self.assertTrue((not r_no_php['active']) and any(('com.jetbrains.php' in e for e in r_no_php['errors'])))
		self.assertTrue((not r_empty['active']) and any(('com.jetbrains.php' in e for e in r_empty['errors'])))
	# 2026-12-29
	# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
	# https://github.com/dmitry-ai/harness/issues/1264
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		root = self._base() / 't4'
		jb, user_p, prof, df_jar = self._seed_idea(root, include_optional=False)
		ws = root / 'ws'
		(ws / '.idea/ws--1/.idea').mkdir(parents=True)
		(ws / 'A.php').write_text('<?php\n', encoding='utf-8')
		iso_log = ws / 'ꘖ/data/idea-inspect/ws/log/idea.log'
		iso_log.parent.mkdir(parents=True, exist_ok=True)
		iso_log.write_text('INFO - Loaded custom plugins: PHP (com.jetbrains.php, 263.8311.111)\n', encoding='utf-8')
		opts = {'df_idea_jar': df_jar, 'inspect_bat': jb / 'bin/idea.exe', 'm_latest_root': root / 'no_ml', 'plugins_dir': user_p, 'profile_xml': prof}
		# @used-by :meth:`T136.t4()`
		def _no_log(cmd, **_kw):
			(Path(cmd[4]) / '.descriptions.xml').write_text('<inspections/>', encoding='utf-8')
			return SimpleNamespace(returncode=0, stderr='', stdout='')
		r_stale = IdeaPhpInspectionRunner(opts=opts, runner_fn=_no_log).run_target(ws / 'A.php')
		self.assertTrue((not r_stale['valid']) and any(('idea.log' in e for e in r_stale['errors'])))
		# @used-by :meth:`T136.t4()`
		def _with_log(cmd, **kw):
			(Path(cmd[4]) / '.descriptions.xml').write_text('<inspections/>', encoding='utf-8')
			props = Path(kw['env']['IDEA_PROPERTIES']).read_text(encoding='utf-8')
			ldir = Path(next((ln.split('=', 1)[1].strip() for ln in props.splitlines() if ln.startswith('idea.log.path='))))
			(ldir / 'idea.log').write_text('INFO - Loaded custom plugins: PHP (com.jetbrains.php, 263.8311.111)\n', encoding='utf-8')
			return SimpleNamespace(returncode=0, stderr='', stdout='')
		r_ok = IdeaPhpInspectionRunner(opts=opts, runner_fn=_with_log).run_target(ws / 'A.php')
		self.assertTrue(r_ok['valid'] and (not r_ok['errors']) and (ws / 'ꘖ/data/idea-inspect/ws/config/disabled_plugins.txt').is_file())
	# 2026-12-29
	# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
	# https://github.com/dmitry-ai/harness/issues/1264
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		root = self._base() / 't5'
		for name, content, want_ok in (('disabled', 'INFO - Disabled plugins: PHP (com.jetbrains.php, 263.1)\n', False), ('unresolved', 'INFO - plugin com.jetbrains.php is not resolved\n', False), ('custom', 'INFO - Loaded custom plugins: Foo (foo, 1.0), PHP (com.jetbrains.php, 263.1)\n', True), ('bundled', 'INFO - Loaded bundled plugins: PHP (com.jetbrains.php, 263.1)\n', True)):
			d = root / name
			d.mkdir(parents=True)
			(d / 'idea.log').write_text(content, encoding='utf-8')
			self.assertEqual(want_ok, not IdeaPluginPruner.verify_php_plugin_loaded(d), name)
	# 2026-12-29
	# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
	# https://github.com/dmitry-ai/harness/issues/1264
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		root = self._base() / 't6'
		jb, user_p, prof, df_jar = self._seed_idea(root, include_optional=False)
		(jb / 'product-info.json').write_text(json.dumps({'layout': [{'kind': 'productModuleV2', 'name': 'intellij.platform.backend'}, {'kind': 'productModuleV2', 'name': 'intellij.platform.core'}, {'kind': 'pluginAlias', 'name': 'com.intellij.modules.php-capable'}, {'kind': 'pluginAlias', 'name': 'com.intellij.modules.ultimate'}]}), encoding='utf-8')
		self._write_jar(jb / 'plugins/terminal/lib/terminal.jar', {'META-INF/plugin.xml': '<idea-plugin><id>org.jetbrains.plugins.terminal</id></idea-plugin>'})
		self._write_jar(jb / 'plugins/rd/lib/rd.jar', {'META-INF/plugin.xml': '<idea-plugin><id>com.jetbrains.rd</id></idea-plugin>'})
		self._write_jar(user_p / 'ruby/lib/ruby.jar', {'META-INF/plugin.xml': '<idea-plugin><id>org.jetbrains.plugins.ruby</id><content><module name="intellij.platform.commercial.verifier" required-if-available="intellij.platform.backend"><![CDATA[<idea-plugin visibility="private"/>]]></module></content></idea-plugin>'})
		php_xml = '<idea-plugin><id>com.jetbrains.php</id><dependencies><plugin id="com.intellij.modules.ultimate"/><plugin id="com.intellij.modules.php-capable"/></dependencies><content><module name="intellij.php.backend" required-if-available="intellij.platform.backend"><![CDATA[<idea-plugin><dependencies><plugin id="org.jetbrains.plugins.terminal"/><module name="intellij.platform.commercial.verifier"/></dependencies></idea-plugin>]]></module><module name="intellij.php.split" required-if-available="intellij.platform.frontend.split"><![CDATA[<idea-plugin><dependencies><plugin id="com.jetbrains.rd"/></dependencies></idea-plugin>]]></module><module name="intellij.platform.commercial.verifier" required-if-available="intellij.platform.backend"><![CDATA[<idea-plugin visibility="private"/>]]></module></content></idea-plugin>'
		self._write_jar(user_p / 'php-impl/lib/php.jar', {'META-INF/plugin.xml': php_xml})
		res = IdeaPluginPruner.prepare_disabled_plugins(root / 'cfg', jb / 'bin/idea.exe', user_p, {'df_idea_jar': df_jar, 'profile_xml': prof})
		self.assertTrue(res['active'] and (not res['errors']) and ('org.jetbrains.plugins.terminal' in res['kept']))
		self.assertTrue({'com.jetbrains.rd', 'org.jetbrains.plugins.ruby'}.issubset(set(res['disabled'])))
	# 2026-12-29
	# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
	# https://github.com/dmitry-ai/harness/issues/1264
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		root = self._base() / 't7'
		jb, user_p, prof, df_jar = self._seed_idea(root, include_optional=False)
		(jb / 'product-info.json').write_text(json.dumps({'layout': [{'kind': 'productModuleV2', 'name': 'intellij.platform.backend'}, {'kind': 'pluginAlias', 'name': 'com.intellij.modules.php-capable'}, {'kind': 'pluginAlias', 'name': 'com.intellij.modules.ultimate'}]}), encoding='utf-8')
		for pid in ('opt.A', 'opt.B', 'opt.Sibling', 'opt.ReqInA', 'req.Shared', 'cond.IncDep'):
			self._write_jar(jb / f'plugins/{pid}/lib/{pid}.jar', {'META-INF/plugin.xml': f'<idea-plugin><id>{pid}</id></idea-plugin>'})
		php_xml = '<idea-plugin xmlns:xi="http://www.w3.org/2001/XInclude"><id>com.jetbrains.php</id><depends>com.intellij.modules.ultimate</depends><depends>com.intellij.modules.php-capable</depends><depends optional="true" config-file="a.xml">opt.A</depends><xi:include href="/META-INF/shared.xml"/><content><module name="intellij.php.cond" required-if-available="intellij.platform.backend"><![CDATA[<idea-plugin xmlns:xi="http://www.w3.org/2001/XInclude"><xi:include href="/META-INF/cond-inc.xml"/></idea-plugin>]]></module></content></idea-plugin>'
		a_xml = '<idea-plugin xmlns:xi="http://www.w3.org/2001/XInclude"><depends optional="true">opt.Sibling</depends><depends>opt.ReqInA</depends><depends optional="true" config-file="b.xml">opt.B</depends><xi:include href="/META-INF/shared.xml"/><extensions defaultExtensionNs="com.intellij"><localInspection shortName="PhpOptA"/></extensions></idea-plugin>'
		b_xml = '<idea-plugin><extensions defaultExtensionNs="com.intellij"><localInspection shortName="PhpOptB"/></extensions></idea-plugin>'
		self._write_jar(user_p / 'php-impl/lib/php.jar', {'META-INF/a.xml': a_xml, 'META-INF/b.xml': b_xml, 'META-INF/cond-inc.xml': '<idea-plugin><dependencies><plugin id="cond.IncDep"/></dependencies></idea-plugin>', 'META-INF/plugin.xml': php_xml, 'META-INF/shared.xml': '<idea-plugin><depends>req.Shared</depends></idea-plugin>'})
		prof.write_text('<profile version="1.0"><inspection_tool class="PhpOptB" enabled="true"/></profile>', encoding='utf-8')
		res = IdeaPluginPruner.prepare_disabled_plugins(root / 'cfg', jb / 'bin/idea.exe', user_p, {'df_idea_jar': df_jar, 'profile_xml': prof})
		self.assertTrue(res['active'] and (not res['errors']) and {'cond.IncDep', 'opt.A', 'opt.B', 'opt.ReqInA', 'req.Shared'}.issubset(set(res['kept'])))
		self.assertIn('opt.Sibling', res['disabled'])
	# 2026-12-31
	# "Filter IDEA inspection profiles by com.jetbrains.php and SQL descriptors":
	# https://github.com/dmitry-ai/harness/issues/1449
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		root = self._base() / 't8'
		jb, user_p, _, df_jar = self._seed_idea(root, include_optional=False)
		self._write_jar(jb / 'plugins/DatabaseTools/lib/db.jar', {'META-INF/plugin.xml': '<idea-plugin><id>com.intellij.database</id><extensions defaultExtensionNs="com.intellij"><localInspection shortName="SqlResolve" implementationClass="com.intellij.sql.SqlResolveInspection"/><localInspection shortName="SqlTypeInspection"/></extensions></idea-plugin>'})
		self._write_jar(user_p / 'php-impl/lib/php.jar', {'META-INF/plugin.xml': '<idea-plugin><id>com.jetbrains.php</id><extensions defaultExtensionNs="com.intellij"><localInspection shortName="MessDetectorValidationInspection"/><localInspection shortName="PhpUndefinedMethodInspection"/></extensions></idea-plugin>'})
		ids = IdeaPluginPruner.php_and_sql_inspection_ids(jb / 'bin/idea.exe', user_p, df_idea_jar=df_jar)
		self.assertTrue({'MessDetectorValidationInspection', 'PhpUndefinedMethodInspection', 'SqlResolve', 'SqlResolveInspection', 'SqlTypeInspection'}.issubset(ids))
		src, dst = (root / 'dfediuk.xml', root / 'out/php-sql.xml')
		src.write_text('<profile version="1.0"><inspection_tool class="MessDetectorValidationInspection" enabled="true"/><inspection_tool class="SqlResolveInspection" enabled="true"/><inspection_tool class="FakePhpFromKotlin" enabled="true"/><inspection_tool class="SqlTypeInspection" enabled="false"/></profile>', encoding='utf-8')
		cnt, errs = IdeaPhpInspectionRunner.build_php_only_profile(src, dst, allowed_tools=ids)
		self.assertEqual((2, []), (cnt, errs))
		txt = dst.read_text(encoding='utf-8')
		self.assertTrue('class="MessDetectorValidationInspection" enabled="true"' in txt and 'class="SqlResolveInspection" enabled="true"' in txt and 'class="FakePhpFromKotlin" enabled="false"' in txt)
	# 2026-12-31
	# "Filter IDEA inspection profiles by com.jetbrains.php and SQL descriptors":
	# https://github.com/dmitry-ai/harness/issues/1449
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		root = self._base() / 't9'
		jb, user_p, _, df_jar = self._seed_idea(root, include_optional=False)
		self._write_jar(jb / 'plugins/DatabaseTools/lib/db.jar', {'META-INF/plugin.xml': '<idea-plugin><id>com.intellij.database</id><module value="com.intellij.modules.sql"/></idea-plugin>'})
		self._write_jar(jb / 'plugins/SqlAlias/lib/sa.jar', {'META-INF/plugin.xml': '<idea-plugin><id>com.vendor.sql.alias</id><depends>com.intellij.modules.sql</depends><extensions defaultExtensionNs="com.intellij"><localInspection shortName="SqlDialectAliasCheck"/></extensions></idea-plugin>'})
		self._write_jar(jb / 'plugins/OptBridge/lib/ob.jar', {'META-INF/plugin.xml': '<idea-plugin><id>com.vendor.opt.bridge</id><depends optional="true" config-file="php-bridge.xml">com.jetbrains.php</depends></idea-plugin>', 'META-INF/php-bridge.xml': '<idea-plugin><extensions defaultExtensionNs="com.intellij"><localInspection shortName="OptPhpBridgeCheck"/></extensions></idea-plugin>'})
		ids = IdeaPluginPruner.php_and_sql_inspection_ids(jb / 'bin/idea.exe', user_p, df_idea_jar=df_jar)
		self.assertTrue({'OptPhpBridgeCheck', 'SqlDialectAliasCheck'}.issubset(ids))
		src, dst = (root / 'dfediuk.xml', root / 'out/empty.xml')
		src.write_text('<profile version="1.0"><inspection_tool class="PhpUndefinedMethodInspection" enabled="true"/></profile>', encoding='utf-8')
		self.assertEqual(0, IdeaPhpInspectionRunner.build_php_only_profile(src, dst, allowed_tools=set())[0])
	# 2026-12-29
	# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
	# https://github.com/dmitry-ai/harness/issues/1264
	# @used-by :meth:`T136.t1()`
	# @used-by :meth:`T136.t2()`
	# @used-by :meth:`T136.t3()`
	# @used-by :meth:`T136.t4()`
	# @used-by :meth:`T136.t5()`
	# @used-by :meth:`T136.t6()`
	# @used-by :meth:`T136.t7()`
	# @used-by :meth:`T136.t8()`
	# @used-by :meth:`T136.t9()`
	@classmethod
	def _base(cls) -> Path:
		if None is cls._TMP:
			td = tempfile.TemporaryDirectory()
			atexit.register(td.cleanup)
			cls._TMP = Path(td.name).resolve()
		return cls._TMP
	# 2026-12-29
	# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
	# https://github.com/dmitry-ai/harness/issues/1264
	# @used-by :meth:`T136.t1()`
	# @used-by :meth:`T136.t2()`
	# @used-by :meth:`T136.t3()`
	# @used-by :meth:`T136.t4()`
	# @used-by :meth:`T136.t6()`
	# @used-by :meth:`T136.t7()`
	# @used-by :meth:`T136.t8()`
	# @used-by :meth:`T136.t9()`
	@classmethod
	def _seed_idea(cls, root: Path, *, include_optional: bool) -> tuple[Path, Path, Path, Path]:
		jb, user_p, df_jar = (root / 'jb', root / 'user_plugins', root / 'df-idea.jar')
		(jb / 'bin').mkdir(parents=True)
		(jb / 'bin/idea.exe').write_bytes(b'')
		(jb / 'product-info.json').write_text(json.dumps({'layout': [{'kind': 'productModuleV2', 'name': 'intellij.platform.core'}, {'kind': 'pluginAlias', 'name': 'com.intellij.modules.php-capable'}, {'kind': 'pluginAlias', 'name': 'com.intellij.modules.ultimate'}]}), encoding='utf-8')
		cls._write_jar(jb / 'plugins/ultimate-plugin/lib/ultimate-plugin.jar', {'META-INF/plugin.xml': '<idea-plugin><id>com.intellij.modules.ultimate</id></idea-plugin>'})
		cls._write_jar(jb / 'plugins/xml-plugin/lib/xml-plugin.jar', {'META-INF/plugin.xml': '<idea-plugin><id>com.intellij.xml</id><content><module name="intellij.xml.parser" loading="embedded"/></content></idea-plugin>'})
		cls._write_jar(jb / 'plugins/xml-plugin/lib/modules/intellij.xml.parser.jar', {'intellij.xml.parser.xml': '<idea-plugin><dependencies><module name="intellij.platform.core"/></dependencies></idea-plugin>'})
		cls._write_jar(jb / 'plugins/docker/lib/docker.jar', {'META-INF/plugin.xml': '<idea-plugin><id>Docker</id></idea-plugin>'})
		cls._write_jar(jb / 'plugins/kotlin/lib/kotlin.jar', {'META-INF/plugin.xml': '<idea-plugin><id>org.jetbrains.kotlin</id></idea-plugin>'})
		php_xml = '<idea-plugin xmlns:xi="http://www.w3.org/2001/XInclude"><id>com.jetbrains.php</id><depends>com.intellij.modules.ultimate</depends><depends>com.intellij.modules.php-capable</depends><depends optional="true" config-file="php-opt.xml">com.vendor.php.optdep</depends><xi:include href="/META-INF/php-inc.xml"/><content><module name="intellij.php.frontback.impl" loading="embedded"><![CDATA[<idea-plugin><dependencies><module name="intellij.xml.parser"/></dependencies></idea-plugin>]]></module></content></idea-plugin>'
		cls._write_jar(user_p / 'php-impl/lib/php.jar', {'META-INF/php-inc.xml': '<idea-plugin><extensions defaultExtensionNs="com.intellij"><localInspection shortName="PhpUndefinedMethodInspection"/></extensions></idea-plugin>', 'META-INF/php-opt.xml': '<idea-plugin><extensions defaultExtensionNs="com.intellij"><localInspection implementationClass="com.vendor.PhpOptBridgeInspection"/></extensions></idea-plugin>', 'META-INF/plugin.xml': php_xml})
		cls._write_jar(df_jar, {'META-INF/plugin.xml': '<idea-plugin><id>df.idea</id><depends>com.intellij.modules.platform</depends></idea-plugin>'})
		prof = root / 'dfediuk-php-only.xml'
		extra_tools = '<inspection_tool class="PhpExtraCustom" enabled="true"/><inspection_tool class="PhpOptBridge" enabled="true"/>' if include_optional else ''
		if include_optional:
			cls._write_jar(user_p / 'optdep/lib/optdep.jar', {'META-INF/plugin.xml': '<idea-plugin><id>com.vendor.php.optdep</id></idea-plugin>'})
			cls._write_jar(user_p / 'extra/lib/extra.jar', {'META-INF/plugin.xml': '<idea-plugin><id>com.vendor.php.extra</id><extensions defaultExtensionNs="com.intellij"><localInspection implementationClass="com.vendor.PhpExtraCustomInspection"/></extensions></idea-plugin>'})
		prof.write_text(f'<profile version="1.0"><inspection_tool class="PhpUndefinedMethodInspection" enabled="true"/>{extra_tools}</profile>', encoding='utf-8')
		return (jb, user_p, prof, df_jar)
	# 2026-12-29
	# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
	# https://github.com/dmitry-ai/harness/issues/1264
	# @used-by :meth:`T136._seed_idea()`
	# @used-by :meth:`T136.t3()`
	# @used-by :meth:`T136.t6()`
	# @used-by :meth:`T136.t7()`
	# @used-by :meth:`T136.t8()`
	# @used-by :meth:`T136.t9()`
	@staticmethod
	def _write_jar(jar_p: Path, entries: dict[str, str]) -> None:
		jar_p.parent.mkdir(parents=True, exist_ok=True)
		with zipfile.ZipFile(jar_p, 'w') as zf:
			for k, v in entries.items():
				zf.writestr(k, v)
if '__main__' == __name__:
	unittest.main()