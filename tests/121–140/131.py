# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Arch.DiffCohesionSpecification import DiffCohesionSpecification
from Df.Harness.Arch.Enforcement import Enforcement
from Df.Harness.Arch.TriggerClassifier import TriggerClassifier
from Df.Harness.Gate.PolyglotMemberStaticOrderAnalyzer import PolyglotMemberStaticOrderAnalyzer
from Df.Harness.Gate.PythonMemberOrderFixer import PythonMemberOrderFixer
from Df.Harness.Git.DiffPlanePuritySpecification import DiffPlanePuritySpecification
from Df.Harness.Tdd.DiffExecutability import DiffExecutability
from Df.Harness.Tdd.MemberOrderRefactorSpecification import MemberOrderRefactorSpecification
from Df.Harness.lib import cli_registry_defs
import tempfile
import unittest
# 2026-12-29
# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
# https://github.com/dmitry-ai/harness/issues/1247
class T131(unittest.TestCase):
	_PY_OLD = 'class Gate:\n\t# static note\n\t@staticmethod\n\tdef s():\n\t\treturn 1\n\t# inst note\n\tdef run(self):\n\t\treturn self.s()\n\tREFS = (run, s)\n'
	_PY_NEW = 'class Gate:\n\t# inst note\n\tdef run(self):\n\t\treturn self.s()\n\t# static note\n\t@staticmethod\n\tdef s():\n\t\treturn 1\n\tREFS = (run, s)\n'
	_JS_OLD = 'export class CDP {\n\tconstructor(s) { this.s = s; }\n\tstatic async open(u) { return new CDP(u); }\n\tclose() { return this.s; }\n}\n'
	_JS_NEW = 'export class CDP {\n\tconstructor(s) { this.s = s; }\n\tclose() { return this.s; }\n\tstatic async open(u) { return new CDP(u); }\n}\n'
	_JAVA_OLD = 'package demo;\npublic final class Svc {\n\tpublic Svc() {}\n\t@SuppressWarnings("u")\n\tpublic static Svc of() { return new Svc(); }\n\tpublic int run() { return 1; }\n}\n'
	_JAVA_NEW = 'package demo;\npublic final class Svc {\n\tpublic Svc() {}\n\tpublic int run() { return 1; }\n\t@SuppressWarnings("u")\n\tpublic static Svc of() { return new Svc(); }\n}\n'
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertTrue(MemberOrderRefactorSpecification.is_member_order_only('scripts/Gate.py', self._PY_OLD, self._PY_NEW))
		self.assertFalse(MemberOrderRefactorSpecification.is_member_order_only('scripts/Gate.py', self._PY_NEW, self._PY_OLD))
		self.assertFalse(MemberOrderRefactorSpecification.is_member_order_only('scripts/Gate.py', self._PY_NEW, self._PY_NEW))
		self.assertFalse(MemberOrderRefactorSpecification.is_member_order_only('scripts/Gate.py', self._PY_OLD, self._PY_NEW.replace('return 1', 'return 2')))
		self.assertFalse(MemberOrderRefactorSpecification.is_member_order_only('scripts/Gate.py', self._PY_OLD, 'import os\n' + self._PY_NEW))
		mid_old = 'class M:\n\t@staticmethod\n\tdef s():\n\t\treturn 1\n\tX = 2\n\tdef i(self):\n\t\treturn 3\n'
		mid_new = 'class M:\n\tdef i(self):\n\t\treturn 3\n\t@staticmethod\n\tdef s():\n\t\treturn 1\n\tX = 2\n'
		self.assertFalse(MemberOrderRefactorSpecification.is_member_order_only('scripts/M.py', mid_old, mid_new))
		nest_old = 'class O:\n\tclass I:\n\t\t@staticmethod\n\t\tdef s():\n\t\t\treturn 1\n\t\tdef a(self):\n\t\t\treturn 2\n'
		nest_new = 'class O:\n\tclass I:\n\t\tdef a(self):\n\t\t\treturn 2\n\t\t@staticmethod\n\t\tdef s():\n\t\t\treturn 1\n'
		self.assertTrue(MemberOrderRefactorSpecification.is_member_order_only('scripts/O.py', nest_old, nest_new))
		self.assertFalse(MemberOrderRefactorSpecification.is_member_order_only('scripts/Gate.py', self._PY_OLD, self._PY_NEW.replace('class Gate:', 'class Gate2:')))
		self.assertFalse(MemberOrderRefactorSpecification.is_member_order_only('scripts/Gate.py', self._PY_OLD, 'class (\n'))
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		self.assertTrue(MemberOrderRefactorSpecification.is_member_order_only('UI/cdp.mjs', self._JS_OLD, self._JS_NEW))
		self.assertFalse(MemberOrderRefactorSpecification.is_member_order_only('UI/cdp.mjs', self._JS_NEW, self._JS_OLD))
		self.assertFalse(MemberOrderRefactorSpecification.is_member_order_only('UI/cdp.mjs', self._JS_OLD, self._JS_NEW.replace('this.s', 'this.x')))
		self.assertFalse(MemberOrderRefactorSpecification.is_member_order_only('UI/cdp.mjs', self._JS_OLD, 'const z = 1;\n' + self._JS_NEW))
		self.assertFalse(MemberOrderRefactorSpecification.is_member_order_only('README.md', self._JS_OLD, self._JS_NEW))
		ts_old = 'class T {\n\t@ns.dec(1)\n\tstatic s() { return /a/.test("") ? (() => 1)() : 0; }\n\ti() { return 1; }\n}\n'
		ts_new = 'class T {\n\ti() { return 1; }\n\t@ns.dec(1)\n\tstatic s() { return /a/.test("") ? (() => 1)() : 0; }\n}\n'
		self.assertTrue(MemberOrderRefactorSpecification.is_member_order_only('UI/t.ts', ts_old, ts_new))
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		self.assertTrue(MemberOrderRefactorSpecification.is_member_order_only('src/Svc.java', self._JAVA_OLD, self._JAVA_NEW))
		self.assertFalse(MemberOrderRefactorSpecification.is_member_order_only('src/Svc.java', self._JAVA_NEW, self._JAVA_OLD))
		self.assertFalse(MemberOrderRefactorSpecification.is_member_order_only('src/Svc.java', self._JAVA_OLD, self._JAVA_NEW.replace('return 1;', 'return 2;')))
		self.assertFalse(MemberOrderRefactorSpecification.is_member_order_only('src/Svc.java', self._JAVA_OLD, self._JAVA_NEW.replace('package demo;', 'package other;')))
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		fixed, changed, reason = PythonMemberOrderFixer.fix_python_source('scripts/Gate.py', self._PY_OLD)
		self.assertTrue(changed)
		self.assertIsNone(reason)
		self.assertEqual(self._PY_NEW, fixed)
		self.assertTrue(MemberOrderRefactorSpecification.is_member_order_only('scripts/Gate.py', self._PY_OLD, fixed))
		self.assertEqual([], PolyglotMemberStaticOrderAnalyzer.check('scripts/Gate.py', fixed))
		crlf = self._PY_OLD.replace('\n', '\r\n')
		fixed_crlf, ch_crlf, _ = PythonMemberOrderFixer.fix_python_source('scripts/Gate.py', crlf)
		self.assertTrue(ch_crlf and '\r\n' in fixed_crlf)
		mid_old = 'class M:\n\t@staticmethod\n\tdef s():\n\t\treturn 1\n\tX = 2\n\tdef i(self):\n\t\treturn 3\n'
		fixed_mid, ch_mid, skip_reason = PythonMemberOrderFixer.fix_python_source('scripts/M.py', mid_old)
		self.assertFalse(ch_mid)
		self.assertEqual(mid_old, fixed_mid)
		self.assertIsNotNone(skip_reason)
		self.assertEqual((self._PY_NEW, False, None), PythonMemberOrderFixer.fix_python_source('scripts/Gate.py', self._PY_NEW))
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		cli_registry_defs.dfh_ensure_builtin_plugins(target_cmd='member-order-fix')
		self.assertIn('member-order-fix', cli_registry_defs.REGISTRY)
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			py_f, js_f = (root / 'demo/Gate.py', root / 'UI/cdp.mjs')
			py_f.parent.mkdir()
			js_f.parent.mkdir()
			py_f.write_text(self._PY_OLD, encoding='utf-8')
			js_f.write_text(self._JS_OLD, encoding='utf-8')
			chk = PythonMemberOrderFixer.exec_cli(SimpleNamespace(target=root, apply=False, check=True, ext=[]))
			self.assertFalse(chk['valid'])
			self.assertEqual(2, chk['violation_file_count'])
			app = PythonMemberOrderFixer.exec_cli(SimpleNamespace(target=root, apply=True, check=False, ext=['.py']))
			self.assertTrue(app['valid'])
			self.assertEqual(['demo/Gate.py'], app['fixed_files'])
			chk_py = PythonMemberOrderFixer.exec_cli(SimpleNamespace(target=root, apply=False, check=True, ext=['.py']))
			self.assertTrue(chk_py['valid'])
			self.assertEqual(0, chk_py['violation_file_count'])
			self.assertTrue(PythonMemberOrderFixer.audit_repo(py_f)['valid'])
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		self.assertIn('member_order_refactor', DiffExecutability.NON_EXECUTABLE_CATEGORIES)
		self.assertEqual('member_order_refactor', DiffExecutability.classify_text_diff('scripts/Gate.py', self._PY_OLD, self._PY_NEW))
		self.assertTrue(DiffExecutability.is_non_executable_diff('scripts/Gate.py', self._PY_OLD, self._PY_NEW))
		self.assertEqual('executable', DiffExecutability.classify_text_diff('scripts/Gate.py', self._PY_OLD, self._PY_NEW.replace('return 1', 'return 2')))
		fake_info = {'category_counts': {'member_order_refactor': 3}, 'classification': 'member_order_refactor', 'executable_files': [], 'file_categories': {'scripts/Gate.py': 'member_order_refactor'}, 'is_executable': False, 'non_executable_files': ['scripts/Gate.py']}
		plan = DiffExecutability.resolve_land_test_plan(Path('.'), 'main', run_tests=True, classify_range_fn=lambda *_a, **_kw: fake_info)
		self.assertTrue(plan['should_run_tests'])
		self.assertIsNone(plan['blocked_error'])
		plan_no = DiffExecutability.resolve_land_test_plan(Path('.'), 'main', run_tests=False, no_tests_reason='short', classify_range_fn=lambda *_a, **_kw: fake_info)
		self.assertIsNotNone(plan_no['blocked_error'])
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		trig = TriggerClassifier().classify_code_change('scripts/Gate.py', self._PY_OLD, self._PY_NEW, changed_prod_files=['scripts/Gate.py', 'scripts/Other.py'])
		self.assertFalse(trig['triggered'])
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / '.git').mkdir()
			for rel, txt in (('scripts/Gate.py', self._PY_NEW), ('scripts/Other.py', self._PY_NEW), ('tests/1–20/1.py', self._PY_NEW)):
				p = root / rel
				p.parent.mkdir(parents=True, exist_ok=True)
				p.write_text(txt, encoding='utf-8')
			with patch('Df.Harness.Arch.Enforcement._git_head_text', return_value=self._PY_OLD):
				self.assertEqual([], Enforcement().verify_staged(root, ['scripts/Gate.py', 'scripts/Other.py'], use_index=False, strict=True))
			self.assertEqual([], DiffCohesionSpecification.check_preflight(root, ['scripts/Gate.py', 'scripts/Other.py'], {'base_texts': {'scripts/Gate.py': self._PY_OLD, 'scripts/Other.py': self._PY_OLD}}))
			blobs = {'HEAD:scripts/Gate.py': self._PY_OLD, 'HEAD:tests/1–20/1.py': self._PY_OLD}
			with patch('Df.Harness.Git.DiffPlanePuritySpecification.GitBatchBlobReader.read_batch_text', return_value=blobs):
				self.assertEqual([], DiffPlanePuritySpecification.verify_staged(root, ['scripts/Gate.py', 'tests/1–20/1.py'], use_index=False))
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		tpl_old = 'export class C {\n\tstatic s() { return `ok ${1}`; }\n\ti() { return 1; }\n}\n'
		tpl_bad = 'export class C {\n\ti() { return 1; }\n\tstatic s() { return `evil ${1}`; }\n}\n'
		self.assertFalse(MemberOrderRefactorSpecification.is_member_order_only('UI/c.mjs', tpl_old, tpl_bad))
		sh_old = '#!/usr/bin/env node\n' + self._JS_OLD
		sh_bad = '#!/usr/bin/env evil\n' + self._JS_NEW
		self.assertFalse(MemberOrderRefactorSpecification.is_member_order_only('UI/c.mjs', sh_old, sh_bad))
		asi_old = 'function f() { return\n42; }\n' + self._JS_OLD
		asi_bad = 'function f() { return 42; }\n' + self._JS_NEW
		self.assertFalse(MemberOrderRefactorSpecification.is_member_order_only('UI/c.mjs', asi_old, asi_bad))
		dup_old = 'function a() { class D { static s() { return 1; } i() { return 2; } } }\nfunction b() { class D { static s() { return 3; } i() { return 4; } } }\n'
		dup_bad = 'function a() { class D { i() { return 4; } static s() { return 1; } } }\nfunction b() { class D { i() { return 2; } static s() { return 3; } } }\n'
		self.assertFalse(MemberOrderRefactorSpecification.is_member_order_only('UI/d.mjs', dup_old, dup_bad))
		self.assertFalse(MemberOrderRefactorSpecification.is_member_order_only('UI/u.mjs', tpl_old, 'export class C {\n\ti() { return `unterm;\n'))
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		loc_old = 'def make():\n\tclass L:\n\t\t@staticmethod\n\t\tdef s():\n\t\t\treturn 1\n\t\tdef i(self):\n\t\t\treturn 2\n\treturn L\n'
		loc_new, changed, reason = PythonMemberOrderFixer.fix_python_source('scripts/L.py', loc_old)
		self.assertTrue(changed and None is reason)
		self.assertTrue(MemberOrderRefactorSpecification.is_member_order_only('scripts/L.py', loc_old, loc_new))
		prop_old = 'class P:\n\t@staticmethod\n\tdef s():\n\t\treturn 1\n\t@property\n\tdef x(self):\n\t\treturn 2\n\t@x.setter\n\tdef x(self, v):\n\t\tpass\n'
		prop_bad = 'class P:\n\t@x.setter\n\tdef x(self, v):\n\t\tpass\n\t@property\n\tdef x(self):\n\t\treturn 2\n\t@staticmethod\n\tdef s():\n\t\treturn 1\n'
		self.assertFalse(MemberOrderRefactorSpecification.is_member_order_only('scripts/P.py', prop_old, prop_bad))
		deco_old = 'class D:\n\t@staticmethod\n\tdef deco(fn):\n\t\treturn fn\n\t@deco\n\tdef run(self):\n\t\treturn 1\n'
		deco_new = 'class D:\n\t@deco\n\tdef run(self):\n\t\treturn 1\n\t@staticmethod\n\tdef deco(fn):\n\t\treturn fn\n'
		self.assertFalse(MemberOrderRefactorSpecification.is_member_order_only('scripts/D.py', deco_old, deco_new))
		_, ch_d, r_d = PythonMemberOrderFixer.fix_python_source('scripts/D.py', deco_old)
		self.assertFalse(ch_d)
		self.assertEqual('static_ref_in_non_static_header', r_d)
		def_old = 'class F:\n\t@staticmethod\n\tdef d():\n\t\treturn 1\n\tdef run(self, fn=d):\n\t\treturn fn()\n'
		def_new = 'class F:\n\tdef run(self, fn=d):\n\t\treturn fn()\n\t@staticmethod\n\tdef d():\n\t\treturn 1\n'
		self.assertFalse(MemberOrderRefactorSpecification.is_member_order_only('scripts/F.py', def_old, def_new))
		ann_old = 'class A:\n\t@staticmethod\n\tdef d():\n\t\treturn 1\n\tdef run(self, x: d) -> d:\n\t\treturn x\n'
		self.assertFalse(MemberOrderRefactorSpecification.is_member_order_only('scripts/A.py', ann_old, 'class A:\n\tdef run(self, x: d) -> d:\n\t\treturn x\n\t@staticmethod\n\tdef d():\n\t\treturn 1\n'))
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			py_f = root / 'demo/Gate.py'
			py_f.parent.mkdir()
			py_f.write_text(self._PY_OLD, encoding='utf-8')
			calls: list[tuple[Path, bytes]] = []
			with patch('Df.Harness.Gate.PythonMemberOrderFixer.dfh_replace_bytes', side_effect=lambda p, b: calls.append((p, b))):
				res = PythonMemberOrderFixer.apply_repo(root)
			self.assertTrue(res['valid'])
			self.assertEqual([(py_f, self._PY_NEW.encode('utf-8'))], calls)
			(root / 'demo/Skip.py').write_text('class M:\n\t@staticmethod\n\tdef s():\n\t\treturn 1\n\tX = 2\n\tdef i(self):\n\t\treturn 3\n', encoding='utf-8')
			res2 = PythonMemberOrderFixer.apply_repo(root / 'demo/Skip.py')
			self.assertFalse(res2['valid'])
			self.assertEqual(1, res2['skipped_count'])
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		inter_old = 'class X:\n\t@staticmethod\n\tdef s():\n\t\treturn 1\n\tV = s()\n\tdef i(self):\n\t\treturn 2\n'
		inter_bad = 'class X:\n\tdef i(self):\n\t\treturn 2\n\tV = s()\n\t@staticmethod\n\tdef s():\n\t\treturn 1\n'
		self.assertFalse(MemberOrderRefactorSpecification.is_member_order_only('scripts/X.py', inter_old, inter_bad))
		tp_old = 'class G[T]:\n\t@staticmethod\n\tdef s():\n\t\treturn 1\n\tdef i(self):\n\t\treturn 2\n'
		tp_bad = 'class G[T = int]:\n\tdef i(self):\n\t\treturn 2\n\t@staticmethod\n\tdef s():\n\t\treturn 1\n'
		self.assertFalse(MemberOrderRefactorSpecification.is_member_order_only('scripts/G.py', tp_old, tp_bad))
		dup_py = 'class D:\n\t@staticmethod\n\tdef f():\n\t\treturn 1\n\tdef f(self):\n\t\treturn 2\n'
		dup_py_new = 'class D:\n\tdef f(self):\n\t\treturn 2\n\t@staticmethod\n\tdef f():\n\t\treturn 1\n'
		self.assertFalse(MemberOrderRefactorSpecification.is_member_order_only('scripts/D.py', dup_py, dup_py_new))
		self.assertEqual((dup_py, False, 'static_ref_in_non_static_header'), PythonMemberOrderFixer.fix_python_source('scripts/D.py', dup_py))
		dup_js_old = 'class J {\n\tstatic s() { return 1; }\n\tf() { return 2; }\n\tf() { return 3; }\n}\n'
		dup_js_bad = 'class J {\n\tf() { return 3; }\n\tf() { return 2; }\n\tstatic s() { return 1; }\n}\n'
		self.assertFalse(MemberOrderRefactorSpecification.is_member_order_only('UI/j.mjs', dup_js_old, dup_js_bad))
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		js_old = 'class C {\n\tstatic s() { return 1; }\n\ti(x) { return - -x; }\n}\n'
		js_bad = 'class C {\n\ti(x) { return --x; }\n\tstatic s() { return 1; }\n}\n'
		self.assertFalse(MemberOrderRefactorSpecification.is_member_order_only('UI/c.mjs', js_old, js_bad))
		jv_old = 'class C {\n\tstatic int s() { return 12; }\n\tint i(int x) { return - -x; }\n}\n'
		jv_bad = 'class C {\n\tint i(int x) { return --x; }\n\tstatic int s() { return 1 2; }\n}\n'
		self.assertFalse(MemberOrderRefactorSpecification.is_member_order_only('src/C.java', jv_old, jv_bad))
		self.assertFalse(MemberOrderRefactorSpecification.is_member_order_only('scripts/Gate.py', '#!/usr/bin/env python3\n' + self._PY_OLD, '#!/usr/bin/env evil\n' + self._PY_NEW))
		self.assertFalse(MemberOrderRefactorSpecification.is_member_order_only('scripts/Gate.py', '# -*- coding: utf-8 -*-\n' + self._PY_OLD, '# -*- coding: latin-1 -*-\n' + self._PY_NEW))
		dec_old = 'class D {\n\tstatic s() { return 1; }\n\t@dec(obj.static)\n\ti() { return 2; }\n}\n'
		dec_new = 'class D {\n\t@dec(obj.static)\n\ti() { return 2; }\n\tstatic s() { return 1; }\n}\n'
		self.assertTrue(MemberOrderRefactorSpecification.is_member_order_only('UI/d.ts', dec_old, dec_new))
		gen_old = 'class G {\n\tx = foo\n\tstatic s() { return 1; }\n\t*gen() { yield 2; }\n}\n'
		gen_bad = 'class G {\n\tx = foo\n\t*gen() { yield 2; }\n\tstatic s() { return 1; }\n}\n'
		self.assertFalse(MemberOrderRefactorSpecification.is_member_order_only('UI/g.mjs', gen_old, gen_bad))
	# 2026-12-30
	# "Strip comments before generic class regex in TriggerClassifier.extract_symbols":
	# https://github.com/dmitry-ai/harness/issues/1339
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		php = '<?php\nnamespace Df\\Framework\\Log;\n/** "no class registered for scheme" */\n# class fakeHash\n// function fakeSlash\nclass Dispatcher {\n\tfunction handle($d):bool {$s = "class inStr"; return true;}\n}\n'
		syms = TriggerClassifier.extract_symbols(php, rel_path='Framework/Log/Dispatcher.php')
		self.assertEqual({'Dispatcher'}, syms['classes'])
		self.assertEqual({'Dispatcher'}, syms['top_classes'])
		self.assertEqual({'handle'}, syms['functions'])
	# 2026-12-30
	# "Strip comments before generic class regex in TriggerClassifier.extract_symbols":
	# https://github.com/dmitry-ai/harness/issues/1339
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		php = "<?php\n// class fake ?> <?php #[Attr] class RealPhp {\n\tfunction run($d):bool {$h = <<<'EOT'\nclass FakeDoc {}\nEOT;\n\treturn Foo::class === $d->class;}\n}\n"
		self.assertEqual(({'RealPhp'}, {'run'}), (TriggerClassifier.extract_symbols(php, rel_path='a.php')['classes'], TriggerClassifier.extract_symbols(php, rel_path='a.php')['functions']))
		js = "const a = `don't`; class RealJs { #field = 1; } const b = `can't`; const r = /'/; class AfterRe {} const r2 = /'/; const t = `class FakeTpl {}`;\n"
		self.assertEqual({'RealJs', 'AfterRe'}, TriggerClassifier.extract_symbols(js, rel_path='web/app.js')['classes'])
		rs = "fn f<'a>() {} struct RealRs {} fn g<'b>() {} const S: &str = r#\"struct FakeRaw {}\"#; #![allow(unused)] struct AfterAttr {}\n"
		self.assertEqual(({'RealRs', 'AfterAttr'}, {'f', 'g'}), (TriggerClassifier.extract_symbols(rs, rel_path='src/lib.rs')['classes'], TriggerClassifier.extract_symbols(rs, rel_path='src/lib.rs')['functions']))
		jv = 'class RealJv { String s = """\nclass FakeBlock {}\n"""; }\n'
		go = "package p\nvar s = `don't\nstruct FakeGo {}`\nfunc RealGo() {}\n"
		self.assertEqual({'RealJv'}, TriggerClassifier.extract_symbols(jv, rel_path='src/A.java')['classes'])
		self.assertEqual((set(), {'RealGo'}), (TriggerClassifier.extract_symbols(go, rel_path='pkg/a.go')['classes'], TriggerClassifier.extract_symbols(go, rel_path='pkg/a.go')['functions']))
		self.assertEqual({'FallbackCls'}, TriggerClassifier.extract_symbols('class FallbackCls {}', rel_path='unknown.xyz')['classes'])
if '__main__' == __name__:
	unittest.main()