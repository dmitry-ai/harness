# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Apps.Magento.Aspect.PhpDiAbiCompatibilityCheck import PhpDiAbiCompatibilityCheck
from Df.Apps.Magento.Common.ComposerModuleLocator import ComposerModuleLocator
from Df.Apps.Magento.Common.PhpDiXmlScanner import PhpDiXmlScanner
from Df.Harness.App.AppRegistry import AppRegistry
from Df.Harness.Aspect.AspectRegistry import AspectRegistry
from Df.Harness.Aspect.GateEngine import GateEngine
from Df.Harness.Aspect.Polarity import Polarity
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
import json
import tempfile
import unittest
# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
class T91(unittest.TestCase):
	_WT = Path(__file__).resolve().parents[2]
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :meth:`T91.t2()`
	# @used-by :meth:`T91.t3()`
	# @used-by :meth:`T91.t4()`
	# @used-by :meth:`T91.t5()`
	# @used-by :meth:`T91.t7()`
	# @used-by :meth:`T91.t8()`
	@staticmethod
	def _eval(pkg: Path, rel: str, cur: str, *, base: str | None=None) -> tuple:
		fp = pkg / rel
		tgt = TargetDescriptor(surface='code_file', path=fp.as_posix(), tool_name='edit_file', file_ext='.php', repo_root=pkg.as_posix())
		return PhpDiAbiCompatibilityCheck().evaluate(StageContext(stage=Stage.PRE_TOOL, target=tgt, raw_text=cur, baseline_text=base))
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :meth:`T91.t1()`
	# @used-by :meth:`T91.t2()`
	# @used-by :meth:`T91.t3()`
	# @used-by :meth:`T91.t4()`
	# @used-by :meth:`T91.t5()`
	# @used-by :meth:`T91.t7()`
	# @used-by :meth:`T91.t8()`
	@staticmethod
	def _seed(root: Path, name: str='mage2pro/core') -> Path:
		pkg = root / 'vendor' / name
		pkg.mkdir(parents=True, exist_ok=True)
		(pkg / 'composer.json').write_text(json.dumps({'name': name, 'type': 'magento2-module'}), encoding='utf-8')
		return pkg
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		specs = {s.id: s for s in AppRegistry.aspect_specs_for_apps(('magento',), primary=self._WT)}
		sp = specs[PhpDiAbiCompatibilityCheck.ASPECT_ID]
		self.assertEqual((Polarity.DEFAULT_ENFORCED, True, frozenset({Stage.PRE_TOOL, Stage.GIT_STAGED}), 'MAGENTO-2'), (sp.polarity, sp.waivable, sp.stages, sp.rule_ref))
		with tempfile.TemporaryDirectory() as td:
			pkg = self._seed(Path(td).resolve())
			old = '<?php\nnamespace Df\\Payment\\Block;\nuse Magento\\Payment\\Model\\MethodInterface as IM;\nclass Info { function m():IM {return $this->x;} }'
			new = '<?php\nnamespace Df\\Payment\\Block;\nuse Df\\Payment\\Method as M;\nclass Info { function m():M {return $this->x;} }'
			reg = AspectRegistry()
			reg.register(sp)
			eng = GateEngine(reg)
			tgt = TargetDescriptor(surface='code_file', path='Payment/Block/Info.php', file_ext='.php', repo_root=pkg.as_posix())
			ctx = StageContext(stage=Stage.GIT_STAGED, target=tgt, raw_text=new, baseline_text=old)
			self.assertEqual('deny', eng.evaluate(Stage.GIT_STAGED, tgt, ctx)['decision'])
			pol = TurnAspectPolicy(grants={PhpDiAbiCompatibilityCheck.ASPECT_ID: frozenset({'code_file'})}, policy_sha256='wt3b')
			self.assertEqual('allow', eng.evaluate(Stage.GIT_STAGED, tgt, ctx, pol)['decision'])
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			pkg = self._seed(Path(td).resolve())
			base = '<?php\nnamespace Df\\Payment;\nclass ConfigProvider { final function __construct($module = null) {$this->_mc = $module;} }'
			body_edit = base.replace('$this->_mc = $module;', '$this->_mc = (string)$module;')
			with patch.object(ComposerModuleLocator, 'read_manifest', side_effect=AssertionError('unexpected manifest I/O')), patch.object(PhpDiXmlScanner, 'find_argument_refs', side_effect=AssertionError('unexpected di.xml scan')):
				self.assertEqual((), self._eval(pkg, 'Payment/ConfigProvider.php', body_edit, base=base))
				self.assertEqual((), self._eval(pkg, 'Payment/ConfigProvider.php', base, base=None))
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			core, dp, ngp = (self._seed(root, 'mage2pro/core'), self._seed(root, 'mage2pro/dragonpay'), self._seed(root, 'ngp/core'))
			di = dp / 'etc/frontend/di.xml'
			di.parent.mkdir(parents=True, exist_ok=True)
			di.write_text("<config xmlns:xsi='http://www.w3.org/2001/XMLSchema-instance'><virtualType name='Dfe\\Dragonpay\\ConfigProvider' type='Df\\Payment\\ConfigProvider'><arguments><argument name='module' xsi:type='string'>Dfe_Dragonpay</argument></arguments></virtualType><virtualType name='Dfe\\Dragonpay\\SubProvider' type='Dfe\\Dragonpay\\ConfigProvider'><arguments><argument name='extra' xsi:type='string'>1</argument></arguments></virtualType></config>", encoding='utf-8')
			base = '<?php\nnamespace Df\\Payment;\nclass ConfigProvider { final function __construct($module = null, $extra = null, $unused = null) {} }'
			bad = base.replace('$module = null', '$m = null')
			bad_chain = base.replace('$extra = null', '$e = null')
			ok_unref = base.replace('$unused = null', '$u = null')
			ok_add = base.replace('$unused = null', '$unused = null, $opt = null')
			self.assertTrue(any(('module' in v.message and 'di.xml' in v.message for v in self._eval(core, 'Payment/ConfigProvider.php', bad, base=base))))
			self.assertTrue(any(('extra' in v.message and 'di.xml' in v.message for v in self._eval(core, 'Payment/ConfigProvider.php', bad_chain, base=base))))
			self.assertEqual((), self._eval(core, 'Payment/ConfigProvider.php', ok_unref, base=base))
			self.assertEqual((), self._eval(core, 'Payment/ConfigProvider.php', ok_add, base=base))
			self.assertEqual((), self._eval(ngp, 'Payment/ConfigProvider.php', bad, base=base))
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			pkg = self._seed(Path(td).resolve())
			cases_bad = (
				('<?php\nnamespace Df\\P;\nuse Magento\\Payment\\Model\\MethodInterface as IM;\nclass B { function m():IM {} }', '<?php\nnamespace Df\\P;\nuse Df\\Payment\\Method as M;\nclass B { function m():M {} }'),
				('<?php\nnamespace Df\\P;\nclass B { protected function s():?string {} }', '<?php\nnamespace Df\\P;\nclass B { protected function s():string {} }'),
				('<?php\nnamespace Df\\P;\nclass B { function v():int|string {} }', '<?php\nnamespace Df\\P;\nclass B { function v():int {} }'),
				('<?php\nnamespace Df\\P;\nclass B { function u() {} }', '<?php\nnamespace Df\\P;\nclass B { function u():string {} }'),
			)
			for old, new in cases_bad:
				self.assertTrue(any(('return type' in v.message.lower() for v in self._eval(pkg, 'P/B.php', new, base=old))), new)
			cases_ok = (
				('<?php\nnamespace Df\\P;\nuse Df\\Payment\\Method as M;\nclass B { function m():M {} }', '<?php\nnamespace Df\\P;\nuse Magento\\Payment\\Model\\MethodInterface as IM;\nclass B { function m():IM {} }'),
				('<?php\nnamespace Df\\P;\nclass B { function s():string {} }', '<?php\nnamespace Df\\P;\nclass B { function s():?string {} }'),
				('<?php\nnamespace Df\\P;\nclass B { function a():array {} }', '<?php\nnamespace Df\\P;\nclass B { function a():iterable {} }'),
				('<?php\nnamespace Df\\P;\nclass B { private function p():?string {} }', '<?php\nnamespace Df\\P;\nclass B { private function p():string {} }'),
			)
			for old, new in cases_ok:
				self.assertEqual((), self._eval(pkg, 'P/B.php', new, base=old), new)
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			pkg = self._seed(Path(td).resolve())
			cases_bad = (
				('<?php\nnamespace Df\\P;\nclass B { function f($x) {} }', '<?php\nnamespace Df\\P;\nclass B { function f(string $x) {} }'),
				('<?php\nnamespace Df\\P;\nclass B { function f(?string $x) {} }', '<?php\nnamespace Df\\P;\nclass B { function f(string $x) {} }'),
				('<?php\nnamespace Df\\P;\nclass B { function f(string $x = "") {} }', '<?php\nnamespace Df\\P;\nclass B { function f(string $x) {} }'),
				('<?php\nnamespace Df\\P;\nclass B { function f(string $x) {} }', '<?php\nnamespace Df\\P;\nclass B { function f(string $x, int $y) {} }'),
			)
			for old, new in cases_bad:
				self.assertTrue(any(('parameter' in v.message.lower() for v in self._eval(pkg, 'P/B.php', new, base=old))), new)
			cases_ok = (
				('<?php\nnamespace Df\\P;\nclass B { function f(string $x) {} }', '<?php\nnamespace Df\\P;\nclass B { function f(?string $x) {} }'),
				('<?php\nnamespace Df\\P;\nclass B { function f(string $x) {} }', '<?php\nnamespace Df\\P;\nclass B { function f($x) {} }'),
				('<?php\nnamespace Df\\P;\nclass B { function f(string $x) {} }', '<?php\nnamespace Df\\P;\nclass B { function f(string $x, int $y = 0) {} }'),
			)
			for old, new in cases_ok:
				self.assertEqual((), self._eval(pkg, 'P/B.php', new, base=old), new)
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		PhpDiXmlScanner.clear_cache()
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			di = root / 'etc/frontend/di.xml'
			di.parent.mkdir(parents=True)
			di.write_text("<config xmlns:xsi='http://www.w3.org/2001/XMLSchema-instance'><virtualType name='A' type='B'/><virtualType name='B' type='A'/><type name='Df\\Foo'><arguments><argument name='bar' xsi:type='string'>1</argument></arguments></type></config>", encoding='utf-8')
			self.assertEqual({'bar': [di.as_posix()]}, PhpDiXmlScanner.find_argument_refs((root,), 'Df\\Foo', ('bar', 'baz')))
			di.write_text("<config xmlns:xsi='http://www.w3.org/2001/XMLSchema-instance'><type name='Df\\Foo'><arguments><argument name='bar' xsi:type='string'>1</argument><argument name='baz' xsi:type='string'>2</argument></arguments></type></config>", encoding='utf-8')
			res = PhpDiXmlScanner.find_argument_refs((root,), 'Df\\Foo', ('bar', 'baz'))
			self.assertEqual({'bar': [di.as_posix()], 'baz': [di.as_posix()]}, res)
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			pkg = self._seed(Path(td).resolve())
			bad = (
				('<?php\nnamespace Df\\P;\nclass B { function f():string {} }', '<?php\nnamespace Df\\P;\nclass B { function f():object {} }'),
				('<?php\nnamespace Df\\P;\nclass B { function f():object {} }', '<?php\nnamespace Df\\P;\nclass B { function f():self {} }'),
				('<?php\nnamespace Df\\P;\nclass B { function f():int {} }', '<?php\nnamespace Df\\P;\nclass B { function f():MethodInterface {} }'),
				('<?php\nnamespace Df\\P;\nclass B { function f(string ...$x) {} }', '<?php\nnamespace Df\\P;\nclass B { function f(string $x) {} }'),
				('<?php\nnamespace Df\\P;\nclass B { function f(string $x = null) {} }', '<?php\nnamespace Df\\P;\nclass B { function f(string $x = "") {} }'),
			)
			for old, new in bad:
				self.assertTrue(self._eval(pkg, 'P/B.php', new, base=old), new)
			ok = (
				('<?php\nnamespace Df\\P;\nuse Df\\Payment\\Method as M;\nclass B { function m():?M {} }', '<?php\nnamespace Df\\P;\nuse Magento\\Payment\\Model\\MethodInterface as IM;\nclass B { function m():?IM {} }'),
				('<?php\nnamespace Df\\P;\nclass B { function f():self {} }', '<?php\nnamespace Df\\P;\nclass B { function f():object {} }'),
				('<?php\nnamespace Df\\P;\nclass B { function f(string $x = null) {} }', '<?php\nnamespace Df\\P;\nclass B { function f(?string $x = "") {} }'),
			)
			for old, new in ok:
				self.assertEqual((), self._eval(pkg, 'P/B.php', new, base=old), new)
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		PhpDiXmlScanner.clear_cache()
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			stale_v, cur_core = (root / 'stale/vendor/mage2pro', self._seed(root / 'active', 'mage2pro/core'))
			stale_core, stale_dp = (self._seed(root / 'stale', 'mage2pro/core'), self._seed(root / 'stale', 'mage2pro/dragonpay'))
			for p, arg in ((stale_core / 'Payment/etc/frontend/di.xml', 'stale_arg'), (stale_dp / 'Sub/etc/frontend/di.xml', 'sib_arg')):
				p.parent.mkdir(parents=True, exist_ok=True)
				p.write_text(f"<config xmlns:xsi='http://www.w3.org/2001/XMLSchema-instance'><type name='Df\\P\\Cfg'><arguments><argument name='{arg}' xsi:type='string'>1</argument></arguments></type></config>", encoding='utf-8')
			base = '<?php\nnamespace Df\\P;\nclass Cfg { function __construct($stale_arg = null, $sib_arg = null) {} }'
			with patch.object(PhpDiXmlScanner, 'DEFAULT_MAGE2PRO_ROOT', stale_v), patch.object(tempfile, 'gettempdir', return_value=str(root / '__other_tmp__')):
				self.assertEqual((), self._eval(cur_core, 'P/Cfg.php', base.replace('$stale_arg', '$s'), base=base))
				self.assertTrue(any(('sib_arg' in v.message for v in self._eval(cur_core, 'P/Cfg.php', base.replace('$sib_arg', '$b'), base=base))))
	# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		tgt = TargetDescriptor(surface='code_file', path='README.md', tool_name='edit_file', file_ext='.md', repo_root=self._WT.as_posix())
		ctx = StageContext(stage=Stage.PRE_TOOL, target=tgt)
		with patch.object(StageContext, 'baseline_text', side_effect=AssertionError('unexpected read')), patch.object(StageContext, 'raw_text', side_effect=AssertionError('unexpected read')):
			self.assertEqual((), PhpDiAbiCompatibilityCheck().evaluate(ctx))
	# 2026-12-28
	# "Update PhpDiXmlScanner DEFAULT_MAGE2PRO_ROOT to C:/work/m":
	# https://github.com/dmitry-ai/harness/issues/1189
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		# 2026-12-28
		# "Update PhpDiXmlScanner default root to 𝐖/2/latest/⛯":
		# https://github.com/dmitry-ai/harness/issues/1194
		self.assertEqual(Path('C:/work/m/\u2c0f/\u227b/\u2655/\u26ef/\U0001d416/2/latest/\u26ef/vendor/mage2pro'), PhpDiXmlScanner.DEFAULT_MAGE2PRO_ROOT)