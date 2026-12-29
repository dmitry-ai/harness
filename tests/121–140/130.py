# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.Checks.Code1MemberStaticOrderCheck import Code1MemberStaticOrderCheck
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Gate.CodeStyleChecker import CodeStyleChecker
from Df.Harness.Gate.CodeStylePreToolGate import CodeStylePreToolGate
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
from Df.Harness.Gate.PolyglotMemberStaticOrderAnalyzer import PolyglotMemberStaticOrderAnalyzer
from Df.Harness.Gate.StagedGates import StagedGates
from Df.Harness.Tdd.Enforcement import Enforcement
import tempfile
import unittest
# 2026-12-29
# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
# https://github.com/dmitry-ai/harness/issues/1240
class T130(unittest.TestCase):
	_WARM = (AspectCatalog.build_registry(), AspectCatalog.sub_registry(AspectCatalog.GIT_STAGED_ASPECT_IDS), tuple((AspectCatalog.default_registry().load_check(s) for s in AspectCatalog.default_registry().all_specs() if s.module_path)))
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		ok = (
			'class Ok:\n\tdef __init__(self):\n\t\tpass\n\t@property\n\tdef x(self):\n\t\treturn 1\n\t@classmethod\n\tdef build(cls):\n\t\treturn cls()\n\t@staticmethod\n\tdef util():\n\t\treturn 2\n',
			'class OnlyStatic:\n\t@staticmethod\n\tdef a():\n\t\treturn 1\n\t@classmethod\n\tdef b(cls):\n\t\treturn 2\n',
		)
		for src in ok:
			self.assertEqual([], PolyglotMemberStaticOrderAnalyzer.check('scripts/Ok.py', src), src)
		bad = (
			'class Bad:\n\tdef __init__(self):\n\t\tpass\n\t@staticmethod\n\tdef helper():\n\t\treturn 1\n\tdef run(self):\n\t\treturn 2\n',
			'class BadCls:\n\t@classmethod\n\tdef build(cls):\n\t\treturn cls()\n\tdef run(self):\n\t\treturn 1\n',
		)
		for src in bad:
			self.assertTrue(PolyglotMemberStaticOrderAnalyzer.check('scripts/Bad.py', src), src)
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		ok = (
			'<?php\nfinal class Ok {\n\tfunction __construct() {}\n\tprivate function run():void {}\n\tstatic function s():void {}\n\tprivate static function util():void {}\n\tprivate $_a;\n\tprivate static $_b;\n}',
			'<?php\nfinal class Anon {\n\tstatic function make() {\n\t\treturn new class {\n\t\t\tfunction a():void {}\n\t\t\tstatic function b():void {}\n\t\t};\n\t}\n}',
			'<?php\nfinal class Attr {\n\t#[Test("a\\"b")]\n\tfunction run():void { $x = \'c\\\'d\'; }\n\tstatic function s():void {}\n}',
		)
		for src in ok:
			self.assertEqual([], PolyglotMemberStaticOrderAnalyzer.check('app/Ok.php', src), src)
		bad = (
			'<?php\nfinal class Bad {\n\tfunction __construct() {}\n\tprivate static function a():void {}\n\tprivate function b():void {}\n}',
			'<?php\nfinal class BadProp {\n\tprivate static $_s;\n\tprivate $_i;\n}',
		)
		for src in bad:
			self.assertTrue(PolyglotMemberStaticOrderAnalyzer.check('app/Bad.php', src), src)
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		ok = (
			'class Ok {\n\tstatic { const x = 1; }\n\tconstructor() {}\n\tasync run() {}\n\tstatic open() {}\n}',
			'export class TsOk {\n\tconstructor(private a: number) {}\n\tf(a: number): void;\n\tf(a: string): void;\n\tf(a: any): void {}\n\tget val(): number { return this.a; }\n\tstatic async create(): Promise<TsOk> { return new TsOk(1); }\n}',
		)
		for src in ok:
			self.assertEqual([], PolyglotMemberStaticOrderAnalyzer.check('web/ok.ts', src), src)
		bad = (
			'class Bad {\n\tconstructor() {}\n\tstatic async open() {}\n\tclose() {}\n}',
			'export class TsBad {\n\tstatic create(): void {}\n\tprivate #run(): void {}\n}',
			'class AsiBad {\n\tcount = 0\n\tstatic s() {}\n\tinst() {}\n}',
			'class DecBad {\n\tstatic s() {}\n\t@dec\n\tinst() {}\n}',
			'abstract class AbsBad {\n\tstatic s(): void {}\n\tabstract inst(): void;\n}',
		)
		for src in bad:
			self.assertTrue(PolyglotMemberStaticOrderAnalyzer.check('web/bad.ts', src), src)
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		ok = 'package demo;\npublic final class Ok {\n\tpublic Ok() {}\n\tpublic void run() {}\n\t@SuppressWarnings("unchecked")\n\tpublic static Ok of() { return new Ok(); }\n\t@Deprecated(since = "1")\n\tpublic static void util() {}\n\tstatic class Nested {\n\t\tvoid a() {}\n\t\tstatic void b() {}\n\t}\n}\n'
		bad = 'package demo;\npublic final class Bad {\n\tpublic Bad() {}\n\tpublic static void helper() {}\n\tpublic void run() {}\n}\n'
		bad_nested = 'package demo;\npublic final class Outer {\n\t@SuppressWarnings("unused")\n\tstatic class Inner {\n\t\tstatic void s() {}\n\t\tvoid inst() {}\n\t}\n}\n'
		self.assertEqual([], PolyglotMemberStaticOrderAnalyzer.check('src/Ok.java', ok))
		self.assertTrue(PolyglotMemberStaticOrderAnalyzer.check('src/Bad.java', bad))
		nested_errs = PolyglotMemberStaticOrderAnalyzer.check('src/Outer.java', bad_nested)
		self.assertTrue(any(('demo.Outer.Inner:methods' in e for e in nested_errs)), nested_errs)
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		base_py = 'class Legacy:\n\t@staticmethod\n\tdef s():\n\t\treturn 1\n\tdef a(self):\n\t\treturn 2\n'
		self.assertEqual([], PolyglotMemberStaticOrderAnalyzer.check('scripts/Legacy.py', base_py + '# ok\n', baseline_source=base_py))
		worse_py = base_py + '\tdef b(self):\n\t\treturn 3\n'
		self.assertTrue(PolyglotMemberStaticOrderAnalyzer.check('scripts/Legacy.py', worse_py, baseline_source=base_py))
		base_php = '<?php\nclass Old {\n\tstatic function s():void {}\n\tfunction a():void {}\n}'
		self.assertEqual([], PolyglotMemberStaticOrderAnalyzer.check('app/Old.php', base_php, baseline_source=base_php))
		worse_php = '<?php\nclass Old {\n\tstatic function s():void {}\n\tfunction a():void {}\n\tfunction b():void {}\n}'
		self.assertTrue(PolyglotMemberStaticOrderAnalyzer.check('app/Old.php', worse_php, baseline_source=base_php))
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		for ids in (AspectCatalog.PYTHON_CODE_STYLE_ASPECT_IDS, AspectCatalog.NON_PY_CODE_STYLE_ASPECT_IDS, AspectCatalog.GIT_STAGED_ASPECT_IDS):
			self.assertIn('code1.member_static_order', ids)
		bad_py = 'class C:\n\t@staticmethod\n\tdef s():\n\t\treturn 1\n\tdef i(self):\n\t\treturn 2\n'
		self.assertTrue(CodeStyleChecker('scripts/C.py', bad_py).check())
		bad_php = '<?php\nclass C {\n\tstatic function s():void {}\n\tfunction i():void {}\n}'
		with tempfile.TemporaryDirectory() as td, patch.object(Enforcement, 'git_head_text', return_value=None):
			repo = Path(td).resolve()
			(repo / '.git').mkdir()
			php_f = repo / 'app/C.php'
			php_f.parent.mkdir(parents=True)
			self.assertTrue(NonPyCodeStyleSpecification(repo, 'app/C.php', bad_php).violations())
			res = CodeStylePreToolGate().check('write_file', {'Path': str(php_f), 'Content': bad_php}, {'cwd': str(repo)})
			self.assertIsNotNone(res)
			php_f.write_text(bad_php, encoding='utf-8')
			errs = StagedGates(repo, ['app/C.php'], use_index=False).verify_per_file()
			self.assertTrue(any(('code1' in e.lower() and 'static' in e.lower() for e in errs)))
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		bad_php = '<?php\nclass Core {\n\tstatic function s():void {}\n\tfunction i():void {}\n}'
		with tempfile.TemporaryDirectory() as td:
			store = Path(td).resolve()
			(store / 'bin').mkdir()
			(store / 'bin/magento').write_text('#!/usr/bin/env php\n', encoding='utf-8')
			_, up_ctx = StageAdapter.for_git_staged('vendor/magento/framework/Core.php', bad_php, repo_root=str(store), surface='code_file')
			_, own_ctx = StageAdapter.for_git_staged('vendor/mage2pro/core/Core.php', bad_php, repo_root=str(store), surface='code_file')
			self.assertEqual((), Code1MemberStaticOrderCheck().evaluate(up_ctx))
			self.assertEqual(1, len(Code1MemberStaticOrderCheck().evaluate(own_ctx)))
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		base_py = 'class Legacy:\n\t@staticmethod\n\tdef s():\n\t\treturn 1\n\tdef a(self):\n\t\treturn 2\n'
		worse_py = base_py + '\tdef b(self):\n\t\treturn 3\n'
		self.assertEqual([], CodeStyleChecker('scripts/Legacy.py', base_py, baseline_source=base_py).check())
		py_errs = CodeStyleChecker('scripts/Legacy.py', worse_py, baseline_source=base_py).check()
		self.assertTrue(any(("'b'" in e and 'code1.member_static_order' in e for e in py_errs)), py_errs)
		base_php = '<?php\nclass Old {\n\tstatic function s():void {}\n\tfunction a():void {}\n}'
		worse_php = '<?php\nclass Old {\n\tstatic function s():void {}\n\tfunction a():void {}\n\tfunction b():void {}\n}'
		with tempfile.TemporaryDirectory() as td, patch.object(Enforcement, 'git_head_text', return_value=base_php):
			repo = Path(td).resolve()
			(repo / '.git').mkdir()
			php_f = repo / 'app/Old.php'
			php_f.parent.mkdir(parents=True)
			php_f.write_text(worse_php, encoding='utf-8')
			php_errs = StagedGates(repo, ['app/Old.php'], use_index=False).verify_per_file()
			self.assertTrue(any(("'b'" in e and 'code1.member_static_order' in e for e in php_errs)), php_errs)
