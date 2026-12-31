# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Apps.Magento.Common.CleanCoreReferenceProvider import CleanCoreReferenceProvider
from Df.Apps.Magento.Common.ComposerModuleLocator import ComposerModuleLocator
from Df.Apps.Magento.Common.MagentoMonorepoPathMapper import MagentoMonorepoPathMapper
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Common.VendorPathClassifier import VendorPathClassifier
from Df.Apps.Magento.Common.WinAdaptationCatalog import WinAdaptationCatalog
from Df.Apps.Magento.ModuleRelease.ModuleReleaseSpecification import ModuleReleaseSpecification
# 2026-12-27
# "Pre-seed module fixtures for slow unit test cases":
# https://github.com/dmitry-ai/harness/issues/1128
import atexit
import json
import tempfile
import unittest
import zipfile
# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
class T12(unittest.TestCase):
	# 2026-12-27
	# "Pre-seed module fixtures for slow unit test cases":
	# https://github.com/dmitry-ai/harness/issues/1128
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			cfg_dir = root / 'ꘖ/apps/magento'
			cfg_dir.mkdir(parents=True)
			doc = {'default_branch': 'master', 'owned_modules': {'innomuebles/core': {'scope': 'dedicated'}, 'mage2pro/alignet': {'scope': 'dedicated'}, 'mage2pro/core': {'scope': 'shared'}}, 'reference_policy': {'local_versions_root_var': 'M2_VERSIONS_ROOT', 'official_git_repo': 'https://github.com/magento/magento2.git'}, 'schema_version': 1}
			(cfg_dir / 'config.json').write_text(json.dumps(doc), encoding='utf-8')
			cfg = MagentoProjectConfig.load(root)
			self.assertEqual(('master', 'dedicated', 'shared', None), (cfg.default_branch, cfg.module_scope('mage2pro/alignet'), cfg.module_scope('mage2pro/core'), cfg.module_scope('magento/framework')))
			self.assertEqual(('innomuebles/core', 'mage2pro/alignet'), cfg.dedicated_modules())
			self.assertEqual(('mage2pro/core',), cfg.shared_modules())
			self.assertTrue(cfg.is_owned_module('INNOMUEBLES/CORE') and 'default_branch' in cfg.to_dict())
			doc['owned_modules']['bad/pkg'] = {'scope': 'invalid'}
			(cfg_dir / 'config.json').write_text(json.dumps(doc), encoding='utf-8')
			with self.assertRaises(ValueError):
				MagentoProjectConfig.load(root)
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			m1, m2 = (root / 'vendor/ngp/core', root / 'vendor/mage2pro/core')
			for mp, pkg in ((m1, 'ngp/core'), (m2, 'mage2pro/core')):
				(mp / '.git').mkdir(parents=True)
				(mp / 'composer.json').write_text(json.dumps({'name': pkg, 'type': 'magento2-module', 'version': '1.2.3'}), encoding='utf-8')
			self.assertEqual([m2, m1], ComposerModuleLocator.discover(root))
			self.assertEqual([m1], ComposerModuleLocator.discover(root, module_filters=('ngp/core',)))
			self.assertEqual((1, 2, 3, 1, ''), ComposerModuleLocator.parse_semver('1.2.3'))
			self.assertTrue(ComposerModuleLocator.is_programming_path('Plugin/Foo.php') and (not ComposerModuleLocator.is_programming_path('README.md')))
			cfg = MagentoProjectConfig(root, root / 'c.json', 'main', {'mage2pro/core': 'shared', 'ngp/core': 'dedicated'}, {})
			located = ComposerModuleLocator.locate_owned(root, root, cfg)
			self.assertEqual(('dedicated', 'shared'), (located['ngp/core']['scope'], located['mage2pro/core']['scope']))
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		self.assertEqual(6, len(WinAdaptationCatalog.CANONICAL_PATHS))
		self.assertFalse(WinAdaptationCatalog.is_canonical_path('vendor/magento/framework/Model/ResourceModel/Db/AbstractDb.php'))
		for rel, clean in self._sample_clean_win_files().items():
			adapted = WinAdaptationCatalog.apply_to_text(rel, clean)
			self.assertNotEqual(clean, adapted)
			self.assertTrue(WinAdaptationCatalog.matches_canonical_adaptation(rel, adapted, clean_text=clean))
			self.assertTrue(WinAdaptationCatalog.matches_canonical_adaptation(rel, '# 2026-12-26 custom comment\n' + adapted, clean_text=clean))
			self.assertFalse(WinAdaptationCatalog.matches_canonical_adaptation(rel, adapted + '$hack = 1;\n', clean_text=clean))
			self.assertFalse(WinAdaptationCatalog.matches_canonical_adaptation(rel, clean, clean_text=clean))
			self.assertEqual(adapted, WinAdaptationCatalog.apply_to_text(rel, adapted))
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		manifests = {'': {'extra': {'component_paths': {'lib/web': 'lib/web'}}, 'name': 'magento/magento2'}, 'app/code/Magento/Catalog': {'name': 'magento/module-catalog'}, 'lib/internal/Magento/Framework': {'name': 'magento/framework'}}
		mapper = MagentoMonorepoPathMapper.from_manifests(manifests)
		self.assertEqual('lib/internal/Magento/Framework/Image/Adapter/Gd2.php', mapper.to_monorepo_path('vendor/magento/framework/Image/Adapter/Gd2.php'))
		self.assertEqual('app/code/Magento/Catalog/Model/View/Asset/Image.php', mapper.to_monorepo_path('vendor/magento/module-catalog/Model/View/Asset/Image.php'))
		self.assertEqual('pub/get.php', mapper.to_monorepo_path('pub/get.php'))
		self.assertEqual('vendor/magento/framework/Image/Adapter/Gd2.php', mapper.to_installed_path('lib/internal/Magento/Framework/Image/Adapter/Gd2.php'))
		self.assertIsNone(mapper.to_monorepo_path('vendor/thirdparty/pkg/Foo.php'))
		with tempfile.TemporaryDirectory() as td:
			mroot = Path(td).resolve()
			(mroot / 'app/code/Magento/Sales').mkdir(parents=True)
			(mroot / 'app/code/Magento/Sales/composer.json').write_text('{"name":"magento/module-sales"}', encoding='utf-8')
			dm = MagentoMonorepoPathMapper.from_directory(mroot)
			self.assertEqual('app/code/Magento/Sales/Model/Order.php', dm.to_monorepo_path('vendor/magento/module-sales/Model/Order.php'))
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			store, m2v, ccache = self._seed_ref_fixtures(Path(td).resolve())
			mapper = MagentoMonorepoPathMapper.from_manifests({'app/code/Magento/Catalog': {'name': 'magento/module-catalog'}})
			prov = CleanCoreReferenceProvider(store, local_versions_root=m2v, composer_cache_dir=ccache, monorepo_mapper=mapper, git_blob_fn=lambda _t, p: b'git-blob\n' if 'app/code/Magento/Catalog/B.php' == p else None)
			r1 = prov.resolve('vendor/magento/framework/A.php')
			r2 = prov.resolve('vendor/magento/module-catalog/B.php')
			r3 = prov.resolve('vendor/vendorx/saas/S.php')
			self.assertEqual(('local_dist', b'<?php\necho 1;\n'), (r1['source'], r1['bytes']))
			self.assertEqual(('monorepo_git', b'git-blob\n'), (r2['source'], r2['bytes']))
			self.assertEqual(('composer_archive', b'new-2.17\n'), (r3['source'], r3['bytes']))
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			cfg = MagentoProjectConfig(root, root / 'c.json', 'main', {'mage2pro/core': 'shared', 'ngp/core': 'dedicated'}, {})
			clf = VendorPathClassifier(cfg)
			samples = self._sample_clean_win_files()
			c_own = clf.classify('vendor/ngp/core/Plugin/A.php')
			c_shr = clf.classify('vendor/mage2pro/core/lib/core.php')
			c_win = clf.classify('pub/get.php', candidate_text=WinAdaptationCatalog.apply_to_text('pub/get.php', samples['pub/get.php']), clean_text=samples['pub/get.php'])
			c_bad_win = clf.classify('pub/get.php', candidate_text=samples['pub/get.php'] + '$evil = 1;\n', clean_text=samples['pub/get.php'])
			c_patch = clf.classify('patches/csp-fix.patch')
			c_vendor = clf.classify('vendor/thirdparty/mod/Block.php')
			self.assertEqual(('OUR_MODULE', 'dedicated'), (c_own['classification'], c_own['scope']))
			self.assertEqual(('OUR_MODULE', 'shared'), (c_shr['classification'], c_shr['scope']))
			self.assertEqual(('WIN_ADAPTATION', True), (c_win['classification'], c_win['win_adaptation_verified']))
			self.assertEqual(('CORE_OR_VENDOR_MODIFICATION', 'CORE_OR_VENDOR_MODIFICATION', 'CORE_OR_VENDOR_MODIFICATION'), (c_bad_win['classification'], c_patch['classification'], c_vendor['classification']))
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			mod = Path(td).resolve() / 'ngp-core'
			(mod / '.git').mkdir(parents=True)
			(mod / 'composer.json').write_text(json.dumps({'name': 'ngp/core', 'type': 'magento2-module', 'version': '1.0.1'}), encoding='utf-8')
			sha = 'a' * 40
			git_map = {('rev-parse', 'HEAD'): sha, ('-c', 'core.quotePath=false', 'status', '--porcelain'): '', ('for-each-ref', '--format=%(objectname)\t%(*objectname)\t%(refname:short)', 'refs/tags'): f'{sha}\t\t1.0.1\n' + 'b' * 40 + '\t\t1.0.0\n', ('rev-list', 'HEAD'): f'{sha}\n' + 'b' * 40 + '\n'}
			fake_git = lambda _r, *a, **_kw: SimpleNamespace(returncode=0, stdout=git_map.get(a, ''), stderr='')
			spec = ModuleReleaseSpecification(release_lookup_fn=lambda _s, _t: {'body': '', 'draft': False, 'name': '', 'prerelease': False, 'tag_name': '1.0.1'}, remote_tags_fn=lambda _r: {'1.0.1': sha})
			with patch.object(ModuleReleaseSpecification, '_ModuleReleaseSpecification__git_read', side_effect=fake_git), patch('Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.origin_repo_slug', return_value='ngp/core'):
				res = spec.evaluate_repo(mod, offline=False)
			self.assertTrue(res['released'] and '1.0.1' == res['expected_tag'])
			self.assertIsNone(ModuleReleaseSpecification.release_metadata_error({'body': '', 'draft': False, 'name': '', 'prerelease': False, 'tag_name': '1.0.1'}, '1.0.1'))
			self.assertIsNotNone(ModuleReleaseSpecification.release_metadata_error({'body': 'notes', 'draft': False, 'name': '', 'prerelease': False, 'tag_name': '1.0.1'}, '1.0.1'))
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		root, store, m2v, ccache = self._T8_FIX
		prov = CleanCoreReferenceProvider(store, local_versions_root=m2v, composer_cache_dir=ccache)
		self.assertEqual('2.4.7-p4', prov.core_version)
		self.assertIn('echo 1;', prov.read_clean_text('vendor/magento/framework/A.php') or '')
		out = WinAdaptationCatalog.apply_to_store(store, prov)
		self.assertEqual((6, []), (len(out['applied']), out['missing']))
		clf = VendorPathClassifier(MagentoProjectConfig(root, root / 'c.json', 'main', {'ngp/core': 'dedicated'}, {}))
		self.assertEqual(VendorPathClassifier.CORE_OR_VENDOR_MODIFICATION, clf.classify('composer.json', candidate_text='{"extra":{"patches":{"a/b":{"k":"p.patch"}}}}')['classification'])
		self.assertEqual(VendorPathClassifier.STORE_CUSTOM, clf.classify('app/design/frontend/Ngp/default/theme.xml')['classification'])
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			git_dir = Path(td).resolve()
			ls_out = 'composer.json\napp/code/Magento/Catalog/composer.json\nREADME.md\n'
			blobs = {'2.4.8-p5:composer.json': b'{"name":"magento/magento2","extra":{"component_paths":{"lib/web":"lib/web"}}}', '2.4.8-p5:app/code/Magento/Catalog/composer.json': b'{"name":"magento/module-catalog"}'}
			with patch('subprocess.run', return_value=SimpleNamespace(returncode=0, stdout=ls_out, stderr='')), patch('Df.Core.Git.GitBatchBlobReader.GitBatchBlobReader.read_batch_bytes', return_value=blobs):
				mapper = MagentoMonorepoPathMapper.from_git_tag(git_dir, '2.4.8-p5')
			self.assertEqual('app/code/Magento/Catalog/Model/Product.php', mapper.to_monorepo_path('vendor/magento/module-catalog/Model/Product.php'))
			self.assertEqual('lib/web/mage/mage.js', mapper.to_installed_path('lib/web/mage/mage.js'))
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			mod = Path(td).resolve() / 'ngp-core'
			(mod / '.git').mkdir(parents=True)
			(mod / '.git/config').write_text('[remote "origin"]\n\turl = https://github.com/ngp/core.git\n', encoding='utf-8')
			(mod / 'composer.json').write_text(json.dumps({'name': 'ngp/core', 'type': 'magento2-module', 'version': '1.0.2'}), encoding='utf-8')
			sha, tag_obj = ('c' * 40, 'd' * 40)
			out_map = {'rev-parse': sha, 'status': '', 'for-each-ref': f'{sha}\t\t1.0.2\n', 'rev-list': f'{sha}\n', 'merge-base': '', 'ls-remote': f'{tag_obj}\trefs/tags/1.0.2\n{sha}\trefs/tags/1.0.2^{{}}\n', 'diff-tree': 'Plugin/A.php\n'}
			gh_out = json.dumps({'body': '', 'draft': False, 'name': '', 'prerelease': False, 'tag_name': '1.0.2'})
			fake_run = lambda cmd, **_kw: SimpleNamespace(returncode=0, stdout=gh_out if 'gh' == cmd[0] else next((v for k, v in out_map.items() if k in cmd), ''), stderr='')
			# 2026-12-31
			# "Add transactional verify-before-tag release publishing and Packagist parity":
			# https://github.com/dmitry-ai/harness/issues/1547
			spec = ModuleReleaseSpecification(packagist_lookup_fn=lambda _p: None)
			with patch('subprocess.run', side_effect=fake_run):
				tgt = spec.evaluate_target(mod, offline=False)
				self.assertTrue(tgt['valid'] and ModuleReleaseSpecification.commit_touches_programming(mod, sha))
				self.assertEqual([], spec.audit_turn_repo(mod, ('Plugin/A.php',), offline=False))
				self.assertIn('[OK] ngp/core v1.0.2', ModuleReleaseSpecification.format_text(tgt))
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			mod = Path(td).resolve() / 'ngp-bad'
			(mod / '.git').mkdir(parents=True)
			(mod / '.git/config').write_text('[core]\n', encoding='utf-8')
			(mod / 'composer.json').write_text(json.dumps({'name': 'ngp/bad', 'type': 'magento2-module', 'version': '1.0.0'}), encoding='utf-8')
			ModuleReleaseSpecification.bind_runtime_hooks(release_lookup_fn=lambda _s, _t: None)
			try:
				self.assertEqual('ngp/bad', (ModuleReleaseSpecification.read_composer_manifest(mod) or {}).get('name'))
				with patch('subprocess.run', return_value=SimpleNamespace(returncode=0, stdout='', stderr='')):
					errs = ModuleReleaseSpecification().audit_turn_repo(mod, ('Model/X.php',), offline=True)
				self.assertTrue(1 == len(errs) and 'EXEC-5 violation' in errs[0])
			finally:
				ModuleReleaseSpecification.bind_runtime_hooks(release_lookup_fn=None)
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		clean = "$fileAbsolutePath = __DIR__ . '/' . $relativePath;\nreturn new Foo();\n"
		adapted = WinAdaptationCatalog.apply_to_text('PUB/get.php', clean)
		self.assertFalse(WinAdaptationCatalog.matches_canonical_adaptation('pub/get.php', adapted.replace('return new Foo();', 'return newFoo();'), clean_text=clean))
		self.assertFalse(WinAdaptationCatalog.matches_canonical_adaptation('pub/get.php', '#[AllowDynamicProperties]\n' + adapted, clean_text=clean))
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			cfg = MagentoProjectConfig(root, root / 'c.json', 'main', {'ngp/core': 'dedicated'}, {})
			clf = VendorPathClassifier(cfg)
			self.assertEqual((VendorPathClassifier.CORE_OR_VENDOR_MODIFICATION, False), (clf.classify('PUB/get.php', candidate_text='evil')['classification'], clf.classify('PUB/get.php', candidate_text='evil')['win_adaptation_verified']))
			self.assertEqual(VendorPathClassifier.CORE_OR_VENDOR_MODIFICATION, clf.classify('Vendor/magento/framework/App.php')['classification'])
			self.assertEqual(VendorPathClassifier.CORE_OR_VENDOR_MODIFICATION, clf.classify('pub/index.php')['classification'])
			with self.assertRaises(ValueError):
				clf.classify('vendor/ngp/core/../../magento/framework/App.php')
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			bare = Path(td).resolve() / 'magento2.git'
			(bare / 'objects').mkdir(parents=True)
			(bare / 'HEAD').write_text('ref: refs/heads/2.4-develop\n', encoding='utf-8')
			body = b'{"name":"magento/module-catalog","version":"104.0.7"}'
			raw_batch = b'aaa blob ' + str(len(body)).encode('ascii') + b'\n' + body + b'\n'
			with patch('subprocess.run', return_value=SimpleNamespace(returncode=0, stdout=raw_batch, stderr=b'')):
				blobs = MagentoMonorepoPathMapper.read_git_blobs(bare, ('2.4.7-p4:app/code/Magento/Catalog/composer.json',))
			self.assertEqual(body, blobs['2.4.7-p4:app/code/Magento/Catalog/composer.json'])
			manifests = {'': {'extra': {'component_paths': {'src/web': 'dst/web'}}, 'name': 'magento/magento2'}, 'app/code/Magento/Catalog': {'name': 'magento/module-catalog', 'version': 'v104.0.7'}, 'dev/tests/integration/_files/Catalog': {'name': 'magento/module-catalog', 'version': '999.0.0'}}
			mp = MagentoMonorepoPathMapper.from_manifests(manifests)
			self.assertEqual(('app/code/Magento/Catalog/A.php', '104.0.7', 'src/web/x.js', 'dst/web/x.js'), (mp.to_monorepo_path('vendor/magento/module-catalog/A.php'), mp.package_version('magento/module-catalog'), mp.to_monorepo_path('dst/web/x.js'), mp.to_installed_path('src/web/x.js')))
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			store, m2v, ccache = (root / 's', root / 'v', root / 'c')
			store.mkdir()
			lock = {'packages': [{'name': 'magento/product-community-edition', 'version': '2.4.7-p4'}, {'dist': {'reference': 'deadbeef', 'url': 'https://example.invalid/cat.zip'}, 'name': 'magento/module-catalog', 'version': '104.0.7-p1'}]}
			(store / 'composer.lock').write_text(json.dumps(lock), encoding='utf-8')
			inst, mdir, zp = (m2v / '2.4.7-p4/vendor/composer/installed.json', m2v / '2.4.7-p4/vendor/magento/module-catalog', ccache / 'magento/module-catalog/deadbeef.zip')
			for d in (inst.parent, mdir, zp.parent):
				d.mkdir(parents=True, exist_ok=True)
			inst.write_text(json.dumps({'packages': [{'name': 'magento/module-catalog', 'version': 'v104.0.7'}]}), encoding='utf-8')
			(mdir / 'M.php').write_bytes(b'old-dist')
			with zipfile.ZipFile(zp, 'w') as zf:
				zf.writestr('pkg/Test/Unit/M.php', b'nested-wrong')
				zf.writestr('pkg/M.php', b'exact-104.0.7-p1')
			mp = MagentoMonorepoPathMapper.from_manifests({'app/code/Magento/Catalog': {'name': 'magento/module-catalog', 'version': '104.0.7'}})
			prov = CleanCoreReferenceProvider(store, local_versions_root=m2v, composer_cache_dir=ccache, monorepo_mapper=mp, git_blob_fn=lambda _t, _p: b'skewed-mono')
			res = prov.resolve('vendor/magento/module-catalog/M.php')
			self.assertEqual(('composer_archive', b'exact-104.0.7-p1'), (res['source'], res['bytes']))
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			cfg_f = root / 'ꘖ/apps/magento/config.json'
			cfg_f.parent.mkdir(parents=True)
			for bad in ({'default_branch': 'main', 'schema_version': 0}, {'default_branch': 'main', 'schema_version': False}, {'default_branch': '', 'schema_version': 1}):
				cfg_f.write_text(json.dumps(bad), encoding='utf-8')
				with self.assertRaises(ValueError):
					MagentoProjectConfig.load(root)
			cfg = MagentoProjectConfig(root, cfg_f, 'main', {'ngp/core': 'dedicated'}, {'local_versions_root_var': 'TEST_M2_ROOT'})
			with patch.dict('os.environ', {'TEST_M2_ROOT': str(root)}):
				prov = CleanCoreReferenceProvider(root, config=cfg)
			self.assertEqual('', prov.core_version)
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :mod:`unittest`
	def t16(self) -> None:
		clean = "$fileAbsolutePath = __DIR__ . '/' . $relativePath;\n"
		adapted = WinAdaptationCatalog.apply_to_text('pub/get.php', clean)
		self.assertFalse(WinAdaptationCatalog.matches_canonical_adaptation('pub/get.php', adapted + "// ok ?> <?php system('x');\n", clean_text=clean) or WinAdaptationCatalog.matches_canonical_adaptation('pub/get.php', adapted + "# ok ?> <?php system('x');\n", clean_text=clean))
		with tempfile.TemporaryDirectory() as td:
			bare, store, ccache = (Path(td).resolve() / n for n in ('b.git', 's', 'c'))
			for d in (bare / 'objects', store, ccache / 'vendorx/flat'):
				d.mkdir(parents=True)
			(bare / 'HEAD').write_text('ref: refs/heads/main\n', encoding='utf-8')
			with patch('subprocess.run', return_value=SimpleNamespace(returncode=0, stdout=b'abc tree 4\ntree\n', stderr=b'')):
				self.assertEqual({}, MagentoMonorepoPathMapper.read_git_blobs(bare, ('2.4.7:pub', 'bad\nspec')))
			self.assertEqual('app/code/Magento/Catalog/M.php', MagentoMonorepoPathMapper.from_manifests({'app/code/Magento/Catalog': {'name': 'magento/module-catalog'}}).to_monorepo_path('Vendor/magento/module-catalog/M.php'))
			(store / 'composer.lock').write_text(json.dumps({'packages': [{'name': 'vendorx/flat', 'version': '1.0.0'}]}), encoding='utf-8')
			with zipfile.ZipFile(ccache / 'vendorx/flat/1.0.0.zip', 'w') as zf:
				for nm, data in (('Admin/etc/di.xml', b'wrong'), ('etc/di.xml', b'root-di'), ('Helper/Data.php', b'helper'), ('.htaccess', b'deny')):
					zf.writestr(nm, data)
			prov = CleanCoreReferenceProvider(store, composer_cache_dir=ccache)
			self.assertEqual((b'root-di', b'deny', False), (prov.resolve('vendor/vendorx/flat/etc/di.xml')['bytes'], prov.resolve('vendor/vendorx/flat/.htaccess')['bytes'], prov.resolve('vendor/vendorx/flat/Data.php')['found']))
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`T12._seed_t8_fixture()`
	# @used-by :meth:`T12.t3()`
	# @used-by :meth:`T12.t6()`
	@staticmethod
	def _sample_clean_win_files() -> dict[str, str]:
		return {'pub/get.php': "if ($mediaDirectory) {\n    $fileAbsolutePath = __DIR__ . '/' . $relativePath;\n}\n", 'setup/src/Magento/Setup/Module/Di/Code/Reader/ClassesScanner.php': "$realPath = realpath($path);\n", 'vendor/magento/framework/Image/Adapter/Gd2.php': "if ($url && isset($url['scheme']) && !in_array($url['scheme'], $allowed_schemes)) {\n    return false;\n}\n", 'vendor/magento/framework/Interception/PluginListGenerator.php': '$cacheId = implode(\'|\', $this->scopePriorityScheme) . "|" . $this->cacheId;\n', 'vendor/magento/framework/View/Element/Template/File/Validator.php': "foreach ($directories as $directory) {\n    if ($directory !== null && 0 === strpos($realPath, $directory)) {\n        return true;\n    }\n}\n", 'vendor/magento/module-catalog/Model/View/Asset/Image.php': "return $this->context->getBaseUrl() . DIRECTORY_SEPARATOR . $this->getImageInfo();\n$path = $this->getModule()\n    . DIRECTORY_SEPARATOR . $this->getMiscPath()\n    . DIRECTORY_SEPARATOR . $this->getFilePath();\nreturn preg_replace('|\\Q'. DIRECTORY_SEPARATOR . '\\E+|', DIRECTORY_SEPARATOR, $path);\n"}
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`T12._seed_t8_fixture()`
	# @used-by :meth:`T12.t5()`
	@staticmethod
	def _seed_ref_fixtures(root: Path) -> tuple[Path, Path, Path]:
		store, m2v, ccache = (root / 'store', root / 'm2v', root / 'ccache')
		store.mkdir()
		lock = {'packages': [{'name': 'magento/product-community-edition', 'version': '2.4.7-p4'}, {'name': 'magento/framework', 'version': '103.0.7-p4'}, {'name': 'vendorx/saas', 'version': '2.17.0'}]}
		(store / 'composer.lock').write_text(json.dumps(lock), encoding='utf-8')
		for rel, ver, data in (('vendor/magento/framework/A.php', '103.0.7-p4', b'<?php\r\necho 1;\r\n'), ('vendor/vendorx/saas/S.php', '2.16.1', b'old-2.16')):
			fp = m2v / '2.4.7-p4' / rel
			fp.parent.mkdir(parents=True, exist_ok=True)
			fp.write_bytes(data)
			pkg = '/'.join(rel.split('/')[1:3])
			(m2v / '2.4.7-p4/vendor' / pkg / 'composer.json').write_text(json.dumps({'name': pkg, 'version': ver}), encoding='utf-8')
		zpath = ccache / 'vendorx/saas/2.17.0.zip'
		zpath.parent.mkdir(parents=True)
		with zipfile.ZipFile(zpath, 'w') as zf:
			zf.writestr('vendorx-saas-2.17.0/S.php', b'new-2.17\r\n')
		return (store, m2v, ccache)
	# 2026-12-27
	# "Pre-seed module fixtures for slow unit test cases":
	# https://github.com/dmitry-ai/harness/issues/1128
	# @used-by tests/1–20/12.py
	@classmethod
	def _seed_t8_fixture(cls) -> tuple[Path, Path, Path, Path]:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / 't8'
		root.mkdir(parents=True, exist_ok=True)
		store, m2v, ccache = cls._seed_ref_fixtures(root)
		for rel, txt in cls._sample_clean_win_files().items():
			p = m2v / '2.4.7-p4' / rel
			p.parent.mkdir(parents=True, exist_ok=True)
			p.write_text(txt, encoding='utf-8', newline='\n')
		return (root, store, m2v, ccache)
# 2026-12-27
# "Pre-seed module fixtures for slow unit test cases":
# https://github.com/dmitry-ai/harness/issues/1128
T12._T8_FIX = T12._seed_t8_fixture()