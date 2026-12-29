# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Apps.Magento.Common.VendorPathClassifier import VendorPathClassifier
from Df.Harness.Arch.DesignProxyEvaluator import DesignProxyEvaluator
from Df.Harness.Arch.Enforcement import Enforcement
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.Checks.Code4FuncParamsCheck import Code4FuncParamsCheck
from Df.Harness.Aspect.GateEngine import GateEngine
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
from Df.Harness.Gate.PolyglotFuncParamsAnalyzer import PolyglotFuncParamsAnalyzer
import atexit
import json
import tempfile
import unittest
# 2026-12-29
# "Exempt upstream Magento core files from personal style, param, and arch gates":
# https://github.com/dmitry-ai/harness/issues/1225
class T126(unittest.TestCase):
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-29
	# "Exempt upstream Magento core files from personal style, param, and arch gates":
	# https://github.com/dmitry-ai/harness/issues/1225
	# @used-by :meth:`T126.t1()`
	# @used-by :meth:`T126.t2()`
	# @used-by :meth:`T126.t3()`
	@classmethod
	def _mk_store(cls, name: str) -> tuple[Path, Path]:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		proj = Path(cls._td.name).resolve() / name
		store = proj / 'store'
		(proj / 'ꘖ/apps/magento').mkdir(parents=True, exist_ok=True)
		(store / 'bin').mkdir(parents=True, exist_ok=True)
		(store / 'bin/magento').write_text('#!/usr/bin/env php\n', encoding='utf-8')
		(proj / 'ꘖ/apps/magento/config.json').write_text(json.dumps({'owned_modules': {'ngp/core': {'scope': 'dedicated'}}}), encoding='utf-8')
		return (proj, store)
	# 2026-12-29
	# "Exempt upstream Magento core files from personal style, param, and arch gates":
	# https://github.com/dmitry-ai/harness/issues/1225
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		proj, store = self._mk_store('t1')
		mod = proj / 'standalone_mod'
		mod.mkdir(parents=True, exist_ok=True)
		(mod / 'composer.json').write_text(json.dumps({'name': 'ngp/core', 'type': 'magento2-module'}), encoding='utf-8')
		for p in ('vendor/magento/framework/Webapi/ServiceInputProcessor.php', 'pub/errors/processor.php', 'app/bootstrap.php', 'app/etc/di.xml', 'pub/get.php', 'vendor/amasty/x/A.php', 'lib/internal/A.php', 'setup/src/A.php'):
			self.assertTrue(VendorPathClassifier.is_upstream_store_path(store, p), p)
			self.assertTrue(NonPyCodeStyleSpecification.is_upstream_magento_core_path(store, p), p)
		for p in ('vendor/mage2pro/core/A.php', 'vendor/ngp/core/A.php', 'app/code/Custom/Mod/A.php', 'app/design/frontend/T/a.phtml', 'pub/errors/local.xml'):
			self.assertFalse(VendorPathClassifier.is_upstream_store_path(store, p), p)
			self.assertFalse(NonPyCodeStyleSpecification.is_upstream_magento_core_path(store, p), p)
		self.assertFalse(VendorPathClassifier.is_upstream_store_path(mod, 'vendor/magento/a.php'))
		self.assertFalse(NonPyCodeStyleSpecification.is_upstream_magento_core_path(proj, 'scripts/A.py'))
	# 2026-12-29
	# "Exempt upstream Magento core files from personal style, param, and arch gates":
	# https://github.com/dmitry-ai/harness/issues/1225
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		_, store = self._mk_store('t2')
		php_src = "<?php\nuse Magento\\Framework\\App\\Config;\nclass P {\n\tfunction f($a, $b, $c, $d, $e) {}\n}\n"
		up_rel, own_rel = ('pub/errors/processor.php', 'vendor/ngp/core/P.php')
		self.assertEqual([], NonPyCodeStyleSpecification(store, up_rel, php_src).violations())
		self.assertTrue(bool(NonPyCodeStyleSpecification(store, own_rel, php_src).violations()))
		_, up_ctx = StageAdapter.for_git_staged(up_rel, php_src, repo_root=str(store), surface='code_file')
		_, own_ctx = StageAdapter.for_git_staged(own_rel, php_src, repo_root=str(store), surface='code_file')
		self.assertEqual((), Code4FuncParamsCheck().evaluate(up_ctx))
		self.assertEqual(1, len(Code4FuncParamsCheck().evaluate(own_ctx)))
	# 2026-12-29
	# "Exempt upstream Magento core files from personal style, param, and arch gates":
	# https://github.com/dmitry-ai/harness/issues/1225
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		_, store = self._mk_store('t3')
		(store / '.git').mkdir(exist_ok=True)
		up_f, own_f = (store / 'vendor/magento/framework/A.php', store / 'vendor/ngp/core/A.php')
		up_f.parent.mkdir(parents=True, exist_ok=True)
		own_f.parent.mkdir(parents=True, exist_ok=True)
		src = "<?php\nclass A { public function f() { return 1; } }\n"
		up_f.write_text(src, encoding='utf-8')
		own_f.write_text(src, encoding='utf-8')
		self.assertIsNone(Enforcement._Enforcement__resolve_pre_tool_target({'Path': str(up_f)}, {'cwd': str(store)}))
		self.assertIsNotNone(Enforcement._Enforcement__resolve_pre_tool_target({'Path': str(own_f)}, {'cwd': str(store)}))
		with patch('Df.Harness.Arch.Enforcement._git_head_text', return_value=None):
			entries, _, _ = Enforcement._Enforcement__staged_code_entries(store, ['vendor/magento/framework/A.php', 'vendor/ngp/core/A.php'], False)
		self.assertEqual(['vendor/ngp/core/A.php'], [e['rel'] for e in entries])
if '__main__' == __name__:
	unittest.main()