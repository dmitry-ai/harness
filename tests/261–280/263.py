# 2027-01-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.Checks.Code1HardcodedPathLiteralCheck import Code1HardcodedPathLiteralCheck
from Df.Harness.Aspect.GateEngine import GateEngine
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Gate.CodeStyleChecker import CodeStyleChecker
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
from Df.Harness.Tdd.Enforcement import Enforcement
import tempfile
import unittest
# 2027-01-02
# "Enforce polyglot hardcoded path and URL literal ban": https://github.com/dmitry-ai/harness/issues/1718
class T263(unittest.TestCase):
	_PHP = '<' + '?php\n'
	_WARM = (AspectCatalog.build_registry(), CodeStyleChecker('scripts/w.py', 'X = 1\n').check(), NonPyCodeStyleSpecification(Path('.').resolve(), 'web/w.js', 'const x = 1;\n').violations())
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		bad = (
			"P = 'ꘖ/data/turns'\n",
			"P = 'app/etc/env.php'\n",
			"P = 'C:/work/m'\n",
			"U = 'https://github.com/dmitry-ai/harness'\n",
			"U = 'http://127.0.0.1:9222/json/version'\n",
			"U = 'ws://127.0.0.1:9222/devtools/browser'\n",
			"U = 'file:///C:/work/demo'\n",
			"P = root / 'environments.json'\n",
			"P = os.path.join(root, 'ꘖ')\n",
			"P = df_cc_path_p(root, 'data')\n",
		)
		for src in bad:
			self.assertTrue(Code1HardcodedPathLiteralCheck.violations('scripts/tool.py', src), src)
		ok = (
			"D = {'data': 1, 'environments.json': 2}\nX = doc['data']\nS = '/'\n",
			"MSG = 'Use A/B testing or C/D mode'\nRX = r'app/etc/env\\.php'\n",
			"MT = 'application/json'\nDT = '%Y/%m/%d'\nXP = './component[@name]'\nFL = '/c'\n",
		)
		for src in ok:
			self.assertEqual([], Code1HardcodedPathLiteralCheck.violations('scripts/tool.py', src), src)
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		bad_cases = (
			('app/A.php', self._PHP + "$p = 'app/etc/env.php';\n"),
			('app/B.php', self._PHP + "$u = 'https://example.com/api';\n"),
			('app/C.php', self._PHP + "$p = df_cc_path($r, 'vendor');\n"),
			('web/a.js', "const p = 'ꘖ/data/turns';\n"),
			('web/b.ts', "const u = 'https://api.github.com/repos';\n"),
			('web/c.js', "const p = path.join(root, 'ꘖ');\n"),
			('src/A.java', 'class A { String p = "app/etc/env.php"; String q = Paths.get(r, "config.json").toString(); }\n'),
		)
		for rel, src in bad_cases:
			self.assertTrue(Code1HardcodedPathLiteralCheck.violations(rel, src), rel)
		ok_cases = (
			('app/Ok.php', self._PHP + "$s = '/';\n$a = explode('/', $x);\n$t = 'Df_Core::view/a.phtml';\n"),
			('web/ok.ts', "import x from './a/b';\nexport { y } from '../c/d';\nconst r = require('./e/f');\nconst rx = /a\\/b/;\n"),
			('web/amd.js', "define(['jquery', 'Magento_Ui/js/modal/modal'], function($, m) { return '/'; });\n"),
		)
		for rel, src in ok_cases:
			self.assertEqual([], Code1HardcodedPathLiteralCheck.violations(rel, src), rel)
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		sample = "P = 'ꘖ/data/turns'\nU = 'https://github.com/a/b'\n"
		exempt = (
			'scripts/Df/Harness/Aspect/Checks/Code1HardcodedPathLiteralCheck.py',
			'scripts/Df/Harness/Path/Layout.py',
			'scripts/Df/Harness/Path/PathNameContract.py',
			'scripts/Df/Harness/Path/Urls.py',
			'scripts/Df/Apps/Magento/Common/MagentoPathLayout.py',
			'scripts/Df/Apps/Magento/Common/MagentoPathNameContract.py',
			'scripts/Df/Core/lib/fs/path/ds/cc.py',
			'scripts/Df/Harness/Migrate/V3ProjectMigrator.py',
			'tests/1–20/1.py',
			'web/sample.test.mjs',
		)
		for rel in exempt:
			self.assertEqual([], Code1HardcodedPathLiteralCheck.violations(rel, sample), rel)
		with patch.object(NonPyCodeStyleSpecification, 'is_upstream_magento_core_file', return_value=True):
			_, ctx = StageAdapter.for_git_staged('vendor/magento/a/B.php', self._PHP + "$p = 'app/etc/env.php';\n", surface='code_file')
			self.assertEqual((), Code1HardcodedPathLiteralCheck().evaluate(ctx))
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		old_py = "P = 'ꘖ/data/turns'\n"
		new_py = old_py + "U = 'https://github.com/a/b'\n"
		_, c1 = StageAdapter.for_git_staged('scripts/legacy.py', old_py, baseline_text=old_py, surface='code_file')
		self.assertEqual((), Code1HardcodedPathLiteralCheck().evaluate(c1))
		_, c2 = StageAdapter.for_git_staged('scripts/legacy.py', new_py, baseline_text=old_py, surface='code_file')
		res = Code1HardcodedPathLiteralCheck().evaluate(c2)
		self.assertEqual(1, len(res))
		self.assertIn('https://github.com/a/b', res[0].message)
		old_js = "const a = 'ꘖ/data/turns';\n"
		new_js = old_js + "const b = 'https://example.com/v1';\n"
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			(repo / '.git').mkdir()
			with patch.object(Enforcement, 'git_head_text', return_value=old_js):
				self.assertEqual([], NonPyCodeStyleSpecification(repo, 'web/a.js', old_js).violations())
				errs = NonPyCodeStyleSpecification(repo, 'web/a.js', new_js).violations()
				self.assertTrue(any(('code1.hardcoded_path_literal' in e for e in errs)), errs)
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		aid = Code1HardcodedPathLiteralCheck.ASPECT_ID
		for ids in (AspectCatalog.PYTHON_CODE_STYLE_ASPECT_IDS, AspectCatalog.NON_PY_CODE_STYLE_ASPECT_IDS, AspectCatalog.GIT_STAGED_ASPECT_IDS):
			self.assertIn(aid, ids)
		eng = GateEngine(AspectCatalog.sub_registry(frozenset({aid})))
		tgt, ctx = StageAdapter.for_git_staged('scripts/a.py', "P = 'app/etc/env.php'\n", surface='code_file')
		out = eng.evaluate(Stage.GIT_STAGED, tgt, ctx)
		self.assertTrue(any((aid == v.aspect_id for v in out['violations'])))
		py_errs = CodeStyleChecker('scripts/a.py', "P = 'app/etc/env.php'\n").check()
		self.assertTrue(any((aid in e for e in py_errs)), py_errs)
		js_errs = NonPyCodeStyleSpecification(None, 'web/a.js', "const u = 'https://example.com/x';\n").violations()
		self.assertTrue(any((aid in e for e in js_errs)), js_errs)
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		chk = Code1HardcodedPathLiteralCheck()
		ok_lex = (('web/a.js', "const a = 'foo\\nbar'; const b = 'col1\\tcol2'; const c = \"\\r\\n\"; const d = \"err\\n\";\n"), ('web/b.js', "const x = map.get('data'); const y = Promise.resolve('data'); const z = fs.readFileSync(cfg['data']);\n"), ('src/B.java', 'class B { Object x = List.of("app", "vendor"); }\n'), ('scripts/ok.py', "P = Path(cfg['data'])\nQ = os.path.join(cfg['app'], name)\nR = stats['data'] / total\nS = sep.join(['data', 'logs'])\n"))
		for rel, src in ok_lex:
			self.assertEqual([], Code1HardcodedPathLiteralCheck.violations(rel, src), rel)
		must_hit = (('scripts/h1.py', "P = os.path.join(root, 'env.php')\n"), ('scripts/h2.py', "P = Path(root, 'turns')\n"), ('web/h3.js', "const p = path.join(root, 'locks');\n"), ('app/H4.php', self._PHP + "$p = df_cc_path($r, 'app');\n"), ('scripts/h5.py', "L = Path('app/etc/env.php').read_text().split('\\n')\n"), ('scripts/h6.py', "U = 'https://example.com/a/b'.split('?')[0]\n"), ('scripts/h7.py', "M = re.search(pat, open('app/etc/env.php').read())\n"))
		for rel, src in must_hit:
			_, ctx = StageAdapter.for_git_staged(rel, src, surface='code_file')
			self.assertTrue(chk.evaluate(ctx), rel)
if '__main__' == __name__:
	unittest.main()