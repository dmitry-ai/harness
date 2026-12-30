# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.Checks.Code2PhpDirectorySeparatorCheck import Code2PhpDirectorySeparatorCheck
from Df.Harness.Aspect.GateEngine import GateEngine
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
import json
import tempfile
import unittest
# 2026-12-30
# "Ban DIRECTORY_SEPARATOR in owned Magento PHP code via Code2PhpDirectorySeparatorCheck":
# https://github.com/dmitry-ai/harness/issues/1431
class T196(unittest.TestCase):
	# 2026-12-30
	# "Ban DIRECTORY_SEPARATOR in owned Magento PHP code via Code2PhpDirectorySeparatorCheck":
	# https://github.com/dmitry-ai/harness/issues/1431
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve() / 'mod'
			repo.mkdir()
			(repo / 'composer.json').write_text(json.dumps({'name': 'acme/mod', 'type': 'magento2-module'}), encoding='utf-8')
			bad1 = '\n'.join(('<?php', '$u = $base . DIRECTORY_SEPARATOR . $p;'))
			bad2 = '\n'.join(('<?php', '$u = $base . \\DIRECTORY_SEPARATOR . $p;'))
			ok_ctx = '\n'.join(('<?php', '// DIRECTORY_SEPARATOR in comment', "$s = 'DIRECTORY_SEPARATOR';", '$a = $obj->DIRECTORY_SEPARATOR;', '$b = Foo::DIRECTORY_SEPARATOR;'))
			v1 = self._eval(repo, 'Model/Img.php', bad1)
			v2 = self._eval(repo, 'Test/Img.php', bad2)
			self.assertTrue(1 == len(v1) and 'code2.php_directory_separator' == v1[0].aspect_id and 'DIRECTORY_SEPARATOR' in v1[0].message, v1)
			self.assertTrue(1 == len(v2) and 'DIRECTORY_SEPARATOR' in v2[0].message, v2)
			self.assertEqual((), self._eval(repo, 'Model/Safe.php', ok_ctx))
			self.assertIn('code2.php_directory_separator', AspectCatalog.NON_PY_CODE_STYLE_ASPECT_IDS)
			self.assertIn('code2.php_directory_separator', AspectCatalog.GIT_STAGED_ASPECT_IDS)
	# 2026-12-30
	# "Ban DIRECTORY_SEPARATOR in owned Magento PHP code via Code2PhpDirectorySeparatorCheck":
	# https://github.com/dmitry-ai/harness/issues/1431
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			m2p, core, non_m = (base / 'm2p', base / 'store', base / 'plain')
			for d in (m2p, core / 'app/etc', core / 'vendor/magento/module-catalog', non_m):
				d.mkdir(parents=True)
			(m2p / 'composer.json').write_text(json.dumps({'name': 'mage2pro/core', 'type': 'magento2-module'}), encoding='utf-8')
			(core / 'app/etc/env.php').write_text('<?php return [];', encoding='utf-8')
			leg = '\n'.join(('<?php', 'const DF_DS = DIRECTORY_SEPARATOR;'))
			self.assertEqual((), self._eval(m2p, 'Core/lib/text/const.php', leg + '\n$x = 1;', base=leg))
			self.assertEqual(1, len(self._eval(m2p, 'Core/lib/text/const.php', leg + '\n$y = DIRECTORY_SEPARATOR;', base=leg)))
			self.assertEqual(1, len(self._eval(core, 'app/code/Acme/Mod/X.php', leg)))
			self.assertEqual((), self._eval(core, 'vendor/magento/module-catalog/Model/X.php', leg))
			self.assertEqual((), self._eval(non_m, 'src/a.php', leg))
	# 2026-12-30
	# "Ban DIRECTORY_SEPARATOR in owned Magento PHP code via Code2PhpDirectorySeparatorCheck":
	# https://github.com/dmitry-ai/harness/issues/1431
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve() / 'mod'
			repo.mkdir()
			(repo / 'composer.json').write_text(json.dumps({'name': 'mage2pro/core', 'type': 'magento2-module'}), encoding='utf-8')
			edge_bad = '\n'.join(('<?php', "if (DIRECTORY_SEPARATOR === '/' || DIRECTORY_SEPARATOR == '/') {}", "$m = [DIRECTORY_SEPARATOR => '/'];", "$x = $c ? DIRECTORY_SEPARATOR : '/';", 'switch ($s) { case DIRECTORY_SEPARATOR: break; }', 'require \\DIRECTORY_SEPARATOR;'))
			self.assertEqual(6, len(self._eval(repo, 'Model/Edge.php', edge_bad)))
			self.assertEqual((), self._eval(repo, 'view/a.phtml', '<div>DIRECTORY_SEPARATOR</div>'))
			self.assertEqual(1, len(self._eval(repo, 'view/b.phtml', '<div><?= $base . DIRECTORY_SEPARATOR . $p ?></div>')))
			self.assertEqual(1, len(self._eval(repo, 'Model/Close.php', '\n'.join(('<?PHP', '$x = "?>";', '$u = DIRECTORY_SEPARATOR;', '?>')))))
			eng = GateEngine(AspectCatalog.sub_registry(frozenset({'code2.php_directory_separator'})))
			leg = '\n'.join(('<?php', '$a = DIRECTORY_SEPARATOR;'))
			fp = (repo / 'Core/lib/text/const.php').as_posix()
			tgt = TargetDescriptor(surface='code_file', path=fp, file_ext='.php', repo_root=repo.as_posix())
			r_ok = eng.evaluate(Stage.GIT_STAGED, tgt, StageContext(stage=Stage.GIT_STAGED, target=tgt, raw_text=leg + '\n$b = 1;', baseline_text=leg))
			r_bad = eng.evaluate(Stage.GIT_STAGED, tgt, StageContext(stage=Stage.GIT_STAGED, target=tgt, raw_text=leg + '\n$b = DIRECTORY_SEPARATOR;', baseline_text=leg))
			self.assertEqual(('allow', 'deny'), (r_ok['decision'], r_bad['decision']))
	# 2026-12-30
	# "Ban DIRECTORY_SEPARATOR in owned Magento PHP code via Code2PhpDirectorySeparatorCheck":
	# https://github.com/dmitry-ai/harness/issues/1431
	# @used-by :meth:`T196.t1()`
	# @used-by :meth:`T196.t2()`
	# @used-by :meth:`T196.t3()`
	@staticmethod
	def _eval(repo: Path, rel: str, raw: str, *, base: str | None=None) -> tuple:
		fp = repo / rel
		tgt = TargetDescriptor(surface='code_file', path=fp.as_posix(), tool_name='write_file', file_ext=fp.suffix, repo_root=repo.as_posix())
		return Code2PhpDirectorySeparatorCheck().evaluate(StageContext(stage=Stage.PRE_TOOL, target=tgt, raw_text=raw, baseline_text=base))