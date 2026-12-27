# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Gate.XrefChecker import XrefChecker
from Df.Harness.Xref.Java.Syncer import Syncer as JavaSyncer
from Df.Harness.Xref.Js.Syncer import Syncer as JsSyncer
from Df.Harness.Xref.Python.Syncer import Syncer as PythonSyncer
import unittest
# 2026-12-27 "Enforce override @used-by triad": https://github.com/dmitry-ai/harness/issues/1070
class T87(unittest.TestCase):
	# 2026-12-27 "Enforce override @used-by triad": https://github.com/dmitry-ai/harness/issues/1070
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		js_base = "class Sub {\n\thelper() {return 1;}\n\t/**\n\t * @override\n\t * @see {@link Base#run}\n\t */\n\trun() {return 2;}\n}\n"
		js_errs = JsSyncer.check_file_local('app/sub.js', js_base, baseline_source=js_base, strict_existing=False)
		self.assertEqual(1, len(js_errs), js_errs)
		self.assertIn('Sub#run missing @used-by', js_errs[0])
		js_ok = js_base.replace('@override', '@override\n\t * @used-by unused')
		self.assertEqual([], JsSyncer.check_file_local('app/sub.js', js_ok, baseline_source=js_base, strict_existing=False))
		ts_base = "class Sub {\n\thelper(): number {return 1;}\n\t/**\n\t * @see {@link Base#run}\n\t */\n\toverride run(): number {return 2;}\n}\n"
		ts_errs = XrefChecker('app/sub.ts', ts_base, baseline_source=ts_base).check()
		self.assertEqual(1, len(ts_errs), ts_errs)
		self.assertIn('Sub#run missing @used-by', ts_errs[0])
		ts_ok = ts_base.replace('@see {@link Base#run}', '@used-by unused\n\t * @see {@link Base#run}')
		self.assertEqual([], XrefChecker('app/sub.ts', ts_ok, baseline_source=ts_base).check())
	# 2026-12-27 "Enforce override @used-by triad": https://github.com/dmitry-ai/harness/issues/1070
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		py_base = "from typing import override\nclass Sub:\n\tdef helper(self) -> int:\n\t\treturn 1\n\t# @see :meth:`Base.run()`\n\t@override\n\tdef run(self) -> int:\n\t\treturn 2\n"
		py_errs = PythonSyncer.check_file_local('scripts/sub.py', py_base, baseline_source=py_base, strict_existing=False)
		self.assertEqual(1, len(py_errs), py_errs)
		self.assertIn('Sub.run missing @used-by', py_errs[0])
		self.assertEqual(1, len(XrefChecker('scripts/sub.py', py_base, baseline_source=py_base).check()))
		py_ok = py_base.replace('# @see', '# @used-by unused\n\t# @see')
		self.assertEqual([], PythonSyncer.check_file_local('scripts/sub.py', py_ok, baseline_source=py_base, strict_existing=False))
	# 2026-12-27 "Enforce override @used-by triad": https://github.com/dmitry-ai/harness/issues/1070
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		jv_base = "public class Sub {\n\tpublic int helper() {return 1;}\n\t/**\n\t * @see Base#run()\n\t */\n\t@Override\n\tpublic int run() {return 2;}\n}\n"
		jv_errs = JavaSyncer.check_file_local('src/Sub.java', jv_base, baseline_source=jv_base, strict_existing=False)
		self.assertEqual(1, len(jv_errs), jv_errs)
		self.assertIn('missing - @used-by', jv_errs[0])
		self.assertEqual(1, len(XrefChecker('src/Sub.java', jv_base, baseline_source=jv_base).check()))
		jv_ok = jv_base.replace('@see Base#run()', '- @used-by unused\n\t * @see Base#run()')
		self.assertEqual([], JavaSyncer.check_file_local('src/Sub.java', jv_ok, baseline_source=jv_base, strict_existing=False))