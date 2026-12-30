# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.Checks.Code2PhpPrivatePropNamingCheck import Code2PhpPrivatePropNamingCheck
from Df.Harness.Aspect.GateEngine import GateEngine
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
import json
import tempfile
import unittest
# 2026-12-30
# "Enforce mage2pro PHP private property naming via Code2PhpPrivatePropNamingCheck":
# https://github.com/dmitry-ai/harness/issues/1432
class T195(unittest.TestCase):
	# 2026-12-30
	# "Enforce mage2pro PHP private property naming via Code2PhpPrivatePropNamingCheck":
	# https://github.com/dmitry-ai/harness/issues/1432
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve() / 'mod'
			repo.mkdir()
			(repo / 'composer.json').write_text(json.dumps({'name': 'mage2pro/core', 'type': 'magento2-module'}), encoding='utf-8')
			bad_s = '\n'.join(('<?php', 'final class Img {', '\tprivate static $_loaded = false;', '\tstatic private ?array $cache = null;', '}'))
			bad_i = '\n'.join(('<?php', 'final class Img {', '\tprivate $mp;', '\tprivate readonly string $rc;', '}'))
			ok = '\n'.join(('<?php', 'final class Img {', '\tprivate $_mp;', '\tprivate ?string $_rc = null;', '\tprivate static $LOADED = false;', '\tstatic private array $CACHE_MAP = [];', '\tfunction go():void {$local = 1;}', '}'))
			vs = self._eval(repo, 'Catalog/Test/Img.php', bad_s)
			vi = self._eval(repo, 'Catalog/Model/Img.php', bad_i)
			self.assertTrue(2 == len(vs) and all(('II/A.2.9' in v.message for v in vs)), vs)
			self.assertTrue(2 == len(vi) and all(('II/A.2.8' in v.message for v in vi)), vi)
			self.assertEqual((), self._eval(repo, 'Catalog/Model/Ok.php', ok))
			self.assertIn('code2.php_private_prop_naming', AspectCatalog.NON_PY_CODE_STYLE_ASPECT_IDS)
			self.assertIn('code2.php_private_prop_naming', AspectCatalog.GIT_STAGED_ASPECT_IDS)
	# 2026-12-30
	# "Enforce mage2pro PHP private property naming via Code2PhpPrivatePropNamingCheck":
	# https://github.com/dmitry-ai/harness/issues/1432
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			m2p, core = (base / 'm2p', base / 'store')
			for d in (m2p, core / 'app/etc', core / 'vendor/magento/module-catalog'):
				d.mkdir(parents=True)
			(m2p / 'composer.json').write_text(json.dumps({'name': 'mage2pro/core', 'type': 'magento2-module'}), encoding='utf-8')
			(core / 'app/etc/env.php').write_text('<?php return [];', encoding='utf-8')
			leg = '\n'.join(('<?php', 'class Old { private static $_old = 1; }'))
			self.assertEqual((), self._eval(m2p, 'Core/Old.php', leg.replace('1', '2'), base=leg))
			self.assertEqual(1, len(self._eval(m2p, 'Core/Old.php', leg.replace('}', 'private static $_new = 2; }'), base=leg)))
			self.assertEqual(1, len(self._eval(core, 'app/code/Acme/Mod/X.php', leg)))
			self.assertEqual((), self._eval(core, 'vendor/magento/module-catalog/Model/X.php', leg))
			promo = '\n'.join(('<?php', 'class C { public function __construct(private int $x) {} }'))
			self.assertEqual((), self._eval(m2p, 'Core/C.php', promo))
	# 2026-12-30
	# "Enforce mage2pro PHP private property naming via Code2PhpPrivatePropNamingCheck":
	# https://github.com/dmitry-ai/harness/issues/1432
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve() / 'mod'
			repo.mkdir()
			(repo / 'composer.json').write_text(json.dumps({'name': 'mage2pro/core', 'type': 'magento2-module'}), encoding='utf-8')
			m1 = '\n'.join(('<?php', 'class A { function __construct(private int $x) {} private static $_loaded = false; }'))
			m2 = '\n'.join(('<?php', 'class B { function selfRef(): static { return $this; } function go($a = static::X): void {} private static $_loaded = false; }'))
			m3 = '\n'.join(('<?php', 'namespace App\\Class { final class Real { private static $_loaded = false; } }'))
			self.assertEqual(['Core/A.php|static|$_loaded'], [v.fingerprint for v in self._eval(repo, 'Core/A.php', m1)])
			self.assertEqual(['Core/B.php|static|$_loaded'], [v.fingerprint for v in self._eval(repo, 'Core/B.php', m2)])
			self.assertEqual(['Core/R.php|static|$_loaded'], [v.fingerprint for v in self._eval(repo, 'Core/R.php', m3)])
			eng = GateEngine(AspectCatalog.sub_registry(frozenset({'code2.php_private_prop_naming'})))
			base_src = '\n'.join(('<?php', 'class A { private static $_loaded = false; }'))
			new_src = base_src + '\nclass B { private static $_loaded = false; }'
			fp = (repo / 'Core/A.php').as_posix()
			tgt = TargetDescriptor(surface='code_file', path=fp, file_ext='.php', repo_root=repo.as_posix())
			r_ok = eng.evaluate(Stage.GIT_STAGED, tgt, StageContext(stage=Stage.GIT_STAGED, target=tgt, raw_text=base_src + '\n// x', baseline_text=base_src))
			r_bad = eng.evaluate(Stage.GIT_STAGED, tgt, StageContext(stage=Stage.GIT_STAGED, target=tgt, raw_text=new_src, baseline_text=base_src))
			self.assertEqual(('allow', 'deny'), (r_ok['decision'], r_bad['decision']))
	# 2026-12-30
	# "Enforce mage2pro PHP private property naming via Code2PhpPrivatePropNamingCheck":
	# https://github.com/dmitry-ai/harness/issues/1432
	# @used-by :meth:`T195.t1()`
	# @used-by :meth:`T195.t2()`
	# @used-by :meth:`T195.t3()`
	@staticmethod
	def _eval(repo: Path, rel: str, raw: str, *, base: str | None=None) -> tuple:
		fp = repo / rel
		tgt = TargetDescriptor(surface='code_file', path=fp.as_posix(), tool_name='write_file', file_ext='.php', repo_root=repo.as_posix())
		return Code2PhpPrivatePropNamingCheck().evaluate(StageContext(stage=Stage.PRE_TOOL, target=tgt, raw_text=raw, baseline_text=base))