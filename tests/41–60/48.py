# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Idea.IdeaModels import IdeaModels
from Df.Harness.Idea.Profile.BaseProfile import BaseProfile
from Df.Harness.Idea.Profile.GenericProfile import GenericProfile
from Df.Harness.Idea.Profile.ServerProfile import ServerProfile
from Df.Harness.Idea.ProfileRegistry import ProfileRegistry
from Df.Harness.Idea.ProjectContext import ProjectContext
from Df.Harness.Idea.PropertiesResolver import PropertiesResolver
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
class T48(unittest.TestCase):
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertEqual(31, len(IdeaModels.EXCLUDE_PATTERNS))
		self.assertFalse(hasattr(IdeaModels, 'SLOT1_MAGENTO'))
		for req in ('ꘖ', '.git', 'node_modules', '.venv*', '*.hprof', 'Cache_Data'):
			self.assertIn(req, IdeaModels.EXCLUDE_PATTERNS)
		expected_ngp = ('NGP ⛯ 𝐌', 'NGP Plans', 'NGP ꙮ ≺', 'NGP ꙮ ≻', 'NGP ꙮM ≺', 'NGP ꙮM ≻', 'NGP 🕮 1', 'NGP 🕮 2', 'NGP 🕮 3', 'NGP 10', 'NGP 11', 'NGP 12')
		for idx, title in enumerate(expected_ngp, 1):
			self.assertEqual(title, IdeaModels.format_instance_title('NGP', idx, '⛯ 𝐌'))
			self.assertEqual('NGP', IdeaModels.extract_title_prefix(title))
		self.assertEqual('DISC', IdeaModels.extract_title_prefix(IdeaModels.format_instance_title('DISC', 1, '⛯ 𝐃')))
		self.assertEqual('SHOP', IdeaModels.extract_title_prefix(IdeaModels.format_instance_title('SHOP', 1, '⛯ Custom Badge'), '⛯ Custom Badge'))
		self.assertEqual('𝐒 ⛯', IdeaModels.format_instance_title('𝐒', 1, IdeaModels.SLOT1_DEFAULT))
		self.assertEqual('𝐒', IdeaModels.extract_title_prefix('𝐒 ⛯'))
		self.assertEqual('P.H', IdeaModels.extract_title_prefix('P.H ꙮM ≻'))
		self.assertTrue(IdeaModels.derive_auto_prefix('smokeday.com'))
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		raw_m = {'df.s': '../Ⰿ/≻/♕/⛯/𝐒', 'df.s.5.9.188.84': '${df.s}/5.9.188.84'}
		resolved = PropertiesResolver.resolve_macros(raw_m)
		self.assertEqual('../Ⰿ/≻/♕/⛯/𝐒/5.9.188.84', resolved['df.s.5.9.188.84'])
		for bad in ({'a': '${b}', 'b': '${a}'}, {'MODULE_DIR': 'bad'}, {'df.c': 'a\nb'}):
			with self.assertRaises(ValueError):
				PropertiesResolver.render_properties(bad)
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			props_p = root / '.idea/.properties'
			props_p.parent.mkdir(parents=True)
			props_p.write_text('\ufeff' + PropertiesResolver.render_properties(raw_m), encoding='utf-8')
			self.assertEqual(raw_m, PropertiesResolver.parse_raw_file(props_p))
			self.assertEqual(resolved, PropertiesResolver.parse_file(props_p))
			self.assertEqual(root, PropertiesResolver.resolve_module_dir(root / '.idea/_.iml'))
			dirs = IdeaModels.MacroDirs(base_dir=root / '.idea/p--1', props_dir=root / '.idea', project_dir=root / '.idea/p--1')
			self.assertEqual((root / 'Ⰿ/≻/♕/⛯/𝐒/5.9.188.84').resolve(), PropertiesResolver.expand_url('file://$df.s.5.9.188.84$', dirs, raw_m))
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			direct = self._seed_v2(Path(td).resolve() / 'latest')
			(direct / 'Ⰿ/≻/♕/⛯/𝐖/⛯/app/etc').mkdir(parents=True)
			(direct / '.idea/m-latest--1/.idea').mkdir(parents=True)
			(direct / '.idea/m-latest--1/.idea/.name').write_text('ML ⛯ 𝐌', encoding='utf-8')
			(direct / 'ꘖ/apps/discourse').mkdir(parents=True)
			(direct / 'ꘖ/apps/discourse/config.json').write_text('{"mode": "live"}', encoding='utf-8')
			ctx1 = ProjectContext.scan(direct)
			self.assertEqual(((direct / 'Ⰿ/≻/♕/⛯/𝐖/⛯').resolve(),), ctx1.website_roots)
			self.assertEqual('ML ⛯ 𝐌', ctx1.instance_names['m-latest--1'])
			self.assertEqual({'mode': 'live'}, ctx1.app_config('discourse'))
			self.assertFalse(hasattr(ctx1, 'magento_config'))
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = self._seed_v2(Path(td).resolve() / 'df-servers')
			for rel in ('5.9.188.84', 'Nexcess/19432193', 'Digital Ocean/web1', 'Digital_Ocean/web1'):
				(root / 'Ⰿ/≻/♕/⛯/𝐒' / rel / '.git').mkdir(parents=True)
			ctx = ProjectContext.scan(root)
			prof = ServerProfile()
			self.assertTrue(prof.detect(ctx))
			macros = prof.macros(ctx)
			resolved = PropertiesResolver.resolve_macros(macros)
			self.assertEqual('${df.s}/Digital Ocean/web1', macros['df.s.Digital_Ocean.web1'])
			self.assertEqual('${df.s}/Digital_Ocean/web1', macros['df.s.Digital_Ocean.web1_2'])
			self.assertIn('df.s.5.9.188.84', resolved)
			self.assertEqual(4, len(prof.vcs_roots(ctx)))
			(root / 'Ⰿ/≻/♕/⛯/𝐖/site/2026-05-01/⛯').mkdir(parents=True)
			self.assertFalse(prof.detect(ProjectContext.scan(root)))
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = self._seed_v2(Path(td).resolve() / 'vm')
			(root / 'Ⰿ/≻/♕/⛯/.git').mkdir(parents=True)
			ctx = ProjectContext.scan(root)
			prof = GenericProfile()
			self.assertTrue(prof.detect(ctx))
			self.assertEqual('⛯', prof.slot1_suffix)
			self.assertEqual({'df.c': '../Ⰿ/≻/♕/⛯'}, prof.macros(ctx))
			self.assertEqual(['$df.c$'], prof.vcs_roots(ctx))
			self.assertEqual(['Ⰿ/≻/♕/⛯'], prof.root_excludes(ctx))
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		reg = ProfileRegistry.default()
		self.assertTrue({'server', 'generic'}.issubset(set(reg.profile_ids())))
		# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
		class DiscourseStub(BaseProfile):
			display_name = 'Discourse'
			doc_ref = 'profiles/discourse.md'
			priority = 30
			profile_id = 'discourse'
			# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
			# @used-by :meth:`T48.t6()`
			def detect(self, ctx) -> bool:
				return bool(ctx)
		reg.register(DiscourseStub())
		self.assertLess(reg.profile_ids().index('discourse'), reg.profile_ids().index('server'))
		with self.assertRaises(TypeError):
			reg.register(object())
		with self.assertRaises(ValueError):
			reg.get('missing')
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			outside = base / 'outside_code'
			outside.mkdir()
			dated = self._seed_v2(base / 'shop.test')
			for stamp in ('2025-09-03', '2026-12-26'):
				(dated / f'Ⰿ/≻/♕/⛯/𝐖/shop.test/{stamp}/⛯').mkdir(parents=True)
			overlay = {'profile': 'v2', 'paths': {'client_code_dir': 'Ⰿ/≻/♕/⛯/𝐖/shop.test/2025-09-03/⛯'}}
			(dated / 'ꘖ/paths.json').write_text(json.dumps(overlay), encoding='utf-8')
			ctx = ProjectContext.scan(dated)
			self.assertEqual((dated / 'Ⰿ/≻/♕/⛯/𝐖/shop.test/2025-09-03/⛯').resolve(), ctx.website_roots[0])
			self.assertTrue(ctx.rel_posix(ctx.website_roots[0]).endswith('2025-09-03/⛯'))
			(dated / 'ꘖ/paths.json').write_text(json.dumps({'profile': 'v2', 'paths': {'client_code_dir': outside.as_posix()}}), encoding='utf-8')
			ctx_out = ProjectContext.scan(dated)
			self.assertNotIn(outside.resolve(), ctx_out.website_roots)
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
		class MinimalProfile(BaseProfile):
			profile_id = 'minimal'
			# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
			# @used-by :meth:`T48.t8()`
			def detect(self, ctx: ProjectContext) -> bool:
				return bool(ctx)
		with tempfile.TemporaryDirectory() as td:
			ctx = ProjectContext.scan(self._seed_v2(Path(td).resolve() / 'min'))
			mp = MinimalProfile()
			self.assertEqual(([], []), mp.audit_instance(ctx, ctx.root, 1, {}))
			self.assertEqual(([], []), mp.audit_project(ctx, {}))
			self.assertEqual(([], []), mp.audit_v2_layout(ctx))
			self.assertIsNone(mp.customize_workspace(ctx, ET.Element('project'), 1))
			self.assertEqual({}, mp.instance_files(ctx, 1, {}))
			self.assertEqual(([], [], [], {}, []), (mp.module_specs(ctx), mp.root_excludes(ctx), mp.vcs_roots(ctx), mp.macros(ctx), []))
			with self.assertRaises(NotImplementedError):
				BaseProfile.detect(mp, ctx)
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = self._seed_v2(Path(td).resolve() / 'srv')
			(root / 'Ⰿ/≻/♕/⛯/.git').mkdir(parents=True)
			(root / 'Ⰿ/≻/♕/⛯/𝐒/node1/.git').mkdir(parents=True)
			ctx = ProjectContext.scan(root)
			self.assertEqual('srv', GenericProfile().module_specs(ctx)[0]['name'])
			self.assertEqual('node1', ServerProfile().module_specs(ctx)[0]['name'])
			self.assertEqual(['Ⰿ/≻/♕/⛯/𝐒'], ServerProfile().root_excludes(ctx))
			self.assertTrue(ProfileRegistry.default().describe())
	# 2026-12-31
	# "Exclude journal and manual directories from V2 root IDEA IML":
	# https://github.com/dmitry-ai/harness/issues/1441
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		from Df.Harness.Idea.ProjectDetector import ProjectDetector
		with tempfile.TemporaryDirectory() as td:
			ctx = ProjectContext.scan(self._seed_v2(Path(td).resolve() / 'ex'))
			ex = ProjectDetector.collect_root_excludes(ctx, (GenericProfile(),))
			# 2026-12-31
			# "Enforce bidirectional V2 IDEA root zone visibility invariant":
			# https://github.com/dmitry-ai/harness/issues/1555
			self.assertFalse(hasattr(BaseProfile, 'DEFAULT_ROOT_EXCLUDES'))
			self.assertEqual(('.agents', 'ꙮ', '🕮'), IdeaModels.FORBIDDEN_ROOT_EXCLUDES)
			for zone in IdeaModels.FORBIDDEN_ROOT_EXCLUDES:
				self.assertNotIn(zone, ex)
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`T48.t10()`
	# @used-by :meth:`T48.t3()`
	# @used-by :meth:`T48.t4()`
	# @used-by :meth:`T48.t5()`
	# @used-by :meth:`T48.t7()`
	# @used-by :meth:`T48.t8()`
	# @used-by :meth:`T48.t9()`
	@staticmethod
	def _seed_v2(root: Path) -> Path:
		for rel in ('Ⰿ/≻/♕/⛯', 'ꘖ/data', 'ꙮ/≻', 'ꙮ/≺', '🕮'):
			(root / rel).mkdir(parents=True, exist_ok=True)
		return root
if '__main__' == __name__:
	unittest.main()