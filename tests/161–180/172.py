# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.Checks.Code1StringifiedClassNameCheck import Code1StringifiedClassNameCheck
from Df.Harness.Aspect.GateEngine import GateEngine
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageAdapter import StageAdapter
import unittest
# 2026-12-30
# "Forbid stringified class names across all languages": https://github.com/dmitry-ai/harness/issues/1346
class T172(unittest.TestCase):
	# 2026-12-30
	# "Forbid stringified class names across all languages":
	# https://github.com/dmitry-ai/harness/issues/1346
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		bad_php = "<?php\n$a = ['class' => 'Magento\\\\DirectoryGraphQl\\\\Controller\\\\HttpHeaderProcessor\\\\CurrencyProcessor'];\n"
		bad_py = "CLS = 'Df.Harness.Gate.CodeStyleChecker'\n"
		bad_java = 'String c = "com.example.order.OrderService";\n'
		bad_ts = "const n = 'MyApp.Services.OrderProcessor';\n"
		self.assertTrue(Code1StringifiedClassNameCheck.violations('GraphQL/Log/Handler.php', bad_php))
		self.assertTrue(Code1StringifiedClassNameCheck.violations('scripts/tool.py', bad_py))
		self.assertTrue(Code1StringifiedClassNameCheck.violations('src/App.java', bad_java))
		self.assertTrue(Code1StringifiedClassNameCheck.violations('web/app.ts', bad_ts))
	# 2026-12-30
	# "Forbid stringified class names across all languages":
	# https://github.com/dmitry-ai/harness/issues/1346
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		good_php = "<?php\nuse Magento\\DirectoryGraphQl\\Controller\\HttpHeaderProcessor\\CurrencyProcessor;\n$a = ['class' => CurrencyProcessor::class];\n"
		good_py = "URL = 'https://example.com/a.b.C'\nPATH = 'C:\\\\Users\\\\Foo\\\\Bar'\nRE = r'Magento\\\\GraphQl\\\\Foo'\n"
		good_catalog = "AspectSpec(module_path='Df.Harness.Aspect.Checks.FooCheck', class_name='FooCheck')\n"
		self.assertEqual([], Code1StringifiedClassNameCheck.violations('GraphQL/Log/Handler.php', good_php))
		self.assertEqual([], Code1StringifiedClassNameCheck.violations('scripts/tool.py', good_py))
		self.assertEqual([], Code1StringifiedClassNameCheck.violations('scripts/Df/Harness/Aspect/AspectCatalog.py', good_catalog))
	# 2026-12-30
	# "Forbid stringified class names across all languages":
	# https://github.com/dmitry-ai/harness/issues/1346
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		one = "<?php\n$a = 'Magento\\\\Foo\\\\Bar\\\\Baz';\n"
		two = "<?php\n$a = 'Magento\\\\Foo\\\\Bar\\\\Baz';\n$b = 'Df\\\\GraphQL\\\\Log\\\\Handler';\n"
		_, ctx1 = StageAdapter.for_git_staged('GraphQL/A.php', one, baseline_text=one, surface='code_file')
		self.assertEqual((), Code1StringifiedClassNameCheck().evaluate(ctx1))
		_, ctx2 = StageAdapter.for_git_staged('GraphQL/A.php', two, baseline_text=one, surface='code_file')
		res = Code1StringifiedClassNameCheck().evaluate(ctx2)
		self.assertEqual(1, len(res))
		self.assertIn('Df\\GraphQL\\Log\\Handler', res[0].message)
	# 2026-12-30
	# "Forbid stringified class names across all languages":
	# https://github.com/dmitry-ai/harness/issues/1346
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		aid = Code1StringifiedClassNameCheck.ASPECT_ID
		for ids in (AspectCatalog.PYTHON_CODE_STYLE_ASPECT_IDS, AspectCatalog.NON_PY_CODE_STYLE_ASPECT_IDS, AspectCatalog.GIT_STAGED_ASPECT_IDS):
			self.assertIn(aid, ids)
		eng = GateEngine(AspectCatalog.sub_registry(frozenset({aid})))
		tgt, ctx = StageAdapter.for_git_staged('GraphQL/A.php', "<?php\n$c = 'Df\\\\Core\\\\Test\\\\Foo';\n", surface='code_file')
		out = eng.evaluate(Stage.GIT_STAGED, tgt, ctx)
		self.assertTrue(any(('code1.stringified_class_name' == v.aspect_id for v in out['violations'])))
	# 2026-12-30
	# "Forbid stringified class names across all languages":
	# https://github.com/dmitry-ai/harness/issues/1346
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		py_ok = "mods = ('Df.Harness.Aspect.Checks.FooCheck',)\nfor m in mods:\n\tsys.modules.pop(m, None)\npatch('django.contrib.auth.models.User')\npatch.dict(sys.modules, {'Df.Harness.Gate.CodeStyleChecker': None})\nassertNotIn('Df.Harness.Gate.CodeStyleChecker', sys.modules)\ncmd = ['python', '-m', 'Df.Harness.Tdd.UnittestDurationRunner']\n"
		py_fstr = "p = 'ꘖ/data'; rx = rf'Df.Harness.Gate.CodeStyleChecker'; m = f'See {p}\\nDf.Harness.Gate.CodeStyleChecker'\n"
		js_ok = "import C from 'MyApp.Services.Client';\nconst x = require('MyApp.Services.Core');\nconst y = import('MyApp.Services.Dyn');\n"
		self.assertEqual([], Code1StringifiedClassNameCheck.violations('tests/1–20/20.py', py_ok))
		self.assertEqual([], Code1StringifiedClassNameCheck.violations('scripts/u.py', py_fstr))
		self.assertEqual([], Code1StringifiedClassNameCheck.violations('web/a.ts', js_ok))
		self.assertTrue(Code1StringifiedClassNameCheck.violations('scripts/p.py', "C = 'django.contrib.auth.models.User'\n"))
		self.assertTrue(Code1StringifiedClassNameCheck.violations('web/a.ts', 'const k = `MyApp.Services.OrderProcessor`;\n'))
		_, ctx = StageAdapter.for_git_staged('scripts/t.py', "C = 'Df.Harness.' 'Gate.CodeStyleChecker'\n", surface='code_file')
		self.assertTrue(Code1StringifiedClassNameCheck().evaluate(ctx))
	# 2026-12-30
	# "Forbid stringified class names across all languages":
	# https://github.com/dmitry-ai/harness/issues/1346
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		chk = Code1StringifiedClassNameCheck()
		_, c_php = StageAdapter.for_git_staged('GraphQL/H.php', "<?php\n$c = '\\\\Magento\\\\Foo\\\\Bar\\\\Baz';\n", surface='code_file')
		_, c_java = StageAdapter.for_git_staged('src/App.java', 'String s = """com.example.order.OrderService""";\n', surface='code_file')
		_, c_pop = StageAdapter.for_git_staged('scripts/my_appregistry.py', "cache.pop('Df.Harness.Gate.CodeStyleChecker')\n", surface='code_file')
		_, c_sys = StageAdapter.for_git_staged('scripts/t.py', "sys.modules.pop('Df.Harness.Gate.CodeStyleChecker', None)\n", surface='code_file')
		self.assertTrue(chk.evaluate(c_php))
		self.assertTrue(chk.evaluate(c_java))
		self.assertTrue(chk.evaluate(c_pop))
		self.assertEqual((), chk.evaluate(c_sys))
if '__main__' == __name__:
	unittest.main()