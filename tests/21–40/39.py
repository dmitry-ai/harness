# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Common.PhpAstAbiExtractor import PhpAstAbiExtractor
from Df.Apps.Magento.Common.PhpLexer import PhpLexer
from Df.Apps.Magento.Common.ThemeTopologyResolver import ThemeTopologyResolver
from Df.Apps.Magento.Common.WinAdaptationCatalog import WinAdaptationCatalog
from Df.Apps.Magento.Deploy.AffectedThemeSelector import AffectedThemeSelector
from Df.Apps.Magento.Deploy.ComposerBypassEvaluator import ComposerBypassEvaluator
from Df.Apps.Magento.Deploy.DeployGoalResolver import DeployGoalResolver
from Df.Apps.Magento.Deploy.MagentoDeployOrchestrator import MagentoDeployOrchestrator
# 2026-12-27
# "Restore root app core overlays for magento2-base in VendorOverlayRestorer":
# https://github.com/dmitry-ai/harness/issues/1105
from Df.Apps.Magento.Deploy.VendorOverlayRestorer import VendorOverlayRestorer
from Df.Harness.Deploy.EnvironmentRegistry import EnvironmentRegistry
from Df.Harness.Deploy.PayloadWorkspace import PayloadWorkspace
import json
import sys
import tempfile
import unittest
# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
class T39(unittest.TestCase):
	# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		gd2_clean = "<?php\nfunction open($filename){ if ($filename === null || !file_exists($filename)) { return; } }\nfunction v($filename){ if ($url && isset($url['scheme']) && !in_array($url['scheme'], $allowed_schemes)) { return false; } }\n"
		gd2_live = gd2_clean.replace("!in_array($url['scheme'], $allowed_schemes)", "!in_array($url['scheme'], $allowed_schemes)\n\t&& !file_exists($filename)")
		self.assertTrue(WinAdaptationCatalog.matches_canonical_adaptation('vendor/magento/framework/Image/Adapter/Gd2.php', gd2_live, clean_text=gd2_clean))
		val_clean = "<?php\n$realPath = $x;\nforeach ($directories as $directory) {\n\tif ($directory !== null && 0 === strpos($realPath, $directory)) { return true; }\n}\n"
		val_live = "<?php\n$realPath = $x;\n$isWin = 'WIN' === strtoupper(substr(PHP_OS, 0, 3));\nforeach ($directories as $directory) {\n\tif ($directory !== null && 0 === strpos($realPath, !$isWin ? $directory : str_replace('/', DIRECTORY_SEPARATOR, $directory))) { return true; }\n}\n"
		self.assertTrue(WinAdaptationCatalog.matches_canonical_adaptation('vendor/magento/framework/View/Element/Template/File/Validator.php', val_live, clean_text=val_clean))
		img_clean = "<?php\nreturn $this->context->getBaseUrl() . DIRECTORY_SEPARATOR . $this->getImageInfo();\n$path = $this->getModule() . DIRECTORY_SEPARATOR . $this->getMiscPath() . DIRECTORY_SEPARATOR . $this->getFilePath();\nreturn preg_replace('|x|', DIRECTORY_SEPARATOR, $path);\n"
		img_live = "<?php\nreturn $this->context->getBaseUrl() . '/' . $this->getImageInfo();\nreturn \"{$this->getModule()}/{$this->getMiscPath()}\" . $this->getFilePath();\n"
		self.assertTrue(WinAdaptationCatalog.matches_canonical_adaptation('vendor/magento/module-catalog/Model/View/Asset/Image.php', img_live, clean_text=img_clean))
		with tempfile.TemporaryDirectory() as td:
			st = Path(td).resolve()
			prov = SimpleNamespace(read_clean_text=lambda rel: '<?php\n// unrelated\n' if 'pub/get.php' == rel else None)
			res = WinAdaptationCatalog.apply_to_store(st, prov)
			self.assertTrue(('pub/get.php' in res['unmatched']) and (not (st / 'pub/get.php').exists()))
	# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		lib_cj = {'autoload': {'psr-4': {'Mage2pro\\Lib\\': ''}}, 'name': 'mage2pro/lib', 'type': 'library', 'version': '1.0.0'}
		sb = {'installed_packages': {'mage2pro/lib': {'composer_json': lib_cj, 'modules': [], 'version': '1.0.0'}}}
		info = {'deletes': (), 'local_composer_json': {**lib_cj, 'version': '1.0.1'}, 'local_modules': (), 'release_changed_files': ('A.php', 'B.php'), 'released_version': '1.0.1', 'uploads': {'vendor/mage2pro/lib/A.php': b'<?php'}}
		r_inc = ComposerBypassEvaluator.evaluate({'mage2pro/lib': info}, sb)
		self.assertTrue(r_inc['requires_composer'] and any(('incomplete_release_fileset' in x for x in r_inc['reasons'])))
		info_ok = {**info, 'uploads': {'vendor/mage2pro/lib/A.php': b'<?php', 'vendor/mage2pro/lib/B.php': b'<?php'}}
		r_ok = ComposerBypassEvaluator.evaluate({'mage2pro/lib': info_ok}, sb)
		self.assertEqual((False, ('mage2pro/lib:1.0.1',)), (r_ok['requires_composer'], r_ok['deferred_lock_sync']))
		r_cfg = ComposerBypassEvaluator.evaluate({'mage2pro/lib': info_ok}, sb, config_php_changed=True, prior_deferred=('ngp/core:1.0.2',))
		self.assertTrue(r_cfg['requires_composer'] and ('ngp/core:1.0.2' in r_cfg['composer_packages']))
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			ComposerBypassEvaluator.record_deferred_lock_sync(proj, 'production', ('mage2pro/lib:1.0.1',))
			self.assertEqual({'mage2pro/lib': 'mage2pro/lib:1.0.1'}, ComposerBypassEvaluator.load_deferred_lock_sync(proj).get('production'))
			ComposerBypassEvaluator.record_deferred_lock_sync(proj, 'production', (), cleared=True)
			self.assertEqual({}, ComposerBypassEvaluator.load_deferred_lock_sync(proj).get('production', {}))
	# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / 'ꘖ').mkdir()
			env_doc = {'environments': {'production': {'confinement_prefix': '/html', 'kind': 'remote', 'private_repo_ssh_keys': {'Ngp/Core': '~/.ssh/ngp_core'}, 'root_dir': '/html', 'ssh_target': 'u@h'}}, 'schema_version': 1}
			(root / 'ꘖ/environments.json').write_text(json.dumps(env_doc), encoding='utf-8')
			reg = EnvironmentRegistry.load(root)
			self.assertEqual({'ngp/core': '~/.ssh/ngp_core'}, reg.get('production')['private_repo_ssh_keys'])
			env_doc['environments']['production']['private_repo_ssh_keys'] = ['bad']
			(root / 'ꘖ/environments.json').write_text(json.dumps(env_doc), encoding='utf-8')
			with self.assertRaises(ValueError):
				EnvironmentRegistry.load(root)
	# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		s1 = '<?php\nnamespace App;\n#[Route("/v1")]\nclass C {\n\tuse T1, T2 { T1::a insteadof T2; T2::b as protected c; }\n\t#[Inject]\n\tpublic readonly string $id;\n\tprivate int $p = 1;\n\t#[Pure]\n\tpublic function f(#[Sensitive] int $x): void {}\n}\nenum E: string { case A = "a"; }\n'
		self.assertTrue(PhpAstAbiExtractor.diff_abi(s1, s1.replace('/v1', '/v2'))['abi_changed'])
		self.assertTrue(PhpAstAbiExtractor.diff_abi(s1, s1.replace('as protected c', 'as public c'))['abi_changed'])
		self.assertTrue(PhpAstAbiExtractor.diff_abi(s1, s1.replace('string $id', 'int $id'))['abi_changed'])
		self.assertTrue(PhpAstAbiExtractor.diff_abi(s1, s1.replace('case A = "a";', 'case A = "a"; case B = "b";'))['abi_changed'])
		self.assertFalse(PhpAstAbiExtractor.diff_abi(s1, s1.replace('private int $p = 1;', 'private int $p2 = 2;'))['abi_changed'])
		raw_toks = [('T_NAMESPACE', 'namespace'), ('T_WHITESPACE', ' '), ('T_STRING', 'App'), (';', ';'), ('T_CLASS', 'class'), ('T_WHITESPACE', ' '), ('T_STRING', 'X'), ('{', '{'), ('}', '}')]
		abi_inj = PhpAstAbiExtractor.extract_abi(s1, php_tokenizer=lambda _s: PhpLexer.from_php_tokens(raw_toks))
		self.assertEqual(['App\\X'], [t['fqcn'] for t in abi_inj['types']])
	# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		rows = [{'area': 'frontend', 'code': 'Smartwave/porto', 'parent_id': None, 'theme_id': 1}]
		cfgs = [{'path': 'design/theme/theme_id', 'scope': 'default', 'scope_id': 0, 'value': '1'}, {'path': 'dev/js/minify_files', 'scope': 'default', 'scope_id': 0, 'value': '1'}, {'path': 'dev/js/minify_files', 'scope': 'stores', 'scope_id': 1, 'value': '0'}]
		topo = ThemeTopologyResolver.resolve(theme_rows=rows, store_configs=cfgs)
		self.assertFalse(topo['js_minified'])
		csv_p = 'app/design/frontend/Smartwave/porto/Magento_Catalog/i18n/en_GB.csv'
		self.assertTrue(AffectedThemeSelector.select(topo, (csv_p,))['requires_static'])
		self.assertFalse(AffectedThemeSelector.select(topo, (csv_p,), i18n_js_impact={csv_p: False})['requires_static'])
		self.assertEqual((True, False), (AffectedThemeSelector.classify_i18n_js_impact(('Add to Cart',), ("$t('Add to Cart')",)), AffectedThemeSelector.classify_i18n_js_impact(('Order Saved',), ("$t('Add to Cart')",))))
		g_test = DeployGoalResolver.resolve({'files': {}, 'installed_packages': {}, 'topology': topo}, {'vendor/ngp/core/Test/Unit/FooTest.php': b'<?php\nclass FooTest {}\n'}, ())
		self.assertEqual((False, False, False, False), (g_test.di, g_test.upgrade, g_test.maintenance, g_test.opcache_reset))
		g_cfg = DeployGoalResolver.resolve({'files': {}, 'installed_packages': {}, 'topology': topo}, {'app/etc/config.php': b'<?php return [];\n'}, ())
		self.assertTrue(g_cfg.di and g_cfg.upgrade and g_cfg.maintenance)
	# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		lib_cj = {'name': 'mage2pro/lib', 'type': 'library', 'version': '1.0.0'}
		sb = {'installed_packages': {'mage2pro/lib': {'composer_json': lib_cj, 'modules': [], 'version': '1.0.0'}}}
		info2 = {'deletes': (), 'local_composer_json': {**lib_cj, 'version': '1.0.2'}, 'local_modules': (), 'released_version': '1.0.2', 'uploads': {'vendor/mage2pro/lib/A.php': b'<?php'}}
		r_drain = ComposerBypassEvaluator.evaluate({'mage2pro/lib': info2}, sb, root_composer_changed=True, prior_deferred=('mage2pro/lib:1.0.1', 'ngp/core:1.0.0'))
		self.assertEqual((True, ('mage2pro/lib:1.0.2', 'ngp/core:1.0.0'), ()), (r_drain['requires_composer'], r_drain['composer_packages'], r_drain['deferred_lock_sync']))
		with tempfile.TemporaryDirectory() as td:
			with self.assertRaises(ValueError):
				ComposerBypassEvaluator.record_deferred_lock_sync(Path(td), '', ('a/b:1.0.0',))
		rows = [{'area': 'frontend', 'code': 'M/l', 'parent_id': None, 'theme_id': 1}]
		cfgs = [{'path': 'dev/js/minify_files', 'scope': 'default', 'scope_id': 0, 'value': '1'}, {'path': 'dev/js/minify_files', 'scope': 'stores', 'scope_id': 1, 'value': '0'}, {'path': 'dev/css/minify_files', 'scope': 'bogus_scope', 'scope_id': 0, 'value': '1'}]
		st_two = [{'is_active': 1, 'store_id': 1, 'website_id': 1}, {'is_active': 1, 'store_id': 2, 'website_id': 1}]
		st_inact = [{'is_active': 0, 'store_id': 1, 'website_id': 1}, {'is_active': 1, 'store_id': 2, 'website_id': 1}]
		self.assertEqual((True, False), (ThemeTopologyResolver.resolve(theme_rows=rows, store_configs=cfgs, stores=st_two)['js_minified'], ThemeTopologyResolver.resolve(theme_rows=rows, store_configs=cfgs, stores=st_two)['css_minified']))
		self.assertTrue(ThemeTopologyResolver.resolve(theme_rows=rows, store_configs=cfgs, stores=st_inact)['js_minified'])
	# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		toks = PhpLexer.from_php_tokens([('T_CLASS', 'class'), ('T_STRING', 'M'), ('{', '{'), ('T_PUBLIC', 'public'), ('T_FUNCTION', 'function'), ('T_STRING', 'a'), ('(', '('), (')', ')'), ('{', '{'), ('T_VARIABLE', '$x'), ('=', '='), ('"', '"'), ('T_DOLLAR_OPEN_CURLY_BRACES', '${'), ('T_STRING_VARNAME', 'v'), ('}', '}'), ('T_ENCAPSED_AND_WHITESPACE', '}'), ('"', '"'), (';', ';'), ('}', '}'), ('T_PUBLIC', 'public'), ('T_FUNCTION', 'function'), ('T_STRING', 'b'), ('(', '('), (')', ')'), ('{', '{'), ('}', '}'), ('}', '}')])
		self.assertEqual(['a', 'b'], [m['name'] for m in PhpAstAbiExtractor.extract_abi('', php_tokenizer=lambda _s: (toks, False))['types'][0]['methods']])
		mp = '<?php\nclass P { public int $a = 1, $b = 2; }\n'
		self.assertTrue(PhpAstAbiExtractor.diff_abi(mp, mp.replace('$b = 2', '$c = 2'))['abi_changed'])
		attr_doc = '<?php\nnamespace A;\n#[AllowDynamicProperties]\n/** @api @method int foo() */\ninterface SvcInterface {}\n'
		self.assertTrue(PhpAstAbiExtractor.diff_abi(attr_doc, attr_doc.replace('int foo()', 'string foo()'), rel_path='Api/SvcInterface.php')['abi_changed'])
		leak = '<?php\n#[Deprecated]\nfunction h() {}\nclass Clean {}\n'
		self.assertEqual([], PhpAstAbiExtractor.extract_abi(leak)['types'][0]['attrs'])
		fb = PhpAstAbiExtractor.extract_abi('<?php class Ok {}', php_tokenizer=lambda _s: (_ for _ in ()).throw(FileNotFoundError('no php')))
		self.assertEqual((['Ok'], False), ([t['fqcn'] for t in fb['types']], fb['parse_incomplete']))
		self.assertTrue(PhpAstAbiExtractor.extract_abi('<?php class Ok {}', php_tokenizer=lambda _s: ([], True))['parse_incomplete'])
		via = PhpLexer.tokenize_via_php_bin('<?php class Z {}', runner_fn=lambda a, **k: SimpleNamespace(returncode=0, stdout=json.dumps([['T_CLASS', 'class'], ['T_STRING', 'Z'], ['{', '{'], ['}', '}']]), stderr=''))
		self.assertEqual([('ID', 'class'), ('ID', 'Z'), ('OP', '{'), ('OP', '}')], via[0])
		self.assertEqual([('ID', 'App'), ('NS', '\\'), ('ID', 'Sub')], PhpLexer.from_php_tokens([('T_NAME_QUALIFIED', 'App\\Sub')]))
	# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		self.assertTrue(AffectedThemeSelector.classify_i18n_js_impact(('Place Order',), ('<span translate="\'Place Order\'"></span>',)))
		self.assertTrue(AffectedThemeSelector.classify_i18n_js_impact(("Don't forget",), ('$t("Don\'t forget")',)))
		self.assertTrue(AffectedThemeSelector.classify_i18n_js_impact(("You're ready",), ("mage.translate('You\\'re ready')",)))
		topo = ThemeTopologyResolver.resolve(theme_rows=[{'area': 'frontend', 'code': 'M/l', 'parent_id': None, 'theme_id': 1}], store_configs=[{'path': 'design/theme/theme_id', 'scope': 'default', 'scope_id': 0, 'value': '1'}])
		csv_p = 'app/design/frontend/M/l/i18n/en_US.csv'
		g_php_i18n = DeployGoalResolver.resolve({'files': {}, 'installed_packages': {}, 'topology': topo}, {csv_p: b'"A","B"\n'}, (), i18n_js_impact={csv_p: False})
		self.assertEqual((False, ('block_html', 'full_page', 'translate')), (g_php_i18n.static, g_php_i18n.cache))
		g_test_fe = DeployGoalResolver.resolve({'files': {}, 'installed_packages': {}, 'topology': topo}, {'vendor/ngp/core/Test/Unit/view/frontend/web/x.js': b'x', 'vendor/ngp/core/Test/Unit/i18n/en_US.csv': b'"A","B"\n'}, ())
		self.assertEqual((False, False), (g_test_fe.static, g_test_fe.maintenance))
	# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		seen: list[tuple[list[str], dict[str, object]]] = []
		# @used-by :meth:`T39.t9()`
		def _cap(argv: list[str], **kw: object) -> SimpleNamespace:
			seen.append((argv, kw))
			return SimpleNamespace(returncode=0, stdout='{"parse_error":true}', stderr='')
		self.assertEqual(([], True), PhpLexer.tokenize_via_php_bin('<?php /* bad', runner_fn=_cap))
		# 2026-12-30
		# "Extract PhpLexer tokenizer PHP blob into lexer_tokenize.php":
		# https://github.com/dmitry-ai/harness/issues/1365
		# 2027-01-01
		# "Refactor lexer_tokenize.php into LexerTokenizer class":
		# https://github.com/dmitry-ai/harness/issues/1648
		expected_php = (Path(__file__).resolve().parents[2] / 'scripts/Df/Apps/Magento/Php/LexerTokenizer.php').resolve()
		self.assertTrue('utf-8' == seen[0][1].get('encoding') and expected_php.is_file() and ['php', str(expected_php)] == seen[0][0])
		with self.assertRaises(ValueError):
			PhpLexer.tokenize_via_php_bin('<?php class A {}', runner_fn=lambda a, **k: SimpleNamespace(returncode=0, stdout='', stderr=''))
		self.assertEqual(([], True), PhpLexer.tokenize_via_php_bin('<?php', runner_fn=lambda a, **k: SimpleNamespace(returncode=0, stdout=json.dumps([['T_BAD_CHARACTER', '@']]), stderr='')))
		to_cls = getattr(sys.modules['subprocess'], 'TimeoutExpired')
		fb_to = PhpAstAbiExtractor.extract_abi('<?php class To {}', php_tokenizer=lambda _s: (_ for _ in ()).throw(to_cls(['php'], 15)))
		self.assertEqual((['To'], False), ([t['fqcn'] for t in fb_to['types']], fb_to['parse_incomplete']))
		self.assertTrue(AffectedThemeSelector.classify_i18n_js_impact(('Place Order',), ("$t(\n  'Place Order'\n)",)))
	# 2026-12-27
	# "Enforce complete owned module release filesets in Composer bypass":
	# https://github.com/dmitry-ai/harness/issues/1100
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			self.assertEqual((), ComposerBypassEvaluator.resolve_release_changed_files(repo, '1.0.0', '1.0.0'))
			self.assertIsNone(ComposerBypassEvaluator.resolve_release_changed_files(repo, '1.0.0', '1.0.1'))
			self.assertEqual(('A.php', 'view/frontend/web/js/c.js'), ComposerBypassEvaluator.resolve_release_changed_files(repo, '1.0.0', '1.0.1', diff_fn=lambda _r, _b: ('./A.php', 'view\\frontend\\web\\js\\c.js')))
			self.assertIsNone(ComposerBypassEvaluator.resolve_release_changed_files(repo, '1.0.0', '1.0.1', diff_fn=lambda _r, _b: None))
			(repo / '.git').mkdir()
			fake_git = lambda _r, *a, **_kw: 'sha\n' if ('rev-parse', '--verify', 'refs/tags/v1.0.0') == a else ('A.php\x00composer.json\x00' if ('-c', 'core.quotepath=false', 'diff', '--no-renames', '--name-only', '-z', 'refs/tags/v1.0.0..HEAD') == a else None)
			with patch('Df.Apps.Magento.Deploy.ComposerBypassEvaluator.df_git_read_text', side_effect=fake_git):
				self.assertEqual(('A.php', 'composer.json'), ComposerBypassEvaluator.resolve_release_changed_files(repo, '1.0.0', '1.0.1'))
		cj = {'name': 'ngp/core', 'type': 'magento2-module', 'version': '1.0.0'}
		sb = {'installed_packages': {'ngp/core': {'composer_json': cj, 'modules': ['Ngp_Core'], 'version': '1.0.0'}}}
		base_i = {'deletes': (), 'local_composer_json': {**cj, 'version': '1.0.1'}, 'local_modules': ('Ngp_Core',), 'released_version': '1.0.1', 'uploads': {'vendor/ngp/core/A.php': b'<?php'}}
		r_none = ComposerBypassEvaluator.evaluate({'ngp/core': {**base_i, 'release_changed_files': None}}, sb)
		r_miss = ComposerBypassEvaluator.evaluate({'ngp/core': base_i}, sb)
		self.assertTrue(r_none['requires_composer'] and any(('incomplete_release_fileset' in x for x in r_none['reasons'])))
		self.assertTrue(r_miss['requires_composer'] and any(('incomplete_release_fileset' in x for x in r_miss['reasons'])))
	# 2026-12-27
	# "Enforce complete owned module release filesets in Composer bypass":
	# https://github.com/dmitry-ai/harness/issues/1100
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			store = self._seed_owned_store(root)
			ws = PayloadWorkspace.load(root, PayloadWorkspace.stage_files(root / 'st', {'vendor/ngp/core/A.php': b'<?php\n'}))
			pref = {'core_version': '2.4.7-p4', 'errors': [], 'files': {}, 'installed_packages': {'ngp/core': {'composer_json': {'name': 'ngp/core', 'type': 'magento2-module', 'version': '0.1.6'}, 'modules': ['Ngp_Core'], 'version': '0.1.6'}}, 'topology': ThemeTopologyResolver.resolve()}
			orch = MagentoDeployOrchestrator(root, store_root=store, config=MagentoProjectConfig.load(root), git_blob_fn=lambda _r, _p: None)
			env, ctx = (orch.registry.get('production'), {'dry_run': True, 'provenance': {'releases': {'ngp/core': {'version': '0.1.7'}}, 'touched_owned': ['ngp/core']}, 'run_id': 'r1'})
			with patch.object(ComposerBypassEvaluator, 'resolve_release_changed_files', return_value=('A.php', 'view/frontend/web/js/carousel.js')):
				p_part = orch._build_execution_plan(env, ws, pref, ctx)
			with patch.object(ComposerBypassEvaluator, 'resolve_release_changed_files', return_value=None):
				p_unres = orch._build_execution_plan(env, ws, pref, ctx)
			with patch.object(ComposerBypassEvaluator, 'resolve_release_changed_files', return_value=('A.php',)):
				p_ok = orch._build_execution_plan(env, ws, pref, ctx)
			self.assertEqual(('GuardedMaintenancePlan', 'GuardedMaintenancePlan', 'HotOverlayPlan'), (p_part['strategy'], p_unres['strategy'], p_ok['strategy']))
			self.assertTrue(any(('incomplete_release_fileset' in x for x in p_part['goal']['reasons'])) and any(('incomplete_release_fileset' in x for x in p_unres['goal']['reasons'])))
	# 2026-12-27
	# "Enforce complete owned module release filesets in Composer bypass":
	# https://github.com/dmitry-ai/harness/issues/1100
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			(repo / '.git').mkdir()
			diff_args = ('-c', 'core.quotepath=false', 'diff', '--no-renames', '--name-only', '-z', 'refs/tags/1.0.0..HEAD')
			fake_git = lambda _r, *a, **_kw: 'sha\n' if ('rev-parse', '--verify', 'refs/tags/1.0.0') == a else ('Old.php\x00New.php\x00i18n/тест.csv\x00' if diff_args == a else None)
			with patch('Df.Apps.Magento.Deploy.ComposerBypassEvaluator.df_git_read_text', side_effect=fake_git):
				self.assertEqual(('New.php', 'Old.php', 'i18n/тест.csv'), ComposerBypassEvaluator.resolve_release_changed_files(repo, '1.0.0', '1.0.1'))
		cj = {'name': 'ngp/core', 'type': 'magento2-module', 'version': '1.0.0'}
		sb = {'installed_packages': {'ngp/core': {'composer_json': cj, 'modules': ['Ngp_Core'], 'version': '1.0.0'}}}
		base_i = {'deletes': (), 'local_composer_json': {**cj, 'version': '1.0.1'}, 'local_modules': ('Ngp_Core',), 'release_changed_files': ('New.php', 'Old.php'), 'released_version': '1.0.1', 'uploads': {'vendor/ngp/core/New.php': b'<?php'}}
		r_miss = ComposerBypassEvaluator.evaluate({'ngp/core': base_i}, sb)
		r_ok = ComposerBypassEvaluator.evaluate({'ngp/core': {**base_i, 'deletes': ('vendor/ngp/core/Old.php',)}}, sb)
		self.assertTrue(r_miss['requires_composer'] and any(('incomplete_release_fileset' in x for x in r_miss['reasons'])) and (not r_ok['requires_composer']))
	# 2026-12-27
	# "Restore root app core overlays for magento2-base in VendorOverlayRestorer":
	# https://github.com/dmitry-ai/harness/issues/1105
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			store = self._seed_owned_store(root)
			rels = ('app/bootstrap.php', 'app/etc/di.xml', 'app/etc/config.php', 'app/etc/env.php', 'app/etc/env.php.bak', 'app/etc/env.local.php', 'app/code/Acme/Mod/A.php', 'app/design/frontend/Acme/t/theme.xml', 'app/i18n/acme/en_US/en_US.csv', 'pub/get.php')
			for rel in rels:
				fp = store / rel
				fp.parent.mkdir(parents=True, exist_ok=True)
				fp.write_text('x\n', encoding='utf-8')
			gi = ('*\n!*/\n' + '\n'.join((f'!/{r}' for r in rels)) + '\n').encode('utf-8')
			cfg = MagentoProjectConfig.load(root)
			ov = VendorOverlayRestorer.list_whitelisted_overlays(store, cfg, git_blob_fn=lambda _r, p: gi if '.gitignore' == p else None)
			self.assertEqual(('app/bootstrap.php', 'app/etc/di.xml', 'pub/get.php'), ov)
			self.assertEqual(ov, VendorOverlayRestorer.filter_overlays_for_remote(ov, touched_packages=('magento/magento2-base',)))
			self.assertEqual((), VendorOverlayRestorer.filter_overlays_for_remote(ov, touched_packages=('ngp/core',)))
	# 2026-12-27
	# "Restore root app core overlays for magento2-base in VendorOverlayRestorer":
	# https://github.com/dmitry-ai/harness/issues/1105
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		root = Path(__file__).resolve().parent
		rels = ('app/.env', 'app/composer.lock', 'app/custom.php', 'app/env.php.bak', 'app/etc/.env.prod', 'app/etc/auth.json', 'app/etc/cert.pem', 'app/etc/composer.phar', 'app/etc/config.local.php', 'app/etc/config.php.bak', 'app/etc/di.xml.bak', 'app/etc/k.key', 'app/etc/registration_globlist.php', 'app/functions.php')
		gi = ('*\n!*/\n' + '\n'.join((f'!/{r}' for r in rels)) + '\n').encode('utf-8')
		cfg = MagentoProjectConfig(root, root / 'cfg.json', 'main', {'ngp/core': 'dedicated'}, {})
		ov = VendorOverlayRestorer.list_whitelisted_overlays(root, cfg, extra_uploads=rels, git_blob_fn=lambda _r, p: gi if '.gitignore' == p else None)
		self.assertEqual(('app/etc/registration_globlist.php', 'app/functions.php'), ov)
		self.assertEqual(ov, VendorOverlayRestorer.filter_overlays_for_remote(ov, touched_packages=('magento/magento2-base',)))
	# 2026-12-27
	# "Enforce complete owned module release filesets in Composer bypass":
	# https://github.com/dmitry-ai/harness/issues/1100
	# @used-by :meth:`T39.t11()`
	# @used-by :meth:`T39.t13()`
	@staticmethod
	def _seed_owned_store(root: Path) -> Path:
		store = root / 'store'
		for d in (root / 'ꘖ/apps/magento', store / 'vendor/ngp/core/etc'):
			d.mkdir(parents=True, exist_ok=True)
		(root / 'ꘖ/apps/magento/config.json').write_text(json.dumps({'default_branch': 'main', 'owned_modules': {'ngp/core': {'scope': 'dedicated'}}, 'schema_version': 1}), encoding='utf-8')
		(root / 'ꘖ/environments.json').write_text(json.dumps({'environments': {'local': {'kind': 'local', 'root_dir': store.as_posix(), 'url': 'http://localhost/'}, 'production': {'confinement_prefix': '/srv/app', 'kind': 'remote', 'root_dir': '/srv/app/html', 'ssh_target': 'u@h'}}, 'schema_version': 1}), encoding='utf-8')
		(store / 'vendor/ngp/core/composer.json').write_text(json.dumps({'name': 'ngp/core', 'type': 'magento2-module', 'version': '0.1.7'}), encoding='utf-8')
		(store / 'vendor/ngp/core/etc/module.xml').write_text('<config><module name="Ngp_Core"/></config>', encoding='utf-8')
		return store