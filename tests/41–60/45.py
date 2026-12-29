# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Gate.CodeStylePreToolGate import CodeStylePreToolGate
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
from Df.Harness.Gate.PolyglotFuncParamsAnalyzer import PolyglotFuncParamsAnalyzer
from Df.Harness.Gate.StagedGates import StagedGates
from Df.Harness.Tdd.Enforcement import Enforcement
from Df.Harness.lib import hook_budget_ops
import tempfile
import unittest
# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
class T45(unittest.TestCase):
	_WT = Path(__file__).resolve().parents[2]
	_WARM = (AspectCatalog.build_registry(), (lambda reg: tuple((reg.load_check(s) for s in reg.all_specs())))(AspectCatalog.sub_registry(AspectCatalog.GIT_STAGED_ASPECT_IDS)), hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(_WT, [r for p in hook_budget_ops.HOOK_TRANSITIVE_POLICIES.values() for r in p['roots']]))
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		ok = (
			'<?php\nfunction ok($a, $b, $c, $d,) { return $a; }\n',
			'<?php\nfunction defaults(array $a = [1, 2, 3], #[Attr(1, 2)] string $b = "x,y", int $c = 1, int $d = 2) {}\n',
			'<?php\n$fn = function ($a, $b) use ($x, $y, $z, $w, $v) { return $a; };\n',
			'<?php\n$obj->fn(1, 2, 3, 4, 5);\n',
		)
		for src in ok:
			self.assertEqual([], PolyglotFuncParamsAnalyzer.check('app/Foo.php', src), src)
		bad = (
			'<?php\nfunction tooMany($a, $b, $c, $d, $e) {}\n',
			'<?php\nfunction variadic($a, $b, $c, $d, ...$rest) {}\n',
			'<?php\nclass Svc { public function run($a, $b, $c, $d, $e) {} }\n',
			'<?php\n$arrow = fn($a, $b, $c, $d, $e) => $a;\n',
			'<?php\n#[\\Override]\nfunction topLevelBad($a, $b, $c, $d, $e) {}\n',
		)
		for src in bad:
			self.assertTrue(PolyglotFuncParamsAnalyzer.check('app/Bad.php', src), src)
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		ok = (
			('app/Sub.php', '<?php\nclass Sub extends Base {\n\t#[\\Override]\n\tpublic function render($a, $b, $c, $d, $e) {}\n}\n'),
			('app/Sub.php', '<?php\nclass Sub extends Base {\n\t/**\n\t * @override\n\t */\n\tpublic function render($a, $b, $c, $d, $e) {}\n}\n'),
			('app/Sub.php', '<?php\nclass Sub extends Base {\n\t/** {@inheritdoc} */\n\tpublic function render($a, $b, $c, $d, $e) {}\n}\n'),
			('app/Block.php', '<?php\nclass Block {\n\tpublic function __construct(public readonly $a, $b, $c, $d, $e, $f) {}\n}\n'),
			('app/Plugin/Cart.php', '<?php\nclass Cart {\n\tpublic function aroundAdd($subject, callable $proceed, $a, $b, $c) {}\n\tpublic function afterAdd($subject, $result, $a, $b, $c) {}\n}\n'),
		)
		for rel, src in ok:
			self.assertEqual([], PolyglotFuncParamsAnalyzer.check(rel, src), rel)
		non_plugin = '<?php\nclass Service {\n\tpublic function beforeSave($a, $b, $c, $d, $e) {}\n}\n'
		self.assertTrue(PolyglotFuncParamsAnalyzer.check('app/Model/Service.php', non_plugin))
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		ok = (
			('web/ok.js', 'function render({ a, b, c, d, e }, opts, cb, flag,) { return a; }\n'),
			('web/mod.js', "define(['jquery', 'ko', 'uiComponent', 'mage/translate', 'underscore'], function ($, ko, C, $t, _) {\n\treturn C.extend({ run: function (a, b, c, d) { return a; } });\n});\n"),
			('web/req.js', "require(['a', 'b', 'c', 'd', 'e'], (a, b, c, d, e) => a);\n"),
			('web/sub.ts', 'class Sub extends Base {\n\toverride run(a: number, b: number, c: number, d: number, e: number): void {}\n\t/** @inheritdoc */\n\tdraw(a: number, b: number, c: number, d: number, e: number): void {}\n\tmethod(this: Sub, a: Map<string, number>, b: [number, string], c: (x: number, y: number) => void, d = { k: 1, m: 2 }) {}\n}\n'),
			('web/dto.ts', 'class Dto {\n\tconstructor(public readonly a: string, private b: number, protected c: boolean, readonly d: string, public e: number) {}\n}\n'),
			('web/di.ts', 'class Svc {\n\tconstructor(@Inject(A) a: A, @Inject(B) b: B, c: C, d: D, e: E) {}\n\tf(cb: (a: A, b: B, c: C, d: D, e: E) => void) {}\n}\n'),
		)
		for rel, src in ok:
			self.assertEqual([], PolyglotFuncParamsAnalyzer.check(rel, src), rel)
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		bad = (
			('web/bad.js', 'function bad(a, b, c, d, e) { return a; }\n'),
			('web/bad.js', 'const bad = (a, b, c, d, ...rest) => a;\n'),
			('web/bad.js', 'class C { constructor(a, b, c, d, e) {} }\n'),
			('web/bad.js', "define(['a', 'b', 'c', 'd', 'e'], function (a, b, c, d, e) {\n\tfunction innerBad(x1, x2, x3, x4, x5) { return x1; }\n});\n"),
			('web/bad.js', 'const obj = { calc(a, b, c, d, e) { return a; } };\n'),
			('web/bad.ts', 'function topBad(a: number, b: number, c: number, d: number, e: number) {}\n'),
		)
		for rel, src in bad:
			self.assertTrue(PolyglotFuncParamsAnalyzer.check(rel, src), src)
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		ok = (
			'public record UserRec(String a, int b, boolean c, String d, long e) {\n\tpublic UserRec(String a, int b, boolean c, String d, long e) {}\n}\n',
			'public class Sub extends Base {\n\t@Override\n\tpublic void run(int a, int b, int c, int d, int e) {}\n\t@Inject\n\tpublic Sub(A a, B b, C c, D d, E e) {}\n\t@Provides\n\tpublic Svc build(A a, B b, C c, D d, E e) { return null; }\n\tpublic void recv(Sub this, Map<String, Integer> a, int b, int c, int d) {}\n}\n',
		)
		for src in ok:
			self.assertEqual([], PolyglotFuncParamsAnalyzer.check('src/Ok.java', src), src)
		bad = (
			'public class Bad {\n\tpublic void run(int a, int b, int c, int d, int e) {}\n}\n',
			'public class Bad {\n\tpublic void varargs(int a, int b, int c, int d, String... rest) {}\n}\n',
			'public class Bad {\n\tpublic Bad(int a, int b, int c, int d, int e) {}\n}\n',
			'public class SameLine { @Override public void a() {} public void b(int x1, int x2, int x3, int x4, int x5) {} }\n',
			'public class Lam { void f() { var fn = (a, b, c, d, e) -> a; } }\n',
		)
		for src in bad:
			self.assertTrue(PolyglotFuncParamsAnalyzer.check('src/Bad.java', src), src)
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		php_base = '<?php\nclass Old { public function legacy($a, $b, $c, $d, $e, $f) {} }\n'
		self.assertEqual([], PolyglotFuncParamsAnalyzer.check('app/Old.php', php_base + '// ok\n', baseline_source=php_base))
		self.assertEqual([], PolyglotFuncParamsAnalyzer.check('app/Old.php', php_base.replace(', $f)', ')'), baseline_source=php_base))
		self.assertTrue(any(('ratchet' in e.lower() for e in PolyglotFuncParamsAnalyzer.check('app/Old.php', php_base.replace(', $f)', ', $f, $g)'), baseline_source=php_base))))
		java_base = 'public class Old { public void m(int a, int b, int c, int d, int e, int f) {} }\n'
		self.assertEqual([], PolyglotFuncParamsAnalyzer.check('src/Old.java', java_base.replace(', int f)', ')'), baseline_source=java_base))
		self.assertTrue(any(('ratchet' in e.lower() for e in PolyglotFuncParamsAnalyzer.check('src/Old.java', java_base.replace(', int f)', ', int f, int g)'), baseline_source=java_base))))
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		self.assertIn('code4.func_params', AspectCatalog.NON_PY_CODE_STYLE_ASPECT_IDS)
		self.assertIn('code4.func_params', AspectCatalog.GIT_STAGED_ASPECT_IDS)
		bad_php = '<?php\nfunction bad($a, $b, $c, $d, $e) {}\n'
		bad_java = 'public class Bad {\n\tpublic void run(int a, int b, int c, int d, int e) {}\n}\n'
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			(repo / '.git').mkdir()
			php_f, java_f = (repo / 'app/Bad.php', repo / 'src/Bad.java')
			php_f.parent.mkdir(parents=True)
			java_f.parent.mkdir(parents=True)
			gate = CodeStylePreToolGate()
			with patch.object(Enforcement, 'git_head_text', return_value=None):
				self.assertIn('parameters', str(gate.check('write_file', {'Path': str(php_f), 'Content': bad_php}, {'cwd': str(repo)}) or ''))
				self.assertIn('parameters', str(gate.check('write_file', {'Path': str(java_f), 'Content': bad_java}, {'cwd': str(repo)}) or ''))
			with patch.object(Enforcement, 'git_head_text', return_value=bad_php):
				php_f.write_text(bad_php, encoding='utf-8')
				self.assertIsNone(gate.check('edit_file', {'Path': str(php_f), 'Target': '{}', 'Replacement': '{ return $a; }'}, {'cwd': str(repo)}))
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		bad_ts = 'function bad(a: number, b: number, c: number, d: number, e: number) {}\n'
		ok_ts = 'function ok(a: number) {}\n'
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			(repo / 'bin').mkdir()
			(repo / 'bin/magento').write_text('', encoding='utf-8')
			(repo / 'web').mkdir()
			(repo / 'web/app.ts').write_text(ok_ts, encoding='utf-8')
			self.assertEqual([], NonPyCodeStyleSpecification(repo, 'web/app.ts', ok_ts).violations())
			self.assertTrue(any(('parameters' in v for v in NonPyCodeStyleSpecification(repo, 'web/app.ts', bad_ts).violations())))
			waived = TurnAspectPolicy(grants={'code4.func_params': frozenset({'any'})})
			self.assertEqual([], NonPyCodeStyleSpecification(repo, 'web/app.ts', bad_ts, policy=waived).violations())
			with patch.object(Enforcement, 'git_head_text', return_value=None):
				(repo / 'web/app.ts').write_text(bad_ts, encoding='utf-8')
				self.assertTrue(any(('parameters' in v for v in StagedGates(repo, ['web/app.ts'], use_index=False, policy=TurnAspectPolicy()).verify_per_file())))
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		all_roots = [r for p in hook_budget_ops.HOOK_TRANSITIVE_POLICIES.values() for r in p['roots']]
		self.assertEqual([], hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(self._WT, all_roots))
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		# 2026-12-27
		# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
		# https://github.com/dmitry-ai/harness/issues/1088
		ok_ts = 'type Cb = (a: number, b: number, c: number, d: number, e: number) => void;\ninterface Api { cb: (a: number, b: number, c: number, d: number, e: number) => void; }\nlet ref: Promise<(a: number, b: number, c: number, d: number, e: number) => void>;\nlet mapCb: Record<string, (a: number, b: number, c: number, d: number, e: number) => void>;\nlet directCb: (a: number, b: number, c: number, d: number, e: number) => void;\nconst x = fn as (a: number, b: number, c: number, d: number, e: number) => void;\n@Injectable()\nexport default class Svc extends Base { cb: (a: number, b: number, c: number, d: number, e: number) => void; constructor(a, b, c, d, e) {} override make(a, b, c, d, e): (x: number) => void { return fn; } }\nfunction f(a = new Map<string, number>(), b = 1, c = 2, d = 3) {}\n'
		self.assertEqual([], PolyglotFuncParamsAnalyzer.check('web/ok.ts', ok_ts))
		self.assertTrue(PolyglotFuncParamsAnalyzer.check('web/bad.ts', 'const make = (a, b, c, d, e): { x: number } => ({ x: a });\n'))
		ok_java = 'public class Sw { int f(Object o) { return switch (o) { case UserRec(String a, int b, boolean c, String d, long e) -> 1; case Order x when isValid(a, b, c, d, e) -> 2; default -> 0; }; } }\n'
		self.assertEqual([], PolyglotFuncParamsAnalyzer.check('src/Sw.java', ok_java))
		# 2026-12-27
		# "Decompose PHP header scanner for polyglot CODE-4 taxonomy hardening":
		# https://github.com/dmitry-ai/harness/issues/1083
		ok_php = "<?php\n$obj->function($a, $b, $c, $d, $e);\nFoo::function($a, $b, $c, $d, $e);\nif ($obj->class) { $x = 1; }\n$h = <<<'EOT'\nfunction ignored($a, $b, $c, $d, $e) {}\nEOT;\nclass Sub extends Base { #[\\Override]\n/** doc */\npublic function render($a, $b, $c, $d, $e) {} }\n"
		self.assertEqual([], PolyglotFuncParamsAnalyzer.check('app/Ok.php', ok_php))
		self.assertTrue(PolyglotFuncParamsAnalyzer.check('app/Bad.php', '<?php\nclass Bad { #[SomeAttr(1, Override::class)]\npublic function m($a, $b, $c, $d, $e) {} }\n'))
		self.assertTrue(PolyglotFuncParamsAnalyzer.check('app/Bad2.php', '<?php\n$f = fn($a, $b, $c, $d, $e): (A&B)|null => $a;\n'))
	# 2026-12-27
	# "Decompose PHP header scanner for polyglot CODE-4 taxonomy hardening":
	# https://github.com/dmitry-ai/harness/issues/1083
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		base_cl = '<?php\nclass Svc { public function run() { $f = function ($a, $b, $c, $d, $e) { return $a; }; } }\n'
		wrap_cl = '<?php\nclass Svc { public function run() { if ($ok) { try { $f = function ($a, $b, $c, $d, $e) { return $a; }; } catch (\\Throwable $t) {} } } }\n'
		self.assertEqual([], PolyglotFuncParamsAnalyzer.check('app/Svc.php', wrap_cl, baseline_source=base_cl))
		self.assertTrue(PolyglotFuncParamsAnalyzer.check('app/Svc.php', wrap_cl.replace('$e)', '$e, $f)'), baseline_source=base_cl))
		ok_php = (
			'<?php\nnamespace App;\nuse Override as Ov;\nclass Sub extends \\App\\Enum\\Base {\n\t#[Ov]\n\tpublic function render($a, $b, $c, $d, $e) {}\n}\n',
			'<?php\nnamespace App\\Enum {\n\tuse \\Override as O;\n\tclass Sub implements \\App\\Interface\\Api {\n\t\t#[O]\n\t\tpublic function render($a, $b, $c, $d, $e) {}\n\t}\n}\n',
			'<?php\nnamespace App;\nuse Override;\nclass Sub extends Base {\n\t#[Override]\n\tpublic function render($a, $b, $c, $d, $e) {}\n}\n',
			"<?php\n$h = <<<HTML\nHTML is invalid\nfunction ignored($a, $b, $c, $d, $e) {}\nHTML;\n$arr = [<<<SQL\nfunction ignored2($a, $b, $c, $d, $e) {}\nSQL, fn($x) => $x];\nfoo(<<<EOD\nfunction ignored3($a, $b, $c, $d, $e) {}\nEOD);\n",
		)
		for src in ok_php:
			self.assertEqual([], PolyglotFuncParamsAnalyzer.check('app/Ok.php', src), src)
		self.assertTrue(PolyglotFuncParamsAnalyzer.check('app/BadHd.php', '<?php\n$arr = [<<<SQL\nSQL\nSQL, fn($a, $b, $c, $d, $e) => $a];\n'))
		self.assertTrue(PolyglotFuncParamsAnalyzer.check('app/BadHd2.php', '<?php\n$arr = [<<<SQL\nSELECT 1\nSQL, fn($a, $b, $c, $d, $e) => $a];\n'))
		enum_base = '<?php\nclass Svc { public function run(\\App\\Enum\\Mode $m) { $f = function ($a, $b, $c, $d, $e) { return $a; }; } }\n'
		self.assertEqual([], PolyglotFuncParamsAnalyzer.check('app/Svc.php', enum_base.replace('$f =', 'if ($m) { $f =') + '}', baseline_source=enum_base))
		match_base = '<?php\nclass Svc { public function run($v) { $f = fn($a, $b, $c, $d, $e) => $a; } }\n'
		match_cur = '<?php\nclass Svc { public function run($v) { Enum::$m = match ($v) { default => fn($a, $b, $c, $d, $e) => $a }; } }\n'
		self.assertEqual([], PolyglotFuncParamsAnalyzer.check('app/Svc.php', match_cur, baseline_source=match_base))
	# 2026-12-27
	# "Decompose PHP header scanner for polyglot CODE-4 taxonomy hardening":
	# https://github.com/dmitry-ai/harness/issues/1083
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		ok = (
			'<?php\nclass WithTrait {\n\tuse MyTrait;\n\t#[\\Override]\n\tpublic function run($a, $b, $c, $d, $e) {}\n}\n',
			'<?php\ntrait MyTrait {\n\t/** @override */\n\tprotected function run($a, $b, $c, $d, $e) {}\n}\n',
		)
		for src in ok:
			self.assertEqual([], PolyglotFuncParamsAnalyzer.check('app/Ok.php', src), src)
		bad = (
			'<?php\nclass Plain {\n\t#[\\Override]\n\tpublic function run($a, $b, $c, $d, $e) {}\n}\n',
			'<?php\nclass Sub extends Base {\n\t#[\\Override]\n\tprivate function secret($a, $b, $c, $d, $e) {}\n}\n',
			'<?php\nclass Sub extends Base {\n\t/** @inheritdoc */\n\tprivate function secret($a, $b, $c, $d, $e) {}\n}\n',
			'<?php\nnamespace App;\nuse Other\\Override as Ov;\nclass Sub extends Base {\n\t#[Ov]\n\tpublic function run($a, $b, $c, $d, $e) {}\n}\n',
			'<?php\nnamespace App;\nuse Other\\Fake as Override;\nclass Sub extends Base {\n\t#[Override]\n\tpublic function run($a, $b, $c, $d, $e) {}\n}\n',
			'<?php\nnamespace App;\nuse Foo\\Bar\\{Baz, Override as Ov};\nclass Sub extends Base {\n\t#[Ov]\n\tpublic function run($a, $b, $c, $d, $e) {}\n}\n',
			'<?php\nnamespace App;\nclass Sub extends Base {\n\t#[Override]\n\tpublic function fake($a, $b, $c, $d, $e) {}\n}\n',
			'<?php\nclass FakeTrait {\n\tpublic const USE = 1;\n\tpublic function helper(\\App\\Use\\Cfg $c, $x = self::USE) {}\n\t#[\\Override]\n\tpublic function fake($a, $b, $c, $d, $e) {}\n}\n',
			'<?php\nenum E {\n\tcase USE;\n\t#[\\Override]\n\tpublic function fake($a, $b, $c, $d, $e) {}\n}\n',
			'<?php\n/** Copyright */\nnamespace Magento\\Catalog\\Model;\nclass Product extends AbstractModel {\n\t#[Override]\n\tpublic function fake($a, $b, $c, $d, $e) {}\n}\n',
			'<?php\nnamespace App;\n$a = [Foo::USE, Override::class];\nclass Sub extends Base {\n\t#[Override]\n\tpublic function fake($a, $b, $c, $d, $e) {}\n}\n',
		)
		for src in bad:
			self.assertTrue(PolyglotFuncParamsAnalyzer.check('app/Bad.php', src), src)
	# 2026-12-27
	# "Decompose PHP header scanner for polyglot CODE-4 taxonomy hardening":
	# https://github.com/dmitry-ai/harness/issues/1083
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		ok_main = (
			'public class Dto {\n\t@JsonCreator\n\tpublic Dto(int a, int b, int c, int d, int e) {}\n\t@ConstructorProperties({"a","b","c","d","e"})\n\tpublic Dto(String a, int b, int c, int d, int e) {}\n\t@Produces\n\tpublic Svc build(A a, B b, C c, D d, E e) { return null; }\n}\n',
			'public class Holder {\n\tApi make() { return new Api() {\n\t\t@Override\n\t\tpublic void call(int a, int b, int c, int d, int e) {}\n\t}; }\n}\n',
		)
		for src in ok_main:
			self.assertEqual([], PolyglotFuncParamsAnalyzer.check('src/main/java/Dto.java', src), src)
		pt_src = 'public class CalcTest {\n\t@ParameterizedTest\n\tvoid t1(int a, int b, int c, int d, int e) {}\n}\n'
		self.assertEqual([], PolyglotFuncParamsAnalyzer.check('src/test/java/CalcTest.java', pt_src))
		self.assertTrue(PolyglotFuncParamsAnalyzer.check('src/main/java/Prod.java', pt_src))
		bad_java = (
			'public class Plain {\n\t@Override\n\tpublic void m(int a, int b, int c, int d, int e) {}\n}\n',
			'public class PlainObj extends Object {\n\t@Override\n\tpublic void m(int a, int b, int c, int d, int e) {}\n}\n',
			'public class Sub extends Base {\n\t@Override\n\tprivate void m(int a, int b, int c, int d, int e) {}\n}\n',
			'public class Sub extends Base {\n\t/** {@inheritdoc} */\n\tprivate void m(int a, int b, int c, int d, int e) {}\n}\n',
			'public class Holder {\n\tObject make() { return new Object() {\n\t\t@Override\n\t\tpublic void fake(int a, int b, int c, int d, int e) {}\n\t}; }\n}\n',
		)
		for src in bad_java:
			self.assertTrue(PolyglotFuncParamsAnalyzer.check('src/main/java/Bad.java', src), src)
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :mod:`unittest`
	# @uses :class:`Df.Harness.Gate.JsFuncParamsScanner.JsFuncParamsScanner`
	def t14(self) -> None:
		base_js = 'class Svc {\n\trun() {\n\t\tconst f = (a, b, c, d, e) => a;\n\t}\n}\n'
		wrap_js = 'class Svc {\n\trun() {\n\t\tif (ok) {\n\t\t\ttry {\n\t\t\t\tconst f = (a, b, c, d, e) => a;\n\t\t\t} catch (e) {}\n\t\t}\n\t}\n}\n'
		self.assertEqual([], PolyglotFuncParamsAnalyzer.check('web/svc.js', wrap_js, baseline_source=base_js))
		self.assertTrue(PolyglotFuncParamsAnalyzer.check('web/svc.js', wrap_js.replace('e) =>', 'e, f) =>'), baseline_source=base_js))
		ok_m2 = (
			'return Component.extend({\n\t/** @override */\n\tinitialize(a, b, c, d, e) { return a; },\n\t/** @inheritdoc */\n\trender: function (a, b, c, d, e) { return a; }\n});\n',
			"$.widget('mage.cart', {\n\t/** @override */\n\t_create: function (a, b, c, d, e) { return a; }\n});\n",
			'/** @override */\nFoo.prototype.bar = function (a, b, c, d, e) { return a; };\nObject.assign(Foo.prototype, {\n\t/** @override */\n\tbaz(a, b, c, d, e) { return a; }\n});\n',
			"define(['mage/utils/wrapper'], function (wrapper) {\n\treturn function (target) {\n\t\ttarget.send = wrapper.wrap(target.send, function (orig, a, b, c, d) { return orig(a, b, c, d); });\n\t};\n});\n",
			"(function (root, factory) {\n\tif (typeof define === 'function' && define.amd) { define(['a', 'b', 'c', 'd', 'e'], factory); }\n}(this, function (a, b, c, d, e) {\n\treturn { ok(x) { return x; } };\n}));\n",
		)
		for src in ok_m2:
			self.assertEqual([], PolyglotFuncParamsAnalyzer.check('web/m2.js', src), src)
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		ok_ts = (
			'type ApiSpec = { onEvent: (a: number, b: number, c: number, d: number, e: number) => void; nested: { cb: (a: A, b: B, c: C, d: D, e: E) => void } };\n',
			'interface Outer { inner: { cb: (a: number, b: number, c: number, d: number, e: number) => void }; }\n',
			'type TupleFn = [(a: number, b: number, c: number, d: number, e: number) => void];\n',
			'class Box { api: { cb: (a: number, b: number, c: number, d: number, e: number) => void }; }\n',
			'declare function ext(a: number, b: number, c: number, d: number, e: number): void;\n',
		)
		for src in ok_ts:
			self.assertEqual([], PolyglotFuncParamsAnalyzer.check('web/types.ts', src), src)
		base_ovl = 'function parse(a: any, b: any, c: any, d: any, e: any): void {\n\treturn;\n}\n'
		with_ovl = 'function parse(a: string, b: number, c: boolean, d: string, e: number): void;\nfunction parse(a: number, b: number, c: boolean, d: string, e: number): void;\n' + base_ovl
		self.assertEqual([], PolyglotFuncParamsAnalyzer.check('web/ovl.ts', with_ovl, baseline_source=base_ovl))
		self.assertTrue(PolyglotFuncParamsAnalyzer.check('web/ovl.ts', with_ovl.replace('e: any)', 'e: any, f: any)'), baseline_source=base_ovl))
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :mod:`unittest`
	def t16(self) -> None:
		bad = (
			('web/plain.js', 'const plain = {\n\t/** @override */\n\tbad(a, b, c, d, e) { return a; }\n};\n'),
			('web/plain2.js', 'const plain = {\n\t/** @override */\n\tbad: function (a, b, c, d, e) { return a; }\n};\n'),
			('web/no_base.ts', 'class Plain {\n\toverride bad(a: number, b: number, c: number, d: number, e: number): void {}\n}\n'),
			('web/priv.ts', 'class Sub extends Base {\n\tprivate override bad(a: number, b: number, c: number, d: number, e: number): void {}\n}\n'),
			('web/hash.js', 'class Sub extends Base {\n\t/** @override */\n\t#secret(a, b, c, d, e) { return a; }\n}\n'),
			('web/umd_bad.js', "(function (root, factory) {\n\tdefine(['a', 'b', 'c', 'd', 'e'], factory);\n}(this, function (a, b, c, d, e) {\n\tfunction innerBad(x1, x2, x3, x4, x5) { return x1; }\n}));\n"),
			('web/var_bad.ts', 'const x: { cb: (a: number, b: number, c: number, d: number, e: number) => void } = { cb: (a, b, c, d, e) => a };\n'),
		)
		for rel, src in bad:
			self.assertTrue(PolyglotFuncParamsAnalyzer.check(rel, src), src)
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :mod:`unittest`
	def t17(self) -> None:
		ok = (
			'function register(cb: (a: number, b: number, c: number, d: number, e: number) => void): void;\nfunction register(cb: any): void {}\n',
			'declare function onEvent(cb: (a: number, b: number, c: number, d: number, e: number) => void): void;\n',
			'type Api<T> = T extends Base ? { onEvent: (a: number, b: number, c: number, d: number, e: number) => void } : never;\n',
			'class Sub extends Mixin(Base, { x: 1 }) {\n\t/** @override */\n\trun(a, b, c, d, e) { return a; }\n}\n',
		)
		for src in ok:
			self.assertEqual([], PolyglotFuncParamsAnalyzer.check('web/ok17.ts', src), src)
		base_no_semi = 'function parse(a: any, b: any, c: any, d: any, e: any): void { return; }\n'
		ovl_no_semi = 'function parse(a: string, b: number, c: boolean, d: string, e: number): void\n' + base_no_semi
		self.assertEqual([], PolyglotFuncParamsAnalyzer.check('web/ns.ts', ovl_no_semi, baseline_source=base_no_semi))
		bad = (
			'class Svc { run = (a: number) => { const bad = (p1, p2, p3, p4, p5) => p1; return bad; }; }\n',
			'class Svc { cfg = flag ? null : { cb: (a, b, c, d, e) => a }; }\n',
			'abstract class A { abstract f(a: number): void\n\tbad(a: number, b: number, c: number, d: number, e: number): void { return; } }\n',
			'function f(type) { return type\n\tfoo = (a, b, c, d, e) => a; }\n',
			'class Sub extends Base { mode = this.override\n\tbad(a, b, c, d, e) { return a; } }\n',
			"(function (root, factory) { define(['a', 'b', 'c', 'd', 'e'], factory); }(this, function (a, b, c, d, e) { return a; }));\nfunction factory(x1, x2, x3, x4, x5) { return x1; }\n",
		)
		for src in bad:
			self.assertTrue(PolyglotFuncParamsAnalyzer.check('web/bad17.ts', src), src)
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :mod:`unittest`
	def t18(self) -> None:
		ok = (
			'class A {\n\tf(cb: (a: number, b: number, c: number, d: number, e: number) => void): void;\n\tf(cb: any): void {}\n}\n',
			'class A {\n\tprivate readonly [SYM]?: (a: number, b: number, c: number, d: number, e: number) => void;\n}\n',
		)
		for src in ok:
			self.assertEqual([], PolyglotFuncParamsAnalyzer.check('web/ok18.ts', src), src)
		bad = (
			'class Svc { static handle = (req: Req, res: Res): void => { const bad = (a, b, c, d, e) => a; }; }\n',
			'class Svc { x = init(flag ? a : b, (p1, p2, p3, p4, p5) => p1); }\n',
			'class Svc { run(a: number, @Dec((p1, p2, p3, p4, p5) => p1) b: string) {} }\n',
			'class Svc { x = flag ? getVal() : (p1, p2, p3, p4, p5) => p1; }\n',
			'const t = flag ? (a) : (p1, p2, p3, p4, p5) => p1;\n',
			'class Svc { x = flag ? a : foo(ok ? 1 : (a, b, c, d, e) => a); }\n',
			'class Svc { cb: (a: number, b: number, c: number, d: number, e: number) => void = (p1, p2, p3, p4, p5) => p1; }\n',
			'class P { parse(a: string, b: number): void\n\tparse(a: any, b: any, c: any, d: any, e: any): void { return; } }\n',
			'abstract class P { abstract f(): Promise<void>\n\tbad(a: number, b: number, c: number, d: number, e: number): void { return; } }\n',
		)
		for src in bad:
			self.assertTrue(PolyglotFuncParamsAnalyzer.check('web/bad18.ts', src), src)
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :mod:`unittest`
	def t19(self) -> None:
		ok = (
			"define(['a'], function () { class Svc { cb: (a: number, b: number, c: number, d: number, e: number) => void; } });\n",
			'class Svc { count = 0\n\tcb: (a: number, b: number, c: number, d: number, e: number) => void\n}\n',
		)
		for src in ok:
			self.assertEqual([], PolyglotFuncParamsAnalyzer.check('web/ok19.ts', src), src)
		bad = (
			"define(['jquery'], function ($) { class Svc { bad(a, b, c, d, e) { return a; } } return Svc; });\n",
			"(function () { class Svc { bad(a, b, c, d, e) { return a; } } })();\n",
			"define(['a'], function (a) { return class C { constructor(p1, p2, p3, p4, p5) {} }; });\n",
			"describe('x', () => { class Svc { bad(a, b, c, d, e) {} } });\n",
			'register(class Svc { bad(a, b, c, d, e) {} });\n',
			'class Svc { count = 0\n\tbad(a: number, b: number, c: number, d: number, e: number): void { return; } }\n',
			'class Svc { rate = 1.5\n\tbad(a, b, c, d, e) { return a; } }\n',
			'class Svc { re = /abc/g\n\tbad(a, b, c, d, e) { return a; } }\n',
		)
		for src in bad:
			self.assertTrue(PolyglotFuncParamsAnalyzer.check('web/bad19.ts', src), src)
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :mod:`unittest`
	def t20(self) -> None:
		ok = (
			'const make = (a: number): (x1: number, x2: number, x3: number, x4: number, x5: number) => void => existingFn;\n',
			'const makeG = (a: number): <T>(x1: T, x2: T, x3: T, x4: T, x5: T) => void => existingFn;\n',
		)
		for src in ok:
			self.assertEqual([], PolyglotFuncParamsAnalyzer.check('web/ok20.ts', src), src)
		bad = (
			'const make = (a: number, b: number, c: number, d: number, e: number): (x: number, y: number) => void => existingFn;\n',
			'const t1 = flag ? (a) : async (p1, p2, p3, p4, p5) => p1;\n',
			'const t2 = flag ? (a) : (p1, p2, p3, p4, p5): number => p1;\n',
			'const t3 = flag ? (a) : <T>(p1: T, p2: T, p3: T, p4: T, p5: T) => p1;\n',
			'const t4 = flag ? obj[k]() : async (p1, p2, p3, p4, p5) => p1;\n',
			'const t5 = flag ? (a) : (p1, p2, p3, p4, p5) => (x) => p1;\n',
			'const t6 = flag ? (a, b, c, d, e): number => a : null;\n',
			'{ type X = number } function f() {\n\tconst bad = (a, b, c, d, e) => a;\n}\n',
			'if (ok) { let x: number } function f() {\n\tconst bad = (a, b, c, d, e) => a;\n}\n',
		)
		for src in bad:
			self.assertTrue(PolyglotFuncParamsAnalyzer.check('web/bad20.ts', src), src)
	# 2026-12-27
	# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
	# https://github.com/dmitry-ai/harness/issues/1120
	# @used-by :mod:`unittest`
	def t21(self) -> None:
		ok = (
			"define(['mage/utils/wrapper'], function (w) {\n\tconst fn = function (orig, a, b, c, d) { return orig(a, b, c, d); };\n\treturn function (t) { t.send = w.wrap(t.send, fn); };\n});\n",
			"const w = require('mage/utils/wrapper');\ntarget.run = w.wrapSuper(target.run, (orig, a, b, c, d) => orig(a, b, c, d));\n",
			"import w from 'mage/utils/wrapper';\ntarget.run = w.wrap(target.run, (orig, a, b, c, d) => orig(a, b, c, d));\n",
			"((root, factory) => {\n\tdefine(['a', 'b', 'c', 'd', 'e'], factory);\n})(this, (a, b, c, d, e) => a);\n",
			"const factory = (a, b, c, d, e) => a;\ndefine(['a', 'b', 'c', 'd', 'e'], factory);\n",
			"let factory = function (a, b, c, d, e) { return a; };\ndefine(['a', 'b', 'c', 'd', 'e'], factory);\n",
		)
		for src in ok:
			self.assertEqual([], PolyglotFuncParamsAnalyzer.check('web/ok21.js', src), src)
		bad = (
			'const wrapper = { wrap: (_, f) => f };\nwrapper.wrap(obj, function (a, b, c, d, e) { return a; });\n',
			"define(['mage/utils/wrapper'], function (wrapper) {\n\treturn function (t) { t.send = wrapper.wrap(t.send, function (orig, a, b, c, d, e) { return orig(a, b, c, d, e); }); };\n});\n",
			"define(['mage/utils/wrapper'], function (w) {\n\tother.wrap(x, function (a, b, c, d, e) { return a; });\n});\n",
			"define(['mage/utils/wrapper'], function (w) {\n\tfunction myWrap(orig, a, b, c, d, e) { return orig(a, b, c, d, e); }\n\tt.send = w.wrap(t.send, myWrap);\n});\n",
		)
		for src in bad:
			self.assertTrue(PolyglotFuncParamsAnalyzer.check('web/bad21.js', src), src)
	# 2026-12-27
	# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
	# https://github.com/dmitry-ai/harness/issues/1120
	# @used-by :mod:`unittest`
	def t22(self) -> None:
		ok = (
			'function parse(a: string, b: number, c: boolean, d: string): void;\nfunction parse(...args: unknown[]): void {}\n',
			'interface SubApi extends BaseApi {\n\t/** @override */\n\tonEvent(a: number, b: number, c: number, d: number, e: number): void;\n}\n',
			'abstract class SubBase extends Base {\n\tabstract override run(a: number, b: number, c: number, d: number, e: number): void;\n}\n',
			'interface Clean { cb(a: (x1: number, x2: number, x3: number, x4: number, x5: number) => void, b: number): void; }\n',
			'class Sub extends Base {\n\toverride parse(a: string, b: number, c: boolean, d: string, e: number): void;\n\toverride parse(...args: unknown[]): void {}\n}\n',
		)
		for src in ok:
			self.assertEqual([], PolyglotFuncParamsAnalyzer.check('web/ok22.ts', src), src)
		bad = (
			'function parse(a: string, b: number, c: boolean, d: string, e: number): void;\nfunction parse(...args: unknown[]): void {}\n',
			'class Svc {\n\tparse(a: string, b: number, c: boolean, d: string, e: number): void;\n\tparse(...args: unknown[]): void {}\n}\n',
			'interface Api {\n\tonEvent(a: number, b: number, c: number, d: number, e: number): void;\n}\n',
			'abstract class Base {\n\tabstract run(a: number, b: number, c: number, d: number, e: number): void;\n}\n',
			'interface LocalApi { run(a: number, b: number, c: number, d: number, e: number, f: number): void; }\nclass Svc implements LocalApi { override run(a: number, b: number, c: number, d: number, e: number, f: number): void {} }\n',
		)
		for src in bad:
			self.assertTrue(PolyglotFuncParamsAnalyzer.check('web/bad22.ts', src), src)
	# 2026-12-27
	# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
	# https://github.com/dmitry-ai/harness/issues/1120
	# @used-by :mod:`unittest`
	def t23(self) -> None:
		ok = (
			'declare class Ext { constructor(a: number, b: number, c: number, d: number, e: number); run(a: number, b: number, c: number, d: number, e: number): void; }\n',
			'declare abstract class BaseExt { abstract run(a: number, b: number, c: number, d: number, e: number): void; }\n',
			"declare module 'ext' { export function call(a: number, b: number, c: number, d: number, e: number): void; }\n",
			'declare global { interface Window { onExt(a: number, b: number, c: number, d: number, e: number): void; } }\n',
			'class Dto {\n\tconstructor(a: string, b: number, c: boolean, d: string, e: number);\n\tconstructor(public a: string, public b: number, public c: boolean, public d: string, public e: number) {}\n}\n',
			'class Sub extends Base {\n\t/** @override */\n\trun(a: string, b: number, c: boolean, d: string, e: number): void;\n\trun(...args: unknown[]): void {}\n}\n',
			"define(['mage/utils/wrapper'], w => {\n\tfunction wrapFn(orig: any, a: number, b: number, c: number, d: number): void;\n\tfunction wrapFn(orig: any, ...args: any[]): void {}\n\tt.send = w.wrap(t.send, wrapFn);\n});\n",
			"const w: Wrapper = require('mage/utils/wrapper');\nt.run = w.wrap(t.run, (orig, a, b, c, d) => orig(a, b, c, d));\n",
			"const factory: FactoryFn = (a, b, c, d, e) => a;\ndefine(['a', 'b', 'c', 'd', 'e'], factory);\n",
			"(function umd(root, factory) { define(['a', 'b', 'c', 'd', 'e'], factory); })(this, function (a, b, c, d, e) { return a; });\n",
		)
		for src in ok:
			self.assertEqual([], PolyglotFuncParamsAnalyzer.check('web/ok23.ts', src), src)
		bad = (
			'interface Foo { run(a: number, b: number, c: number, d: number, e: number): void; }\nclass Foo { run(a: number): void {} }\n',
			"define(['a', 'b', 'c', 'd', 'e'], factory);\nfunction top(factory = (a, b, c, d, e) => a) {}\n",
			"const bad: factory = (a, b, c, d, e) => a;\ndefine(['a', 'b', 'c', 'd', 'e'], factory);\n",
		)
		for src in bad:
			self.assertTrue(PolyglotFuncParamsAnalyzer.check('web/bad23.ts', src), src)
	# 2026-12-28
	# "Scope PHP Override aliases per namespace block in CODE-4":
	# https://github.com/dmitry-ai/harness/issues/1144
	# @used-by :mod:`unittest`
	# @uses :class:`Df.Harness.Gate.PhpFuncParamsScanner.PhpFuncParamsScanner`
	# @uses :class:`Df.Harness.Gate.PhpHeaderContextScanner.PhpHeaderContextScanner`
	def t24(self) -> None:
		ok = (
			'<?php\nnamespace First { class A {} }\nnamespace { class B extends Base { #[Override] public function f($a, $b, $c, $d, $e) {} } }\n',
			'<?php\nnamespace First { use Other\\Override; class A {} }\nnamespace { class B extends Base { #[Override] public function f($a, $b, $c, $d, $e) {} } }\n',
			'<?php\nnamespace A;\nuse Other\\Fake as Override;\nclass X {}\nnamespace B;\nuse Override;\nclass Y extends Base { #[Override] public function g($a, $b, $c, $d, $e) {} }\n',
		)
		for src in ok:
			self.assertEqual([], PolyglotFuncParamsAnalyzer.check('app/NsOk.php', src), src)
		bad = (
			'<?php\nnamespace First { use Override as Ov; class A extends Base { #[Ov] public function f($a, $b, $c, $d, $e) {} } }\nnamespace Second { class B extends Base { #[Ov] public function g($a, $b, $c, $d, $e) {} } }\n',
			'<?php\nnamespace First { class A {} }\nnamespace { use Other\\Override; class B extends Base { #[Override] public function f($a, $b, $c, $d, $e) {} } }\n',
			'<?php\nnamespace A;\nuse Override as Ov;\nclass X extends Base { #[Ov] public function f($a, $b, $c, $d, $e) {} }\nnamespace B;\nclass Y extends Base { #[Ov] public function g($a, $b, $c, $d, $e) {} }\n',
		)
		for src in bad:
			self.assertTrue(PolyglotFuncParamsAnalyzer.check('app/NsBad.php', src), src)
	# 2026-12-28
	# "Extract Java EnumConstScanner to harden Java CODE-4 checks":
	# https://github.com/dmitry-ai/harness/issues/1167
	# @used-by :mod:`unittest`
	# @uses :class:`Df.Harness.Xref.Java.EnumConstScanner.EnumConstScanner`
	def t25(self) -> None:
		ok = 'public enum Calc implements Api {\n\tSUM {\n\t\t@Override\n\t\tpublic int apply(int a, int b, int c, int d, int e) { return 0; }\n\t};\n}\n'
		self.assertEqual([], PolyglotFuncParamsAnalyzer.check('src/main/java/Calc.java', ok))
		bad = (
			'public class Sub extends Base {\n\t@Override\n\tpublic static void fake(int a, int b, int c, int d, int e) {}\n}\n',
			'public class Sub extends Base {\n\t@Override\n\tpublic Sub(int a, int b, int c, int d, int e) {}\n}\n',
			'public class Sub extends Base {\n\t/** @override */\n\tpublic Sub(int a, int b, int c, int d, int e) {}\n}\n',
			'public enum Calc {\n\tSUM {\n\t\tvoid helper(int a, int b, int c, int d, int e) {}\n\t};\n}\n',
			'public enum Op {\n\t@Ann PLUS("+") {\n\t\tvoid helper(int a, int b, int c, int d, int e) {}\n\t};\n\tOp(String s) {}\n}\n',
		)
		for src in bad:
			self.assertTrue(PolyglotFuncParamsAnalyzer.check('src/main/java/Bad.java', src), src)
		base = 'public class L {\n\tvoid a() { var f = (p1, p2, p3, p4, p5) -> p1; }\n\tvoid b() {}\n}\n'
		self.assertEqual([], PolyglotFuncParamsAnalyzer.check('src/main/java/L.java', base + '// ok\n', baseline_source=base))
		cur = base.replace('void b() {}', 'void b() { var g = (q1, q2, q3, q4, q5) -> q1; }')
		self.assertTrue(PolyglotFuncParamsAnalyzer.check('src/main/java/L.java', cur, baseline_source=base))
	# 2026-12-29
	# "Extract Java EnumConstScanner to harden Java CODE-4 checks":
	# https://github.com/dmitry-ai/harness/issues/1167
	# @used-by :mod:`unittest`
	# @uses :class:`Df.Harness.Xref.Java.EnumConstScanner.EnumConstScanner`
	def t26(self) -> None:
		anon_arg = 'public enum Op {\n\tADD(new Helper() {\n\t\tvoid bad(int a, int b, int c, int d, int e) {}\n\t});\n\tOp(Object o) {}\n}\n'
		self.assertTrue(PolyglotFuncParamsAnalyzer.check('src/main/java/Op.java', anon_arg))
		ov_base = 'public class O {\n\tvoid f(int x) { var a = (p1, p2, p3, p4, p5) -> p1; }\n\tvoid f(String s) {}\n}\n'
		ov_cur = ov_base.replace('void f(String s) {}', 'void f(String s) { var b = (q1, q2, q3, q4, q5) -> q1; }')
		self.assertEqual([], PolyglotFuncParamsAnalyzer.check('src/main/java/O.java', ov_base + '// ok\n', baseline_source=ov_base))
		self.assertTrue(PolyglotFuncParamsAnalyzer.check('src/main/java/O.java', ov_cur, baseline_source=ov_base))
