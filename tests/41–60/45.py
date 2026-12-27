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
		ok_ts = 'type Cb = (a: number, b: number, c: number, d: number, e: number) => void;\ninterface Api { cb: (a: number, b: number, c: number, d: number, e: number) => void; }\nlet ref: Promise<(a: number, b: number, c: number, d: number, e: number) => void>;\nlet mapCb: Record<string, (a: number, b: number, c: number, d: number, e: number) => void>;\nlet directCb: (a: number, b: number, c: number, d: number, e: number) => void;\nconst x = fn as (a: number, b: number, c: number, d: number, e: number) => void;\n@Injectable()\nexport default class Svc { cb: (a: number, b: number, c: number, d: number, e: number) => void; constructor(a, b, c, d, e) {} override make(a, b, c, d, e): (x: number) => void { return fn; } }\nfunction f(a = new Map<string, number>(), b = 1, c = 2, d = 3) {}\n'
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
