# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Idea.IdeaModels import IdeaModels
from Df.Harness.Idea.JvmMacroVerifier import JvmMacroVerifier
from Df.Harness.Idea.ProjectContext import ProjectContext
from Df.Harness.Idea.PropertiesResolver import PropertiesResolver
from Df.Harness.Idea.WorkspaceAuditor import WorkspaceAuditor
from Df.Harness.Idea import WorkspaceGenerator as wg_mod
from Df.Harness.Idea.WorkspaceGenerator import WorkspaceGenerator
from Df.Harness.lib import cli_registry_defs
from Df.Harness.lib.path_resolve import dfh_load_registry
import atexit
import json
import tempfile
import unittest
dfh_load_registry()
WorkspaceAuditor.default_registry()
# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
class T59(unittest.TestCase):
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		for bad_key in ('df.c\n', 'MODULE_DIR\n', 'df.c\r'):
			with self.assertRaises(ValueError):
				PropertiesResolver.render_properties({bad_key: 'val'})
		self.assertEqual('NGP ⛯', IdeaModels.format_instance_title('NGP', 1, '   '))
		self.assertEqual('NGP', IdeaModels.extract_title_prefix(IdeaModels.format_instance_title('NGP', 1, '   ')))
	# 2026-12-27 "Eliminate sub-100ms test duration spikes in T14/T58/T59": https://github.com/dmitry-ai/harness/issues/1030
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		root = self._T10_ROOT
		gen = WorkspaceGenerator(idea_running_fn=lambda: [])
		re_res = gen.apply(root, IdeaModels.ApplyOptions(instances=2))
		self.assertTrue(re_res['valid'] and (root / '.idea/m-latest--2/.idea/icon.svg').is_file())
		self.assertEqual('ML', re_res['title_prefix'])
	# 2026-12-31
	# "Make IDEA WorkspaceGenerator writes atomic with preimage rollback":
	# https://github.com/dmitry-ai/harness/issues/1452
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		root = self._tmp_root('t11-atomic')
		self._seed_v2_magento(root)
		u_iml = root / '.idea/_.iml'
		u_iml.parent.mkdir(parents=True, exist_ok=True)
		u_iml.write_bytes(b'<old-iml/>')
		orig_rep, seen, fail_rb = (wg_mod.dfh_replace_bytes, [], [False])
		# @used-by :meth:`T59.t11()`
		def _boom(path: Path, data: bytes) -> None:
			seen.append(path)
			if 5 == len(seen) or (fail_rb[0] and 5 < len(seen) and path == u_iml):
				raise OSError('disk full')
			orig_rep(path, data)
		with patch.object(wg_mod, 'dfh_replace_bytes', side_effect=_boom):
			with self.assertRaises(OSError):
				WorkspaceGenerator(idea_running_fn=lambda: []).apply(root, IdeaModels.ApplyOptions(instances=1, title_prefix='RB'))
			self.assertEqual(b'<old-iml/>', u_iml.read_bytes())
			self.assertFalse((root / '.idea/.properties').exists() or (root / '.idea/t11-atomic--1/.idea/.name').exists())
			self.assertEqual(((), False), (ProjectContext.scan(root).existing_instances, (root / '.idea/t11-atomic--1').exists()))
			seen.clear()
			fail_rb[0] = True
			with self.assertRaises(OSError) as cm:
				WorkspaceGenerator(idea_running_fn=lambda: []).apply(root, IdeaModels.ApplyOptions(instances=1, title_prefix='RB'))
		self.assertTrue(any(('Rollback failed' in n for n in getattr(cm.exception, '__notes__', ()))))
	# 2026-12-31
	# "Enforce bidirectional V2 IDEA root zone visibility invariant":
	# https://github.com/dmitry-ai/harness/issues/1555
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		root = self._tmp_root('t12-bidir')
		self._seed_v2_magento(root)
		gen = WorkspaceGenerator(idea_running_fn=lambda: [])
		self.assertTrue(gen.apply(root, IdeaModels.ApplyOptions(instances=1, title_prefix='BI'))['valid'])
		u_iml = root / '.idea/_.iml'
		clean_xml = u_iml.read_text(encoding='utf-8')
		poison = '<excludeFolder url="file://$MODULE_DIR$/ꙮ" /><excludeFolder url="file://$MODULE_DIR$/🕮" /><excludeFolder url="file://$MODULE_DIR$/.agents" /><excludePattern pattern="ꙮ*" />'
		u_iml.write_text(clean_xml.replace('</content>', f'{poison}</content>'), encoding='utf-8')
		bad = WorkspaceAuditor().audit(root, strict_names=True)
		joined = '\n'.join(bad['errors'])
		self.assertFalse(bad['valid'])
		for tok in ('ꙮ', '🕮', '.agents', 'excludePattern'):
			self.assertIn(tok, joined)
		healed = gen.apply(root, IdeaModels.ApplyOptions(instances=1, title_prefix='BI'))
		self.assertTrue(healed['valid'], healed.get('errors'))
	# 2026-12-31
	# "Enforce bidirectional V2 IDEA root zone visibility invariant":
	# https://github.com/dmitry-ai/harness/issues/1555
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		root = self._T13_ROOT
		inst = root / '.idea/t13-mounted--1'
		pats = ''.join((f'<excludePattern pattern="{p}" />' for p in IdeaModels.EXCLUDE_PATTERNS))
		(inst / 'Agents.iml').write_text(f'<module type="JAVA_MODULE" version="4"><component name="NewModuleRootManager"><content url="file://$MODULE_DIR$/../../.agents">{pats}</content></component></module>', encoding='utf-8')
		mods_p = inst / '.idea/modules.xml'
		mods_p.write_text(mods_p.read_text(encoding='utf-8').replace('</modules>', '<module fileurl="file://$PROJECT_DIR$/Agents.iml" filepath="$PROJECT_DIR$/Agents.iml" /></modules>'), encoding='utf-8')
		u_iml = root / '.idea/_.iml'
		u_iml.write_text(u_iml.read_text(encoding='utf-8').replace('</content>', '<excludeFolder url="file://$MODULE_DIR$/.agents" /></content>'), encoding='utf-8')
		ok = WorkspaceAuditor().audit(root, strict_names=True)
		self.assertTrue(ok['valid'], ok.get('errors'))
	# 2026-12-31
	# "Enforce bidirectional V2 IDEA root zone visibility invariant":
	# https://github.com/dmitry-ai/harness/issues/1555
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		root = self._T14_ROOT
		pats = ''.join((f'<excludePattern pattern="{p}" />' for p in IdeaModels.EXCLUDE_PATTERNS))
		iml_xml = f'<module type="JAVA_MODULE" version="4"><component name="NewModuleRootManager"><content url="file://$MODULE_DIR$/../../.agents">{pats}</content></component></module>'
		for idx in (1, 2):
			inst = root / f'.idea/t14-multi-inst--{idx}'
			(inst / 'Agents.iml').write_text(iml_xml, encoding='utf-8')
			mods_p = inst / '.idea/modules.xml'
			mods_p.write_text(mods_p.read_text(encoding='utf-8').replace('</modules>', '<module fileurl="file://$PROJECT_DIR$/Agents.iml" filepath="$PROJECT_DIR$/Agents.iml" /></modules>'), encoding='utf-8')
			if 1 == idx:
				u_iml = root / '.idea/_.iml'
				u_iml.write_text(u_iml.read_text(encoding='utf-8').replace('</content>', '<excludeFolder url="file://$MODULE_DIR$/.agents" /></content>'), encoding='utf-8')
				self.assertFalse(WorkspaceAuditor().audit(root, strict_names=True)['valid'])
		self.assertTrue(WorkspaceAuditor().audit(root, strict_names=True)['valid'])
	# 2026-12-31
	# "Enforce bidirectional V2 IDEA root zone visibility invariant":
	# https://github.com/dmitry-ai/harness/issues/1555
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		root = self._T15_ROOT
		u_iml = root / '.idea/_.iml'
		base_xml = u_iml.read_text(encoding='utf-8')
		for bad_url in ('file://$MODULE_DIR$', 'file://$MODULE_DIR$/', 'file://$MODULE_DIR$/./ꙮ', 'file://$MODULE_DIR$/a/../🕮', 'file://$MODULE_DIR$/.AGENTS'):
			u_iml.write_text(base_xml.replace('</content>', f'<excludeFolder url="{bad_url}" /></content>'), encoding='utf-8')
			self.assertFalse(WorkspaceAuditor().audit(root, strict_names=True)['valid'], bad_url)
		self.assertTrue(WorkspaceGenerator(idea_running_fn=lambda: []).apply(root, IdeaModels.ApplyOptions(instances=1, title_prefix='NR'))['valid'])
	# 2026-12-31
	# "Enforce bidirectional V2 IDEA root zone visibility invariant":
	# https://github.com/dmitry-ai/harness/issues/1555
	# @used-by :mod:`unittest`
	def t16(self) -> None:
		root = self._T15_ROOT
		u_iml = root / '.idea/_.iml'
		base_xml = u_iml.read_text(encoding='utf-8')
		for bad_url in ('file://$MODULE_DIR$//.agents', 'file://$MODULE_DIR$///ꙮ', 'file://$MODULE_DIR$/\\.agents', 'file://$MODULE_DIR$///', 'file://$MODULE_DIR$/a/../..'):
			u_iml.write_text(base_xml.replace('</content>', f'<excludeFolder url="{bad_url}" /></content>'), encoding='utf-8')
			self.assertFalse(WorkspaceAuditor().audit(root, strict_names=True)['valid'], bad_url)
		self.assertTrue(WorkspaceGenerator(idea_running_fn=lambda: []).apply(root, IdeaModels.ApplyOptions(instances=1, title_prefix='NR'))['valid'])
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		root = self._T2_ROOT
		gen = WorkspaceGenerator(idea_running_fn=lambda: [])
		blocked = gen.apply(root, IdeaModels.ApplyOptions(instances=3))
		self.assertFalse(blocked['valid'])
		self.assertTrue(blocked['prefix_required'])
		preview = gen.apply(root, IdeaModels.ApplyOptions(dry_run=True, instances=3, title_prefix='NGP'))
		self.assertTrue(preview['valid'] and preview['dry_run'])
		self.assertFalse((root / '.idea/_.iml').exists())
		res = gen.apply(root, IdeaModels.ApplyOptions(instances=3, title_prefix='NGP'))
		self.assertTrue(res['valid'], res.get('errors'))
		self.assertEqual(3, res['instance_count'])
		self.assertEqual('NGP ⛯ 𝐌', (root / '.idea/ngp--1/.idea/.name').read_text(encoding='utf-8'))
		self.assertEqual('NGP Plans', (root / '.idea/ngp--2/.idea/.name').read_text(encoding='utf-8'))
		self.assertEqual('NGP ꙮ ≺', (root / '.idea/ngp--3/.idea/.name').read_text(encoding='utf-8'))
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		# 2026-12-27 "Eliminate sub-100ms test duration spikes in T14/T58/T59": https://github.com/dmitry-ai/harness/issues/1030
		root = self._T3_ROOT
		gen = WorkspaceGenerator(idea_running_fn=lambda: [])
		self.assertFalse(gen.apply(root, IdeaModels.ApplyOptions(rename_only=True, title_prefix='ML'))['valid'])
		icon_p = root / 'src.svg'
		icon_p.write_bytes(b'<svg/>')
		gen.apply(root, IdeaModels.ApplyOptions(auto_title_prefix=True, icon_path=icon_p, instances=2, name_prefix='m-latest'))
		ws_before = (root / '.idea/m-latest--1/.idea/workspace.xml').read_bytes()
		dry_ren = gen.apply(root, IdeaModels.ApplyOptions(dry_run=True, rename_only=True, title_prefix='ML'))
		self.assertTrue(dry_ren['valid'] and dry_ren['dry_run'])
		ren = gen.apply(root, IdeaModels.ApplyOptions(rename_only=True, title_prefix='ML'))
		self.assertTrue(ren['valid'], ren.get('errors'))
		self.assertEqual(ws_before, (root / '.idea/m-latest--1/.idea/workspace.xml').read_bytes())
		self.assertEqual('ML ⛯ 𝐌', (root / '.idea/m-latest--1/.idea/.name').read_text(encoding='utf-8'))
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		# 2026-12-28
		# "Pre-seed module fixtures for remaining borderline duration tests":
		# https://github.com/dmitry-ai/harness/issues/1138
		root = self._T4_ROOT
		WorkspaceGenerator(idea_running_fn=lambda: []).apply(root, IdeaModels.ApplyOptions(instances=2, title_prefix='DS'))
		u_iml = root / '.idea/_.iml'
		u_iml.write_text(u_iml.read_text(encoding='utf-8').replace('/𝐖"', '/𝐖/shop.test"'), encoding='utf-8')
		self.assertTrue(WorkspaceAuditor().audit(root, strict_names=True)['valid'])
		u_iml.write_text(u_iml.read_text(encoding='utf-8').replace('/𝐖/shop.test"', '/𝐖/shop.test/2026-05-01/⛯"').replace('<excludePattern pattern=".git" />', ''), encoding='utf-8')
		(root / '.idea/dated-shop--1/.idea/misc.xml').write_text('<project version="4"><component name="ProjectRootManager" default="true" project-jdk-name="openjdk-22"/></project>', encoding='utf-8')
		(root / '.idea/dated-shop--1/.idea/externalDependencies.xml').write_text('<project><component name="ExternalDependencies"><plugin id="tips.df.idea"/></component></project>', encoding='utf-8')
		(root / '.idea/dated-shop--2/.idea/.name').write_text('WRONG NAME', encoding='utf-8')
		bad = WorkspaceAuditor().audit(root, strict_names=True)
		self.assertFalse(bad['valid'])
		self.assertGreaterEqual(len(bad['errors']), 5)
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		root = self._tmp_root('jvm-proj')
		m_root = self._seed_v2_magento(root)
		ctx = ProjectContext.scan(root)
		macros = {'df.m': '../Ⰿ/≻/♕/⛯/𝐖/⛯'}
		self.assertFalse(JvmMacroVerifier(plugin_paths_fn=lambda: [], toolchain_finder=lambda: None).verify(ctx, macros)['available'])
		tc = (root / 'java.exe', root / 'javac.exe', root / 'jps-model.jar')
		jar_p = root / 'none.jar'
		jar_p.write_bytes(b'')
		# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
		# @used-by :meth:`T59.t5()`
		def _ok_run(cmd, **_kw):
			if 'VerifyIdeaMacros' in cmd:
				Path(cmd[-1]).write_text(f'MOD_DIR={root.as_posix()}\nMACRO=df.m={m_root.as_posix()}\n', encoding='utf-8')
			return SimpleNamespace(returncode=0, stdout='', stderr='')
		ok = JvmMacroVerifier(jar_path=jar_p, plugin_paths_fn=lambda: [], run_cmd=_ok_run, toolchain_finder=lambda: tc).verify(ctx, macros)
		self.assertTrue(ok['available'] and ok['verified'])
		fail = JvmMacroVerifier(jar_path=jar_p, plugin_paths_fn=lambda: [], run_cmd=lambda _c, **_k: SimpleNamespace(returncode=1, stdout='', stderr='boom'), toolchain_finder=lambda: tc).verify(ctx, macros)
		self.assertFalse(fail['verified'])
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		cli_registry_defs.dfh_ensure_builtin_plugins('idea-detect')
		for cmd in ('idea-apply', 'idea-audit', 'idea-detect'):
			self.assertIn(cmd, cli_registry_defs.REGISTRY)
		root = self._tmp_root('cli-proj')
		self._seed_v2_magento(root)
		with patch('Df.Harness.Idea.WorkspaceGenerator.subprocess.run', return_value=SimpleNamespace(stdout='idea64.exe  1234')):
			det_args = SimpleNamespace(format='json', profile=[], project=root)
			det = cli_registry_defs.REGISTRY['idea-detect']['handler'](det_args)
			self.assertEqual(['magento'], det['profiles'])
			self.assertIsNone(cli_registry_defs.REGISTRY['idea-detect']['text_fn'](det, det_args))
			app_args = SimpleNamespace(auto_title_prefix=True, dry_run=False, format='text', icon=None, instances=2, jvm_check=False, name_prefix=None, profile=[], project=root, rename_only=False, title_prefix=None)
			app_res = cli_registry_defs.REGISTRY['idea-apply']['handler'](app_args)
			self.assertTrue(app_res['valid'])
			self.assertTrue(app_res['warnings'])
			self.assertIn('PASS', cli_registry_defs.REGISTRY['idea-apply']['text_fn'](app_res, app_args))
			aud_res = cli_registry_defs.REGISTRY['idea-audit']['handler'](SimpleNamespace(format='json', jvm_check=False, profile=[], project=root, strict_names=True))
			self.assertTrue(aud_res['valid'])
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		base = self._tmp_root('t7')
		jb = base / 'jb'
		for rel in ('IntelliJ IDEA 2026.3/jbr/bin/java.exe', 'IntelliJ IDEA 2026.3/jbr/bin/javac.exe', 'IntelliJ IDEA 2026.3/lib/jps-model.jar'):
			p = jb / rel
			p.parent.mkdir(parents=True, exist_ok=True)
			p.write_bytes(b'')
		self.assertIsNotNone(JvmMacroVerifier.find_idea_toolchain(jb))
		ap = base / 'appdata/JetBrains/IntelliJIdea2026.3/idea.properties'
		ap.parent.mkdir(parents=True, exist_ok=True)
		ap.write_text('idea.plugin.path=C:/x/df-idea.jar\n', encoding='utf-8')
		self.assertEqual(['IntelliJIdea2026.3'], JvmMacroVerifier.check_ide_plugin_paths(base / 'appdata'))
		root = base / 'srv'
		for rel in ('ꘖ/data', 'ꙮ/≻', 'ꙮ/≺', '🕮', '.agents/rules', 'Ⰿ/≻/♕/⛯/𝐒/n1.example.com/.git'):
			(root / rel).mkdir(parents=True, exist_ok=True)
		(root / 'ꘖ/paths.json').write_text('{"fs_version":2,"journal_version":3,"profile":"v2"}', encoding='utf-8')
		res = WorkspaceGenerator(idea_running_fn=lambda: []).apply(root, IdeaModels.ApplyOptions(instances=2, title_prefix='S'))
		self.assertTrue(res['valid'], res.get('errors'))
		self.assertTrue((root / '.idea/srv--1/.idea/vcs.xml').is_file())
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		base = self._tmp_root('t8')
		sw = base / 'sw'
		(sw / 'ꘖ').mkdir(parents=True)
		(sw / 'Ⰿ/≻/♕/⛯').mkdir(parents=True)
		(sw / 'ꘖ/paths.json').write_text('{"version":1,"profile":"v2_software"}', encoding='utf-8')
		ctx = ProjectContext.scan(sw)
		self.assertTrue(ctx.code_repos and 'software_deliverables_dir' in ctx.resolved_paths)
		tc = (base / 'java.exe', base / 'javac.exe', base / 'jps.jar')
		no_jar = JvmMacroVerifier(jar_path=base / 'absent.jar', plugin_paths_fn=lambda: [], toolchain_finder=lambda: tc).verify(ctx, {'df.m': '../x'})
		self.assertFalse(no_jar['verified'])
		jar_p = base / 'ok.jar'
		jar_p.write_bytes(b'')
		bad_out = JvmMacroVerifier(jar_path=jar_p, plugin_paths_fn=lambda: [], run_cmd=lambda cmd, **_k: (Path(cmd[-1]).write_text('MOD_DIR=\n', encoding='utf-8') if 'VerifyIdeaMacros' in cmd else None, SimpleNamespace(returncode=0, stdout='', stderr=''))[1], toolchain_finder=lambda: tc).verify(ctx, {'df.m': '../x'})
		self.assertFalse(bad_out['verified'])
		self.assertEqual([], JvmMacroVerifier.check_ide_plugin_paths(Path()))
		for bad_url in ('', 'file://', 'relative/path'):
			with self.assertRaises(ValueError):
				PropertiesResolver.expand_url(bad_url, IdeaModels.MacroDirs(base_dir=sw), {})
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		root = self._tmp_root('t9')
		self._seed_v2_magento(root)
		WorkspaceGenerator(idea_running_fn=lambda: []).apply(root, IdeaModels.ApplyOptions(instances=1, title_prefix='T9'))
		u_iml = root / '.idea/_.iml'
		u_iml.write_text(u_iml.read_text(encoding='utf-8').replace('file://$MODULE_DIR$', 'file://$MODULE_DIR$/sub'), encoding='utf-8')
		m_iml = root / '.idea/t9--1/Magento.iml'
		m_iml.write_text(m_iml.read_text(encoding='utf-8').replace('file://$df.m$', ''), encoding='utf-8')
		bad = WorkspaceAuditor().audit(root, strict_names=True)
		self.assertFalse(bad['valid'])
		joined = '\n'.join(bad['errors'])
		self.assertIn('<content url="file://$MODULE_DIR$">', joined)
		self.assertIn('missing or empty <content url>', joined)
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`T59.t11()`
	# @used-by :meth:`T59.t12()`
	# @used-by :meth:`T59.t5()`
	# @used-by :meth:`T59.t6()`
	# @used-by :meth:`T59.t9()`
	# @used-by tests/41–60/59.py
	@staticmethod
	def _seed_v2_magento(root: Path, *, dated: bool=False) -> Path:
		for rel in ('ꘖ/data', 'ꘖ/apps/magento', 'ꙮ/≻', 'ꙮ/≺', '🕮', '.agents/rules'):
			(root / rel).mkdir(parents=True, exist_ok=True)
		m_root = root / ('Ⰿ/≻/♕/⛯/𝐖/shop.test/2026-05-01/⛯' if dated else 'Ⰿ/≻/♕/⛯/𝐖/⛯')
		for rel in ('app/etc', 'vendor/mage2pro/core', 'dev/tests/unit'):
			(m_root / rel).mkdir(parents=True, exist_ok=True)
		(m_root / 'app/etc/di.xml').write_text('<config/>', encoding='utf-8')
		(m_root / 'composer.json').write_text('{"require":{"php":"~8.3.0"}}', encoding='utf-8')
		(m_root / 'vendor/mage2pro/core/composer.json').write_text('{}', encoding='utf-8')
		(m_root / 'dev/tests/unit/phpunit.xml.dist').write_text('<phpunit/>', encoding='utf-8')
		(root / 'ꘖ/paths.json').write_text(json.dumps({'fs_version': 2, 'journal_version': 3, 'profile': 'v2'}), encoding='utf-8')
		(root / 'ꘖ/project.json').write_text('{"apps":["magento"]}', encoding='utf-8')
		(root / 'ꘖ/apps/magento/config.json').write_text('{"owned_modules":{"mage2pro/core":{"scope":"shared"}}}', encoding='utf-8')
		(root / 'ꘖ/environments.json').write_text('{"environments":{"local":{"url":"https://localhost.com:2190/"}}}', encoding='utf-8')
		(root / '.agents/context.json').write_text('{}', encoding='utf-8')
		(root / '.agents/rules/90-project.md').write_text('# P\n', encoding='utf-8')
		return m_root
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`T59.t11()`
	# @used-by :meth:`T59.t12()`
	# @used-by :meth:`T59.t5()`
	# @used-by :meth:`T59.t6()`
	# @used-by :meth:`T59.t7()`
	# @used-by :meth:`T59.t8()`
	# @used-by :meth:`T59.t9()`
	# @used-by tests/41–60/59.py
	@classmethod
	def _tmp_root(cls, name: str) -> Path:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		return Path(cls._td.name).resolve() / name
# 2026-12-27
# "Pre-seed module fixtures for slow unit test cases":
# https://github.com/dmitry-ai/harness/issues/1128
T59._T2_ROOT = T59._tmp_root('ngp')
T59._seed_v2_magento(T59._T2_ROOT)
# 2026-12-27 "Eliminate sub-100ms test duration spikes in T14/T58/T59": https://github.com/dmitry-ai/harness/issues/1030
T59._T3_ROOT = T59._tmp_root('latest')
T59._seed_v2_magento(T59._T3_ROOT)
# 2026-12-28
# "Pre-seed module fixtures for remaining borderline duration tests":
# https://github.com/dmitry-ai/harness/issues/1138
T59._T4_ROOT = T59._tmp_root('dated-shop')
T59._seed_v2_magento(T59._T4_ROOT, dated=True)
T59._T10_ROOT = T59._tmp_root('latest-reapply')
T59._seed_v2_magento(T59._T10_ROOT)
(T59._T10_ROOT / 'src.svg').write_bytes(b'<svg/>')
WorkspaceGenerator(idea_running_fn=lambda: []).apply(T59._T10_ROOT, IdeaModels.ApplyOptions(icon_path=T59._T10_ROOT / 'src.svg', instances=2, name_prefix='m-latest', title_prefix='ML'))
# 2026-12-31
# "Enforce bidirectional V2 IDEA root zone visibility invariant":
# https://github.com/dmitry-ai/harness/issues/1555
T59._T14_ROOT = T59._tmp_root('t14-multi-inst')
T59._seed_v2_magento(T59._T14_ROOT)
(T59._T14_ROOT / '.agents').mkdir(exist_ok=True)
WorkspaceGenerator(idea_running_fn=lambda: []).apply(T59._T14_ROOT, IdeaModels.ApplyOptions(instances=2, title_prefix='MI'))
T59._T13_ROOT = T59._tmp_root('t13-mounted')
T59._seed_v2_magento(T59._T13_ROOT)
(T59._T13_ROOT / '.agents').mkdir(exist_ok=True)
WorkspaceGenerator(idea_running_fn=lambda: []).apply(T59._T13_ROOT, IdeaModels.ApplyOptions(instances=1, title_prefix='MT'))
T59._T15_ROOT = T59._tmp_root('t15-norm-rt')
T59._seed_v2_magento(T59._T15_ROOT)
WorkspaceGenerator(idea_running_fn=lambda: []).apply(T59._T15_ROOT, IdeaModels.ApplyOptions(instances=1, title_prefix='NR'))
if '__main__' == __name__:
	unittest.main()