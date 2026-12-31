# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Apps.Magento.Aspect.PhpTestHygieneCheck import PhpTestHygieneCheck
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
# 2026-12-27
# "Recognize PHPUnit static self::assert calls in SubstantiveTestChecker":
# https://github.com/dmitry-ai/harness/issues/1114
from Df.Harness.Tdd.SubstantiveTestChecker import SubstantiveTestChecker
import json
import tempfile
import unittest
# 2026-12-27 "Strict mage2pro PHPUnit hygiene": https://github.com/dmitry-ai/harness/issues/1076
class T90(unittest.TestCase):
	# 2026-12-27 "Strict mage2pro PHPUnit hygiene": https://github.com/dmitry-ai/harness/issues/1076
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			m2p, ngp = (self._seed(root, 'mage2pro/core'), self._seed(root, 'ngp/core'))
			bad_cls = "<?php\nnamespace Df\\Payment\\Test;\nfinal class MethodTest extends \\Df\\Core\\TestCase {\n\t/** @test */\n\tfunction t01():void {self::assertTrue(true);}\n}"
			bad_mth = "<?php\nnamespace Df\\Payment\\Test;\nfinal class Method extends \\Df\\Core\\TestCase {\n\tfunction testFooBar():void {self::assertTrue(true);}\n}"
			bad_dig = "<?php\nnamespace Df\\Payment\\Test;\nfinal class Method extends \\Df\\Core\\TestCase {\n\t/** @test */\n\tfunction t1():void {self::assertTrue(true);}\n}"
			no_tag = "<?php\nnamespace Df\\Payment\\Test;\nfinal class Method extends \\Df\\Core\\TestCase {\n\tfunction t00():void {}\n}"
			self.assertTrue(any(('suffix' in v.message.lower() for v in self._eval(m2p, 'Payment/Test/MethodTest.php', bad_cls))))
			self.assertTrue(any(('testFooBar' in v.message for v in self._eval(m2p, 'Payment/Test/Method.php', bad_mth))))
			self.assertTrue(any(('t1' in v.message for v in self._eval(m2p, 'Payment/Test/Method.php', bad_dig))))
			self.assertTrue(any(('@test' in v.message for v in self._eval(m2p, 'Payment/Test/Method.php', no_tag))))
			self.assertEqual((), self._eval(ngp, 'Test/Unit/MethodTest.php', bad_mth.replace('\\Df\\Core\\TestCase', '\\PHPUnit\\Framework\\TestCase')))
	# 2026-12-27 "Strict mage2pro PHPUnit hygiene": https://github.com/dmitry-ai/harness/issues/1076
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			m2p = self._seed(Path(td).resolve())
			dyn = "<?php\nnamespace Df\\Payment\\Test;\nfinal class Method extends \\Df\\Core\\TestCase {\n\t/** @test */\n\tfunction t01():void {\n\t\t$s = $this->createStub(\\stdClass::class);\n\t\t$this->assertSame($s, $s);\n\t\t$this->once();\n\t}\n\n\tprotected function setUp():void {}\n}"
			ok = "<?php\nnamespace Df\\Payment\\Test;\nfinal class Method extends \\Df\\Core\\TestCase {\n\t/** @test */\n\tfunction t01():void {\n\t\t$s = self::createStub(\\stdClass::class);\n\t\t$m = $this->createMock(\\stdClass::class);\n\t\tself::assertNotSame($s, $m);\n\t\tself::once();\n\t}\n\n\tprotected function setUp():void {}\n}"
			viols = [v.message for v in self._eval(m2p, 'Payment/Test/Method.php', dyn)]
			self.assertTrue(any(('createstub' in m.lower() for m in viols)) and any(('assertsame' in m.lower() for m in viols)) and any(('once' in m.lower() for m in viols)), viols)
			self.assertEqual((), self._eval(m2p, 'Payment/Test/Method.php', ok))
	# 2026-12-27 "Strict mage2pro PHPUnit hygiene": https://github.com/dmitry-ai/harness/issues/1076
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			m2p = self._seed(Path(td).resolve())
			bad_s = "<?php\nnamespace Df\\Payment\\Test;\nuse Magento\\Quote\\Model\\Quote\\Payment as QP;\nfinal class Method extends \\Df\\Core\\TestCase {\n\t/** @test */\n\tfunction t01():void {\n\t\t$qp = self::createStub(QP::class); /** @var QP $qp */\n\t\tself::assertNotNull($qp);\n\t}\n\n\tprotected function setUp():void {}\n}"
			bad_m = "<?php\nnamespace Df\\Payment\\Test;\nuse Magento\\Framework\\DB\\Adapter\\AdapterInterface as IA;\nfinal class Method extends \\Df\\Core\\TestCase {\n\t/** @test */\n\tfunction t01():void {\n\t\t$c = $this->createMock(IA::class); /** @var IA $c */\n\t\tself::assertNotNull($c);\n\t}\n\n\tprotected function setUp():void {}\n}"
			ok_int = "<?php\nnamespace Df\\Payment\\Test;\nuse Magento\\Framework\\DB\\Adapter\\AdapterInterface as IA;\nuse Magento\\Quote\\Model\\Quote\\Payment as QP;\nuse PHPUnit\\Framework\\MockObject\\MockObject as MO;\nuse PHPUnit\\Framework\\MockObject\\Stub;\nfinal class Method extends \\Df\\Core\\TestCase {\n\t/** @test */\n\tfunction t01():void {\n\t\t$qp = self::createStub(QP::class); /** @var QP&Stub $qp */\n\t\t$c = $this->createMock(IA::class); /** @var IA&MO $c */\n\t\tself::assertNotSame($qp, $c);\n\t}\n\n\tprotected function setUp():void {}\n}"
			self.assertTrue(any(('&Stub' in v.message for v in self._eval(m2p, 'Payment/Test/Method.php', bad_s))))
			self.assertTrue(any(('&MockObject' in v.message for v in self._eval(m2p, 'Payment/Test/Method.php', bad_m))))
			self.assertEqual((), self._eval(m2p, 'Payment/Test/Method.php', ok_int))
	# 2026-12-27 "Strict mage2pro PHPUnit hygiene": https://github.com/dmitry-ai/harness/issues/1076
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			m2p = self._seed(Path(td).resolve())
			bad_acc = "<?php\nnamespace Df\\Payment\\Test;\nfinal class ConfigProvider extends \\Df\\Core\\TestCase {\n\t/** @test */\n\tfunction t01():void {\n\t\t$rp = new \\ReflectionProperty(\\stdClass::class, 'x');\n\t\t$rp->setAccessible(true);\n\t}\n}"
			no_gap = "<?php\nnamespace Df\\Payment\\Test;\nfinal class Method extends \\Df\\Core\\TestCase {\n\t/** @test */\n\tfunction t00():void {}\n\t/** @test */\n\tfunction t01():void {self::assertTrue(true);}\n}"
			two_gap = "<?php\nnamespace Df\\Payment\\Test;\nfinal class Method extends \\Df\\Core\\TestCase {\n\t/** @test */\n\tfunction t00():void {}\n\n\n\t/** @test */\n\tfunction t01():void {self::assertTrue(true);}\n}"
			ok_anon = "<?php\nnamespace Df\\Payment\\Test;\nfinal class Method extends \\Df\\Core\\TestCase {\n\t/** @test */\n\tfunction t00():void {}\n\n\t/** @test */\n\tfunction t01():void {\n\t\t$x = new class {\n\t\t\tfunction a():int {return 1;}\n\t\t\tfunction b():int {return 2;}\n\t\t};\n\t\tself::assertSame(1, $x->a());\n\t}\n}"
			self.assertTrue(any(('setAccessible' in v.message for v in self._eval(m2p, 'Payment/Test/ConfigProvider.php', bad_acc))))
			self.assertTrue(any(('II/A.1.3' in v.message for v in self._eval(m2p, 'Payment/Test/Method.php', no_gap))))
			self.assertTrue(any(('II/A.1.3' in v.message for v in self._eval(m2p, 'Payment/Test/Method.php', two_gap))))
			self.assertEqual((), self._eval(m2p, 'Payment/Test/Method.php', ok_anon))
	# 2026-12-27 "Strict mage2pro PHPUnit hygiene": https://github.com/dmitry-ai/harness/issues/1076
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			m2p = self._seed(Path(td).resolve())
			no_setup = "<?php\nnamespace Df\\Payment\\Test;\nfinal class Method extends \\Df\\Core\\TestCase {\n\t/** @test */\n\tfunction t01():void {\n\t\t$s = self::createStub(\\stdClass::class);\n\t\tself::assertNotNull($s);\n\t}\n}"
			om_test = "<?php\nnamespace Df\\Payment\\Test;\nfinal class ConfigProvider extends \\Df\\Core\\TestCase {\n\t/** @test */\n\tfunction t01():void {\n\t\t$s = self::createStub(\\stdClass::class);\n\t\t$x = df_om()->create(\\stdClass::class);\n\t\tself::assertNotSame($s, $x);\n\t}\n}"
			self.assertTrue(any(('setUp():void {}' in v.message for v in self._eval(m2p, 'Payment/Test/Method.php', no_setup))))
			self.assertEqual((), self._eval(m2p, 'Payment/Test/ConfigProvider.php', om_test))
	# 2026-12-27 "Strict mage2pro PHPUnit hygiene": https://github.com/dmitry-ai/harness/issues/1076
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			m2p = self._seed(Path(td).resolve())
			leg = "<?php\nnamespace Df\\Payment\\Test;\nfinal class OldTest extends \\Df\\Core\\TestCase {\n\tfunction testOld():void {$this->assertTrue(true);}\n\tfunction testOld2():void {$this->assertTrue(true);}\n}"
			self.assertEqual((), self._eval(m2p, 'Payment/Test/OldTest.php', leg.replace('true', '1 === 1', 1), base=leg))
			added = leg[:-1] + "\tfunction testBrandNew():void {$this->assertTrue(true);}\n}"
			viols = [v.message for v in self._eval(m2p, 'Payment/Test/OldTest.php', added, base=leg)]
			self.assertTrue(any(('testBrandNew' in m for m in viols)) and any(('II/A.1.3' in m for m in viols)), viols)
	# 2026-12-27 "Strict mage2pro PHPUnit hygiene": https://github.com/dmitry-ai/harness/issues/1076
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			m2p = self._seed(Path(td).resolve())
			ml_ok = "<?php\nnamespace Df\\Payment\\Test;\nfinal class Method extends \\Df\\Core\\TestCase {\n\t/** @test */\n\tfunction t01():void {\n\t\t$j = '{\n\t\"a\": 1\n}';\n\t\t$h = <<<'EOF'\n/*\n}\nEOF;\n\t\tself::assertNotSame($j, $h);\n\t}\n\n\t/** @test */\n\tfunction t02():void {self::assertTrue(true);}\n}"
			self.assertEqual((), self._eval(m2p, 'Payment/Test/Method.php', ml_ok))
			hd_bad = ml_ok.replace('\n\n\t/** @test */\n\tfunction t02', '\n\t/** @test */\n\tfunction t02')
			self.assertTrue(any(('II/A.1.3' in v.message for v in self._eval(m2p, 'Payment/Test/Method.php', hd_bad))))
			multi_var = "<?php\nnamespace Df\\Payment\\Test;\nuse Magento\\Quote\\Model\\Quote\\Payment as QP;\nfinal class Method extends \\Df\\Core\\TestCase {\n\t/** @test */\n\tfunction t01():void {\n\t\t/**\n\t\t * @var int $x\n\t\t * @var QP $qp\n\t\t */\n\t\t$qp = self::createStub(QP::class);\n\t\tself::assertNotNull($qp);\n\t}\n\n\tprotected function setUp():void {}\n}"
			self.assertTrue(any(('&Stub' in v.message for v in self._eval(m2p, 'Payment/Test/Method.php', multi_var))))
	# 2026-12-27 "Strict mage2pro PHPUnit hygiene": https://github.com/dmitry-ai/harness/issues/1076
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			m2p = self._seed(Path(td).resolve())
			base = "<?php\nnamespace Df\\Payment\\Test;\nfinal class Leg extends \\Df\\Core\\TestCase {\n\t/** @test */\n\tfunction t01():void {$this->assertTrue(true);}\n\t/** @test */\n\tfunction t02():void {self::assertTrue(true);}\n}"
			ins_ok = base.replace('\t/** @test */\n\tfunction t01', '\t/** @test */\n\tfunction t00():void {}\n\n\t/** @test */\n\tfunction t01')
			self.assertEqual((), self._eval(m2p, 'Payment/Test/Leg.php', ins_ok, base=base))
			ins_bad = base.replace('\t/** @test */\n\tfunction t01', '\t/** @test */\n\tfunction t00():void {}\n\t/** @test */\n\tfunction t01').replace('}\n\t/** @test */\n\tfunction t02', '}\n\n\t/** @test */\n\tfunction t02')
			self.assertTrue(any(('II/A.1.3' in v.message for v in self._eval(m2p, 'Payment/Test/Leg.php', ins_bad, base=base))))
			add_dyn = base[:-1] + "\n\t/** @test */\n\tfunction t03():void {$this->assertTrue(true);}\n}"
			self.assertTrue(any(('asserttrue' in v.message.lower() for v in self._eval(m2p, 'Payment/Test/Leg.php', add_dyn, base=base))))
			scoped = "<?php\nnamespace Df\\Payment\\Test;\nfinal class Helper { function fail():void {} function check():void {$this->assertValid();} }\nfinal class Method extends \\Df\\Core\\TestCase {\n\t/** @test */\n\tfunction t01():void {\n\t\t$x = new class { function go():void {$this->fail();} };\n\t\tself::assertNotNull($x);\n\t}\n}"
			self.assertEqual((), self._eval(m2p, 'Payment/Test/Method.php', scoped))
			self.assertTrue(any(('fail' in v.message for v in self._eval(m2p, 'Payment/Test/Method.php', scoped.replace('self::assertNotNull($x);', '$this->fail();')))))
	# 2026-12-27 "Strict mage2pro PHPUnit hygiene": https://github.com/dmitry-ai/harness/issues/1076
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			m2p = self._seed(Path(td).resolve())
			om_alias = "<?php\nnamespace Df\\Payment\\Test;\nuse Magento\\Framework\\App\\ObjectManager as OM;\nfinal class Method extends \\Df\\Core\\TestCase {\n\t/** @test */\n\tfunction t01():void {\n\t\t$s = self::createStub(\\stdClass::class);\n\t\tself::assertNotSame($s, OM::getInstance());\n\t}\n}"
			self.assertEqual((), self._eval(m2p, 'Payment/Test/Method.php', om_alias))
			for bad_m in ('/** @test */\n\tfunction shouldValidate():void {}', '/** @test */\n\tfunction T01():void {}', 'function test():void {}'):
				src = f"<?php\nnamespace Df\\Payment\\Test;\nfinal class Method extends \\Df\\Core\\TestCase {{\n\t{bad_m}\n}}"
				self.assertTrue(any(('t00/t01..' in v.message for v in self._eval(m2p, 'Payment/Test/Method.php', src))), bad_m)
			caset = "<?php\nnamespace Dfe\\Stripe\\Test;\nfinal class Card extends \\Dfe\\Stripe\\Test\\CaseT {\n\t/** @test */\n\tfunction t01():void {self::assertNotNull(self::createStub(\\stdClass::class));}\n}"
			self.assertTrue(any(('setUp():void {}' in v.message for v in self._eval(m2p, 'Test/Card.php', caset))))
	# 2026-12-27
	# "Recognize PHPUnit static self::assert calls in SubstantiveTestChecker":
	# https://github.com/dmitry-ai/harness/issues/1114
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		for call in ('self::assertTrue(true);', 'static::assertSame(1, 1);', 'parent::assertFalse(false);'):
			src = f"<?php\nnamespace Df\\Framework\\Test;\nfinal class Sample extends \\Df\\Core\\TestCase {{\n\t/** @test */\n\tfunction t01():void {{{call}}}\n}}"
			ok, err = SubstantiveTestChecker('Framework/Test/Sample.php', src).check_content()
			self.assertTrue(ok, f'{call}: {err}')
		stub = "<?php\nnamespace Df\\Framework\\Test;\nfinal class EmptyStub extends \\Df\\Core\\TestCase {\n\t/** @test */\n\tfunction t01():void {$x = 1;}\n}"
		ok_stub, _ = SubstantiveTestChecker('Framework/Test/EmptyStub.php', stub).check_content()
		self.assertFalse(ok_stub)
	# 2026-12-30
	# "Extract PhpTestStrictRules and ban manual autoloaders, require/eval, and setUpBeforeClass class_exists in PHP tests":
	# https://github.com/dmitry-ai/harness/issues/1426
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			m2p = self._seed(Path(td).resolve())
			bad_al = '\n'.join(('<?php', 'namespace Df\\Catalog\\Test;', 'final class Img extends \\Df\\Core\\TestCase {', '\tstatic function setUpBeforeClass():void {', '\t\tspl_autoload_register(static function():void {});', '\t\tclass_exists(\\stdClass::class);', '\t\tinterface_exists(\\Countable::class);', '\t}', '', '\t/** @test */', '\tfunction t01():void {self::assertTrue(true);}', '}'))
			bad_req = '\n'.join(('<?php', 'namespace Df\\Catalog\\Test;', 'final class Req extends \\Df\\Core\\TestCase {', '\t/** @test */', '\tfunction t01():void {', '\t\trequire_once "a.php";', '\t\teval("1;");', '\t\tself::assertTrue(true);', '\t}', '}'))
			ok_m = '\n'.join(('<?php', 'namespace Df\\Catalog\\Test;', 'final class Ok extends \\Df\\Core\\TestCase {', '\t/** @test */', '\tfunction t01():void {', '\t\t$m = $this->createMock(\\stdClass::class);', '\t\t$m->require("x");', '\t\tself::assertNotNull($m);', '\t}', '', '\tprotected function setUp():void {}', '}'))
			v_al = [v.message.lower() for v in self._eval(m2p, 'Catalog/Test/Img.php', bad_al)]
			v_rq = [v.message.lower() for v in self._eval(m2p, 'Catalog/Test/Req.php', bad_req)]
			self.assertTrue(any(('spl_autoload_register' in m for m in v_al)) and any(('class_exists' in m for m in v_al)) and any(('interface_exists' in m for m in v_al)), v_al)
			self.assertTrue(any(('require_once' in m for m in v_rq)) and any(('eval' in m for m in v_rq)), v_rq)
			self.assertEqual((), self._eval(m2p, 'Catalog/Test/Ok.php', ok_m))
	# 2026-12-30
	# "Extract PhpTestStrictRules and ban manual autoloaders, require/eval, and setUpBeforeClass class_exists in PHP tests":
	# https://github.com/dmitry-ai/harness/issues/1426
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			ngp = self._seed(root, 'ngp/core', req={'mage2pro/core': '*', 'php': '>=7.4.0'})
			owned = self._seed(root, 'acme/owned', req={'php': '>=7.4.0'})
			ext = self._seed(root, 'third/pkg', req={'php': '>=7.4.0'})
			cfg = root / 'ꘖ/apps/magento/config.json'
			cfg.parent.mkdir(parents=True, exist_ok=True)
			cfg.write_text(json.dumps({'owned_modules': {'acme/owned': {'scope': 'dedicated'}}}), encoding='utf-8')
			bad = '\n'.join(('<?php', 'namespace Ngp\\Core\\Test;', 'final class Sample extends \\PHPUnit\\Framework\\TestCase {', '\t/** @test */', '\tfunction t01():void {', '\t\tspl_autoload_unregister(static function():void {});', '\t\tinclude "b.php";', '\t\t$s = $this->createStub(\\stdClass::class);', '\t\tself::assertNotNull($s);', '\t}', '', '\tprotected function setUp():void {}', '}'))
			v_ngp = [v.message.lower() for v in self._eval(ngp, 'Test/Sample.php', bad)]
			v_own = [v.message.lower() for v in self._eval(owned, 'Test/Sample.php', bad)]
			self.assertTrue(any(('spl_autoload_unregister' in m for m in v_ngp)) and any(('include' in m for m in v_ngp)) and any(('createstub' in m for m in v_ngp)), v_ngp)
			self.assertTrue(any(('spl_autoload_unregister' in m for m in v_own)) and any(('createstub' in m for m in v_own)), v_own)
			self.assertEqual((), self._eval(ext, 'Test/Unit/ExtTest.php', '\n'.join(('<?php', 'namespace Third\\Pkg\\Test;', 'final class ExtTest extends \\PHPUnit\\Framework\\TestCase {', '\tfunction testBar():void {self::assertTrue(true);}', '}'))))
	# 2026-12-30
	# "Extract PhpTestStrictRules and ban manual autoloaders, require/eval, and setUpBeforeClass class_exists in PHP tests":
	# https://github.com/dmitry-ai/harness/issues/1426
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			m2p = self._seed(root)
			ngp = self._seed(root, 'ngp/core', req={'mage2pro/core': '*', 'php': '>=7.4.0'})
			php8_ok = '\n'.join(('<?php', 'namespace Df\\Require\\Test;', 'use Foo\\Include\\Bar;', 'final class Ok extends \\Df\\Core\\TestCase {', '\tpublic const int REQUIRE = 1;', '', '\t/** @test */', '\tfunction t01():void {', '\t\t$m = $this->createMock(\\stdClass::class);', '\t\t$m->go(include: true, require: 1);', '\t\tself::assertNotNull($m);', '\t}', '', '\tprotected function setUp():void {}', '}'))
			self.assertEqual((), self._eval(m2p, 'Catalog/Test/Ok.php', php8_ok))
			base_p = '\n'.join(('<?php', 'namespace Df\\Catalog\\Test;', 'final class R extends \\Df\\Core\\TestCase {', '\tstatic function setUpBeforeClass():void {class_exists(\\stdClass::class);}', '}'))
			more_p = base_p.replace('class_exists(\\stdClass::class);', 'class_exists(\\stdClass::class); class_exists(\\Countable::class);')
			self.assertEqual(1, len(self._eval(m2p, 'Catalog/Test/R.php', more_p, base=base_p)))
			direct = '\n'.join(('<?php', 'namespace Ngp\\Core\\Test;', 'final class Clean extends \\PHPUnit\\Framework\\TestCase {', '\t/** @test */', '\tfunction t01():void {self::assertNotNull(self::createStub(\\stdClass::class));}', '}'))
			self.assertEqual((), self._eval(ngp, 'Test/Clean.php', direct))
	# 2026-12-31
	# "Recognize C++ test assertion macros in SubstantiveTestChecker":
	# https://github.com/dmitry-ai/harness/issues/1573
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		for call in ('DF_CHECK(a, 1 == 1);', 'EXPECT_EQ(1, 1);', 'ASSERT_TRUE(true);', 'REQUIRE(1 == 1);', 'CHECK(1 == 1);', 'static_assert(true);'):
			src = f'int main() {{\n\t{call}\n\treturn 0;\n}}'
			ok, err = SubstantiveTestChecker('tests/sample_test.cpp', src).check_content()
			self.assertTrue(ok, f'{call}: {err}')
		ok_stub, _ = SubstantiveTestChecker('tests/empty_test.cpp', 'int main() {\n\tint x = 1;\n\treturn x;\n}').check_content()
		self.assertFalse(ok_stub)
	# 2026-12-27 "Strict mage2pro PHPUnit hygiene": https://github.com/dmitry-ai/harness/issues/1076
	# @used-by :meth:`T90.t1()`
	# @used-by :meth:`T90.t11()`
	# @used-by :meth:`T90.t12()`
	# @used-by :meth:`T90.t13()`
	# @used-by :meth:`T90.t2()`
	# @used-by :meth:`T90.t3()`
	# @used-by :meth:`T90.t4()`
	# @used-by :meth:`T90.t5()`
	# @used-by :meth:`T90.t6()`
	# @used-by :meth:`T90.t7()`
	# @used-by :meth:`T90.t8()`
	# @used-by :meth:`T90.t9()`
	@staticmethod
	def _eval(pkg: Path, rel: str, php: str, *, base: str | None=None) -> tuple:
		fp = pkg / rel
		tgt = TargetDescriptor(surface='code_file', path=fp.as_posix(), tool_name='write_file', file_ext='.php', repo_root=pkg.as_posix())
		return PhpTestHygieneCheck().evaluate(StageContext(stage=Stage.PRE_TOOL, target=tgt, raw_text=php, baseline_text=base))
	# 2026-12-27 "Strict mage2pro PHPUnit hygiene": https://github.com/dmitry-ai/harness/issues/1076
	# @used-by :meth:`T90.t1()`
	# @used-by :meth:`T90.t11()`
	# @used-by :meth:`T90.t12()`
	# @used-by :meth:`T90.t13()`
	# @used-by :meth:`T90.t2()`
	# @used-by :meth:`T90.t3()`
	# @used-by :meth:`T90.t4()`
	# @used-by :meth:`T90.t5()`
	# @used-by :meth:`T90.t6()`
	# @used-by :meth:`T90.t7()`
	# @used-by :meth:`T90.t8()`
	# @used-by :meth:`T90.t9()`
	@staticmethod
	def _seed(root: Path, name: str='mage2pro/core', *, req: dict[str, str] | None=None) -> Path:
		pkg = root / 'vendor' / name
		pkg.mkdir(parents=True, exist_ok=True)
		(pkg / 'composer.json').write_text(json.dumps({'name': name, 'require': req or {'php': '>=7.1.0'}, 'type': 'magento2-module'}), encoding='utf-8')
		return pkg