# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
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
		src = "<?php\nfinal class Svc {\n\t/**\n\t * 2026-12-27 Note.\n\t * @used-by view/frontend/a.phtml\n\t * @used-by \\Df\\Core\\Runner::go()\n\t */\n\tprivate static function calc():int {return 1;}\n\t/** @used-by \\App::main() */\n\tstatic function run():int {return self::calc();}\n}"
		updated = PhpSyncer.sync_source('svc.php', src)
		self.assertFalse(updated.endswith('\n'))
		ub_lines = [ln.strip() for ln in updated.splitlines() if '@used-by' in ln and 'App::main' not in ln]
		self.assertEqual(['* @used-by self::run()', '* @used-by \\Df\\Core\\Runner::go()', '* @used-by view/frontend/a.phtml'], ub_lines)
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
		coloc = "<?php\nfinal class C {\n\t/** 2026-12-27 @override @see \\Base::run() @used-by \\App::go() */\n\tfunction run():void {}\n\t/**\n\t * @used-by \\Df\\Core\\Runner::go()\n\t * @used-by view/a.phtml\n\t * @used-by df_helper()\n\t */\n\tprivate static function calc():int {return 1;}\n\t/** @used-by \\App::main() */\n\tstatic function go():int {return self::calc();}\n}"
		synced = PhpSyncer.sync_source('C.php', coloc)
		self.assertEqual([], PhpSyncer.check_file_local('C.php', synced, strict_existing=True))
		self.assertIn('2026-12-27 @override @see \\Base::run()', synced)
		calc_ub = [ln.strip() for ln in synced.splitlines() if ln.strip().startswith('* @used-by')]
		self.assertEqual(['* @used-by self::go()', '* @used-by df_helper()', '* @used-by \\Df\\Core\\Runner::go()', '* @used-by view/a.phtml'], calc_ub)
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
