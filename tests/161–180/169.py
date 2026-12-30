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
		# 2026-12-30
		# "Require typed Sb plugin parameters and constructor-only optional-module guards":
		# https://github.com/dmitry-ai/harness/issues/1385
		ok_plugin = 'namespace Df\\GraphQL\\Plugin;\nuse Closure as F;\nuse Magento\\GraphQl\\Controller\\HttpRequestValidator\\HttpVerbValidator as Sb;\nfinal class HttpVerbValidator {\n\tfunction aroundValidate(Sb $sb, F $f):void {$f();}\n}'
		ok_zero = 'namespace Df\\Catalog\\Plugin;\nfinal class P {\n\tfunction beforeRun():void {}\n}'
		bad_untyped = 'namespace Df\\Catalog\\Plugin;\nfinal class Image {\n\tfunction afterGetRelatedWebsiteIds($sb, array $r):array {return $r;}\n}'
		bad_obj = 'namespace Df\\Catalog\\Plugin;\nfinal class Image {\n\tfunction afterGetRelatedWebsiteIds(?object $sb, array $r):array {return $r;}\n}'
		bad_no_use = 'namespace Df\\Catalog\\Plugin;\nfinal class Image {\n\tfunction afterGetRelatedWebsiteIds(Sb $sb, array $r):array {return $r;}\n}'
		ok_priv = 'namespace Df\\Catalog\\Plugin;\nfinal class Image {\n\tprivate function beforeNormalize($x):void {}\n\tprotected static function afterNormalize($x):void {}\n}'
		bad_ctor = 'namespace Df\\GraphQL\\Plugin;\nuse Magento\\GraphQl\\Helper\\Query\\Logger\\LogData;\nfinal class Front {\n\tfunction __construct(LogData $d) {}\n}'
		self.assertEqual((), self._eval('GraphQL/Plugin/HttpVerbValidator.php', ok_plugin))
		self.assertEqual((), self._eval('Catalog/Plugin/P.php', ok_zero))
		self.assertEqual((), self._eval('Catalog/Plugin/Image.php', ok_priv))
		self.assertTrue(any(('Sb $sb' in v.message for v in self._eval('Catalog/Plugin/Image.php', bad_untyped))))
		self.assertTrue(any(('Sb $sb' in v.message for v in self._eval('Catalog/Plugin/Image.php', bad_obj))))
		self.assertTrue(any(('Sb $sb' in v.message for v in self._eval('Catalog/Plugin/Image.php', bad_no_use))))
		self.assertTrue(any(('Magento\\GraphQl' in v.message for v in self._eval('GraphQL/Plugin/Front.php', bad_ctor))))
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		# 2026-12-30
		# "Require typed Sb plugin parameters and constructor-only optional-module guards":
		# https://github.com/dmitry-ai/harness/issues/1385
		bad_php = 'namespace Df\\GraphQL\\Plugin;\nuse Magento\\GraphQl\\Helper\\Query\\Logger\\LogData;\nfinal class A {\n\tfunction __construct(LogData $d) {}\n}'
		two_php = 'namespace Df\\GraphQL\\Plugin;\nuse Magento\\GraphQl\\Helper\\Query\\Logger\\LogData;\nfinal class A {\n\tfunction __construct(LogData $d, LogData $e) {}\n}'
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
		# 2026-12-30
		# "Require typed Sb plugin parameters and constructor-only optional-module guards":
		# https://github.com/dmitry-ai/harness/issues/1385
		cases = (
			'use Magento\\GraphQl\\Helper\\Query\\Logger\\{LogData, Other};\nfinal class C { function __construct(private LogData $d) {} }',
			'use Foo\\Bar, Magento\\GraphQl\\Helper\\Query\\Logger\\LogData;\nfinal class C { function __construct(#[Attr] /** doc */ LogData ...$ds) {} }',
			'use Magento\\GraphQl\\Helper\\Query\\Logger\\LogData;\nfinal class C { function __construct((LogData&\\Countable)|null $d) {} }',
			'use Magento\\AdobeStockImageAdminUi\\Model\\Config;\nfinal class C { function __construct(Config $c) {} }',
		)
		for idx, php in enumerate(cases):
			self.assertTrue(self._eval(f'GraphQL/C{idx}.php', php), f'case {idx} missed optional constructor typehint')
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		# 2026-12-30
		# "Require typed Sb plugin parameters and constructor-only optional-module guards":
		# https://github.com/dmitry-ai/harness/issues/1385
		trait_php = 'namespace Df\\GraphQL;\nuse Magento\\GraphQl\\Helper\\Query\\Logger\\LogData;\nfinal class C {\n\tuse SomeTrait { helper as LogData; }\n\tfunction __construct(LogData $d) {$x = $this->namespace;}\n}'
		method_ok = 'namespace Df\\GraphQL;\nuse Magento\\GraphQl\\Helper\\Query\\Logger\\LogData;\nfinal class C {\n\tfunction g(LogData $d):void {$d->fn(\\Magento\\GraphQl\\Foo::$x);}\n}'
		self.assertTrue(self._eval('GraphQL/TraitCase.php', trait_php))
		self.assertEqual((), self._eval('GraphQL/CallCase.php', method_ok))
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		nested = self._SEED['core'].parent / 'test/m/vendor/mage2pro/core'
		nested.mkdir(parents=True, exist_ok=True)
		(nested / 'composer.json').write_text(json.dumps({'name': 'mage2pro/core', 'type': 'magento2-module'}), encoding='utf-8')
		abs_p = (nested / 'GraphQL/Plugin/HttpVerbValidator.php').as_posix()
		# 2026-12-30
		# "Require typed Sb plugin parameters and constructor-only optional-module guards":
		# https://github.com/dmitry-ai/harness/issues/1385
		bad_php = self._php('use Magento\\GraphQl\\Helper\\Query\\Logger\\LogData;\nfinal class C { function __construct(LogData $d) {} function aroundValidate($sb, \\Closure $f):void {$f();} }')
		_, ctx = StageAdapter.for_pre_tool({'cwd': str(nested), 'toolCall': {'args': {'Path': abs_p}, 'name': 'write_file'}}, raw_text=bad_php, surface='code_file')
		vs = MagentoModuleMirrorCompatCheck().evaluate(ctx)
		self.assertTrue(any(('Magento\\GraphQl' in v.message for v in vs)) and any(('Sb $sb' in v.message for v in vs)))
	# 2026-12-30
	# "Require typed Sb plugin parameters and constructor-only optional-module guards":
	# https://github.com/dmitry-ai/harness/issues/1385
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		bad_f = 'namespace Df\\GraphQL\\Plugin;\nuse Magento\\GraphQl\\Controller\\HttpVerbValidator as Sb;\nfinal class H {\n\tfunction aroundValidate(Sb $sb, $f):void {$f();}\n}'
		bad_root_sb = 'namespace Df\\Catalog\\Plugin;\nuse Magento\\Catalog\\Model\\Image as Sb;\nfinal class I {\n\tfunction afterRun(\\Sb $sb):void {}\n}'
		ok_f = 'namespace Df\\GraphQL\\Plugin;\nuse Closure as F;\nuse Magento\\GraphQl\\Controller\\HttpVerbValidator as Sb;\nfinal class H {\n\tfunction aroundValidate(Sb $sb, F $f):void {$f();}\n}'
		self.assertTrue(any(('F $f' in v.message for v in self._eval('GraphQL/Plugin/H.php', bad_f))))
		self.assertTrue(any(('Sb $sb' in v.message for v in self._eval('Catalog/Plugin/I.php', bad_root_sb))))
		self.assertEqual((), self._eval('GraphQL/Plugin/H.php', ok_f))
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# @used-by :meth:`T169.t1()`
	# @used-by :meth:`T169.t2()`
	# @used-by :meth:`T169.t3()`
	# @used-by :meth:`T169.t4()`
	# @used-by :meth:`T169.t6()`
	# @used-by :meth:`T169.t7()`
	# @used-by :meth:`T169.t9()`
	def _eval(self, rel: str, raw: str, *, baseline: str | None=None, pkg_dir: Path | None=None) -> tuple:
		root = self._SEED['core'] if None is pkg_dir else pkg_dir
		# 2026-12-30
		# "Require typed Sb plugin parameters and constructor-only optional-module guards":
		# https://github.com/dmitry-ai/harness/issues/1385
		src = self._php(raw) if rel.endswith('.php') else raw
		base = self._php(baseline) if None is not baseline and rel.endswith('.php') else baseline
		tgt, ctx = StageAdapter.for_git_staged(rel, src, baseline_text=base, repo_root=str(root), surface='code_file')
		if None is not base:
			eng = self._ENG
			r = tuple((v for v in eng.evaluate(Stage.GIT_STAGED, tgt, ctx)['violations'] if MagentoModuleMirrorCompatCheck.ASPECT_ID == v.aspect_id))
		else:
			r = MagentoModuleMirrorCompatCheck().evaluate(ctx)
		return r
	# 2026-12-30
	# "Require typed Sb plugin parameters and constructor-only optional-module guards":
	# https://github.com/dmitry-ai/harness/issues/1385
	# @used-by :meth:`T169._eval()`
	# @used-by :meth:`T169.t8()`
	@staticmethod
	def _php(body: str) -> str:
		tag = '<' + '?php\n'
		return body if body.startswith('<') else (tag + body)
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