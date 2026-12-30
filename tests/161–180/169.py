# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Apps.Magento.Aspect.MagentoModuleMirrorCompatCheck import MagentoModuleMirrorCompatCheck
from Df.Harness.App.AppRegistry import AppRegistry
from Df.Harness.Aspect.AspectRegistry import AspectRegistry
from Df.Harness.Aspect.GateEngine import GateEngine
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageAdapter import StageAdapter
import atexit
import json
import tempfile
import unittest
# 2026-12-30
# "Enforce Magento module mirroring and optional-module compatibility":
# https://github.com/dmitry-ai/harness/issues/1333
class T169(unittest.TestCase):
	_ENG: GateEngine | None = None
	_SEED: dict[str, Path] = {}
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		bad_p = self._eval('Framework/GraphQL/EnvelopeValidator.php', '<?php\nnamespace Df\\Framework\\GraphQL;\nfinal class EnvelopeValidator {}')
		bad_d = self._eval('Framework/etc/graphql/di.xml', "<config><type name='A'/></config>")
		bad_h = self._eval('Framework/Log/Handler/GraphQL.php', '<?php\nnamespace Df\\Framework\\Log\\Handler;\nfinal class GraphQL {}')
		ok_p = self._eval('GraphQL/EnvelopeValidator.php', '<?php\nnamespace Df\\GraphQL;\nfinal class EnvelopeValidator {}')
		ok_d = self._eval('GraphQL/etc/graphql/di.xml', "<config><type name='A'/></config>")
		self.assertTrue(any(('Df_GraphQL' in v.message for v in bad_p)))
		self.assertTrue(any(('Df_GraphQL' in v.message for v in bad_d)))
		self.assertTrue(any(('Df_GraphQL' in v.message for v in bad_h)))
		self.assertEqual((), ok_p)
		self.assertEqual((), ok_d)
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		bad_xml = "<config><module name='Df_GraphQL' setup_version='1.0.0'><sequence><module name='Magento_GraphQl'/><module name='Df_Core'/></sequence></module></config>"
		bad_inv = "<config><module name='Df_InventoryCatalog' setup_version='1.0.0'><sequence><module name='Magento_InventoryCatalog'/></sequence></module></config>"
		ok_xml = "<config><module name='Df_GraphQL' setup_version='1.0.0'><sequence><module name='Df_Core'/></sequence></module></config>"
		self.assertTrue(any(('Magento_GraphQl' in v.message for v in self._eval('GraphQL/etc/module.xml', bad_xml))))
		self.assertTrue(any(('Magento_InventoryCatalog' in v.message for v in self._eval('InventoryCatalog/etc/module.xml', bad_inv))))
		self.assertEqual((), self._eval('GraphQL/etc/module.xml', ok_xml))
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		bad_php = '<?php\nnamespace Df\\GraphQL\\Plugin;\nuse Magento\\GraphQl\\Controller\\HttpRequestValidator\\HttpVerbValidator as Sb;\nfinal class HttpVerbValidator {\n\tfunction aroundValidate(Sb $sb, \\Closure $f):void {$f();}\n}'
		ok_php = '<?php\nnamespace Df\\GraphQL\\Plugin;\nuse Magento\\GraphQl\\Helper\\Query\\Logger\\LogData;\nfinal class Front {\n\tfunction aroundValidate($sb, \\Closure $f):void {if (df_class_exists(LogData::class)) {$f();}}\n}'
		self.assertTrue(any(('Magento\\GraphQl' in v.message for v in self._eval('GraphQL/Plugin/HttpVerbValidator.php', bad_php))))
		self.assertEqual((), self._eval('GraphQL/Plugin/Front.php', ok_php))
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		bad_php = '<?php\nnamespace Df\\GraphQL\\Plugin;\nuse Magento\\GraphQl\\Helper\\Query\\Logger\\LogData;\nfinal class A {\n\tfunction f(LogData $d):void {}\n}'
		two_php = '<?php\nnamespace Df\\GraphQL\\Plugin;\nuse Magento\\GraphQl\\Helper\\Query\\Logger\\LogData;\nfinal class A {\n\tfunction f(LogData $d):void {}\n\tfunction g(LogData $e):void {}\n}'
		self.assertEqual((), self._eval('GraphQL/Plugin/A.php', bad_php, baseline=bad_php))
		self.assertTrue(self._eval('GraphQL/Plugin/A.php', two_php, baseline=bad_php))
		self.assertEqual((), self._eval('GraphQL/Plugin/A.php', bad_php, pkg_dir=self._SEED['other']))
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		specs = AppRegistry.aspect_specs_for_apps(('magento',))
		ids = {s.id for s in specs}
		self.assertIn('magento.module_mirror_compat', ids)
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		cases = (
			'<?php\nuse Magento\\GraphQl\\Helper\\Query\\Logger\\{LogData, Other};\nfinal class C { function __construct(private LogData $d) {} }',
			'<?php\nuse Foo\\Bar, Magento\\GraphQl\\Helper\\Query\\Logger\\LogData;\nfinal class C { function f(#[Attr] /** doc */ LogData ...$ds):void {} }',
			'<?php\nuse Magento\\GraphQl\\Helper\\Query\\Logger\\LogData;\nfinal class C { function f((LogData&\\Countable)|null $d):void {} }',
			'<?php\nuse Magento\\AdobeStockImageAdminUi\\Model\\Config;\n$fn = fn(Config $c) => $c;',
		)
		for idx, php in enumerate(cases):
			self.assertTrue(self._eval(f'GraphQL/C{idx}.php', php), f'case {idx} missed optional typehint')
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		trait_php = '<?php\nnamespace Df\\GraphQL;\nuse Magento\\GraphQl\\Helper\\Query\\Logger\\LogData;\nfinal class C {\n\tuse SomeTrait { helper as LogData; }\n\tfunction f(LogData $d):void {$x = $this->namespace;}\n}'
		call_php = '<?php\nnamespace Df\\GraphQL;\nfinal class C {\n\tfunction g($obj):void {$obj->fn(\\Magento\\GraphQl\\Foo::$x); bar(fn: \\Magento\\GraphQl\\Foo::$x);}\n}'
		self.assertTrue(self._eval('GraphQL/TraitCase.php', trait_php))
		self.assertEqual((), self._eval('GraphQL/CallCase.php', call_php))
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		nested = self._SEED['core'].parent / 'test/m/vendor/mage2pro/core'
		nested.mkdir(parents=True, exist_ok=True)
		(nested / 'composer.json').write_text(json.dumps({'name': 'mage2pro/core', 'type': 'magento2-module'}), encoding='utf-8')
		abs_p = (nested / 'GraphQL/Plugin/HttpVerbValidator.php').as_posix()
		bad_php = '<?php\nuse Magento\\GraphQl\\Helper\\Query\\Logger\\LogData;\nfinal class C { function f(LogData $d):void {} }'
		_, ctx = StageAdapter.for_pre_tool({'cwd': str(nested), 'toolCall': {'args': {'Path': abs_p}, 'name': 'write_file'}}, raw_text=bad_php, surface='code_file')
		self.assertTrue(MagentoModuleMirrorCompatCheck().evaluate(ctx))
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by :meth:`T169.t1()`
	# @used-by :meth:`T169.t2()`
	# @used-by :meth:`T169.t3()`
	# @used-by :meth:`T169.t4()`
	# @used-by :meth:`T169.t6()`
	# @used-by :meth:`T169.t7()`
	def _eval(self, rel: str, raw: str, *, baseline: str | None=None, pkg_dir: Path | None=None) -> tuple:
		root = self._SEED['core'] if None is pkg_dir else pkg_dir
		tgt, ctx = StageAdapter.for_git_staged(rel, raw, baseline_text=baseline, repo_root=str(root), surface='code_file')
		if None is not baseline:
			eng = self._ENG
			r = tuple((v for v in eng.evaluate(Stage.GIT_STAGED, tgt, ctx)['violations'] if MagentoModuleMirrorCompatCheck.ASPECT_ID == v.aspect_id))
		else:
			r = MagentoModuleMirrorCompatCheck().evaluate(ctx)
		return r
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by tests/161–180/169.py
	@classmethod
	def _seed(cls) -> dict[str, Path]:
		cls._td = tempfile.TemporaryDirectory()
		atexit.register(cls._td.cleanup)
		base = Path(cls._td.name).resolve()
		core, other = (base / 'core', base / 'other')
		core.mkdir()
		other.mkdir()
		(core / 'composer.json').write_text(json.dumps({'name': 'mage2pro/core', 'type': 'magento2-module'}), encoding='utf-8')
		(other / 'composer.json').write_text(json.dumps({'name': 'acme/custom', 'type': 'magento2-module'}), encoding='utf-8')
		spec = next((s for s in AppRegistry.aspect_specs_for_apps(('magento',)) if MagentoModuleMirrorCompatCheck.ASPECT_ID == s.id))
		reg = AspectRegistry()
		reg.register(spec)
		cls._ENG = GateEngine(reg)
		return {'core': core, 'other': other}
# 2026-12-30
# "Enforce Magento module mirroring and optional-module compatibility":
# https://github.com/dmitry-ai/harness/issues/1333
T169._SEED = T169._seed()