# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Apps.Magento.Aspect.MagentoCodegenFinalCheck import MagentoCodegenFinalCheck
from Df.Harness.App.AppRegistry import AppRegistry
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
import tempfile
import unittest
# 2027-01-01
# "Add MagentoCodegenFinalCheck PRE_TOOL and GIT_STAGED aspect":
# https://github.com/dmitry-ai/harness/issues/1640
class T250(unittest.TestCase):
	# 2027-01-01
	# "Add MagentoCodegenFinalCheck PRE_TOOL and GIT_STAGED aspect":
	# https://github.com/dmitry-ai/harness/issues/1640
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		wt = Path(__file__).resolve().parents[2]
		spec = AppRegistry.find_aspect_spec('magento.codegen_final', primary=wt)
		specs = {spec.id: spec} if None is not spec else {}
		self.assertIn('magento.codegen_final', specs)
		# RATCHET-OK: AppRegistry.find_aspect_spec returns stages as an unordered frozenset
		self.assertEqual(frozenset({Stage.GIT_STAGED, Stage.PRE_TOOL}), frozenset(specs['magento.codegen_final'].stages))
		with tempfile.TemporaryDirectory() as td:
			mod = self._seed_mod(Path(td))
			bad = self._php('namespace Df\\Payment\\Block;\nuse Magento\\Framework\\View\\Element\\AbstractBlock as _P;\nfinal class CheckoutSuccess extends _P {}\n')
			viols = self._eval(mod / 'Block/CheckoutSuccess.php', bad)
			self.assertEqual(1, len(viols))
			self.assertIn('final class', viols[0].message)
			ok = self._php('namespace Df\\Payment\\Block;\nuse Magento\\Framework\\View\\Element\\AbstractBlock as _P;\n/** @final Unable to use the PHP «final» keyword here because of the M2 code generation. */\nclass CheckoutSuccess extends _P {}\n')
			self.assertEqual((), self._eval(mod / 'Block/CheckoutSuccess.php', ok))
	# 2027-01-01
	# "Add MagentoCodegenFinalCheck PRE_TOOL and GIT_STAGED aspect":
	# https://github.com/dmitry-ai/harness/issues/1640
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			mod = self._seed_mod(Path(td))
			ni = self._php('namespace Df\\Payment;\nuse Magento\\Framework\\Model\\AbstractModel as _P;\nuse Magento\\Framework\\ObjectManager\\NoninterceptableInterface as INon;\nfinal class Method extends _P implements INon {}\n')
			self.assertEqual((), self._eval(mod / 'Method.php', ni))
			obs = self._php('namespace Df\\Core\\Observer;\nuse Magento\\Framework\\Event\\ObserverInterface;\nfinal class Hit implements ObserverInterface {}\n')
			self.assertEqual((), self._eval(mod / 'Observer/Hit.php', obs))
			vo = self._php('namespace Df\\Core;\nfinal class O {}\n')
			self.assertEqual((), self._eval(mod / 'O.php', vo))
			tst = self._php('namespace Df\\Payment\\Test\\Block;\nuse Magento\\Framework\\View\\Element\\AbstractBlock as _P;\nfinal class FakeBlock extends _P {}\n')
			self.assertEqual((), self._eval(mod / 'Test/Block/FakeBlock.php', tst))
	# 2027-01-01
	# "Add MagentoCodegenFinalCheck PRE_TOOL and GIT_STAGED aspect":
	# https://github.com/dmitry-ai/harness/issues/1640
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			mod = self._seed_mod(Path(td))
			typo = self._php('namespace Df\\Payment\\Block;\nuse Magento\\Framework\\View\\Element\\AbstractBlock as _P;\n/** @final Unable to use the PHP «final» keyword because of the M2 code generation. */\nclass CheckoutSuccess extends _P {}\n')
			v_typo = self._eval(mod / 'Block/CheckoutSuccess.php', typo)
			self.assertEqual(1, len(v_typo))
			self.assertIn('@final Unable to use the PHP', v_typo[0].message)
			both = self._php('namespace Df\\Config\\Plugin;\n/** @final Unable to use the PHP «final» keyword here because of the M2 code generation. */\nfinal class Fieldset {}\n')
			v_both = self._eval(mod / 'Plugin/Fieldset.php', both)
			self.assertEqual(1, len(v_both))
			self.assertIn('simultaneously', v_both[0].message)
			ctor = self._php('namespace Df\\Payment\\Block;\nuse Magento\\Framework\\View\\Element\\AbstractBlock as _P;\nclass BadCtor extends _P {final function __construct() {}}\n')
			v_ctor = self._eval(mod / 'Block/BadCtor.php', ctor)
			self.assertEqual(1, len(v_ctor))
			self.assertIn('__construct', v_ctor[0].message)
	# 2027-01-01
	# "Add MagentoCodegenFinalCheck PRE_TOOL and GIT_STAGED aspect":
	# https://github.com/dmitry-ai/harness/issues/1640
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			mod = self._seed_mod(Path(td))
			(mod / 'etc').mkdir(parents=True, exist_ok=True)
			(mod / 'etc/di.xml').write_text('<config><virtualType name="Dfe\\Demo\\Virt" type="Dfe\\Demo\\Service"/></config>', encoding='utf-8')
			src = self._php('namespace Dfe\\Demo;\nfinal class Service {}\n')
			viols = self._eval(mod / 'Service.php', src)
			self.assertEqual(1, len(viols))
			self.assertIn('Service', viols[0].message)
			(mod / 'etc/di.xml').write_text('<config><type name="Dfe\\Demo\\Other"><arguments><argument name="s" xsi:type="object">Dfe\\Demo\\Proxied\\Proxy</argument></arguments></type></config>', encoding='utf-8')
			v_px = self._eval(mod / 'Proxied.php', self._php('namespace Dfe\\Demo;\nfinal class Proxied {}\n'))
			self.assertEqual(1, len(v_px))
			(mod / 'view/frontend/layout').mkdir(parents=True, exist_ok=True)
			(mod / 'view/frontend/layout/default.xml').write_text('<page><block class="Dfe\\Demo\\LayBlock"/></page>', encoding='utf-8')
			v_lay = self._eval(mod / 'LayBlock.php', self._php('namespace Dfe\\Demo;\nfinal class LayBlock {}\n'))
			self.assertEqual(1, len(v_lay))
	# 2027-01-01
	# "Add MagentoCodegenFinalCheck PRE_TOOL and GIT_STAGED aspect":
	# https://github.com/dmitry-ai/harness/issues/1640
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			mod = self._seed_mod(Path(td))
			(mod / 'etc').mkdir(parents=True, exist_ok=True)
			(mod / 'etc/di.xml').write_text('<config><type name="Dfe\\Demo\\Api\\FooInterface"><plugin name="p1" type="Dfe\\Demo\\P"/></type><type name="Dfe\\Demo\\Api\\OffA"><plugin name="p2" type="Dfe\\Demo\\P" disabled="true"/></type><type name="Dfe\\Demo\\Api\\OffB"><plugin name="p3" type="Dfe\\Demo\\P" disabled="1"/></type></config>', encoding='utf-8')
			v_st = self._eval(mod / 'Model/Foo.php', self._php('namespace Dfe\\Demo\\Model;\nuse Dfe\\Demo\\Api\\FooInterface;\nfinal class Foo implements FooInterface {}\n'), stage=Stage.GIT_STAGED)
			self.assertEqual(1, len(v_st))
			self.assertEqual((), self._eval(mod / 'Model/A.php', self._php('namespace Dfe\\Demo\\Model;\nuse Dfe\\Demo\\Api\\OffA;\nfinal class A implements OffA {}\n'), stage=Stage.GIT_STAGED))
			self.assertEqual((), self._eval(mod / 'Model/B.php', self._php('namespace Dfe\\Demo\\Model;\nuse Dfe\\Demo\\Api\\OffB;\nfinal class B implements OffB {}\n')))
			v_priv = self._eval(mod / 'Block/P.php', self._php('namespace Dfe\\Demo\\Block;\nuse Magento\\Framework\\View\\Element\\{AbstractBlock as _P, Template};\nclass P extends _P {private function __construct() {}}\n'))
			v_prot = self._eval(mod / 'Block/Q.php', self._php('namespace Dfe\\Demo\\Block;\nuse Magento\\Framework\\View\\Element\\{AbstractBlock as _P, Template};\nfinal class Q extends _P {protected function __construct() {}}\n'))
			self.assertEqual((1, 2), (len(v_priv), len(v_prot)))
	# 2027-01-01
	# "Add MagentoCodegenFinalCheck PRE_TOOL and GIT_STAGED aspect":
	# https://github.com/dmitry-ai/harness/issues/1640
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			mod = self._seed_mod(Path(td))
			ok_attr = self._php('namespace Dfe\\Demo\\Block;\nuse Magento\\Framework\\View\\Element\\AbstractBlock as _P;\n/** @final Unable to use the PHP «final» keyword here because of the M2 code generation. */\n#[\\AllowDynamicProperties]\nclass Good extends _P {#[MyAttr(private: false, final: true)] public function __construct() {}}\n')
			self.assertEqual((), self._eval(mod / 'Block/Good.php', ok_attr))
			bad_attr = self._php('namespace Dfe\\Demo\\Block;\nuse Magento\\Framework\\View\\Element\\AbstractBlock as _P;\n/** @final Bad wording */\n#[\\AllowDynamicProperties]\nclass BadAttr extends _P {}\n')
			self.assertEqual(1, len(self._eval(mod / 'Block/BadAttr.php', bad_attr)))
			rel_anon = self._php('namespace Dfe\\Demo\\Block;\nuse Magento\\Framework\\View\\Element\\AbstractBlock as _P;\nnamespace\\Util::run();\n$x = new class extends _P {};\nfinal class Real extends _P {}\n')
			v_ra = self._eval(mod / 'Block/Real.php', rel_anon)
			self.assertTrue(1 == len(v_ra) and 'Dfe\\Demo\\Block\\Real' in v_ra[0].message)
	# 2027-01-01
	# "Add MagentoCodegenFinalCheck PRE_TOOL and GIT_STAGED aspect":
	# https://github.com/dmitry-ai/harness/issues/1640
	# @used-by :meth:`T250.t1()`
	# @used-by :meth:`T250.t2()`
	# @used-by :meth:`T250.t3()`
	# @used-by :meth:`T250.t4()`
	# @used-by :meth:`T250.t5()`
	# @used-by :meth:`T250.t6()`
	@staticmethod
	def _eval(fp: Path, content: str, *, stage: Stage=Stage.PRE_TOOL):
		ctx = StageContext(stage=stage, target=TargetDescriptor(surface='code_file', path=fp.as_posix(), tool_name='write_file' if Stage.PRE_TOOL == stage else ''), raw_text=content)
		return MagentoCodegenFinalCheck().evaluate(ctx)
	# 2027-01-01
	# "Add MagentoCodegenFinalCheck PRE_TOOL and GIT_STAGED aspect":
	# https://github.com/dmitry-ai/harness/issues/1640
	# @used-by :meth:`T250.t1()`
	# @used-by :meth:`T250.t2()`
	# @used-by :meth:`T250.t3()`
	# @used-by :meth:`T250.t4()`
	# @used-by :meth:`T250.t5()`
	# @used-by :meth:`T250.t6()`
	@staticmethod
	def _php(body: str) -> str:
		return f'{"<?php"}\n{body}'
	# 2027-01-01
	# "Add MagentoCodegenFinalCheck PRE_TOOL and GIT_STAGED aspect":
	# https://github.com/dmitry-ai/harness/issues/1640
	# @used-by :meth:`T250.t1()`
	# @used-by :meth:`T250.t2()`
	# @used-by :meth:`T250.t3()`
	# @used-by :meth:`T250.t4()`
	# @used-by :meth:`T250.t5()`
	# @used-by :meth:`T250.t6()`
	@staticmethod
	def _seed_mod(root: Path) -> Path:
		mod = root / 'vendor/mage2pro/demo'
		mod.mkdir(parents=True, exist_ok=True)
		(mod / 'composer.json').write_text('{"name":"mage2pro/demo","type":"magento2-module"}', encoding='utf-8')
		return mod
if '__main__' == __name__:
	unittest.main()