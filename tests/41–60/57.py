# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Apps.Magento.Aspect.PhpTestHygieneCheck import PhpTestHygieneCheck
from Df.Harness.App.AppRegistry import AppRegistry
from Df.Harness.Aspect.GateEngine import GateEngine
from Df.Harness.Aspect.Polarity import Polarity
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
import json
import tempfile
import unittest
# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
class T57(unittest.TestCase):
	# 2026-12-31 "Pre-warm Magento aspect registry in T57":
	# https://github.com/dmitry-ai/harness/issues/1585
	_MAGENTO_REG = None
	_WRITE_TOOLS = frozenset({'apply_patch', 'edit', 'edit_file', 'multi_replace_file_content', 'patch', 'replace_file_content', 'write', 'write_file', 'write_to_file'})
	_WT = Path(__file__).resolve().parents[2]
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		specs = {s.id: s for s in AppRegistry.aspect_specs_for_apps(('magento',), primary=self._WT)}
		sp = specs[PhpTestHygieneCheck.ASPECT_ID]
		self.assertEqual((Polarity.DEFAULT_ENFORCED, True, frozenset({Stage.PRE_TOOL, Stage.GIT_STAGED}), self._WRITE_TOOLS), (sp.polarity, sp.waivable, sp.stages, sp.tool_selector))
		self.assertEqual('MAGENTO-2', sp.rule_ref)
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			pkg = self._seed_pkg(Path(td).resolve(), 'ngp/core', '>=8.1')
			bad_ref = "<?php\nnamespace Ngp\\Core\\Test;\nfinal class FooTest extends \\PHPUnit\\Framework\\TestCase {\n\tfunction testA():void {\n\t\t$rc = new \\ReflectionClass(\\stdClass::class);\n\t\t$src = file_get_contents($rc->getFileName());\n\t\t$this->assertStringContainsString('return $r;', $src);\n\t}\n}"
			bad_php = "<?php\nnamespace Ngp\\Core\\Test;\nfinal class BarTest extends \\PHPUnit\\Framework\\TestCase {\n\tfunction testA():void {\n\t\t$src = implode('', file(__DIR__ . '/../Model/Foo.php'));\n\t\t$this->assertStringNotContainsString('bad', $src);\n\t}\n}"
			ok_json = "<?php\nnamespace Ngp\\Core\\Test;\nfinal class BazTest extends \\PHPUnit\\Framework\\TestCase {\n\tfunction testA():void {\n\t\t$raw = file_get_contents(__DIR__ . '/fixture.json');\n\t\t$this->assertSame('{}', $raw);\n\t}\n}"
			self.assertTrue(any(('source-grep' in v.message.lower() for v in self._eval(pkg, 'Test/Unit/FooTest.php', bad_ref, stage=Stage.PRE_TOOL))))
			self.assertTrue(any(('source-grep' in v.message.lower() for v in self._eval(pkg, 'Test/Unit/BarTest.php', bad_php, stage=Stage.GIT_STAGED))))
			self.assertEqual((), self._eval(pkg, 'Test/Unit/BazTest.php', ok_json))
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			m2p, ngp = (self._seed_pkg(root, 'mage2pro/core', '>=7.1.0'), self._seed_pkg(root, 'ngp/core', '>=8.1'))
			bad_alias = "<?php\nnamespace Df\\Qa\\Test\\Trace;\nuse PHPUnit\\Framework\\TestCase as _P;\nfinal class FormatterTest extends _P { function t01():void { $this->assertSame(1, 1); } }"
			bad_pu75 = "<?php\nnamespace Df\\Qa\\Test\\Trace;\nfinal class Formatter extends \\Df\\Core\\TestCase { function t01():void { $this->assertStringContainsString('a', 'ab'); } }"
			# 2026-12-27 "Strict mage2pro PHPUnit hygiene": https://github.com/dmitry-ai/harness/issues/1076
			ok_m2p = "<?php\nnamespace Df\\Qa\\Test\\Trace;\nfinal class Formatter extends \\Df\\Core\\TestCase { /** @test */ function t01():void { self::assertTrue(false !== strpos('ab', 'a')); } }"
			ok_poly = "<?php\nnamespace Df\\Qa\\Test\\Trace;\nfinal class Formatter extends \\Df\\Core\\TestCase { protected function assertStringContainsString($n, $h):void {} /** @test */ function t01():void { $this->assertStringContainsString('a', 'ab'); } }"
			self.assertTrue(any(('TestCase' in v.message for v in self._eval(m2p, 'Qa/Test/Trace/FormatterTest.php', bad_alias))))
			self.assertTrue(any(('PHPUnit 7.5+' in v.message for v in self._eval(m2p, 'Qa/Test/Trace/Formatter.php', bad_pu75, stage=Stage.GIT_STAGED))))
			self.assertEqual((), self._eval(m2p, 'Qa/Test/Trace/Formatter.php', ok_m2p))
			self.assertEqual((), self._eval(m2p, 'Qa/Test/Trace/Formatter.php', ok_poly))
			self.assertEqual((), self._eval(ngp, 'Test/Unit/OkTest.php', bad_alias))
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			pkg = self._seed_pkg(Path(td).resolve(), 'ngp/core', '>=8.1')
			bad_om = "<?php\nnamespace Ngp\\Core\\Test;\nuse Magento\\Framework\\App\\ObjectManager as OM;\nfinal class OmTest extends \\PHPUnit\\Framework\\TestCase { function testA():void { OM::setInstance($this->om); $this->assertTrue(true); } }"
			ok_om = "<?php\nnamespace Ngp\\Core\\Test;\nuse Magento\\Framework\\App\\ObjectManager as OM;\nfinal class OmTest extends \\PHPUnit\\Framework\\TestCase { function testA():void { OM::setInstance($this->om); $this->assertTrue(true); } protected function tearDown():void { OM::setInstance($this->prev); } }"
			self.assertTrue(any(('ObjectManager::setInstance' in v.message for v in self._eval(pkg, 'Test/Unit/OmTest.php', bad_om))))
			self.assertEqual((), self._eval(pkg, 'Test/Unit/OmTest.php', ok_om))
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			m_def, m_74, m_80 = (self._seed_pkg(root, 'mage2pro/alignet'), self._seed_pkg(root, 'ngp/v74', '^7.4 || ^8.1'), self._seed_pkg(root, 'ngp/v80', '>=8.0'))
			php_80 = "<?php\nnamespace Dfe\\Alignet\\Test;\nfinal class A extends \\Df\\Core\\TestCase { function t01():void { $this->assertTrue(str_starts_with('ab', 'a')); } }"
			# 2026-12-27 "Strict mage2pro PHPUnit hygiene": https://github.com/dmitry-ai/harness/issues/1076
			php_guard = "<?php\nnamespace Dfe\\Alignet\\Test;\nfinal class A extends \\Df\\Core\\TestCase { /** @test */ function t01():void { $ok = function_exists('str_starts_with') ? str_starts_with('ab', 'a') : true; self::assertTrue($ok); } }"
			php_cmt = "<?php\nnamespace Dfe\\Alignet\\Test;\nfinal class A extends \\Df\\Core\\TestCase { /** @test */ function t01():void { // str_starts_with('a', 'b')\n $s = 'str_contains(x)'; self::assertSame('str_contains(x)', $s); } }"
			self.assertTrue(any(('str_starts_with' in v.message and '7.1' in v.message for v in self._eval(m_def, 'Test/A.php', php_80))))
			self.assertTrue(any(('str_starts_with' in v.message and '7.4' in v.message for v in self._eval(m_74, 'Test/A.php', php_80, stage=Stage.GIT_STAGED))))
			self.assertEqual((), self._eval(m_80, 'Test/A.php', php_80))
			self.assertEqual((), self._eval(m_def, 'Test/A.php', php_guard))
			self.assertEqual((), self._eval(m_def, 'Test/A.php', php_cmt))
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			pkg = self._seed_pkg(Path(td).resolve(), 'mage2pro/core', '>=7.1.0')
			prod = "<?php\nnamespace Df\\Core;\nfinal class Helper { function f():bool { return str_starts_with('a', 'a'); } }"
			tc_base = "<?php\nnamespace Df\\Core;\nabstract class TestCaseBase extends \\PHPUnit\\Framework\\TestCase {}"
			self.assertEqual((), self._eval(pkg, 'Core/Helper.php', prod))
			self.assertEqual((), self._eval(pkg, 'Core/TestCaseBase.php', tc_base))
			self.assertEqual((), self._eval(pkg, 'Test/README.md', 'str_starts_with()'))
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			pkg = self._seed_pkg(Path(td).resolve(), 'mage2pro/core', '>=7.1.0')
			bad = "<?php\nnamespace Df\\Qa\\Test\\Trace;\nfinal class BadTest extends \\PHPUnit\\Framework\\TestCase { function t01():void { $this->assertTrue(str_starts_with('a', 'a')); } }"
			# 2026-12-31 "Pre-warm Magento aspect registry in T57":
			# https://github.com/dmitry-ai/harness/issues/1585
			eng = GateEngine(self._MAGENTO_REG)
			tgt = TargetDescriptor(surface='code_file', path='Qa/Test/Trace/BadTest.php', file_ext='.php', repo_root=pkg.as_posix())
			ctx = StageContext(stage=Stage.GIT_STAGED, target=tgt, raw_text=bad)
			self.assertEqual('deny', eng.evaluate(Stage.GIT_STAGED, tgt, ctx)['decision'])
			pol = TurnAspectPolicy(grants={PhpTestHygieneCheck.ASPECT_ID: frozenset({'code_file'})}, policy_sha256='w1b')
			self.assertEqual('allow', eng.evaluate(Stage.GIT_STAGED, tgt, ctx, pol)['decision'])
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			pkg = self._seed_pkg(Path(td).resolve(), 'mage2pro/core', '>=7.1.0')
			grp_use = "<?php\nnamespace Df\\Qa\\Test\\Trace;\nuse PHPUnit\\Framework\\{TestCase as _P};\nfinal class BadGrp extends _P { function t01():void { $this->assertTrue(true); } }"
			self.assertTrue(any(('TestCase' in v.message for v in self._eval(pkg, 'Qa/Test/Trace/BadGrp.php', grp_use))))
			# 2026-12-31 "Pre-warm Magento aspect registry in T57":
			# https://github.com/dmitry-ai/harness/issues/1585
			eng = GateEngine(self._MAGENTO_REG)
			tgt_pt = TargetDescriptor(surface='code_file', path=(pkg / 'Qa/Test/Trace/BadGrp.php').as_posix(), tool_name='write_file', file_ext='.php', repo_root=pkg.as_posix())
			ctx_pt = StageContext(stage=Stage.PRE_TOOL, target=tgt_pt, raw_text=grp_use)
			self.assertEqual('deny', eng.evaluate(Stage.PRE_TOOL, tgt_pt, ctx_pt)['decision'])
			# 2026-12-31
			# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
			# https://github.com/dmitry-ai/harness/issues/1456
			pol = TurnAspectPolicy(grants={PhpTestHygieneCheck.ASPECT_ID: frozenset({'code_file'}), 'magento.exemplar_grounding': frozenset({'code_file'})}, policy_sha256='w1b')
			self.assertEqual('allow', eng.evaluate(Stage.PRE_TOOL, tgt_pt, ctx_pt, pol)['decision'])
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			ngp, m2p = (self._seed_pkg(root, 'ngp/core', '>=8.1'), self._seed_pkg(root, 'mage2pro/core', '>=7.1.0'))
			ok_split = "<?php\nnamespace Ngp\\Core\\Test;\nfinal class STest extends \\PHPUnit\\Framework\\TestCase {\n\tfunction testJson():void { $this->assertNotEmpty(file_get_contents(__DIR__ . '/fixtures/response.json')); }\n\tfunction testUrl():void { $this->assertStringContainsString('/index.php/', '/index.php/a'); }\n}"
			bad_pos = "<?php\nnamespace Df\\Qa\\Test;\nfinal class P extends \\Df\\Core\\TestCase {\n\tfunction t01():void { $p = (new \\ReflectionClass(\\stdClass::class))->getFileName(); $s = file_get_contents($p); $this->assertTrue(false !== strpos($s, 'x')); }\n}"
			bad_rx = "<?php\nnamespace Df\\Qa\\Test;\nfinal class R extends \\Df\\Core\\TestCase {\n\tfunction t01():void { $s = file_get_contents(__DIR__ . '/../Model/A.php'); $this->assertSame(1, preg_match('/x/', $s)); }\n}"
			bad_kw = "<?php\nnamespace Df\\Qa\\Test;\nfinal class K extends \\Df\\Core\\TestCase {\n\tfunction h(string $s):bool { return \\str_starts_with($s, 'a'); }\n\tfunction t01():void { $this->assertTrue(false or \\str_starts_with('ab', 'a')); }\n}"
			bad_ret = "<?php\nnamespace Ngp\\Core\\Test;\nfinal class LTest extends \\PHPUnit\\Framework\\TestCase {\n\tfunction testA():string { $s = (false or \\file_get_contents(__DIR__ . '/../Model/A.php')); $this->assertStringContainsString('a', $s); return \\file_get_contents(__DIR__ . '/../Model/A.php'); }\n}"
			self.assertEqual((), self._eval(ngp, 'Test/Unit/STest.php', ok_split))
			self.assertTrue(any(('source-grep' in v.message.lower() for v in self._eval(m2p, 'Qa/Test/P.php', bad_pos))))
			self.assertTrue(any(('source-grep' in v.message.lower() for v in self._eval(m2p, 'Qa/Test/R.php', bad_rx))))
			self.assertTrue(any(('str_starts_with' in v.message for v in self._eval(m2p, 'Qa/Test/K.php', bad_kw))))
			self.assertTrue(any(('source-grep' in v.message.lower() for v in self._eval(ngp, 'Test/Unit/LTest.php', bad_ret))))
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			p7, pw, ph, m8 = (self._seed_pkg(root, 'ngp/c7', '^7 || ^8.1'), self._seed_pkg(root, 'ngp/cw', '7.* || ^8.1'), self._seed_pkg(root, 'ngp/ch', '7 - 8.2'), self._seed_pkg(root, 'mage2pro/modern', '^8'))
			# 2026-12-27 "Strict mage2pro PHPUnit hygiene": https://github.com/dmitry-ai/harness/issues/1076
			php8 = "<?php\nnamespace Df\\Qa\\Test;\nfinal class V extends \\Df\\Core\\TestCase { /** @test */ function t01():void { self::assertTrue(str_starts_with('ab', 'a')); } }"
			stub = "<?php\nnamespace Df\\Qa\\Test\\Stub;\nfinal class FakeLogger { function log(string $m):void {} }"
			mix = "<?php\nnamespace Df\\Qa\\Test;\nfinal class DummyItem { function id():int { return 1; } }\nfinal class Real extends \\Df\\Core\\TestCase { /** @test */ function t01():void { self::assertSame(1, (new DummyItem())->id()); } }"
			self.assertTrue(any(('7.0' in v.message for v in self._eval(p7, 'Test/V.php', php8))))
			self.assertTrue(any(('7.0' in v.message for v in self._eval(pw, 'Test/V.php', php8))))
			self.assertTrue(any(('7.0' in v.message for v in self._eval(ph, 'Test/V.php', php8))))
			self.assertEqual((), self._eval(m8, 'Qa/Test/V.php', php8))
			self.assertEqual((), self._eval(m8, 'Qa/Test/Stub/FakeLogger.php', stub))
			self.assertEqual((), self._eval(m8, 'Qa/Test/RealTest.php', mix))
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			ngp, m2p = (self._seed_pkg(root, 'ngp/core', '>=8.1'), self._seed_pkg(root, 'mage2pro/core', '>=7.1.0'))
			om_rp = "<?php\nnamespace Ngp\\Core\\Test;\nuse Magento\\Framework\\App\\ObjectManager as OM;\nfinal class RpTest extends \\PHPUnit\\Framework\\TestCase { function testA():void { OM::setInstance($this->om); } protected function tearDown():void { $r = new \\ReflectionProperty(OM::class, '_instance'); $r->setValue(null, $this->prev); } }"
			om_ac = "<?php\nnamespace Ngp\\Core\\Test;\nuse Magento\\Framework\\App\\ObjectManager as OM;\nfinal class AcTest extends \\PHPUnit\\Framework\\TestCase { public static function setUpBeforeClass():void { OM::setInstance(self::$om); } public static function tearDownAfterClass():void { (new \\ReflectionProperty(OM::class, '_instance'))->setValue(null, self::$prev); } }"
			# 2026-12-27 "Strict mage2pro PHPUnit hygiene": https://github.com/dmitry-ai/harness/issues/1076
			rel_ns = "<?php\nnamespace Df\\Core;\nnamespace\\helper();\nfinal class Ok extends TestCase { /** @test */ function t01():void { self::assertTrue(true); } }"
			two_ns = "<?php\nnamespace A { use Df\\Core\\TestCase as TC; }\nnamespace B { final class BadTest extends TC { function t01():void { $this->assertTrue(true); } } }"
			self.assertEqual((), self._eval(ngp, 'Test/Unit/RpTest.php', om_rp))
			self.assertEqual((), self._eval(ngp, 'Test/Unit/AcTest.php', om_ac))
			self.assertEqual((), self._eval(m2p, 'Core/Test/OkTest.php', rel_ns))
			self.assertTrue(any(('TestCase' in v.message for v in self._eval(m2p, 'Core/Test/TwoTest.php', two_ns))))
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :meth:`T57.t10()`
	# @used-by :meth:`T57.t11()`
	# @used-by :meth:`T57.t2()`
	# @used-by :meth:`T57.t3()`
	# @used-by :meth:`T57.t4()`
	# @used-by :meth:`T57.t5()`
	# @used-by :meth:`T57.t6()`
	# @used-by :meth:`T57.t8()`
	# @used-by :meth:`T57.t9()`
	@staticmethod
	def _eval(pkg: Path, rel: str, php: str, *, stage: Stage=Stage.PRE_TOOL) -> tuple:
		fp = pkg / rel
		tgt = TargetDescriptor(surface='code_file', path=rel if Stage.GIT_STAGED == stage else fp.as_posix(), tool_name='write_file' if Stage.PRE_TOOL == stage else None, file_ext=fp.suffix.lower(), repo_root=pkg.as_posix())
		return PhpTestHygieneCheck().evaluate(StageContext(stage=stage, target=tgt, raw_text=php))
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :meth:`T57.t10()`
	# @used-by :meth:`T57.t11()`
	# @used-by :meth:`T57.t2()`
	# @used-by :meth:`T57.t3()`
	# @used-by :meth:`T57.t4()`
	# @used-by :meth:`T57.t5()`
	# @used-by :meth:`T57.t6()`
	# @used-by :meth:`T57.t7()`
	# @used-by :meth:`T57.t8()`
	# @used-by :meth:`T57.t9()`
	@staticmethod
	def _seed_pkg(root: Path, name: str, php_req: str | None=None) -> Path:
		pkg = root / 'vendor' / name
		pkg.mkdir(parents=True, exist_ok=True)
		doc: dict = {'name': name, 'type': 'magento2-module', 'version': '1.0.0'}
		if None is not php_req:
			doc['require'] = {'php': php_req}
		(pkg / 'composer.json').write_text(json.dumps(doc), encoding='utf-8')
		# 2026-12-30
		# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
		# https://github.com/dmitry-ai/harness/issues/1437
		if 'mage2pro/core' == name:
			(pkg / 'Core/lib').mkdir(parents=True, exist_ok=True)
		return pkg
# 2026-12-31 "Pre-warm Magento aspect registry in T57":
# https://github.com/dmitry-ai/harness/issues/1585
T57._MAGENTO_REG = AppRegistry.sub_registry_for_apps(('magento',), primary=T57._WT)