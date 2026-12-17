# 2026-12-17 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :meth:`NonPyCodeStyleGateTests.test_enforces_js_private_tag_underscore_prefix_and_separate_ordering_in_pretool_and_staged()`
# @used-by :meth:`NonPyCodeStyleGateTests.test_js_lexer_ignores_callbacks_comments_and_distinct_block_scopes()`
# @used-by :meth:`NonPyCodeStyleGateTests.test_rejects_trailing_eof_newline_for_php_phtml_less_and_magento_js_but_allows_generic_js()`
# @used-by :meth:`NonPyCodeStyleGateTests.test_rejects_unaliased_url_interface_in_php_and_phtml()`
def _init_magento_repo(repo: Path) -> None:
	subprocess.run(['git', 'init'], cwd=str(repo), stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
	subprocess.run(['git', 'config', 'user.email', 't@example.com'], cwd=str(repo), stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
	subprocess.run(['git', 'config', 'user.name', 'Test'], cwd=str(repo), stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
	(repo / 'composer.json').write_text(json.dumps({'type': 'magento2-module'}), encoding='utf-8')
# 2026-12-17
# "Enforce mage2pro non-Python coding conventions in rules and gates":
# https://github.com/dmitry-ai/harness/issues/772
class NonPyCodeStyleGateTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_rejects_trailing_eof_newline_for_php_phtml_less_and_magento_js_but_allows_generic_js(self) -> None:
		from Df.Harness.Gate.CodeStylePreToolGate import CodeStylePreToolGate
		with tempfile.TemporaryDirectory() as tmp:
			repo = Path(tmp)
			_init_magento_repo(repo)
			gate = CodeStylePreToolGate()
			for rel, body in (
				('Block/Item.php', '<?php\n$a = 1;\n'),
				('view/frontend/templates/item.phtml', '<?php\n$x = 1;\n'),
				('view/frontend/web/css/_item.less', '.x { color: red; }\n'),
				('view/frontend/web/js/item.js', 'define([], () => ({a: 1}));\n'),
				('etc/frontend/events.xml', '<config/>\n'),
				('view/frontend/web/template/item.html', '<div/>\n'),
				('composer.json', '{"type":"magento2-module"}\n'),
			):
				err = gate.check('write_file', {'Path': str(repo / rel), 'Content': body}, {'cwd': str(repo)})
				self.assertIsNotNone(err, rel)
				ok = gate.check('write_file', {'Path': str(repo / rel), 'Content': body.rstrip('\n')}, {'cwd': str(repo)})
				self.assertIsNone(ok, rel)
		with tempfile.TemporaryDirectory() as gen_tmp:
			gen_repo = Path(gen_tmp)
			subprocess.run(['git', 'init'], cwd=str(gen_repo), stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
			ok_js = CodeStylePreToolGate().check('write_file', {'Path': str(gen_repo / 'app/ok.js'), 'Content': 'function _helper() { return 1; }\nexport function f() {\n\treturn 1;\n}\n'}, {'cwd': str(gen_repo)})
			self.assertIsNone(ok_js)
			ok_php = CodeStylePreToolGate().check('write_file', {'Path': str(gen_repo / 'app/ok.php'), 'Content': '<?php\nreturn 1;\n'}, {'cwd': str(gen_repo)})
			self.assertIsNone(ok_php)
	# @used-by :mod:`unittest`
	def test_js_lexer_ignores_callbacks_comments_and_distinct_block_scopes(self) -> None:
		from Df.Harness.Gate.CodeStylePreToolGate import CodeStylePreToolGate
		with tempfile.TemporaryDirectory() as tmp:
			repo = Path(tmp)
			_init_magento_repo(repo)
			src = "/* function _commented() {} */\ndefine(['jquery'], ($) => {\n\t/** @private */\n\tfunction _inner() { return 1; }\n\t/** Public */\n\tfunction init() {\n\t\t_helper(function() { return 2; });\n\t\treturn _inner();\n\t}\n});"
			bad_err = CodeStylePreToolGate().check('write_file', {'Path': str(repo / 'view/frontend/web/js/amd.js'), 'Content': src}, {'cwd': str(repo)})
			self.assertIsNotNone(bad_err)
			good_src = "/* function _commented() {} */\ndefine(['jquery'], ($) => {\n\tconst a = {\n\t\t/** Pub a */\n\t\trun: function() { return 1; },\n\t\t/** @private */\n\t\t_sub: function() { return 2; }\n\t};\n\tconst b = {\n\t\t/** Pub b */\n\t\trun: function() { return _helper(function() { return a; }); }\n\t};\n\treturn {a, b};\n});"
			self.assertIsNone(CodeStylePreToolGate().check('write_file', {'Path': str(repo / 'view/frontend/web/js/amd.js'), 'Content': good_src}, {'cwd': str(repo)}))
	# @used-by :mod:`unittest`
	def test_rejects_unaliased_url_interface_in_php_and_phtml(self) -> None:
		from Df.Harness.Gate.CodeStylePreToolGate import CodeStylePreToolGate
		with tempfile.TemporaryDirectory() as tmp:
			repo = Path(tmp)
			_init_magento_repo(repo)
			gate = CodeStylePreToolGate()
			bad = '<?php\nuse Magento\\Framework\\UrlInterface;\n$u = 1;'
			good = '<?php\nuse Magento\\Framework\\UrlInterface as U;\n$u = 1;'
			self.assertIsNotNone(gate.check('write_file', {'Path': str(repo / 'view/frontend/templates/a.phtml'), 'Content': bad}, {'cwd': str(repo)}))
			self.assertIsNone(gate.check('write_file', {'Path': str(repo / 'view/frontend/templates/a.phtml'), 'Content': good}, {'cwd': str(repo)}))
	# @used-by :mod:`unittest`
	def test_enforces_js_private_tag_underscore_prefix_and_separate_ordering_in_pretool_and_staged(self) -> None:
		from Df.Harness.Gate.CodeStylePreToolGate import CodeStylePreToolGate
		from Df.Harness.Gate.CodeStyleStagedGate import CodeStyleStagedGate
		with tempfile.TemporaryDirectory() as tmp:
			repo = Path(tmp)
			_init_magento_repo(repo)
			gate = CodeStylePreToolGate()
			bad_missing_prefix = "/** @private */\nfunction helper() {\n\treturn 1;\n}"
			bad_missing_tag = "/** Helper */\nfunction _helper() {\n\treturn 1;\n}"
			bad_order = "/** @private */\nfunction _priv() {\n\treturn 1;\n}\n/** Public */\nfunction pub() {\n\treturn _priv();\n}"
			good_js = "/** Public */\nfunction pub() {\n\treturn _priv();\n}\n/** @private */\nfunction _priv() {\n\treturn 1;\n}"
			for bad in (bad_missing_prefix, bad_missing_tag, bad_order):
				err = gate.check('write_file', {'Path': str(repo / 'view/frontend/web/js/widget.js'), 'Content': bad}, {'cwd': str(repo)})
				self.assertIsNotNone(err, bad)
			self.assertIsNone(gate.check('write_file', {'Path': str(repo / 'view/frontend/web/js/widget.js'), 'Content': good_js}, {'cwd': str(repo)}))
			fpath = repo / 'view/frontend/web/js/widget.js'
			fpath.parent.mkdir(parents=True, exist_ok=True)
			fpath.write_text(bad_order + '\n', encoding='utf-8')
			staged_errs = CodeStyleStagedGate(repo, ['view/frontend/web/js/widget.js'], use_index=False).verify()
			self.assertGreaterEqual(len(staged_errs), 2, staged_errs)
