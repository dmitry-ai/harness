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
		# 2026-12-27
		# "Ratchet untouched legacy override methods in Xref check_file_local":
		# https://github.com/dmitry-ai/harness/issues/1118
		js_edit = js_base.replace('return 2;', 'return 3;')
		js_errs = JsSyncer.check_file_local('app/sub.js', js_edit, baseline_source=js_base, strict_existing=False)
		self.assertEqual(1, len(js_errs), js_errs)
		self.assertIn('Sub#run missing @used-by', js_errs[0])
		self.assertEqual([], JsSyncer.check_file_local('app/sub.js', js_base.replace('return 1;', 'return 9;'), baseline_source=js_base, strict_existing=False))
		js_ok = js_edit.replace('@override', '@override\n\t * @used-by unused')
		self.assertEqual([], JsSyncer.check_file_local('app/sub.js', js_ok, baseline_source=js_base, strict_existing=False))
		ts_base = "class Sub {\n\thelper(): number {return 1;}\n\t/**\n\t * @see {@link Base#run}\n\t */\n\toverride run(): number {return 2;}\n}\n"
		ts_edit = ts_base.replace('return 2;', 'return 3;')
		ts_errs = XrefChecker('app/sub.ts', ts_edit, baseline_source=ts_base).check()
		self.assertEqual(1, len(ts_errs), ts_errs)
		self.assertIn('Sub#run missing @used-by', ts_errs[0])
		self.assertEqual([], XrefChecker('app/sub.ts', ts_base.replace('return 1;', 'return 9;'), baseline_source=ts_base).check())
		ts_ok = ts_edit.replace('@see {@link Base#run}', '@used-by unused\n\t * @see {@link Base#run}')
		self.assertEqual([], XrefChecker('app/sub.ts', ts_ok, baseline_source=ts_base).check())
	# 2026-12-27 "Enforce override @used-by triad": https://github.com/dmitry-ai/harness/issues/1070
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		py_base = "from typing import override\nclass Sub:\n\tdef helper(self) -> int:\n\t\treturn 1\n\t# @see :meth:`Base.run()`\n\t@override\n\tdef run(self) -> int:\n\t\treturn 2\n"
		# 2026-12-27
		# "Ratchet untouched legacy override methods in Xref check_file_local":
		# https://github.com/dmitry-ai/harness/issues/1118
		py_edit = py_base.replace('return 2', 'return 3')
		py_errs = PythonSyncer.check_file_local('scripts/sub.py', py_edit, baseline_source=py_base, strict_existing=False)
		self.assertEqual(1, len(py_errs), py_errs)
		self.assertIn('Sub.run missing @used-by', py_errs[0])
		self.assertEqual([], PythonSyncer.check_file_local('scripts/sub.py', py_base.replace('return 1', 'return 9'), baseline_source=py_base, strict_existing=False))
		self.assertEqual(1, len(XrefChecker('scripts/sub.py', py_edit, baseline_source=py_base).check()))
		py_ok = py_edit.replace('# @see', '# @used-by unused\n\t# @see')
		self.assertEqual([], PythonSyncer.check_file_local('scripts/sub.py', py_ok, baseline_source=py_base, strict_existing=False))
	# 2026-12-27 "Enforce override @used-by triad": https://github.com/dmitry-ai/harness/issues/1070
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		jv_base = "public class Sub {\n\tpublic int helper() {return 1;}\n\t/**\n\t * @see Base#run()\n\t */\n\t@Override\n\tpublic int run() {return 2;}\n}\n"
		# 2026-12-27
		# "Ratchet untouched legacy override methods in Xref check_file_local":
		# https://github.com/dmitry-ai/harness/issues/1118
		jv_edit = jv_base.replace('return 2;', 'return 3;')
		jv_errs = JavaSyncer.check_file_local('src/Sub.java', jv_edit, baseline_source=jv_base, strict_existing=False)
		self.assertEqual(1, len(jv_errs), jv_errs)
		self.assertIn('missing - @used-by', jv_errs[0])
		self.assertEqual([], JavaSyncer.check_file_local('src/Sub.java', jv_base.replace('return 1;', 'return 9;'), baseline_source=jv_base, strict_existing=False))
		self.assertEqual(1, len(XrefChecker('src/Sub.java', jv_edit, baseline_source=jv_base).check()))
		jv_ok = jv_edit.replace('@see Base#run()', '- @used-by unused\n\t * @see Base#run()')
		self.assertEqual([], JavaSyncer.check_file_local('src/Sub.java', jv_ok, baseline_source=jv_base, strict_existing=False))
	# 2026-12-27
	# "Ratchet untouched legacy override methods in Xref check_file_local":
	# https://github.com/dmitry-ai/harness/issues/1118
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		py_prop = "from typing import override\nclass Sub:\n\tdef helper(self) -> int:\n\t\treturn 1\n\t@property\n\t# @see :meth:`Base.val()`\n\t@override\n\tdef val(self) -> int:\n\t\treturn 2\n\t@val.setter\n\tdef val(self, x: int) -> None:\n\t\tself._x = x\n"
		self.assertEqual([], PythonSyncer.check_file_local('scripts/sub.py', py_prop.replace('return 1', 'return 9'), baseline_source=py_prop, strict_existing=False))
		js_pair = "class Sub {\n\thelper() {return 1;}\n\t/**\n\t * @override\n\t * @see {@link Base#val}\n\t */\n\tget val() {return 2;}\n\tset val(v) {this._v = v;}\n}\n"
		self.assertEqual([], JsSyncer.check_file_local('app/sub.js', js_pair.replace('return 1;', 'return 9;'), baseline_source=js_pair, strict_existing=False))
		jv_anon = "public class Sub {\n\tpublic void helper() {int x = 1;}\n\tpublic void legacy() {\n\t\tRunnable r = new Runnable() {\n\t\t\t/**\n\t\t\t * @see Runnable#run()\n\t\t\t */\n\t\t\t@Override\n\t\t\tpublic void run() {}\n\t\t};\n\t}\n}\n"
		jv_shift = jv_anon.replace('int x = 1;', 'Runnable a = new Runnable() { public void run() {} };')
		self.assertEqual([], JavaSyncer.check_file_local('src/Sub.java', jv_shift, baseline_source=jv_anon, strict_existing=False))