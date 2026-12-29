# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Apps.Magento.Common.VendorPathClassifier import VendorPathClassifier
from Df.Harness.Arch.DesignProxyEvaluator import DesignProxyEvaluator
from Df.Harness.Arch.Enforcement import Enforcement
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.Checks.Code3BlockCommentContinuityCheck import Code3BlockCommentContinuityCheck
from Df.Harness.Aspect.Checks.Code3IssueCommentWrapCheck import Code3IssueCommentWrapCheck
from Df.Harness.Aspect.Checks.Code4FuncParamsCheck import Code4FuncParamsCheck
from Df.Harness.Aspect.Checks.StagedIssueCommentCheck import StagedIssueCommentCheck
from Df.Harness.Aspect.GateEngine import GateEngine
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Gate.IssueCommentChecker import IssueCommentChecker
from Df.Harness.Gate.IssueCommentPreToolGate import IssueCommentPreToolGate
from Df.Harness.Gate.IssueCommentStagedGate import IssueCommentStagedGate
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
from Df.Harness.Gate.PolyglotFuncParamsAnalyzer import PolyglotFuncParamsAnalyzer
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Tdd.Enforcement import Enforcement as TddEnforcement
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
	# 2026-12-29
	# "Exempt upstream Magento core files from CODE-3 and issue-comment style gates":
	# https://github.com/dmitry-ai/harness/issues/1226
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		_, store = self._mk_store('t4')
		php = "<?php\n/**\n * Upstream doc.\n */\n# 2026-12-29 \"A very long upstream issue comment line that exceeds one hundred and six visual characters\": https://github.com/national-glass-partitions/m/issues/99\n# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nclass P {\n\tfunction f() {}\n}\n"
		_, up_ctx = StageAdapter.for_git_staged('pub/errors/processor.php', php, repo_root=str(store), surface='code_file')
		_, own_ctx = StageAdapter.for_git_staged('vendor/ngp/core/P.php', php, repo_root=str(store), surface='code_file')
		self.assertEqual((), Code3BlockCommentContinuityCheck().evaluate(up_ctx))
		self.assertEqual((), Code3IssueCommentWrapCheck().evaluate(up_ctx))
		self.assertTrue(bool(Code3BlockCommentContinuityCheck().evaluate(own_ctx)))
		self.assertTrue(bool(Code3IssueCommentWrapCheck().evaluate(own_ctx)))
		with patch.object(RepoGate, 'is_issue_tracked', return_value=True):
			self.assertEqual((), StagedIssueCommentCheck().evaluate(up_ctx))
			self.assertTrue(bool(StagedIssueCommentCheck().evaluate(own_ctx)))
	# 2026-12-29
	# "Exempt upstream Magento core files from CODE-3 and issue-comment style gates":
	# https://github.com/dmitry-ai/harness/issues/1226
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		_, store = self._mk_store('t5')
		php = "<?php\n/**\n * Doc.\n */\n# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nclass P { function f() {} }\n"
		self.assertEqual([], IssueCommentChecker('pub/errors/processor.php', php, require_new_symbol_comment=False).check(allow_hunk_author=True))
		self.assertTrue(bool(IssueCommentChecker('vendor/ngp/core/P.php', php, require_new_symbol_comment=True).check(allow_hunk_author=False)))
		with patch.object(RepoGate, 'is_issue_tracked', return_value=True), patch.object(TddEnforcement, 'git_index_text', return_value=php), patch.object(TddEnforcement, 'git_head_text', return_value=None):
			self.assertEqual([], IssueCommentStagedGate(store, ['pub/errors/processor.php']).verify())
			self.assertTrue(bool(IssueCommentStagedGate(store, ['vendor/ngp/core/P.php']).verify()))
		up_f = store / 'pub/errors/processor.php'
		up_f.parent.mkdir(parents=True, exist_ok=True)
		with patch.object(RepoGate, 'is_issue_tracked', return_value=True), patch.object(TddEnforcement, 'git_head_text', return_value=None), patch('Df.Harness.Gate.IssueCommentScanner.df_git_root', return_value=store):
			self.assertIsNone(IssueCommentPreToolGate().check('write_file', {'Content': php, 'Path': str(up_f)}, {'cwd': str(store)}))
	# 2026-12-29
	# "Exempt upstream Magento core files from personal style, param, and arch gates":
	# https://github.com/dmitry-ai/harness/issues/1225
	# @used-by :meth:`T126.t1()`
	# @used-by :meth:`T126.t2()`
	# @used-by :meth:`T126.t3()`
	# @used-by :meth:`T126.t4()`
	# @used-by :meth:`T126.t5()`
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
if '__main__' == __name__:
	unittest.main()