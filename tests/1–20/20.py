# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.GateEngine import GateEngine
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Gate.CodeStyleAnalyzer import CodeStyleAnalyzer
from Df.Harness.Gate.CodeStyleChecker import CodeStyleChecker
from Df.Harness.Gate.CodeStylePreToolGate import CodeStylePreToolGate
from Df.Harness.Gate.CodeStyleStagedGate import CodeStyleStagedGate
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
from Df.Harness.Tdd.Enforcement import Enforcement
from Df.Harness.Xref.Js.Lexer import Lexer as JsLexer
from agent_tools.code_style_gate import check_python_style_violations, verify_staged_code_style_ratchet
from git_fixture_cache import clone_template_git_repo
# 2026-12-27
# "Pre-seed module fixtures for slow unit test cases":
# https://github.com/dmitry-ai/harness/issues/1128
import atexit
import json
import sys
import tempfile
import unittest
# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
class T20(unittest.TestCase):
	# 2026-12-27
	# "Pre-seed module fixtures for slow unit test cases":
	# https://github.com/dmitry-ai/harness/issues/1128
	_WARM = (CodeStyleChecker('scripts/w.py', 'x = 1\n').check(), NonPyCodeStyleSpecification(None, 'w.js', 'const x = 1;').violations())
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		clean = "def f(x):\n\t'''Docstring ok'''\n\tif None is x:\n\t\tr = \"don't\"\n\telse:\n\t\tr = 'ok' if 0 <= x <= 10 else 'bad\\nline'\n\treturn r\ndef gen(items):\n\tfor it in items:\n\t\tif 0 == it:\n\t\t\treturn\n\t\tyield it\n"
		self.assertEqual([], CodeStyleChecker('scripts/clean.py', clean).check())
		self.assertEqual([], check_python_style_violations('scripts/clean.py', clean))
		bad = 'def f(x):\n    if x == None:\n        return "bad"\n\n    return 1\n'
		joined = '\n'.join(CodeStyleChecker('scripts/bad.py', bad).check()).lower()
		for tok in ('blank line', 'tab', 'return', 'yoda', 'single quote'):
			self.assertIn(tok, joined)
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		legacy = 'def old(x):\n    if x == None:\n        return "old"\n\n    return 0\n'
		unchanged = legacy + 'def added(y):\n    return 1 if 2 == y else 0\n'
		self.assertEqual([], CodeStyleChecker('scripts/legacy.py', unchanged, baseline_source=legacy).check())
		regressed = legacy + '\ndef bad_new(y):\n    if y == 2:\n        return "nope"\n    return 0\n'
		errs = CodeStyleChecker('scripts/legacy.py', regressed, baseline_source=legacy).check()
		self.assertGreaterEqual(len(errs), 3, errs)
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		bad_src = 'def demo(v):\n\tif v == 1:\n\t\treturn "x"\n\treturn "y"\n'
		good_src = 'def demo(v):\n\treturn 1 if 1 == v else 0\n'
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		repo = self._T3_REPO
		bad_p = repo / 'scripts/bad.py'
		bad_p.parent.mkdir(parents=True, exist_ok=True)
		with patch.object(Enforcement, 'git_head_text', return_value=None):
			err = CodeStylePreToolGate().check('write_file', {'Path': str(bad_p), 'Content': bad_src}, {'cwd': str(repo)})
			self.assertIsNotNone(err)
			self.assertIsNone(CodeStylePreToolGate().check('write_file', {'Path': str(bad_p), 'Content': good_src}, {'cwd': str(repo)}))
			bad_p.write_text(bad_src, encoding='utf-8')
			self.assertTrue(CodeStyleStagedGate(repo, ['scripts/bad.py'], use_index=False).verify())
			with patch.object(Enforcement, 'git_index_text', return_value=good_src):
				self.assertEqual([], CodeStyleStagedGate(repo, ['scripts/bad.py'], use_index=True).verify())
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		samples = (
			('Block/Item.php', '<?php\n$a = 1;\n'),
			('view/frontend/templates/item.phtml', '<?php\n$x = 1;\n'),
			('view/frontend/web/css/_item.less', '.x { color: red; }\n'),
			('view/frontend/web/js/item.js', 'define([], () => ({a: 1}));\n'),
			('view/frontend/web/js/item.mjs', 'export const a = 1;\n'),
			('etc/frontend/events.xml', '<config/>\n'),
			('view/frontend/web/template/item.html', '<div/>\n'),
			('composer.json', '{"type":"magento2-module"}\n'),
		)
		gate = CodeStylePreToolGate()
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		m_repo, g_repo = (self._T4_M, self._T4_G)
		for rel, body in samples:
			self.assertTrue(NonPyCodeStyleSpecification(m_repo, rel, body).violations(), rel)
			self.assertEqual([], NonPyCodeStyleSpecification(m_repo, rel, body.rstrip('\n')).violations(), rel)
		self.assertIsNotNone(gate.check('write_file', {'Path': str(m_repo / 'Block/Item.php'), 'Content': '<?php\n$a = 1;\n'}, {'cwd': str(m_repo)}))
		self.assertIsNone(gate.check('write_file', {'Path': str(m_repo / 'Block/Item.php'), 'Content': '<?php\n$a = 1;'}, {'cwd': str(m_repo)}))
		self.assertIsNone(gate.check('write_file', {'Path': str(g_repo / 'app/ok.js'), 'Content': 'function _h() { return 1; }\nexport function f() {\n\treturn 1;\n}\n'}, {'cwd': str(g_repo)}))
		self.assertIsNone(gate.check('write_file', {'Path': str(g_repo / 'app/ok.php'), 'Content': '<?php\nreturn 1;\n'}, {'cwd': str(g_repo)}))
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		gate = CodeStylePreToolGate()
		bad = '<?php\nuse Magento\\Framework\\UrlInterface;\n$u = 1;'
		good = '<?php\nuse Magento\\Framework\\UrlInterface as U;\n$u = 1;'
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		repo = self._T5_REPO
		for rel in ('Block/A.php', 'view/frontend/templates/a.phtml'):
			self.assertIsNotNone(gate.check('write_file', {'Path': str(repo / rel), 'Content': bad}, {'cwd': str(repo)}), rel)
			self.assertIsNone(gate.check('write_file', {'Path': str(repo / rel), 'Content': good}, {'cwd': str(repo)}), rel)
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		gate = CodeStylePreToolGate()
		bad_cases = (
			'/** @private */\nfunction helper() {\n\treturn 1;\n}',
			'/** Helper */\nfunction _helper() {\n\treturn 1;\n}',
			'/** @private */\nfunction _priv() {\n\treturn 1;\n}\n/** Public */\nfunction pub() {\n\treturn _priv();\n}',
			"/* function _commented() {} */\ndefine(['jquery'], ($) => {\n\t/** @private */\n\tfunction _inner() { return 1; }\n\t/** Public */\n\tfunction init() {\n\t\t_helper(function() { return 2; });\n\t\treturn _inner();\n\t}\n});",
		)
		good_js = "/* function _commented() {} */\ndefine(['jquery'], ($) => {\n\tconst a = {\n\t\t/** Pub a */\n\t\trun: function() { return 1; },\n\t\t/** @private */\n\t\t_sub: function() { return 2; }\n\t};\n\tconst b = {\n\t\t/** Pub b */\n\t\trun: function() { return _helper(function() { return a; }); }\n\t};\n\treturn {a, b};\n});"
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		repo = self._T6_REPO
		fp = repo / 'view/frontend/web/js/widget.js'
		# 2026-12-30
		# "Enforce universal polyglot Stringified Code Blob ban":
		# https://github.com/dmitry-ai/harness/issues/1347
		with patch.object(Enforcement, 'git_head_text', return_value=None), patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=TurnAspectPolicy.empty()), patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()):
			for bad in bad_cases:
				self.assertIsNotNone(gate.check('write_file', {'Path': str(fp), 'Content': bad}, {'cwd': str(repo)}), bad)
			self.assertIsNone(gate.check('write_file', {'Path': str(fp), 'Content': good_js}, {'cwd': str(repo)}))
			fp.parent.mkdir(parents=True, exist_ok=True)
			fp.write_text(bad_cases[2] + '\n', encoding='utf-8')
			self.assertGreaterEqual(len(CodeStyleStagedGate(repo, ['view/frontend/web/js/widget.js'], use_index=False).verify()), 2)
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
		# 2026-12-29
		# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
		# https://github.com/dmitry-ai/harness/issues/1240
		# 2026-12-30
		# "Enforce canonical technical term casing across all languages":
		# https://github.com/dmitry-ai/harness/issues/1345
		# "Forbid stringified class names across all languages":
		# https://github.com/dmitry-ai/harness/issues/1346
		# "Enforce universal polyglot Stringified Code Blob ban":
		# https://github.com/dmitry-ai/harness/issues/1347
		# 2026-12-30
		# "Extend code1.yoda to polyglot code and SQL predicates":
		# https://github.com/dmitry-ai/harness/issues/1387
		# 2026-12-30
		# "Ban DIRECTORY_SEPARATOR in owned Magento PHP code via Code2PhpDirectorySeparatorCheck":
		# https://github.com/dmitry-ai/harness/issues/1431
		# "Enforce mage2pro PHP private property naming via Code2PhpPrivatePropNamingCheck":
		# https://github.com/dmitry-ai/harness/issues/1432
		# 2026-12-31
		# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
		# https://github.com/dmitry-ai/harness/issues/1499
		# 2027-01-02
		# "Enforce polyglot hardcoded path and URL literal ban":
		# https://github.com/dmitry-ai/harness/issues/1718
		# RATCHET-OK: Issue #1718 adds code1.hardcoded_path_literal to AspectCatalog.NON_PY_CODE_STYLE_ASPECT_IDS
		expected = frozenset({'code1.canonical_term_casing', 'code1.hardcoded_path_literal', 'code1.literal_unicode', 'code1.magento_eof_newline', 'code1.member_static_order', 'code1.stringified_class_name', 'code1.stringified_code_blob', 'code1.yoda', 'code2.js_private_jsdoc', 'code2.php_directory_separator', 'code2.php_private_prop_naming', 'code2.php_use_alias', 'code4.func_params'})
		self.assertEqual(expected, AspectCatalog.NON_PY_CODE_STYLE_ASPECT_IDS)
		lazy_mods = (
			'Df.Harness.Aspect.Checks.Code1CanonicalTermCasingCheck',
			'Df.Harness.Aspect.Checks.Code1HardcodedPathLiteralCheck',
			'Df.Harness.Aspect.Checks.Code1LiteralUnicodeCheck',
			'Df.Harness.Aspect.Checks.Code1MagentoEofNewlineCheck',
			'Df.Harness.Aspect.Checks.Code1MemberStaticOrderCheck',
			'Df.Harness.Aspect.Checks.Code1StringifiedClassNameCheck',
			'Df.Harness.Aspect.Checks.Code1StringifiedCodeBlobCheck',
			'Df.Harness.Aspect.Checks.Code1YodaCheck',
			'Df.Harness.Aspect.Checks.Code2JsPrivateJsdocCheck',
			'Df.Harness.Aspect.Checks.Code2PhpDirectorySeparatorCheck',
			'Df.Harness.Aspect.Checks.Code2PhpPrivatePropNamingCheck',
			'Df.Harness.Aspect.Checks.Code2PhpUseAliasCheck',
			'Df.Harness.Aspect.Checks.Code4FuncParamsCheck',
			'Df.Harness.Aspect.Providers.JsLexerProvider',
		)
		for mod in lazy_mods:
			sys.modules.pop(mod, None)
		reg = AspectCatalog.build_registry()
		self.assertTrue(all((m not in sys.modules for m in lazy_mods)))
		self.assertTrue(all((None is not reg.get(aid) for aid in expected)))
		calls = [0]
		orig = JsLexer.tokenize
		_, ctx = StageAdapter.for_git_staged('web/js/app.js', 'function _a() {}\nfunction b() {}')
		with patch.object(JsLexer, 'tokenize', lambda s: (calls.__setitem__(0, calls[0] + 1) or orig(s))):
			t1, t2 = (ctx.js_tokens(), ctx.js_tokens())
		self.assertEqual(1, calls[0])
		self.assertIs(t1, t2)
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		eng = GateEngine(AspectCatalog.sub_registry(AspectCatalog.NON_PY_CODE_STYLE_ASPECT_IDS))
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			m_repo, g_repo = (root / 'm', root / 'g')
			m_repo.mkdir()
			g_repo.mkdir()
			(m_repo / 'composer.json').write_text('{"name":"mage2pro/core"}', encoding='utf-8')
			rc, jc, orig_m, orig_t = ([0], [0], NonPyCodeStyleSpecification.is_magento_repo, JsLexer.tokenize)
			with patch.object(NonPyCodeStyleSpecification, 'is_magento_repo', side_effect=lambda rp: (rc.__setitem__(0, rc[0] + 1) or orig_m(rp))):
				tp, cp = StageAdapter.for_git_staged('Block/A.php', '<?php\nuse Magento\\Framework\\UrlInterface;\n', repo_root=str(m_repo))
				rp_res = eng.evaluate(Stage.GIT_STAGED, tp, cp)
			self.assertEqual((1, {'code1.magento_eof_newline', 'code2.php_use_alias'}), (rc[0], {v.aspect_id for v in rp_res['violations']}))
			with patch.object(JsLexer, 'tokenize', lambda s: (jc.__setitem__(0, jc[0] + 1) or orig_t(s))):
				tj, cj = StageAdapter.for_git_staged('web/js/a.js', 'function _p() {}\nfunction pub() {}\n', repo_root=str(m_repo))
				rj_res = eng.evaluate(Stage.GIT_STAGED, tj, cj)
			self.assertEqual((1, {'code1.magento_eof_newline', 'code2.js_private_jsdoc'}), (jc[0], {v.aspect_id for v in rj_res['violations']}))
			tg, cg = StageAdapter.for_git_staged('web/js/a.js', 'function _p() {}\n', repo_root=str(g_repo))
			self.assertEqual('allow', eng.evaluate(Stage.GIT_STAGED, tg, cg)['decision'])
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		php_src = '<?php\nuse Magento\\Framework\\UrlInterface;\n'
		gate = CodeStylePreToolGate()
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		repo = self._T9_REPO
		fp = repo / 'Block/A.php'
		self.assertIsNotNone(gate.check('write_file', {'Path': str(fp), 'Content': php_src}, {'cwd': str(repo)}))
		pol_eof = TurnAspectPolicy.from_dict({'effective': {'grants': {'code1.magento_eof_newline': ['code_file']}, 'restrictions': {}}, 'policy_sha256': 'e'})
		with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=pol_eof):
			err_part = str(gate.check('write_file', {'Path': str(fp), 'Content': php_src}, {'cwd': str(repo)}) or '')
		self.assertNotIn('CODE-1', err_part)
		self.assertIn('CODE-2', err_part)
		pol_both = TurnAspectPolicy.from_dict({'effective': {'grants': {'code1.magento_eof_newline': ['code_file'], 'code2.php_use_alias': ['code_file']}, 'restrictions': {}}, 'policy_sha256': 'b'})
		with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=pol_both):
			self.assertIsNone(gate.check('write_file', {'Path': str(fp), 'Content': php_src}, {'cwd': str(repo)}))
	# 2026-12-27
	# "Propagate live TurnAspectPolicy and gate.code_style grants in CodeStyleStagedGate":
	# https://github.com/dmitry-ai/harness/issues/1087
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		py_bad, php_p6 = ('def f(x):\n\treturn x == 1\n', '<?php\nfunction p6($a, $b, $c, $d, $e, $f) {}\n')
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			(repo / 'scripts').mkdir()
			(repo / 'scripts/bad.py').write_text(py_bad, encoding='utf-8')
			(repo / 'scripts/p6.php').write_text(php_p6, encoding='utf-8')
			pol_yoda = TurnAspectPolicy(grants={'code1.yoda': frozenset({'code_file'})}, policy_sha256='y1')
			pol_p4 = TurnAspectPolicy(grants={'code4.func_params': frozenset({'code_file'})}, policy_sha256='p4')
			pol_agg = TurnAspectPolicy(grants={'gate.code_style': frozenset({'code_file'})}, policy_sha256='a1')
			pol_md = TurnAspectPolicy(grants={'gate.code_style': frozenset({'markdown_file'})}, policy_sha256='m1')
			with patch.object(Enforcement, 'git_head_text', return_value=None):
				self.assertEqual([], CodeStyleStagedGate(repo, ['scripts/bad.py'], use_index=False, policy=pol_yoda).verify())
				self.assertEqual([], CodeStyleStagedGate(repo, ['scripts/p6.php'], use_index=False, policy=pol_p4).verify())
				self.assertEqual([], CodeStyleStagedGate(repo, ['scripts/bad.py', 'scripts/p6.php'], use_index=False, policy=pol_agg).verify())
				self.assertEqual(2, len(CodeStyleStagedGate(repo, ['scripts/bad.py', 'scripts/p6.php'], use_index=False, policy=pol_md).verify()))
				with patch.object(StageAdapter, 'resolve_live_policy', return_value=pol_p4):
					self.assertEqual([], CodeStyleStagedGate(repo, ['scripts/p6.php'], use_index=False).verify())
	# 2026-12-29
	# "Forward TurnAspectPolicy in agent_tools code_style_gate":
	# https://github.com/dmitry-ai/harness/issues/1218
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		py_bad, php_p6 = ('def f(x):\n\treturn x == 1\n', '<?php\nfunction p6($a, $b, $c, $d, $e, $f) {}\n')
		pol_yoda = TurnAspectPolicy(grants={'code1.yoda': frozenset({'code_file'})}, policy_sha256='y11')
		pol_agg = TurnAspectPolicy(grants={'gate.code_style': frozenset({'code_file'})}, policy_sha256='a11')
		pol_md = TurnAspectPolicy(grants={'gate.code_style': frozenset({'markdown_file'})}, policy_sha256='m11')
		self.assertEqual([], check_python_style_violations('scripts/bad.py', py_bad, policy=pol_yoda))
		self.assertEqual([], check_python_style_violations('scripts/bad.py', py_bad, policy=pol_agg))
		self.assertTrue(check_python_style_violations('scripts/bad.py', py_bad, policy=pol_md))
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			(repo / 'scripts').mkdir()
			(repo / 'scripts/bad.py').write_text(py_bad, encoding='utf-8')
			(repo / 'scripts/p6.php').write_text(php_p6, encoding='utf-8')
			with patch.object(Enforcement, 'git_head_text', return_value=None):
				self.assertEqual([], verify_staged_code_style_ratchet(repo, ['scripts/bad.py', 'scripts/p6.php'], use_index=False, policy=pol_agg))
				self.assertEqual(2, len(verify_staged_code_style_ratchet(repo, ['scripts/bad.py', 'scripts/p6.php'], use_index=False, policy=pol_md)))
	# 2026-12-31
	# "Allow double-quoted strings inside single-quoted Python f-strings in CodeStyleAnalyzer":
	# https://github.com/dmitry-ai/harness/issues/1511
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		ok_src = "x = f'Set-Content -Path \"{(src / \"ꘖ/data/scratch\").as_posix()}/$n.txt\"'\ny = rf'a {fn(\"ok\")}'\n"
		self.assertEqual([], CodeStyleAnalyzer(ok_src).analyze()['double_quotes'])
		bad_after = "x = f'a {fn(\"ok\")}'\ny = \"bad\"\n"
		self.assertEqual([2], CodeStyleAnalyzer(bad_after).analyze()['double_quotes'])
		bad_dbl_f = 'x = f"a {fn("bad")}"\n'
		self.assertEqual([1], CodeStyleAnalyzer(bad_dbl_f).analyze()['double_quotes'])
		bad_triple = "x = f'''a {fn(\"bad\")}'''\n"
		self.assertEqual([1], CodeStyleAnalyzer(bad_triple).analyze()['double_quotes'])
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by tests/1–20/20.py
	@staticmethod
	def _make_magento_repo(repo: Path) -> Path:
		clone_template_git_repo(repo)
		(repo / 'composer.json').write_text(json.dumps({'type': 'magento2-module'}), encoding='utf-8')
		return repo
	# 2026-12-27
	# "Pre-seed module fixtures for slow unit test cases":
	# https://github.com/dmitry-ai/harness/issues/1128
	# @used-by tests/1–20/20.py
	@classmethod
	def _tmp_root(cls, name: str) -> Path:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		return Path(cls._td.name).resolve() / name
# 2026-12-27
# "Pre-seed module fixtures for slow unit test cases":
# https://github.com/dmitry-ai/harness/issues/1128
T20._T3_REPO = clone_template_git_repo(T20._tmp_root('t3') / 'r')
T20._T4_M, T20._T4_G = (T20._make_magento_repo(T20._tmp_root('t4') / 'm'), clone_template_git_repo(T20._tmp_root('t4') / 'g'))
T20._T5_REPO = T20._make_magento_repo(T20._tmp_root('t5') / 'm')
T20._T6_REPO = T20._make_magento_repo(T20._tmp_root('t6') / 'm')
T20._T9_REPO = T20._make_magento_repo(T20._tmp_root('t9') / 'm')