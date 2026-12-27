# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Apps.Magento.Common.CleanCoreReferenceProvider import CleanCoreReferenceProvider
from Df.Apps.Magento.Common.MagentoMonorepoPathMapper import MagentoMonorepoPathMapper
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Common.VendorPathClassifier import VendorPathClassifier
from Df.Apps.Magento.Common.WinAdaptationCatalog import WinAdaptationCatalog
from Df.Apps.Magento.Common.WinAdaptationRecipes import WinAdaptationRecipes
from Df.Apps.Magento.Sync.CoreModificationAuditor import CoreModificationAuditor
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
import atexit
import json
import tempfile
import unittest
# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
class T69(unittest.TestCase):
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`T69.t11()`
	# @used-by :meth:`T69.t12()`
	# @used-by :meth:`T69.t13()`
	# @used-by :meth:`T69.t15()`
	# @used-by :meth:`T69.t16()`
	# @used-by :meth:`T69.t17()`
	# @used-by tests/61–80/69.py
	@staticmethod
	def _seed_monorepo(root: Path, *, composer_doc: dict[str, object] | None=None, branch: str='2.4-develop') -> tuple[Path, MagentoProjectConfig]:
		store = root / 'mono'
		for d in (root / '\ua616/apps/magento', store / '.git', store / 'app/code/Magento/Catalog/Model/View/Asset', store / 'app/code/Custom/Mod', store / 'app/design/frontend/Luma', store / 'lib/internal/Magento/Framework/Image/Adapter', store / 'lib/internal/Magento/Framework/Interception', store / 'pub'):
			d.mkdir(parents=True, exist_ok=True)
		(store / '.git/HEAD').write_text(f'ref: refs/heads/{branch}\n', encoding='utf-8')
		(store / 'composer.json').write_text(json.dumps(composer_doc if None is not composer_doc else {'name': 'magento/magento2ce'}), encoding='utf-8')
		cfg_doc = {'default_branch': 'master', 'owned_modules': {'mage2pro/core': {'scope': 'shared'}}, 'reference_policy': {'local_versions_root_var': 'M2_VERSIONS_ROOT'}, 'schema_version': 1}
		(root / '\ua616/apps/magento/config.json').write_text(json.dumps(cfg_doc), encoding='utf-8')
		return (store, MagentoProjectConfig.load(root))
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`T69.t1()`
	# @used-by :meth:`T69.t10()`
	# @used-by :meth:`T69.t11()`
	# @used-by :meth:`T69.t12()`
	# @used-by :meth:`T69.t13()`
	# @used-by :meth:`T69.t15()`
	# @used-by :meth:`T69.t16()`
	# @used-by :meth:`T69.t17()`
	# @used-by :meth:`T69.t2()`
	# @used-by tests/61–80/69.py
	@classmethod
	def _tmp_root(cls, name: str) -> Path:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / name
		root.mkdir(parents=True, exist_ok=True)
		return root
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		root = self._tmp_root('t1')
		m_lib, m_app, m_comp, m_nogit, m_empty = (root / n for n in ('m_lib', 'm_app', 'm_comp', 'm_nogit', 'm_empty'))
		for d in (m_lib / '.git', m_lib / 'lib/internal/Magento', m_app / '.git', m_app / 'app/code/Magento', m_comp / '.git', m_comp / 'lib/internal/Magento', m_comp / 'vendor/magento/framework', m_nogit / 'lib/internal/Magento', m_empty / '.git'):
			d.mkdir(parents=True, exist_ok=True)
		self.assertTrue(MagentoMonorepoPathMapper.is_monorepo_checkout(m_lib))
		self.assertTrue(MagentoMonorepoPathMapper.is_monorepo_checkout(m_app))
		self.assertFalse(MagentoMonorepoPathMapper.is_monorepo_checkout(m_comp))
		self.assertFalse(MagentoMonorepoPathMapper.is_monorepo_checkout(m_nogit))
		self.assertFalse(MagentoMonorepoPathMapper.is_monorepo_checkout(m_empty))
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		plg_fixed = "<?php\n$cacheId = implode('-', $this->scopePriorityScheme) . \"-\" . $this->cacheId;\n"
		plg_rel = 'vendor/magento/framework/Interception/PluginListGenerator.php'
		self.assertFalse(WinAdaptationCatalog.matches_canonical_adaptation(plg_rel, plg_fixed, clean_text=plg_fixed))
		self.assertTrue(WinAdaptationCatalog.matches_canonical_adaptation(plg_rel, plg_fixed, clean_text=plg_fixed, allow_pre_adapted_clean=True))
		self.assertFalse(WinAdaptationCatalog.matches_canonical_adaptation(plg_rel, plg_fixed + '$evil = 1;\n', clean_text=plg_fixed, allow_pre_adapted_clean=True))
		st = self._tmp_root('t10') / 'comp_store'
		st.mkdir(parents=True, exist_ok=True)
		clean_map = {'pub/get.php': "<?php\n$fileAbsolutePath = __DIR__ . '/' . $relativePath;\n", plg_rel: plg_fixed, 'vendor/magento/framework/Image/Adapter/Gd2.php': '<?php\n// unrelated\n'}
		res = WinAdaptationCatalog.apply_to_store(st, SimpleNamespace(read_clean_text=lambda rel: clean_map.get(rel)))
		self.assertEqual((['pub/get.php'], [plg_rel], ['vendor/magento/framework/Image/Adapter/Gd2.php']), (res['applied'], res['already_adapted'], res['unmatched']))
		self.assertTrue((st / 'pub/get.php').is_file() and (not (st / plg_rel).exists()) and (3 == len(res['missing'])))
		mono = self._tmp_root('t10') / 'mono_store'
		for d in (mono / '.git', mono / 'lib/internal/Magento'):
			d.mkdir(parents=True, exist_ok=True)
		m_plg = 'lib/internal/Magento/Framework/Interception/PluginListGenerator.php'
		m_res = WinAdaptationCatalog.apply_to_store(mono, SimpleNamespace(read_clean_text=lambda rel: plg_fixed if m_plg == rel else None))
		self.assertEqual(([], [m_plg], 5), (m_res['applied'], m_res['already_adapted'], len(m_res['missing'])))
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		store, cfg = self._seed_monorepo(self._tmp_root('t11'))
		gd2_rel = 'lib/internal/Magento/Framework/Image/Adapter/Gd2.php'
		gd2_ad = "<?php\nif ($url && isset($url['scheme']) && !in_array($url['scheme'], $allowed_schemes) && !file_exists($filename)) { return false; }\n"
		prov = CleanCoreReferenceProvider(store, config=cfg)
		clf = VendorPathClassifier(cfg, reference_provider=prov)
		self.assertEqual(VendorPathClassifier.CORE_OR_VENDOR_MODIFICATION, clf.classify('app/code/Magento/Sales/Model/Order.php')['classification'])
		self.assertEqual(VendorPathClassifier.STORE_CUSTOM, clf.classify('app/code/Custom/Mod/Model/A.php')['classification'])
		with patch.object(MagentoMonorepoPathMapper, 'read_git_blobs', return_value={f'HEAD:{gd2_rel}': gd2_ad.encode('utf-8')}):
			ok = clf.classify(gd2_rel, candidate_text=gd2_ad.replace('<?php\n', '<?php\n# note\n', 1))
			bad = clf.classify(gd2_rel, candidate_text=gd2_ad + '$evil = 1;\n')
		self.assertEqual((VendorPathClassifier.WIN_ADAPTATION, True, gd2_rel), (ok['classification'], ok['win_adaptation_verified'], ok['rel_path']))
		self.assertEqual((VendorPathClassifier.CORE_OR_VENDOR_MODIFICATION, False), (bad['classification'], bad['win_adaptation_verified']))
		up_prov = SimpleNamespace(resolve=lambda rel: {'bytes': gd2_ad.encode('utf-8'), 'found': True, 'source': 'local_dist'})
		up_bad = VendorPathClassifier(cfg, reference_provider=up_prov).classify(gd2_rel, candidate_text=gd2_ad)
		self.assertEqual((VendorPathClassifier.CORE_OR_VENDOR_MODIFICATION, False), (up_bad['classification'], up_bad['win_adaptation_verified']))
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		store, cfg = self._seed_monorepo(self._tmp_root('t12'))
		gd2_rel, plg_rel, img_rel, cust_rel = ('lib/internal/Magento/Framework/Image/Adapter/Gd2.php', 'lib/internal/Magento/Framework/Interception/PluginListGenerator.php', 'app/code/Magento/Catalog/Model/View/Asset/Image.php', 'app/code/Custom/Mod/A.php')
		gd2_ad = "<?php\nif ($url && isset($url['scheme']) && !in_array($url['scheme'], $allowed_schemes) && !file_exists($filename)) { return false; }\n"
		plg_ok = "<?php\n$cacheId = implode('-', $this->scopePriorityScheme) . \"-\" . $this->cacheId;\n"
		img_clean = '<?php\nclass Image { public function getUrl() { return $this->context->getBaseUrl() . DIRECTORY_SEPARATOR . $this->getImageInfo(); } }\n'
		for rel, txt in ((gd2_rel, gd2_ad), (plg_rel, plg_ok), (img_rel, img_clean), (cust_rel, '<?php\n')):
			(store / rel).write_text(txt, encoding='utf-8', newline='\n')
		(store / '.gitignore').write_text(f'*\n!*/\n!/{gd2_rel}\n!/{img_rel}', encoding='utf-8', newline='\n')
		blobs = {f'HEAD:{gd2_rel}': gd2_ad.encode('utf-8'), f'HEAD:{plg_rel}': plg_ok.encode('utf-8'), f'HEAD:{img_rel}': img_clean.encode('utf-8')}
		with patch.object(MagentoMonorepoPathMapper, 'read_git_blobs', side_effect=lambda _r, sp: {s: blobs[s] for s in sp if s in blobs}):
			res = CoreModificationAuditor(store, cfg, reference_provider=CleanCoreReferenceProvider(store, config=cfg)).audit()
		self.assertEqual(((gd2_rel,), (), (img_rel,), (), 3), (res['win_adaptations'], res['untracked_modifications'], res['stale_clean_entries'], res['errors'], res['checked_count']))
		(store / '.gitignore').write_text('*\n!*/', encoding='utf-8', newline='\n')
		with patch.object(MagentoMonorepoPathMapper, 'read_git_blobs', side_effect=lambda _r, sp: {s: blobs[s] for s in sp if s in blobs}):
			clean_res = CoreModificationAuditor(store, cfg, reference_provider=CleanCoreReferenceProvider(store, config=cfg)).audit()
		self.assertTrue(clean_res['valid'] and (not clean_res['untracked_modifications']) and (not clean_res['win_adaptations']))
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		allowed = ('app/code/Magento/Catalog/Model/View/Asset/Image.php', 'bin/magento', 'lib/internal/Magento/Framework/Image/Adapter/Gd2.php', 'phpserver/router.php', 'pub/errors/default/404.phtml', 'setup/src/Magento/Setup/Module/Di/Code/Reader/ClassesScanner.php', 'pub/get.php', 'pub/static/.htaccess', 'app/.htaccess', 'app/autoload.php', 'app/bootstrap.php', 'app/functions.php', 'app/etc/.htaccess', 'app/etc/di.xml', 'app/etc/NonComposerComponentRegistration.php', 'app/etc/vendor_path.php')
		rejected = ('', 'composer.json', '.gitignore', 'vendor/magento/framework/Image/Adapter/Gd2.php', 'app/code/CustomVendor/Mod/A.php', 'app/code/MagentoCustom/Mod/A.php', 'app/design/frontend/Luma/theme.xml', 'app/i18n/en_us.csv', 'app/etc/env.php', 'patches/a.patch', 'pub/.php', 'pub/media/a.php', '../pub/get.php')
		self.assertTrue(all((MagentoMonorepoPathMapper.is_monorepo_core_path(p) for p in allowed)))
		self.assertFalse(any((MagentoMonorepoPathMapper.is_monorepo_core_path(p) for p in rejected)))
		root = self._tmp_root('t2')
		mono, comp = (root / 'mono', root / 'comp')
		for d in (mono / '.git', mono / 'lib/internal/Magento', comp / '.git', comp / 'vendor/magento/framework'):
			d.mkdir(parents=True, exist_ok=True)
		seen: list[tuple[str, ...]] = []
		fake = lambda _r, specs: (seen.append(tuple(specs)), {s: b'ok' for s in specs})[1]
		with patch.object(MagentoMonorepoPathMapper, 'read_git_blobs', side_effect=fake):
			self.assertIsNone(MagentoMonorepoPathMapper.read_head_blob(mono, 'app/code/Custom/A.php'))
			self.assertIsNone(MagentoMonorepoPathMapper.read_head_blob(comp, 'pub/get.php'))
			self.assertEqual(b'ok', MagentoMonorepoPathMapper.read_head_blob(mono, 'pub/get.php'))
		self.assertEqual([('HEAD:pub/get.php',)], seen)
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		# 2026-12-28
		# "Pre-seed module fixtures for remaining borderline duration tests":
		# https://github.com/dmitry-ai/harness/issues/1138
		st_dev, cfg, st_ee, st_m2, st_other, st_bad = self._T3_FIX
		p_dev = CleanCoreReferenceProvider(st_dev, config=cfg)
		self.assertEqual(('2.4-develop', '2.4.8-p1', '2.4.7', '', ''), (p_dev.core_version, CleanCoreReferenceProvider(st_ee).core_version, CleanCoreReferenceProvider(st_m2).core_version, CleanCoreReferenceProvider(st_other).core_version, CleanCoreReferenceProvider(st_bad).core_version))
		self.assertTrue(p_dev.has_reference_source())
		with patch.object(MagentoMonorepoPathMapper, 'read_git_blobs', return_value={'HEAD:pub/get.php': b'<?php\n'}):
			ok = p_dev.resolve('pub/get.php')
			no_custom = p_dev.resolve('app/code/Custom/Mod/A.php')
			no_vendor = p_dev.resolve('vendor/third/pkg/A.php')
			no_root = p_dev.resolve('composer.json')
		self.assertEqual(('monorepo_head', True, False, False, False), (ok['source'], ok['found'], no_custom['found'], no_vendor['found'], no_root['found']))
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		a = WinAdaptationRecipes.canonical_php_tokens('<?php\n/** doc */\n// line\n$x = 1;\n')
		b = WinAdaptationRecipes.canonical_php_tokens('<?php $x = 1;')
		self.assertTrue(bool(a) and a == b)
		self.assertNotEqual(a, WinAdaptationRecipes.canonical_php_tokens('<?php #[Attr]\n$x = 1;'))
		self.assertIsNotNone(WinAdaptationRecipes.canonical_php_tokens("<?php $s = '?>'; /* ?> */ ?>\n  <?php $x = 1;"))
		for bad in ('<?php $x = "unclosed', '<?php /* unclosed', 'evil <?php $x = 1;', '<?php $x = 1; ?> evil', '<?php $x = 1; ?> evil <?php $y = 2;', '<?php // c ?> evil'):
			self.assertIsNone(WinAdaptationRecipes.canonical_php_tokens(bad), bad)
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		self.assertEqual('https://mage2.pro/t/6229', WinAdaptationCatalog.SOURCE_OF_TRUTH_URL)
		self.assertEqual(6, len(WinAdaptationCatalog.MONOREPO_CANONICAL_PATHS))
		m_img = 'app/code/Magento/Catalog/Model/View/Asset/Image.php'
		m_gd2 = 'lib/internal/Magento/Framework/Image/Adapter/Gd2.php'
		self.assertEqual((m_img, m_gd2), (WinAdaptationCatalog.canonical_path('APP/code/Magento/Catalog/Model/View/Asset/Image.php'), WinAdaptationCatalog.canonical_path(m_gd2)))
		self.assertTrue(WinAdaptationCatalog.is_canonical_path(m_img) and WinAdaptationCatalog.is_canonical_path(m_gd2))
		self.assertEqual(WinAdaptationCatalog.source_links_for('vendor/magento/module-catalog/Model/View/Asset/Image.php'), WinAdaptationCatalog.source_links_for(m_img))
		self.assertIn('https://mage2.pro/t/6571', WinAdaptationCatalog.source_links_for(m_img))
		self.assertEqual((), WinAdaptationCatalog.source_links_for('app/code/Custom/Mod/A.php'))
		gd2_clean = "<?php\nif ($url && isset($url['scheme']) && !in_array($url['scheme'], $allowed_schemes)) { return false; }\n"
		self.assertIn('!file_exists($filename)', WinAdaptationCatalog.apply_to_text(m_gd2, gd2_clean))
		with self.assertRaises(ValueError):
			WinAdaptationCatalog.apply_to_text('app/code/Custom/Mod/A.php', '')
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		gd2_rel = 'vendor/magento/framework/Image/Adapter/Gd2.php'
		gd2_commented = "<?php\nif ($url && isset($url['scheme']) && !in_array($url['scheme'], $allowed_schemes)\n\t// inline comment\n\t/** docblock */\n\t&& !file_exists($filename)) {\n\treturn false;\n}\n"
		self.assertTrue(WinAdaptationRecipes.is_adapted_text(gd2_rel, gd2_commented))
		self.assertEqual(gd2_commented, WinAdaptationCatalog.apply_to_text(gd2_rel, gd2_commented))
		self.assertEqual(1, WinAdaptationCatalog.apply_to_text(gd2_rel, gd2_commented).count('!file_exists($filename)'))
		get_ad = "<?php\n$fileAbsolutePath = str_replace('\\\\', '/', /* win */ __DIR__) . '/' . $relativePath;\n"
		scan_ad = "<?php\n$realPath = str_replace(DIRECTORY_SEPARATOR, '/', /* win */ realpath($path));\n"
		self.assertEqual((get_ad, scan_ad), (WinAdaptationCatalog.apply_to_text('pub/get.php', get_ad), WinAdaptationCatalog.apply_to_text('setup/src/Magento/Setup/Module/Di/Code/Reader/ClassesScanner.php', scan_ad)))
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		img_22 = '<?php\nclass Image { public function getUrl() { return $this->context->getBaseUrl() . $this->getRelativePath(DIRECTORY_SEPARATOR); } }\n'
		img_rel = 'app/code/Magento/Catalog/Model/View/Asset/Image.php'
		img_22_ad = WinAdaptationCatalog.apply_to_text(img_rel, img_22)
		self.assertIn("implode('/', [$this->context->getBaseUrl(), $this->getModule(), $this->getMiscPath()]) . $this->getFilePath();", img_22_ad)
		self.assertTrue(WinAdaptationCatalog.matches_canonical_adaptation(img_rel, img_22_ad, clean_text=img_22) and img_22_ad == WinAdaptationCatalog.apply_to_text(img_rel, img_22_ad))
		val_rel = 'lib/internal/Magento/Framework/View/Element/Template/File/Validator.php'
		val_22 = '<?php\nforeach ($directories as $directory) {\n\tif (0 === strpos($this->fileDriver->getRealPath($path), $directory)) { return true; }\n}\n'
		val_22_ad = WinAdaptationCatalog.apply_to_text(val_rel, val_22)
		self.assertTrue('$realPath = $this->fileDriver->getRealPath($path);' in val_22_ad and WinAdaptationCatalog.matches_canonical_adaptation(val_rel, val_22_ad, clean_text=val_22))
		val_245 = '<?php\nforeach ($directories as $directory) {\n\tif (\n\t\t$directory !== null\n\t\t&& 0 === strpos($realPath, $directory)\n\t) { return true; }\n}\n'
		self.assertTrue(WinAdaptationCatalog.matches_canonical_adaptation(val_rel, WinAdaptationCatalog.apply_to_text(val_rel, val_245), clean_text=val_245))
		val_if = '<?php\nif (0 === strpos($realPath, $directory)) { return true; }\n'
		self.assertTrue(WinAdaptationCatalog.matches_canonical_adaptation(val_rel, WinAdaptationCatalog.apply_to_text(val_rel, val_if), clean_text=val_if))
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		img_rel = 'vendor/magento/module-catalog/Model/View/Asset/Image.php'
		img_246 = "<?php\nclass Image {\n\tpublic function getUrl() { return $this->context->getBaseUrl() . DIRECTORY_SEPARATOR . $this->getImageInfo(); }\n\tpublic function getPath() { return $this->context->getPath() . DIRECTORY_SEPARATOR . $this->getImageInfo(); }\n\tprivate function getImageInfo() {\n\t\t$path = $this->getModule() . DIRECTORY_SEPARATOR . $this->getMiscPath() . DIRECTORY_SEPARATOR . $this->getFilePath();\n\t\treturn preg_replace('|\\Q'. DIRECTORY_SEPARATOR . '\\E+|', DIRECTORY_SEPARATOR, $path);\n\t}\n}\n"
		ad = WinAdaptationCatalog.apply_to_text(img_rel, img_246)
		self.assertTrue(("return preg_replace('|\\Q/\\E+|', '/', $path);" in ad) and ("$this->context->getPath() . '/' . $this->getImageInfo();" in ad))
		self.assertTrue(WinAdaptationCatalog.matches_canonical_adaptation(img_rel, ad, clean_text=img_246))
		legacy = "<?php\nclass Image {\n\tpublic function getUrl() { return $this->context->getBaseUrl() . '/' . $this->getImageInfo(); }\n\tpublic function getPath() { return $this->context->getPath() . '/' . $this->getImageInfo(); }\n\tprivate function getImageInfo() { return \"{$this->getModule()}/{$this->getMiscPath()}\" . $this->getFilePath(); }\n}\n"
		self.assertTrue(WinAdaptationCatalog.matches_canonical_adaptation(img_rel, legacy, clean_text=img_246))
		self.assertEqual(legacy, WinAdaptationCatalog.apply_to_text(img_rel, legacy))
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		img_rel = 'app/code/Magento/Catalog/Model/View/Asset/Image.php'
		img_248 = "<?php\nclass Image {\n\tpublic function getUrl() { return $this->context->getBaseUrl() . DIRECTORY_SEPARATOR . $this->getImageInfo(); }\n\tpublic function getPath() { return $this->context->getPath() . DIRECTORY_SEPARATOR . $this->getImageInfo(); }\n\tpublic function getSourceFile() { return $this->mediaConfig->getBaseMediaPath() . DIRECTORY_SEPARATOR . $path; }\n\tprivate function getImageInfo() {\n\t\t$data = implode('_', $this->convertToReadableFormat($this->miscParams));\n\t\t$pathTemplate = $this->getModule() . DIRECTORY_SEPARATOR . \"%s\" . DIRECTORY_SEPARATOR . $this->getFilePath();\n\t\t/** doc */\n\t\treturn preg_replace('|\\Q' . DIRECTORY_SEPARATOR . '\\E+|', DIRECTORY_SEPARATOR, sprintf($pathTemplate, hash(self::HASH_ALGORITHM, $data)));\n\t}\n}\n"
		ad = WinAdaptationCatalog.apply_to_text(img_rel, img_248)
		self.assertTrue(("'|\\Q/\\E+|', '/', sprintf($pathTemplate, hash(self::HASH_ALGORITHM, $data))" in ad) and ('$this->mediaConfig->getBaseMediaPath() . DIRECTORY_SEPARATOR . $path;' in ad))
		self.assertTrue(WinAdaptationCatalog.matches_canonical_adaptation(img_rel, ad, clean_text=img_248) and ad == WinAdaptationCatalog.apply_to_text(img_rel, ad))
		unk = "<?php\nclass Image {\n\tpublic function getUrl() { return $this->context->getBaseUrl() . DIRECTORY_SEPARATOR . $this->getImageInfo(); }\n\tprivate function getImageInfo() { return $this->futureApi() . DIRECTORY_SEPARATOR . $this->getFilePath(); }\n}\n"
		self.assertEqual(unk, WinAdaptationCatalog.apply_to_text(img_rel, unk))
		self.assertFalse(WinAdaptationCatalog.matches_canonical_adaptation(img_rel, unk.replace('getBaseUrl() . DIRECTORY_SEPARATOR', "getBaseUrl() . '/'"), clean_text=unk))
		self.assertFalse(WinAdaptationRecipes.is_adapted_text(img_rel, '<?php class Image { private function getImageInfo() { $x = 1;'))
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		store, cfg = self._seed_monorepo(self._tmp_root('t13'))
		rels = ('pub/get.php', 'lib/internal/Magento/Framework/Image/Adapter/Gd2.php', 'app/code/Magento/Catalog/Model/View/Asset/Image.php')
		for rel in rels:
			(store / rel).write_text('<?php\n$x = 1;\n', encoding='utf-8', newline='\n')
		(store / '.gitignore').write_text('*\n!*/', encoding='utf-8', newline='\n')
		calls: list[tuple[str, ...]] = []
		blobs = {f'HEAD:{r}': b'<?php\n$x = 1;\n' for r in rels[:2]}
		fake = lambda _r, sp: (calls.append(tuple(sp)), {s: blobs[s] for s in sp if s in blobs})[1]
		with patch.object(MagentoMonorepoPathMapper, 'read_git_blobs', side_effect=fake):
			prov = CleanCoreReferenceProvider(store, config=cfg)
			res = CoreModificationAuditor(store, cfg, reference_provider=prov).audit()
			self.assertFalse(prov.resolve(rels[2])['found'])
		self.assertEqual((1, 2, 1), (len(calls), res['checked_count'], res['unverified_count']))
		self.assertEqual(set((f'HEAD:{r}' for r in rels)), set(calls[0]))
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		get_clean = "<?php\n$fileAbsolutePath = __DIR__ . '/' . $relativePath;\n"
		get_ok = "<?php\n$fileAbsolutePath = str_replace('\\\\', '/', __DIR__) . '/' . $relativePath;\n"
		self.assertTrue(WinAdaptationCatalog.matches_canonical_adaptation('pub/get.php', get_ok, clean_text=get_clean))
		for bad in (get_ok.removeprefix('<?php\n'), get_ok.replace('<?php', '<?=', 1), ' ' + get_ok, get_ok.replace('$file', '?>   \n<?php\n$file', 1)):
			self.assertFalse(WinAdaptationCatalog.matches_canonical_adaptation('pub/get.php', bad, clean_text=get_clean), bad)
		self.assertTrue(WinAdaptationCatalog.matches_canonical_adaptation('pub/get.php', get_ok.removeprefix('<?php\n'), clean_text=get_clean.removeprefix('<?php\n')))
		gd2_rel = 'vendor/magento/framework/Image/Adapter/Gd2.php'
		gd2_clean = "<?php\nif ($url && isset($url['scheme']) && !in_array($url['scheme'], $allowed_schemes)) { return false; }\n"
		gd2_split = "<?php\nif ($url && isset($url['scheme']) && !in_array($url['scheme'], $allowed_schemes) & & !file_exists($filename)) { return false; }\n"
		self.assertFalse(WinAdaptationCatalog.matches_canonical_adaptation(gd2_rel, gd2_split, clean_text=gd2_clean))
		self.assertFalse(WinAdaptationRecipes.is_adapted_text(gd2_rel, gd2_split))
		self.assertIsNone(WinAdaptationRecipes.canonical_php_tokens('<? $x = 1;'))
		self.assertIsNone(WinAdaptationRecipes.canonical_php_tokens('$x = 1; ?> evil'))
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		store, cfg = self._seed_monorepo(self._tmp_root('t15'), composer_doc={'name': 'magento/magento2ce', 'version': '2.4.8-p1'})
		dist = self._tmp_root('t15') / 'm2v/2.4.8-p1'
		(dist / 'pub').mkdir(parents=True, exist_ok=True)
		(dist / 'vendor/magento/framework').mkdir(parents=True, exist_ok=True)
		(dist / 'pub/get.php').write_text('<?php\n$a = 1;\n', encoding='utf-8', newline='\n')
		rels = ('pub/get.php', 'lib/internal/Magento/Framework/Image/Adapter/Gd2.php', 'app/code/Magento/Catalog/Model/View/Asset/Image.php')
		for rel in rels:
			(store / rel).write_text('<?php\n$a = 1;\n', encoding='utf-8', newline='\n')
		(store / '.gitignore').write_text('*\n!*/', encoding='utf-8', newline='\n')
		calls: list[tuple[str, ...]] = []
		fake = lambda _r, sp: (calls.append(tuple(sp)), {s: (b'<?php\n$a = 1;\n' if 'Gd2.php' in s else None) for s in sp})[1]
		with patch.object(GitBatchBlobReader, 'read_batch_bytes', side_effect=fake):
			self.assertEqual({'lib/internal/Magento/Framework/Image/Adapter/Gd2.php': b'<?php\n$a = 1;\n'}, MagentoMonorepoPathMapper.read_head_blobs(store, rels[1:]))
			calls.clear()
			prov = CleanCoreReferenceProvider(store, config=cfg, local_versions_root=dist.parent)
			res = CoreModificationAuditor(store, cfg, reference_provider=prov).audit()
		self.assertEqual((1, 2, 1), (len(calls), res['checked_count'], res['unverified_count']))
		self.assertEqual({f'HEAD:{rels[1]}', f'HEAD:{rels[2]}'}, set(calls[0]))
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :mod:`unittest`
	def t16(self) -> None:
		root = self._tmp_root('t16')
		store, cfg = self._seed_monorepo(root, composer_doc={'name': 'magento/magento2ce', 'version': '2.4.8-p1'})
		mgit = root / 'm2v/.git-cache/magento2.git'
		(mgit / 'refs/tags').mkdir(parents=True, exist_ok=True)
		(mgit / 'refs/tags/2.4.8-p1').write_text('deadbeef\n', encoding='utf-8')
		rels = ('pub/get.php', 'lib/internal/Magento/Framework/Image/Adapter/Gd2.php', 'app/code/Magento/Catalog/Model/View/Asset/Image.php')
		for rel in rels:
			(store / rel).write_text('<?php\n$a = 1;\n', encoding='utf-8', newline='\n')
		(store / '.gitignore').write_text('*\n!*/', encoding='utf-8', newline='\n')
		calls: list[tuple[Path, tuple[str, ...]]] = []
		fake = lambda r, sp: (calls.append((Path(r).resolve(), tuple(sp))), {s: b'<?php\n$a = 1;\n' for s in sp if s.startswith('2.4.8-p1:pub/') or s.startswith('HEAD:lib/')})[1]
		mapper = MagentoMonorepoPathMapper({'magento/framework': 'lib/internal/Magento/Framework', 'magento/module-catalog': 'app/code/Magento/Catalog'})
		with patch.object(MagentoMonorepoPathMapper, 'read_git_blobs', side_effect=fake):
			prov = CleanCoreReferenceProvider(store, config=cfg, monorepo_git_dir=mgit, monorepo_mapper=mapper)
			res = CoreModificationAuditor(store, cfg, reference_provider=prov).audit()
		self.assertEqual((2, 2, 1), (len(calls), res['checked_count'], res['unverified_count']))
		self.assertEqual((mgit.resolve(), store.resolve()), (calls[0][0], calls[1][0]))
		self.assertEqual({f'HEAD:{rels[1]}', f'HEAD:{rels[2]}'}, set(calls[1][1]))
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :mod:`unittest`
	def t17(self) -> None:
		root = self._tmp_root('t17')
		store, cfg = self._seed_monorepo(root)
		mgit = root / 'm2v/.git-cache/magento2.git'
		(mgit / 'refs/heads').mkdir(parents=True, exist_ok=True)
		(mgit / 'refs/heads/2.4-develop').write_text('stale000\n', encoding='utf-8')
		rels = ('pub/get.php', 'lib/internal/Magento/Framework/Image/Adapter/Gd2.php', 'app/code/Magento/Catalog/Model/View/Asset/Image.php')
		for rel in rels:
			(store / rel).write_text('<?php\n$a = 1;\n', encoding='utf-8', newline='\n')
		(store / '.gitignore').write_text('*\n!*/', encoding='utf-8', newline='\n')
		calls: list[tuple[Path, tuple[str, ...]]] = []
		fake = lambda r, sp: (calls.append((Path(r).resolve(), tuple(sp))), {s: (b'<?php\n$a = 1;\n' if s.startswith('HEAD:') else b'<?php\n$stale = 1;\n') for s in sp})[1]
		with patch.object(MagentoMonorepoPathMapper, 'read_git_blobs', side_effect=fake), patch.object(MagentoMonorepoPathMapper, 'from_git_tag', return_value=MagentoMonorepoPathMapper({})) as m_tag:
			prov = CleanCoreReferenceProvider(store, config=cfg, local_versions_root=root / 'm2v')
			res = CoreModificationAuditor(store, cfg, reference_provider=prov).audit()
			one = prov.resolve(rels[0])
		self.assertEqual((1, 0, 3, 'monorepo_head'), (len(calls), m_tag.call_count, res['checked_count'], one['source']))
		self.assertEqual((store.resolve(), {f'HEAD:{r}' for r in rels}), (calls[0][0], set(calls[0][1])))
# 2026-12-28
# "Pre-seed module fixtures for remaining borderline duration tests":
# https://github.com/dmitry-ai/harness/issues/1138
_t3_r = T69._tmp_root('t3')
_t3_dev, _t3_cfg = T69._seed_monorepo(_t3_r / 'dev')
_t3_bad = _t3_r / 'bad_json'
_t3_bad.mkdir(parents=True, exist_ok=True)
(_t3_bad / 'composer.json').write_text('{bad', encoding='utf-8')
T69._T3_FIX = (_t3_dev, _t3_cfg, T69._seed_monorepo(_t3_r / 'ee', composer_doc={'name': 'magento/magento2ee', 'version': '2.4.8-p1'})[0], T69._seed_monorepo(_t3_r / 'm2', composer_doc={'name': 'magento/magento2', 'version': 'v2.4.7'})[0], T69._seed_monorepo(_t3_r / 'other', composer_doc={'name': 'acme/store'})[0], _t3_bad)