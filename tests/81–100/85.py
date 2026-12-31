# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
# 2026-12-31
# "Write synchronized PHP Xref files atomically via dfh_replace_bytes":
# https://github.com/dmitry-ai/harness/issues/1457
from Df.Harness.Config.AtomicWriter import AtomicWriter
from Df.Harness.Gate.XrefChecker import XrefChecker
from Df.Harness.Gate.XrefWorktreeGate import XrefWorktreeGate
from Df.Harness.Xref.Engine import Engine
from Df.Harness.Xref.Php.Syncer import Syncer as PhpSyncer
from Df.Harness.lib import cli_registry_defs
import tempfile
import unittest
# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
class T85(unittest.TestCase):
	# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		ok_php = "<?php\nnamespace Df\\Payment\\Test;\nfinal class Method {\n\t/** 2026-12-27 @test */\n\tfunction t00():void {}\n\t/**\n\t * @test\n\t */\n\tfunction t01():void {\n\t\t$x = new class { protected function amountLimits() {return null;} };\n\t}\n\t/**\n\t * @override\n\t * @see \\Df\\Core\\TestCase::setUp()\n\t * @used-by \\PHPUnit\\Framework\\TestCase::runBare()\n\t */\n\tprotected function setUp():void {}\n}"
		self.assertEqual([], PhpSyncer.check_file_local('Payment/Test/Method.php', ok_php, strict_existing=True))
		miss_ub = "<?php\nfinal class Foo {\n\tfunction helper():int {return 1;}\n}"
		self.assertTrue(any(('missing @used-by' in e for e in PhpSyncer.check_file_local('Foo.php', miss_ub, strict_existing=True))))
		ov_no_ub = "<?php\nfinal class Sub {\n\t/**\n\t * @override\n\t * @see \\Base::setUp()\n\t */\n\tprotected function setUp():void {}\n}"
		self.assertTrue(any(('missing @used-by' in e for e in PhpSyncer.check_file_local('Sub.php', ov_no_ub, strict_existing=True))))
		php8_ov = "<?php\nfinal class Sub8 {\n\t#[\\Override]\n\tprotected function run():void {}\n}"
		errs8 = PhpSyncer.check_file_local('Sub8.php', php8_ov, strict_existing=True)
		self.assertTrue(any(('missing @see' in e for e in errs8)) and any(('missing @used-by' in e for e in errs8)), errs8)
	# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		base = "<?php\nfinal class Legacy {\n\t/** @used-by \\App::run() */\n\tfunction documented():int {return 1;}\n\tfunction legacyHelper():int {return 2;}\n}"
		edited_ok = base.replace('return 2;', 'return 3;')
		self.assertEqual([], XrefChecker('Model/Legacy.php', edited_ok, baseline_source=base).check())
		added_bad = base[:-1] + "\n\tfunction added():int {return 4;}\n}"
		self.assertTrue(any(('Legacy.added' in e and 'missing @used-by' in e for e in XrefChecker('Model/Legacy.php', added_bad, baseline_source=base).check())))
		ov_base = "<?php\nfinal class LegOv {\n\t/**\n\t * @override\n\t * @see \\Base::setUp()\n\t */\n\tprotected function setUp():void {}\n}"
		# 2026-12-27
		# "Ratchet untouched legacy override methods in Xref check_file_local":
		# https://github.com/dmitry-ai/harness/issues/1118
		ov_edit = ov_base.replace('{}', '{$x = 1;}')
		self.assertTrue(any(('missing @used-by' in e for e in XrefChecker('Test/LegOv.php', ov_edit, baseline_source=ov_base).check())))
		self.assertEqual([], XrefChecker('Test/LegOv.php', ov_base, baseline_source=ov_base).check())
	# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		# 2026-12-30
		# "Validate non-PHP @used-by paths and plugin @see entries in PHP Xref Syncer":
		# https://github.com/dmitry-ai/harness/issues/1388
		src = "<?php\nfinal class Svc {\n\t/**\n\t * 2026-12-27 Note.\n\t * @used-by vendor/acme/mod/view/frontend/a.phtml\n\t * @used-by \\Df\\Core\\Runner::go()\n\t */\n\tprivate static function calc():int {return 1;}\n\t/** @used-by \\App::main() */\n\tstatic function run():int {return self::calc();}\n}"
		updated = PhpSyncer.sync_source('svc.php', src)
		self.assertFalse(updated.endswith('\n'))
		ub_lines = [ln.strip() for ln in updated.splitlines() if '@used-by' in ln and 'App::main' not in ln]
		self.assertEqual(['* @used-by self::run()', '* @used-by \\Df\\Core\\Runner::go()', '* @used-by vendor/acme/mod/view/frontend/a.phtml'], ub_lines)
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / 'svc.php').write_text(src, encoding='utf-8')
			self.assertEqual(['svc.php'], PhpSyncer(root).sync(apply=True)['changed_files'])
			self.assertEqual([], PhpSyncer(root).sync(apply=False)['changed_files'])
	# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		self.assertTrue({'generated', 'pub', 'var', 'vendor'}.issubset(XrefChecker.SKIP_PARTS))
		self.assertEqual('php', XrefChecker.lang_for_rel('Payment/Method.php'))
		self.assertEqual('php', XrefChecker.lang_for_rel('view/a.phtml'))
		self.assertIsNone(XrefChecker.lang_for_rel('vendor/mage2pro/core/Method.php'))
		self.assertIsNone(XrefChecker.lang_for_rel('generated/code/Foo.php'))
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			for rel in ('vendor/a/B.php', 'generated/C.php', 'var/D.php', 'pub/E.php'):
				fp = root / rel
				fp.parent.mkdir(parents=True)
				fp.write_text('<?php\nfunction bad() {}\n', encoding='utf-8')
			(root / 'ok.php').write_text('<?php\n/** @used-by \\App::go() */\nfunction ok():void {}\n', encoding='utf-8')
			self.assertFalse(XrefChecker.is_repo_lang_synced(root, 'php', set()))
			rep = PhpSyncer.check_repo(root)
			self.assertEqual((True, 1, 0), (rep['valid'], rep['file_count'], rep['issue_count']))
			ov = PhpSyncer.check_repo(root, overrides_map={'ok.php': '<?php\nfunction ok():void {}\n'})
			self.assertFalse(ov['valid'])
	# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / 'demo.php').write_text('<?php\n/** @used-by \\Main::run() */\nfunction helper():int {return 1;}\n', encoding='utf-8')
			self.assertTrue(Engine(root).check(lang='php')['valid'])
			self.assertTrue(Engine.sync_repo(root, lang='php', apply=False)['valid'])
			seen: list[str] = []
			with patch('Df.Harness.Gate.XrefWorktreeGate.df_git_read_text', return_value='scripts/Df/Harness/Xref/Php/Syncer.py\n'), patch.object(XrefChecker, 'is_governed_repo', return_value=True), patch.object(XrefChecker, 'is_repo_lang_synced', return_value=True), patch.object(XrefChecker, 'run_repo_check', side_effect=lambda _r, *, lang, **_kw: seen.append(lang) or {'issues': []}):
				self.assertEqual([], XrefWorktreeGate(root, 'main').verify())
			self.assertEqual(sorted(XrefChecker.LANG_EXTS), seen)
		cli_registry_defs.dfh_ensure_builtin_plugins('xref-check')
		for cmd in ('xref-check', 'xref-sync'):
			lang_spec = dict(cli_registry_defs.REGISTRY[cmd]['specs'])['--lang']
			self.assertIn('php', lang_spec['choices'])
	# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		trail_var = "<?php\n/** @used-by \\App::cls() */\nfinal class Box {\n\tprivate $_x; /** @var string */\n\tfunction run():void {}\n}"
		self.assertTrue(any(('Box.run' in e and 'missing @used-by' in e for e in PhpSyncer.check_file_local('Box.php', trail_var, strict_existing=True))))
		blank_sep = "<?php\n/** @used-by \\App::cls() */\n\nfunction orphan():void {}\n"
		self.assertTrue(any(('orphan' in e for e in PhpSyncer.check_file_local('O.php', blank_sep, strict_existing=True))))
		# 2026-12-30
		# "Validate non-PHP @used-by paths and plugin @see entries in PHP Xref Syncer":
		# https://github.com/dmitry-ai/harness/issues/1388
		coloc = "<?php\nfinal class C {\n\t/** 2026-12-27 @override @see \\Base::run() @used-by \\App::go() */\n\tfunction run():void {}\n\t/**\n\t * @used-by \\Df\\Core\\Runner::go()\n\t * @used-by vendor/acme/mod/view/a.phtml\n\t * @used-by df_helper()\n\t */\n\tprivate static function calc():int {return 1;}\n\t/** @used-by \\App::main() */\n\tstatic function go():int {return self::calc();}\n}"
		synced = PhpSyncer.sync_source('C.php', coloc)
		self.assertEqual([], PhpSyncer.check_file_local('C.php', synced, strict_existing=True))
		self.assertIn('2026-12-27 @override @see \\Base::run()', synced)
		calc_ub = [ln.strip() for ln in synced.splitlines() if ln.strip().startswith('* @used-by')]
		self.assertEqual(['* @used-by self::go()', '* @used-by df_helper()', '* @used-by \\Df\\Core\\Runner::go()', '* @used-by vendor/acme/mod/view/a.phtml'], calc_ub)
	# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / 'vendor/pkg').mkdir(parents=True)
			(root / 'vendor/pkg/Bad.php').write_text('<?php\nfunction bad() {}\n', encoding='utf-8')
			(root / 'ok.php').write_text('<?php\n/** @used-by \\App::go() */\nfunction ok():void {}\n', encoding='utf-8')
			r_skip = PhpSyncer.check_repo(root, files=['vendor/pkg/Bad.php'])
			self.assertEqual((True, 0, 0), (r_skip['valid'], r_skip['file_count'], r_skip['issue_count']))
			r_del = PhpSyncer.check_repo(root, files=['ok.php'], overrides_map={'./ok.php': None})
			self.assertEqual((True, 0, 0), (r_del['valid'], r_del['file_count'], r_del['issue_count']))
			r_ov = PhpSyncer.check_repo(root, overrides_map={'.\\sub\\new.php': '<?php\nfunction f():void {}\n'})
			self.assertEqual((False, 2, 1), (r_ov['valid'], r_ov['file_count'], r_ov['issue_count']))
	# 2026-12-27
	# "Ratchet untouched legacy override methods in Xref check_file_local":
	# https://github.com/dmitry-ai/harness/issues/1118
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		base = "<?php\nfinal class Method {\n\t/**\n\t * @override\n\t * @see \\I::accept()\n\t */\n\tfunction accept():bool {return true;}\n\t/**\n\t * @override\n\t * @see \\I::set()\n\t * @used-by \\App::go()\n\t */\n\tfunction set():void {$this->a = 1;}\n}"
		edit_other = base.replace('$this->a = 1;', '$this->a = 2;\n\t\t$this->b = 3;')
		self.assertEqual([], PhpSyncer.check_file_local('Payment/Method.php', edit_other, baseline_source=base, strict_existing=False))
		edit_ov = base.replace('return true;', 'return false;')
		errs_ov = PhpSyncer.check_file_local('Payment/Method.php', edit_ov, baseline_source=base, strict_existing=False)
		self.assertEqual(1, len(errs_ov), errs_ov)
		self.assertIn('Method.accept missing @used-by', errs_ov[0])
		errs_strict = PhpSyncer.check_file_local('Payment/Method.php', edit_other, baseline_source=base, strict_existing=True)
		self.assertEqual(1, len(errs_strict), errs_strict)
		self.assertIn('Method.accept missing @used-by', errs_strict[0])
	# 2026-12-30
	# "Validate non-PHP @used-by paths and plugin @see entries in PHP Xref Syncer":
	# https://github.com/dmitry-ai/harness/issues/1388
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		ok_plugin = self._php('final class Image {\n\t/** @see \\Magento\\Catalog\\Model\\ResourceModel\\Product\\Image::getRelatedWebsiteIds() */\n\tfunction afterGetRelatedWebsiteIds(Sb $sb, array $r):array {return $r;}\n}')
		bad_di = self._php('/** @used-by Catalog/etc/di.xml */\nfinal class Image {\n\t/** @used-by Catalog/etc/di.xml */\n\tfunction afterRun(Sb $sb):void {}\n}')
		ok_urls = self._php('final class B {\n\t/**\n\t * @used-by https://github.com/mage2pro/core/blob/2.3.3/Checkout/view/frontend/layout/checkout_index_index.xml#L13\n\t * @used-by vendor/cabinetsbay/catalog/view/frontend/templates/view.phtml\n\t * @used-by app/design/frontend/Acme/default/templates/a.phtml\n\t */\n\tfunction render():string {return "";}\n}')
		self.assertEqual([], PhpSyncer.check_file_local('Catalog/Plugin/Model/Image.php', ok_plugin, strict_existing=True))
		errs_di = PhpSyncer.check_file_local('Catalog/Plugin/Model/Image.php', bad_di, strict_existing=True)
		self.assertEqual(2, len(errs_di), errs_di)
		self.assertTrue(all(('Catalog/etc/di.xml' in e for e in errs_di)))
		self.assertEqual([], PhpSyncer.check_file_local('Checkout/B.php', ok_urls, strict_existing=True))
		self.assertEqual([], PhpSyncer.check_file_local('Catalog/Plugin/Model/Image.php', bad_di, baseline_source=bad_di, strict_existing=False))
	# 2026-12-30
	# "Validate non-PHP @used-by paths and plugin @see entries in PHP Xref Syncer":
	# https://github.com/dmitry-ai/harness/issues/1388
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		ok_non_doc = self._php("final class X {\n\t// @used-by Catalog/etc/di.xml\n\t/* @used-by Catalog/etc/di.xml */\n\t/** @used-by \\App::go() */\n\tfunction f():string {return 'x @used-by Catalog/etc/di.xml';}\n}")
		ok_store = self._php('final class X {\n\t/** @used-by example.com: vendor/acme/mod/view/a.phtml */\n\tfunction f():void {}\n}')
		bad_prefixed = self._php('final class X {\n\t/** @used-by see Catalog/etc/di.xml */ // note\n\tfunction f():void {}\n}')
		bad_dfe = self._php('final class X {\n\t/** @used-by Dfe_Foo/etc/di.xml */\n\tfunction f():void {}\n}')
		bad_no_line = self._php('final class X {\n\t/** @used-by https://github.com/mage2pro/core/blob/2.3.3/a/b.csv */\n\tfunction f():void {}\n}')
		bad_plugin_di = self._php('final class P {\n\t/** @see \\Foo::bar()\n\t * @used-by vendor/mage2pro/core/Catalog/etc/di.xml\n\t */\n\tfunction afterBar(Sb $sb):void {}\n}')
		bad_free = self._php('/** @see \\Foo::bar() */\nfunction beforeRun():void {}')
		self.assertEqual([], PhpSyncer.check_file_local('Catalog/X.php', ok_non_doc, strict_existing=True))
		self.assertEqual([], PhpSyncer.check_file_local('Catalog/X.php', ok_store, strict_existing=True))
		errs_p = PhpSyncer.check_file_local('Catalog/X.php', bad_prefixed, strict_existing=True)
		self.assertTrue(any(('see Catalog/etc/di.xml' in e and '// note' not in e for e in errs_p)), errs_p)
		self.assertTrue(PhpSyncer.check_file_local('Catalog/X.php', bad_dfe, strict_existing=True))
		self.assertTrue(PhpSyncer.check_file_local('Catalog/X.php', bad_no_line, strict_existing=True))
		self.assertTrue(PhpSyncer.check_file_local('Catalog/Plugin/P.php', bad_plugin_di, strict_existing=True))
		errs_f = PhpSyncer.check_file_local('Catalog/Plugin/Free.php', bad_free, strict_existing=True)
		self.assertTrue(any(('missing @used-by' in e for e in errs_f)), errs_f)
	# 2026-12-30
	# "Validate non-PHP @used-by paths and plugin @see entries in PHP Xref Syncer":
	# https://github.com/dmitry-ai/harness/issues/1388
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		ok_empty = self._php('/**/\n// @used-by Catalog/etc/di.xml\n/** @used-by \\App::go() */\nfunction f():void {}')
		ok_docs = self._php('final class X {\n\t/** @see https://devdocs.magento.com/guides/v2.4/extension-dev-guide/plugins.html\n\t * @see \\Foo::bar() via di.xml\n\t * @used-by \\App::go()\n\t */\n\tfunction f():void {}\n}')
		bad_see_bare = self._php('final class X {\n\t/** @see Catalog/etc/di.xml\n\t * @used-by \\App::go()\n\t */\n\tfunction f():void {}\n}')
		self.assertEqual([], PhpSyncer.check_file_local('Catalog/X.php', ok_empty, strict_existing=True))
		self.assertEqual([], PhpSyncer.check_file_local('Catalog/X.php', ok_docs, strict_existing=True))
		self.assertTrue(PhpSyncer.check_file_local('Catalog/X.php', bad_see_bare, strict_existing=True))
	# 2026-12-31
	# "Write synchronized PHP Xref files atomically via dfh_replace_bytes":
	# https://github.com/dmitry-ai/harness/issues/1457
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		src = self._php('final class S {\n\tprivate static function a():int {return 1;}\n\t/** @used-by \\App::go() */\n\tstatic function b():int {return self::a();}\n}')
		seen: list[tuple[Path, bytes]] = []
		orig_init = AtomicWriter.__init__
		# @used-by :meth:`T85.t12()`
		def _spy(inst: AtomicWriter, path: str | Path, data: bytes, *, mode: str='replace') -> None:
			seen.append((Path(path), data))
			orig_init(inst, path, data, mode=mode)
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			target = root / 's.php'
			target.write_bytes(src.replace('\n', '\r\n').encode('utf-8'))
			with patch.object(AtomicWriter, '__init__', autospec=True, side_effect=_spy):
				rep = PhpSyncer(root).sync(apply=True)
			self.assertEqual(['s.php'], rep['changed_files'])
			self.assertEqual([target], [p for p, _ in seen])
			self.assertTrue(b'\r' not in seen[0][1] and b'@used-by self::b()' in seen[0][1])
			self.assertEqual([], PhpSyncer(root).sync(apply=False)['changed_files'])
	# 2026-12-30
	# "Validate non-PHP @used-by paths and plugin @see entries in PHP Xref Syncer":
	# https://github.com/dmitry-ai/harness/issues/1388
	# @used-by :meth:`T85.t10()`
	# @used-by :meth:`T85.t11()`
	# @used-by :meth:`T85.t12()`
	# @used-by :meth:`T85.t9()`
	@staticmethod
	def _php(body: str) -> str:
		return '<' + '?php\n' + body
