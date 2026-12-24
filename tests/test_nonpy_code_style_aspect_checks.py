# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Implement JsLexerProvider and non-Python code-style checks on GateEngine": https://github.com/dmitry-ai/harness/issues/889
from __future__ import annotations
from pathlib import Path
from unittest import mock
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :meth:`NonPyCodeStyleAspectChecksTests.test_03_pretool_policy_grants_waive_nonpy_aspects()`
def _git_init_magento(repo: Path) -> None:
	(repo / 'composer.json').write_text('{"name":"mage2pro/test"}', encoding='utf-8')
	for args in (('init', '-b', 'main'), ('config', 'user.email', 't@e.com'), ('config', 'user.name', 'T')):
		subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, check=True)
# @used-by :mod:`unittest`
class NonPyCodeStyleAspectChecksTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_aspect_catalog_registers_nonpy_specs_lazily_and_js_lexer_provider_memoizes(self) -> None:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Xref.Js.Lexer import Lexer as JsLexer
		expected = frozenset({'code1.magento_eof_newline', 'code2.js_private_jsdoc', 'code2.php_use_alias'})
		self.assertEqual(expected, AspectCatalog.NON_PY_CODE_STYLE_ASPECT_IDS)
		lazy_mods = ('Df.Harness.Aspect.Checks.Code1MagentoEofNewlineCheck', 'Df.Harness.Aspect.Checks.Code2JsPrivateJsdocCheck', 'Df.Harness.Aspect.Checks.Code2PhpUseAliasCheck', 'Df.Harness.Aspect.Providers.JsLexerProvider')
		for mod in lazy_mods:
			sys.modules.pop(mod, None)
		reg = AspectCatalog.build_registry()
		for mod in lazy_mods:
			self.assertNotIn(mod, sys.modules)
		self.assertTrue(all((None is not reg.get(aid) for aid in expected)))
		calls = {'n': 0}
		orig = JsLexer.tokenize
		# @used-by :meth:`NonPyCodeStyleAspectChecksTests.test_01_aspect_catalog_registers_nonpy_specs_lazily_and_js_lexer_provider_memoizes()`
		def _spy(self_inst):
			calls['n'] += 1
			return orig(self_inst)
		_, ctx = StageAdapter.for_git_staged('web/js/app.js', 'function _a() {}\nfunction b() {}')
		with mock.patch.object(JsLexer, 'tokenize', _spy):
			t1 = ctx.js_tokens()
			t2 = ctx.js_tokens()
		self.assertEqual(1, calls['n'])
		self.assertIsInstance(t1, tuple)
		self.assertIs(t1, t2)
	# @used-by :mod:`unittest`
	def test_02_nonpy_atomic_checks_enforce_magento_scope_and_share_repo_and_lexer_cache(self) -> None:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
		from Df.Harness.Xref.Js.Lexer import Lexer as JsLexer
		eng = GateEngine(AspectCatalog.sub_registry(AspectCatalog.NON_PY_CODE_STYLE_ASPECT_IDS))
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			m_repo = root / 'magento'
			m_repo.mkdir()
			(m_repo / 'composer.json').write_text('{"name":"mage2pro/core"}', encoding='utf-8')
			g_repo = root / 'generic'
			g_repo.mkdir()
			repo_calls = {'n': 0}
			orig_is_m = NonPyCodeStyleSpecification.is_magento_repo
			# @used-by :meth:`NonPyCodeStyleAspectChecksTests.test_02_nonpy_atomic_checks_enforce_magento_scope_and_share_repo_and_lexer_cache()`
			def _spy_m(rp):
				repo_calls['n'] += 1
				return orig_is_m(rp)
			php_src = '<?php\nuse Magento\\Framework\\UrlInterface;\n'
			with mock.patch.object(NonPyCodeStyleSpecification, 'is_magento_repo', side_effect=_spy_m):
				t_php, c_php = StageAdapter.for_git_staged('Block/A.php', php_src, repo_root=str(m_repo))
				r_php = eng.evaluate(Stage.GIT_STAGED, t_php, c_php)
			self.assertEqual(1, repo_calls['n'])
			self.assertEqual({'code1.magento_eof_newline', 'code2.php_use_alias'}, {v.aspect_id for v in r_php['violations']})
			js_calls = {'n': 0}
			orig_tok = JsLexer.tokenize
			# @used-by :meth:`NonPyCodeStyleAspectChecksTests.test_02_nonpy_atomic_checks_enforce_magento_scope_and_share_repo_and_lexer_cache()`
			def _spy_tok(self_inst):
				js_calls['n'] += 1
				return orig_tok(self_inst)
			js_src = 'function _priv() {}\nfunction pub() {}\n'
			with mock.patch.object(JsLexer, 'tokenize', _spy_tok):
				t_js, c_js = StageAdapter.for_git_staged('web/js/a.js', js_src, repo_root=str(m_repo))
				r_js = eng.evaluate(Stage.GIT_STAGED, t_js, c_js)
			self.assertEqual(1, js_calls['n'])
			self.assertEqual({'code1.magento_eof_newline', 'code2.js_private_jsdoc'}, {v.aspect_id for v in r_js['violations']})
			t_gen, c_gen = StageAdapter.for_git_staged('web/js/a.js', js_src, repo_root=str(g_repo))
			self.assertEqual('allow', eng.evaluate(Stage.GIT_STAGED, t_gen, c_gen)['decision'])
	# @used-by :mod:`unittest`
	def test_03_pretool_policy_grants_waive_nonpy_aspects(self) -> None:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
		from Df.Harness.Gate.CodeStylePreToolGate import CodeStylePreToolGate
		php_src = '<?php\nuse Magento\\Framework\\UrlInterface;\n'
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			_git_init_magento(repo)
			fp = repo / 'Block/A.php'
			fp.parent.mkdir(parents=True)
			err_default = CodeStylePreToolGate().check('write_file', {'Path': str(fp), 'Content': php_src}, {'cwd': str(repo)})
			self.assertIsNotNone(err_default)
			pol_eof = TurnAspectPolicy.from_dict({'effective': {'grants': {'code1.magento_eof_newline': ['code_file']}, 'restrictions': {}}, 'policy_sha256': 'e'})
			with mock.patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=pol_eof):
				err_part = CodeStylePreToolGate().check('write_file', {'Path': str(fp), 'Content': php_src}, {'cwd': str(repo)})
				self.assertIsNotNone(err_part)
				assert None is not err_part
				self.assertNotIn('CODE-1', err_part)
				self.assertIn('CODE-2', err_part)
			pol_both = TurnAspectPolicy.from_dict({'effective': {'grants': {'code1.magento_eof_newline': ['code_file'], 'code2.php_use_alias': ['code_file']}, 'restrictions': {}}, 'policy_sha256': 'b'})
			with mock.patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=pol_both):
				self.assertIsNone(CodeStylePreToolGate().check('write_file', {'Path': str(fp), 'Content': php_src}, {'cwd': str(repo)}))
if '__main__' == __name__:
	unittest.main()