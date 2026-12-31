# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Idea.IdeaModels import IdeaModels
from Df.Harness.Idea.InstanceXmlBuilder import InstanceXmlBuilder
from Df.Harness.Idea.MagentoHelper import MagentoHelper
from Df.Harness.Idea.Profile.MagentoProfile import MagentoProfile
from Df.Harness.Idea.ProjectContext import ProjectContext
from Df.Harness.Idea.ProjectDetector import ProjectDetector
from Df.Harness.Idea.V2LayoutAuditor import V2LayoutAuditor
from Df.Harness.Idea.WorkspaceXmlBuilder import WorkspaceXmlBuilder
import atexit
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
class T49(unittest.TestCase):
	# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T40 and T49": https://github.com/dmitry-ai/harness/issues/1021
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T40 and T49": https://github.com/dmitry-ai/harness/issues/1021
		root = self._tmp_root('m-latest')
		m_root = self._seed_magento(root)
		(root / 'ꘖ/apps/magento').mkdir(parents=True)
		(root / 'ꘖ/apps/magento/config.json').write_text('{"owned_modules":{"mage2pro/core":{"scope":"shared"}}}', encoding='utf-8')
		ctx, prof = (ProjectContext.scan(root), MagentoProfile())
		self.assertTrue(prof.detect(ctx))
		self.assertEqual(('⛯ 𝐌', ['Ⰿ/≻/♕/⛯/𝐖']), (prof.slot1_suffix, prof.root_excludes(ctx)))
		self.assertEqual({'df.m': '../Ⰿ/≻/♕/⛯/𝐖/⛯'}, prof.macros(ctx))
		files = prof.instance_files(ctx, 1, prof.macros(ctx))
		self.assertIn('php_language_level="8.3"', files['.idea/php.xml'])
		self.assertIn('$df.m$/dev/tests/unit/phpunit.xml.dist', files['.idea/php.xml'])
		self.assertIn('$df.m$/vendor/mage2pro/core/composer.json', files['.idea/jsonSchemas.xml'])
		(m_root / 'dev/tests/unit/phpunit.xml.dist').unlink()
		(m_root / 'update/dev/tests/unit').mkdir(parents=True)
		(m_root / 'update/dev/tests/unit/phpunit.xml.dist').write_text('<phpunit/>', encoding='utf-8')
		self.assertEqual('update/dev/tests/unit/phpunit.xml.dist', MagentoHelper.detect_phpunit_config_rel(m_root))
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T40 and T49": https://github.com/dmitry-ai/harness/issues/1021
		root = self._tmp_root('shop')
		m_root = self._seed_magento(root, dated=True)
		(root / 'ꘖ/environments.json').write_text('{"environments":{"local":{"url":"https://localhost.com:2266/"}}}', encoding='utf-8')
		ctx = ProjectContext.scan(root)
		prof = MagentoProfile()
		self.assertIn('vendor/mage2pro/core/composer.json', prof.instance_files(ctx, 1, prof.macros(ctx))['.idea/jsonSchemas.xml'])
		self.assertEqual(([], []), prof.audit_project(ctx, prof.macros(ctx)))
		self.assertTrue(prof.audit_project(ctx, {})[0])
		ws1, ws2 = (ET.Element('project', {'version': '4'}), ET.Element('project', {'version': '4'}))
		ET.SubElement(ET.SubElement(ws2, 'component', {'name': 'PhpWorkspaceProjectConfiguration'}), 'include_path')
		ET.SubElement(ws2, 'component', {'name': 'PhpDebugGeneral', 'listening_started': 'true'})
		prof.customize_workspace(ctx, ws1, 1)
		prof.customize_workspace(ctx, ws2, 2)
		self.assertEqual('true', ws1.find("./component[@name='PhpDebugGeneral']").attrib.get('listening_started'))
		self.assertIsNone(ws2.find("./component[@name='PhpDebugGeneral']").attrib.get('listening_started'))
		self.assertIsNone(ws2.find("./component[@name='PhpWorkspaceProjectConfiguration']/include_path"))
		self.assertEqual(m_root.as_posix(), ws1.find("./component[@name='PhpServers']//mapping").attrib.get('remote-root'))
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T40 and T49": https://github.com/dmitry-ai/harness/issues/1021
		root = self._tmp_root('audit-m')
		self._seed_magento(root)
		inst1, inst2 = (root / '.idea/a--1', root / '.idea/a--2')
		for inst in (inst1, inst2):
			(inst / '.idea').mkdir(parents=True)
		(inst1 / '.idea/php.xml').write_text('<project><component name="PhpIncludePathManager"/></project>', encoding='utf-8')
		(inst1 / '.idea/workspace.xml').write_text('<project><component name="ComposerSettings" synchronizationState="SYNCHRONIZE"/><component name="PhpServers"><servers><server><path_mappings><mapping remote-root="C:/wrong/path"/></path_mappings></server></servers></component></project>', encoding='utf-8')
		(inst2 / '.idea/workspace.xml').write_text('<project><component name="ComposerSettings" synchronizationState="DONT_SYNCHRONIZE" updatePackages="false"/><component name="PhpDebugGeneral" listening_started="true"/><component name="PhpWorkspaceProjectConfiguration"><include_path/></component></project>', encoding='utf-8')
		ctx = ProjectContext.scan(root)
		prof = MagentoProfile()
		e1, _ = prof.audit_instance(ctx, inst1, 1, prof.macros(ctx))
		e2, _ = prof.audit_instance(ctx, inst2, 2, prof.macros(ctx))
		self.assertGreaterEqual(len(e1), 3)
		self.assertGreaterEqual(len(e2), 2)
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T40 and T49": https://github.com/dmitry-ai/harness/issues/1021
		root = self._tmp_root('t4')
		old_root = root / '_.iml'
		old_root.write_text('<module type="JAVA_MODULE" version="4"><component name="NewModuleRootManager"><content url="file://$MODULE_DIR$"><excludeFolder url="file://$MODULE_DIR$/ꘖ/data" /><excludeFolder url="file://$MODULE_DIR$/.git" /><sourceFolder url="file://$MODULE_DIR$/custom" isTestSource="true" /></content></component></module>', encoding='utf-8')
		root_iml = InstanceXmlBuilder.render_root_iml(['Ⰿ/≻/♕/⛯/𝐖'], existing_iml=old_root)
		self.assertEqual(31, len(ET.fromstring(root_iml).findall('.//excludePattern')))
		self.assertNotIn('ꘖ/data', root_iml)
		self.assertIn('file://$MODULE_DIR$/custom', root_iml)
		mod_iml = InstanceXmlBuilder.render_module_iml({'name': 'Magento', 'macro': 'df.m', 'excludes': ['var'], 'sources': [('var', False)]})
		self.assertEqual(31, len(ET.fromstring(mod_iml).findall('.//excludePattern')))
		self.assertIn('df.idea', InstanceXmlBuilder.render_external_dependencies())
		self.assertIn('../_.iml', InstanceXmlBuilder.render_modules_xml(['Magento']))
		self.assertIn('dfediuk', InstanceXmlBuilder.render_profiles_settings())
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T40 and T49": https://github.com/dmitry-ai/harness/issues/1021
		old_misc = self._tmp_root('t5') / 'misc.xml'
		old_misc.write_text('<project version="4"><component name="ProjectRootManager" version="2" default="true" project-jdk-name="openjdk-22" project-jdk-type="JavaSDK"><output url="file://$PROJECT_DIR$/out" /></component></project>', encoding='utf-8')
		misc = InstanceXmlBuilder.render_misc_xml(old_misc)
		self.assertNotIn('openjdk-22', misc)
		self.assertNotIn('project-jdk-name', misc)
		self.assertNotIn('default="true"', misc)
		fresh_misc = InstanceXmlBuilder.render_misc_xml(None)
		self.assertNotIn('default="true"', fresh_misc)
		self.assertIn('$df.c$', InstanceXmlBuilder.render_vcs_xml(['$df.c$'], include_root_git=False))
		self.assertIn('$PROJECT_DIR$/../..', InstanceXmlBuilder.render_vcs_xml([], include_root_git=True))
		self.assertEqual('ML ⛯ 𝐌', InstanceXmlBuilder.render_name_file('ML', 1, '⛯ 𝐌'))
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T40 and T49": https://github.com/dmitry-ai/harness/issues/1021
		root = self._tmp_root('ws-proj')
		self._seed_magento(root)
		ctx = ProjectContext.scan(root)
		prof = MagentoProfile()
		tracker = IdeaModels.AuditCollector()
		spec1 = IdeaModels.InstanceRenderSpec(flatten_modules=True, index=1, inst_dir=root / '.idea/p--1', macros=prof.macros(ctx), profiles=(prof,), specs=tuple(prof.module_specs(ctx)), title_prefix='P', vcs_roots=())
		ws1_xml = WorkspaceXmlBuilder.build(ctx, spec1, None, tracker)
		ws1_el = ET.fromstring(ws1_xml)
		pid1 = ws1_el.find("./component[@name='ProjectId']").attrib['id']
		self.assertEqual('true', ws1_el.find("./component[@name='ProjectViewState']/option[@name='flattenModules']").attrib['value'])
		old_ws = root / 'old.xml'
		old_ws.write_text(ws1_xml, encoding='utf-8')
		spec2 = IdeaModels.InstanceRenderSpec(flatten_modules=False, index=2, inst_dir=root / '.idea/p--2', macros=prof.macros(ctx), profiles=(prof,), specs=tuple(prof.module_specs(ctx)), title_prefix='P', vcs_roots=())
		ws2_el = ET.fromstring(WorkspaceXmlBuilder.build(ctx, spec2, old_ws, tracker))
		self.assertNotEqual(pid1, ws2_el.find("./component[@name='ProjectId']").attrib['id'])
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T40 and T49": https://github.com/dmitry-ai/harness/issues/1021
		root = self._tmp_root('full-v2')
		apache_c, _ = self._seed_full_v2(root, self._seed_magento(root))
		det = ProjectDetector()
		rep = det.detect(root)
		self.assertEqual(['magento'], rep['profiles'])
		self.assertEqual('FV', rep['detected_title_prefix'])
		self.assertEqual('⛯ 𝐌', rep['slot1_suffix'])
		ctx = det.detect_context(root)
		profs = det.detect_profiles(ctx)
		self.assertEqual(([], []), V2LayoutAuditor.audit(ctx, profs))
		apache_c.write_text('DocumentRoot "C:/wrong/root"\n', encoding='utf-8')
		bad_errs, _ = V2LayoutAuditor.audit(det.detect_context(root), profs)
		self.assertTrue(bad_errs)
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T40 and T49": https://github.com/dmitry-ai/harness/issues/1021
		root = self._tmp_root('rt-fix')
		m_root = self._seed_magento(root)
		ctx = ProjectContext.scan(root)
		prof = MagentoProfile()
		old_ws = root / 'ws1.xml'
		old_ws.write_text('<project version="4"><component name="PropertiesComponent"><property name="k" value="v" /></component><component name="PhpServers"><servers><server id="keep-id" host="localhost.com"><path_mappings><mapping local-root="$df.m$" remote-root="C:/old/snap" /></path_mappings></server></servers></component></project>', encoding='utf-8')
		spec = IdeaModels.InstanceRenderSpec(flatten_modules=False, index=1, inst_dir=root / '.idea/r--1', macros=prof.macros(ctx), profiles=(prof,), specs=tuple(prof.module_specs(ctx)), title_prefix='R', vcs_roots=())
		built = WorkspaceXmlBuilder.build(ctx, spec, old_ws, IdeaModels.AuditCollector())
		el = ET.fromstring(built)
		self.assertEqual('keep-id', el.find("./component[@name='PhpServers']//server").attrib['id'])
		self.assertEqual(m_root.resolve().as_posix(), el.find("./component[@name='PhpServers']//mapping").attrib['remote-root'])
		self.assertIsNone((el.find("./component[@name='PropertiesComponent']").text or '').strip() or None)
		self.assertEqual('v', el.find("./component[@name='PropertiesComponent']/property").attrib['value'])
		old_iml = root / 'M.iml'
		old_iml.write_text('<module><component name="NewModuleRootManager"><content url="file://$df.m$"><sourceFolder url="file://$df.m$/lib" packagePrefix="Acme" generated="true" isTestSource="false" /></content></component></module>', encoding='utf-8')
		re_iml = InstanceXmlBuilder.render_module_iml({'name': 'Magento', 'macro': 'df.m', 'excludes': [], 'sources': []}, existing_iml=old_iml)
		sf = ET.fromstring(re_iml).find(".//sourceFolder[@url='file://$df.m$/lib']")
		self.assertEqual(('Acme', 'true'), (sf.attrib.get('packagePrefix'), sf.attrib.get('generated')))
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T40 and T49": https://github.com/dmitry-ai/harness/issues/1021
		root = self._tmp_root('edge-m')
		m_root = self._seed_magento(root)
		(m_root / 'composer.json').write_text('{"require":{"php":">=8.1 <8.4"}}', encoding='utf-8')
		self.assertEqual('8.1', MagentoHelper.detect_php_version(m_root))
		(m_root / 'composer.json').write_text('{"require":{"php":"~7.4.0"}}', encoding='utf-8')
		self.assertEqual('7.4', MagentoHelper.detect_php_version(m_root))
		nginx_c = root / 'nginx.conf'
		nginx_c.write_text(f"set $MAGE_ROOT '{m_root.as_posix()}';\nroot $MAGE_ROOT/pub;\n", encoding='utf-8')
		(root / 'ꘖ/paths.json').write_text(json.dumps({'fs_version': 2, 'journal_version': 3, 'profile': 'v2', 'paths': {'nginx_vhost_conf': nginx_c.as_posix()}}), encoding='utf-8')
		ctx = ProjectContext.scan(root)
		det = ProjectDetector()
		self.assertEqual(['magento'], [p.profile_id for p in det.detect_profiles(ctx, requested=('auto',))])
		self.assertEqual(['magento'], [p.profile_id for p in det.detect_profiles(ctx, requested=('magento', 'magento'))])
		self.assertEqual([], MagentoProfile().audit_v2_layout(ctx)[0])
		self.assertTrue(MagentoProfile().audit_project(ctx, {'df.m': '${missing}'})[0])
	# 2026-12-30
	# "Reject deprecated legacy manual journal paths in V2LayoutAuditor":
	# https://github.com/dmitry-ai/harness/issues/1406
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		root = self._tmp_root('t10-man')
		self._seed_full_v2(root, self._seed_magento(root))
		(root / '🕮/ꙮM').mkdir(parents=True)
		(root / '.agents/rules/90-project.md').write_text('Журналы: `ꙮ/{≻,≺}`, ручной `🕮/ꙮM/{≻,≺}`.\n', encoding='utf-8')
		self.assertEqual([], V2LayoutAuditor.audit(ProjectContext.scan(root), [])[0])
		bad_dir = root / '🕮/ꙮ - Manual'
		bad_dir.mkdir(parents=True)
		self.assertTrue(any(('ꙮ - Manual' in e for e in V2LayoutAuditor.audit(ProjectContext.scan(root), [])[0])))
		bad_dir.rmdir()
		(root / '.agents/rules/90-project.md').write_text('ручной `🕮/ꙮ - Manual` и `🕮/Legacy/ꙮ`\n', encoding='utf-8')
		errs = V2LayoutAuditor.audit(ProjectContext.scan(root), [])[0]
		self.assertTrue(any(('ꙮ - Manual' in e for e in errs)) and any(('🕮/Legacy/ꙮ' in e for e in errs)))
		(root / '.agents/rules/90-project.md').write_text('ручной `🕮/ꙮGhost`\n', encoding='utf-8')
		self.assertTrue(any(('🕮/ꙮGhost' in e for e in V2LayoutAuditor.audit(ProjectContext.scan(root), [])[0])))
	# 2026-12-31
	# "Remove contradictory Magento var sourceFolder from IDEA module IML":
	# https://github.com/dmitry-ai/harness/issues/1440
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		root = self._tmp_root('t11-var')
		self._seed_magento(root)
		self.assertEqual((), MagentoHelper.DEFAULT_SOURCES)
		specs = MagentoProfile().module_specs(ProjectContext.scan(root))
		self.assertEqual([], specs[0]['sources'])
		self.assertIn('var', specs[0]['excludes'])
	# 2026-12-31
	# "Drop excluded directories from preserved IDEA sourceFolder entries":
	# https://github.com/dmitry-ai/harness/issues/1447
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		root = self._tmp_root('t12-ex')
		old_iml = root / 'Magento.iml'
		old_iml.write_text('<module><component name="NewModuleRootManager"><content url="file://$df.m$"><sourceFolder url="file://$df.m$/var" isTestSource="false"/><sourceFolder url="file://$df.m$/lib" isTestSource="false"/></content></component></module>', encoding='utf-8')
		re_iml = InstanceXmlBuilder.render_module_iml({'name': 'Magento', 'macro': 'df.m', 'excludes': ['var'], 'sources': []}, existing_iml=old_iml)
		sf_urls = [el.attrib.get('url') for el in ET.fromstring(re_iml).findall('.//sourceFolder')]
		self.assertEqual(['file://$df.m$/lib'], sf_urls)
	# 2026-12-31
	# "Enforce bidirectional V2 IDEA root zone visibility invariant":
	# https://github.com/dmitry-ai/harness/issues/1555
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		root = self._tmp_root('t13-root-purge')
		old_root = root / '_.iml'
		old_root.write_text('<module type="JAVA_MODULE" version="4"><component name="NewModuleRootManager"><content url="file://$MODULE_DIR$"><excludeFolder url="file://$MODULE_DIR$/ꙮ" /><excludeFolder url="file://$MODULE_DIR$/ꙮ/" /><excludeFolder url="file://$MODULE_DIR$/🕮" /><excludeFolder url="file://$MODULE_DIR$/.agents" /><excludeFolder url="file://$MODULE_DIR$/custom_ex" /></content></component></module>', encoding='utf-8')
		re_iml = InstanceXmlBuilder.render_root_iml(['Ⰿ/≻/♕/⛯/𝐖', 'ꙮ', '🕮', '.agents'], existing_iml=old_root)
		ex_urls = [el.attrib.get('url') for el in ET.fromstring(re_iml).findall('.//excludeFolder')]
		self.assertEqual(['file://$MODULE_DIR$/custom_ex', 'file://$MODULE_DIR$/Ⰿ/≻/♕/⛯/𝐖'], ex_urls)
	# 2026-12-31
	# "Enforce bidirectional V2 IDEA root zone visibility invariant":
	# https://github.com/dmitry-ai/harness/issues/1555
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		root = self._tmp_root('t14-norm-stack')
		old_root = root / '_.iml'
		old_root.write_text('<module type="JAVA_MODULE" version="4"><component name="NewModuleRootManager"><content url="file://$MODULE_DIR$"><excludeFolder url="file://$MODULE_DIR$" /><excludeFolder url="file://$MODULE_DIR$/./ꙮ" /><excludeFolder url="file://$MODULE_DIR$/a/../🕮" /><excludeFolder url="file://$MODULE_DIR$/.AGENTS" /></content></component></module>', encoding='utf-8')
		re_unmounted = InstanceXmlBuilder.render_root_iml(['Ⰿ/≻/♕/⛯/𝐖'], existing_iml=old_root)
		self.assertEqual(['file://$MODULE_DIR$/Ⰿ/≻/♕/⛯/𝐖'], [el.attrib.get('url') for el in ET.fromstring(re_unmounted).findall('.//excludeFolder')])
		re_mounted = InstanceXmlBuilder.render_root_iml(['Ⰿ/≻/♕/⛯/𝐖', '.agents'], existing_iml=old_root, allowed_zones=frozenset({'.agents'}))
		self.assertIn('file://$MODULE_DIR$/.agents', [el.attrib.get('url') for el in ET.fromstring(re_mounted).findall('.//excludeFolder')])
		old_mod = root / 'Magento.iml'
		old_mod.write_text('<module type="JAVA_MODULE" version="4"><component name="NewModuleRootManager"><content url="file://$df.m$"><excludeFolder url="file://$df.m$/.agents" /><excludeFolder url="file://$df.m$/.git" /></content></component></module>', encoding='utf-8')
		re_mod = InstanceXmlBuilder.render_module_iml({'name': 'Magento', 'macro': 'df.m', 'excludes': ['var'], 'sources': []}, existing_iml=old_mod)
		self.assertEqual(['file://$df.m$/.agents', 'file://$df.m$/var'], [el.attrib.get('url') for el in ET.fromstring(re_mod).findall('.//excludeFolder')])
	# 2026-12-31
	# "Enforce bidirectional V2 IDEA root zone visibility invariant":
	# https://github.com/dmitry-ai/harness/issues/1555
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		root = self._tmp_root('t15-escape-slash')
		old_root = root / '_.iml'
		old_root.write_text('<module type="JAVA_MODULE" version="4"><component name="NewModuleRootManager"><content url="file://$MODULE_DIR$"><excludeFolder url="file://$MODULE_DIR$//" /><excludeFolder url="file://$MODULE_DIR$/a/../.." /><excludeFolder url="file://$MODULE_DIR$/.." /><excludeFolder url="file://$MODULE_DIR$/../p/.agents" /><excludeFolder url="file://$MODULE_DIR$//.agents" /><excludeFolder url="file://$MODULE_DIR$/\\.agents" /></content></component></module>', encoding='utf-8')
		re_iml = InstanceXmlBuilder.render_root_iml(['Ⰿ/≻/♕/⛯/𝐖'], existing_iml=old_root)
		self.assertEqual(['file://$MODULE_DIR$/Ⰿ/≻/♕/⛯/𝐖'], [el.attrib.get('url') for el in ET.fromstring(re_iml).findall('.//excludeFolder')])
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`T49.t10()`
	# @used-by :meth:`T49.t7()`
	@staticmethod
	def _seed_full_v2(root: Path, m_root: Path) -> tuple[Path, Path]:
		apache_c, nginx_c = (root / 'apache.conf', root / 'nginx.conf')
		apache_c.write_text(f'DocumentRoot "{m_root.as_posix()}/pub"\n', encoding='utf-8')
		nginx_c.write_text(f'root "{m_root.as_posix()}/pub";\n', encoding='utf-8')
		(root / 'ꘖ/paths.json').write_text(json.dumps({'fs_version': 2, 'journal_version': 3, 'profile': 'v2', 'paths': {'apache_vhost_conf': apache_c.as_posix(), 'nginx_vhost_conf': nginx_c.as_posix()}}), encoding='utf-8')
		(root / 'ꘖ/project.json').write_text('{"apps":["magento"]}', encoding='utf-8')
		(root / 'ꘖ/apps/magento').mkdir(parents=True, exist_ok=True)
		(root / 'ꘖ/apps/magento/config.json').write_text('{"owned_modules":{"mage2pro/core":{"scope":"shared"}}}', encoding='utf-8')
		(root / 'ꘖ/environments.json').write_text('{"environments":{"local":{"url":"https://localhost.com:2190/"}}}', encoding='utf-8')
		(root / '.agents/context.json').write_text('{}', encoding='utf-8')
		(root / '.agents/rules/90-project.md').write_text('# P\n', encoding='utf-8')
		(root / '.idea/full-v2--1/.idea').mkdir(parents=True, exist_ok=True)
		(root / '.idea/full-v2--1/.idea/.name').write_text('FV ⛯ 𝐌', encoding='utf-8')
		return (apache_c, nginx_c)
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`T49.t1()`
	# @used-by :meth:`T49.t10()`
	# @used-by :meth:`T49.t11()`
	# @used-by :meth:`T49.t2()`
	# @used-by :meth:`T49.t3()`
	# @used-by :meth:`T49.t6()`
	# @used-by :meth:`T49.t7()`
	# @used-by :meth:`T49.t8()`
	# @used-by :meth:`T49.t9()`
	@staticmethod
	def _seed_magento(root: Path, *, dated: bool=False) -> Path:
		for rel in ('ꘖ/data', 'ꙮ/≻', 'ꙮ/≺', '🕮', '.agents/rules'):
			(root / rel).mkdir(parents=True, exist_ok=True)
		m_root = root / ('Ⰿ/≻/♕/⛯/𝐖/shop.test/2026-05-01/⛯' if dated else 'Ⰿ/≻/♕/⛯/𝐖/⛯')
		for rel in ('app/etc', 'app/code/Acme/Demo', 'vendor/mage2pro/core', 'dev/tests/unit'):
			(m_root / rel).mkdir(parents=True, exist_ok=True)
		(m_root / 'app/etc/di.xml').write_text('<config/>', encoding='utf-8')
		(m_root / 'composer.json').write_text('{"require":{"php":"~8.2.0||~8.3.0"}}', encoding='utf-8')
		(m_root / 'app/code/Acme/Demo/composer.json').write_text('{}', encoding='utf-8')
		(m_root / 'vendor/mage2pro/core/composer.json').write_text('{}', encoding='utf-8')
		(m_root / 'dev/tests/unit/phpunit.xml.dist').write_text('<phpunit/>', encoding='utf-8')
		return m_root
	# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T40 and T49": https://github.com/dmitry-ai/harness/issues/1021
	# @used-by :meth:`T49.t1()`
	# @used-by :meth:`T49.t10()`
	# @used-by :meth:`T49.t11()`
	# @used-by :meth:`T49.t12()`
	# @used-by :meth:`T49.t13()`
	# @used-by :meth:`T49.t14()`
	# @used-by :meth:`T49.t15()`
	# @used-by :meth:`T49.t2()`
	# @used-by :meth:`T49.t3()`
	# @used-by :meth:`T49.t4()`
	# @used-by :meth:`T49.t5()`
	# @used-by :meth:`T49.t6()`
	# @used-by :meth:`T49.t7()`
	# @used-by :meth:`T49.t8()`
	# @used-by :meth:`T49.t9()`
	@classmethod
	def _tmp_root(cls, name: str) -> Path:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / name
		root.mkdir(parents=True, exist_ok=True)
		return root
if '__main__' == __name__:
	unittest.main()