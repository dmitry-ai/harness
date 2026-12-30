# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Apps.Magento.Aspect.MagentoPhpDocStyleCheck import MagentoPhpDocStyleCheck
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
# "Enforce inline 130-column PHPDoc @var placement and Interface|Implementation unions":
# https://github.com/dmitry-ai/harness/issues/1386
class T185(unittest.TestCase):
	_ENG: GateEngine | None = None
	_SEED: dict[str, Path] = {}
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-30
	# "Enforce inline 130-column PHPDoc @var placement and Interface|Implementation unions":
	# https://github.com/dmitry-ai/harness/issues/1386
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		bad_split = 'namespace Df\\Catalog\\Test;\nfinal class Image {\n\tfunction t01():void {\n\t\t/** @var RC&MockObject $rc */\n\t\t$rc = $this->createMock(RC::class);\n\t}\n}'
		ok_inline = 'namespace Df\\Catalog\\Test;\nfinal class Image {\n\tfunction t01():void {\n\t\t$rc = $this->createMock(RC::class); /** @var RC&MockObject $rc */\n\t}\n}'
		long_rhs = '$x = $this->veryLongFactoryMethodNameForTestingLineLengthBoundary(' + "'a'" * 18 + ');'
		ok_long = f'namespace Df\\Catalog\\Test;\nfinal class Image {{\n\tfunction t01():void {{\n\t\t/** @var SomeLongClassName&MockObject $x */\n\t\t{long_rhs}\n\t}}\n}}'
		ok_prop = 'namespace Df\\Catalog;\nfinal class Image {\n\t/** @var MP|null */\n\tprivate $_mp;\n}'
		ok_multi = 'namespace Df\\Catalog\\Test;\nfinal class Image {\n\tfunction t01():void {\n\t\t/** @var array $a */\n\t\t$a = [\n\t\t\t1\n\t\t];\n\t}\n}'
		ok_phtml = '/** @var S $s */\n$s = df_store(); ?>'
		ok_cmt = 'namespace Df\\Catalog;\nfinal class Image {\n\tfunction f():void {\n\t\t/** @var int $x */\n\t\t$x = 1; // note;\n\t}\n}'
		bad_url = "namespace Df\\Catalog;\nfinal class Image {\n\tfunction f():void {\n\t\t/** @var string $u */\n\t\t$u = 'https://a.b';\n\t}\n}"
		self.assertTrue(any(('130' in v.message for v in self._eval('Catalog/Test/Image.php', bad_split))))
		self.assertTrue(any(('130' in v.message for v in self._eval('Catalog/Image.php', bad_url))))
		self.assertEqual((), self._eval('Catalog/Test/Image.php', ok_inline))
		self.assertEqual((), self._eval('Catalog/Test/Image.php', ok_long))
		self.assertEqual((), self._eval('Catalog/Image.php', ok_prop))
		self.assertEqual((), self._eval('Catalog/Test/Image.php', ok_multi))
		self.assertEqual((), self._eval('Catalog/view/a.phtml', ok_phtml))
		self.assertEqual((), self._eval('Catalog/Image.php', ok_cmt))
	# 2026-12-30
	# "Enforce inline 130-column PHPDoc @var placement and Interface|Implementation unions":
	# https://github.com/dmitry-ai/harness/issues/1386
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		imp = 'use Magento\\Framework\\EntityManager\\EntityMetadata as Metadata;\nuse Magento\\Framework\\EntityManager\\EntityMetadataInterface as IMetadata;\n'
		bad_iface = imp + 'final class Image {\n\tfunction f($mp):void {\n\t\t$meta = $mp->getMetadata(); /** @var IMetadata $meta */\n\t}\n}'
		bad_null = imp + 'final class Image {\n\tfunction f($mp):void {\n\t\t$meta = $mp->getMetadata(); /** @var IMetadata|null $meta */\n\t}\n}'
		bad_q = imp + 'final class Image {\n\tfunction f($mp):void {\n\t\t$meta = $mp->getMetadata(); /** @var ?IMetadata $meta */\n\t}\n}'
		ok_union = imp + 'final class Image {\n\tfunction f($mp):void {\n\t\t$meta = $mp->getMetadata(); /** @var IMetadata|Metadata $meta */\n\t}\n}'
		ok_test = imp + 'final class Image {\n\tfunction t01():void {\n\t\t$meta = self::createStub(IMetadata::class); /** @var IMetadata&Stub $meta */\n\t}\n}'
		ok_test_plain = imp + 'final class ImageTest {\n\tfunction t01():void {\n\t\t$meta = self::createStub(IMetadata::class); /** @var IMetadata $meta */\n\t}\n}'
		self.assertTrue(any(('IMetadata' in v.message for v in self._eval('Catalog/Plugin/Image.php', bad_iface))))
		self.assertTrue(any(('IMetadata' in v.message for v in self._eval('Catalog/Plugin/Image.php', bad_null))))
		self.assertTrue(any(('IMetadata' in v.message for v in self._eval('Catalog/Plugin/Image.php', bad_q))))
		self.assertEqual((), self._eval('Catalog/Plugin/Image.php', ok_union))
		self.assertEqual((), self._eval('Catalog/Test/Image.php', ok_test))
		self.assertEqual((), self._eval('tests/Image.php', ok_test_plain))
		self.assertEqual((), self._eval('Catalog/ImageTest.php', ok_test_plain))
	# 2026-12-30
	# "Enforce inline 130-column PHPDoc @var placement and Interface|Implementation unions":
	# https://github.com/dmitry-ai/harness/issues/1386
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		one = 'namespace Df\\Catalog;\nfinal class A {\n\tfunction f():void {\n\t\t/** @var int $a */\n\t\t$a = 1;\n\t}\n}'
		two = 'namespace Df\\Catalog;\nfinal class A {\n\tfunction f():void {\n\t\t/** @var int $a */\n\t\t$a = 1;\n\t\t/** @var int $b */\n\t\t$b = 2;\n\t}\n}'
		self.assertEqual((), self._eval('Catalog/A.php', one, baseline=one))
		self.assertTrue(self._eval('Catalog/A.php', two, baseline=one))
		self.assertEqual((), self._eval('Catalog/A.php', one, pkg_dir=self._SEED['third']))
		self.assertTrue(self._eval('Catalog/A.php', one, pkg_dir=self._SEED['client']))
	# 2026-12-30
	# "Enforce inline 130-column PHPDoc @var placement and Interface|Implementation unions":
	# https://github.com/dmitry-ai/harness/issues/1386
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		specs = AppRegistry.aspect_specs_for_apps(('magento',))
		self.assertIn(MagentoPhpDocStyleCheck.ASPECT_ID, {s.id for s in specs})
		abs_p = (self._SEED['core'] / 'Catalog/Test/Image.php').as_posix()
		bad = self._php('final class I { function t01():void {\n\t\t/** @var RC&MockObject $rc */\n\t\t$rc = $this->createMock(RC::class);\n\t} }')
		_, ctx = StageAdapter.for_pre_tool({'cwd': str(self._SEED['core']), 'toolCall': {'args': {'Path': abs_p}, 'name': 'write_file'}}, raw_text=bad, surface='code_file')
		self.assertTrue(MagentoPhpDocStyleCheck().evaluate(ctx))
	# 2026-12-30
	# "Enforce inline 130-column PHPDoc @var placement and Interface|Implementation unions":
	# https://github.com/dmitry-ai/harness/issues/1386
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		ok_unclosed = 'namespace Df\\Catalog;\nfinal class Image {\n\tfunction f():void {\n\t\t/** @var string $css */\n\t\t$css = "color: red;\n\t\t\tmargin: 0;";\n\t}\n}'
		bad_dup = 'namespace Df\\Xml;\nfinal class G {\n\tfunction f($a):void {\n\t\t$attributes = $a; /** @var array $attributes $attributes */\n\t}\n}'
		ok_spi = 'use Magento\\Framework\\App\\ResponseInterface as IRes;\nfinal class Ctrl {\n\tfunction f($r):void {\n\t\t$res = $r; /** @var IRes $res */\n\t}\n}'
		self.assertEqual((), self._eval('Catalog/Image.php', ok_unclosed))
		self.assertEqual((), self._eval('Catalog/Plugin/Ctrl.php', ok_spi))
		self.assertTrue(any(('Duplicate' in v.message for v in self._eval('Xml/G.php', bad_dup))))
	# 2026-12-30
	# "Enforce inline 130-column PHPDoc @var placement and Interface|Implementation unions":
	# https://github.com/dmitry-ai/harness/issues/1386
	# @used-by :meth:`T185.t1()`
	# @used-by :meth:`T185.t2()`
	# @used-by :meth:`T185.t3()`
	# @used-by :meth:`T185.t5()`
	def _eval(self, rel: str, raw: str, *, baseline: str | None=None, pkg_dir: Path | None=None) -> tuple:
		root = self._SEED['core'] if None is pkg_dir else pkg_dir
		src = self._php(raw)
		base = self._php(baseline) if None is not baseline else None
		tgt, ctx = StageAdapter.for_git_staged(rel, src, baseline_text=base, repo_root=str(root), surface='code_file')
		if None is not base:
			eng = self._ENG
			r = tuple((v for v in eng.evaluate(Stage.GIT_STAGED, tgt, ctx)['violations'] if MagentoPhpDocStyleCheck.ASPECT_ID == v.aspect_id))
		else:
			r = MagentoPhpDocStyleCheck().evaluate(ctx)
		return r
	# 2026-12-30
	# "Enforce inline 130-column PHPDoc @var placement and Interface|Implementation unions":
	# https://github.com/dmitry-ai/harness/issues/1386
	# @used-by :meth:`T185._eval()`
	# @used-by :meth:`T185.t4()`
	@staticmethod
	def _php(body: str) -> str:
		tag = '<' + '?php\n'
		return body if body.startswith('<') else (tag + body)
	# 2026-12-30
	# "Enforce inline 130-column PHPDoc @var placement and Interface|Implementation unions":
	# https://github.com/dmitry-ai/harness/issues/1386
	# @used-by tests/181–200/185.py
	@classmethod
	def _seed(cls) -> dict[str, Path]:
		cls._td = tempfile.TemporaryDirectory()
		atexit.register(cls._td.cleanup)
		base = Path(cls._td.name).resolve()
		core, third, client = (base / 'core', base / 'third', base / 'client')
		for d, doc in ((core, {'name': 'mage2pro/core', 'type': 'magento2-module'}), (third, {'name': 'acme/standalone', 'type': 'magento2-module'}), (client, {'name': 'acme/client', 'require': {'mage2pro/core': '*'}, 'type': 'magento2-module'})):
			d.mkdir()
			(d / 'composer.json').write_text(json.dumps(doc), encoding='utf-8')
		spec = next((s for s in AppRegistry.aspect_specs_for_apps(('magento',)) if MagentoPhpDocStyleCheck.ASPECT_ID == s.id))
		reg = AspectRegistry()
		reg.register(spec)
		cls._ENG = GateEngine(reg)
		return {'client': client, 'core': core, 'third': third}
# 2026-12-30
# "Enforce inline 130-column PHPDoc @var placement and Interface|Implementation unions":
# https://github.com/dmitry-ai/harness/issues/1386
T185._SEED = T185._seed()