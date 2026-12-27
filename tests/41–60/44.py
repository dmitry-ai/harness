# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Gate.CodeSizeChecker import CodeSizeChecker
from Df.Harness.Gate.CodeSizePreToolGate import CodeSizePreToolGate
from Df.Harness.Gate.CodeSizeStagedGate import CodeSizeStagedGate
from Df.Harness.Tdd.Enforcement import Enforcement
from Df.Harness.lib import code_params_ops, hook_budget_ops
import tempfile
import unittest
# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
class T44(unittest.TestCase):
	_WT = Path(__file__).resolve().parents[2]
	_WARM = (hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(_WT, [r for p in hook_budget_ops.HOOK_TRANSITIVE_POLICIES.values() for r in p['roots']]),)
	# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		ok = (
			'def f(a, b, c, d):\n\treturn a\n',
			'class C:\n\tdef m(self, a, b, c, d):\n\t\treturn a\n\t@classmethod\n\tdef k(cls, a, b, c, d):\n\t\treturn a\n\tdef __new__(mcs, a, b, c, d):\n\t\treturn mcs\n',
			'class C:\n\tdef p(self, /, a, b, c, d):\n\t\treturn a\n',
		)
		for src in ok:
			self.assertEqual([], code_params_ops.dfh_check_python_params('scripts/ok.py', src), src)
		bad = (
			'def f(a, b, c, d, e):\n\treturn a\n',
			'async def af(a, b, c, d, e):\n\treturn a\n',
			'class C:\n\tdef m(self, a, b, c, d, e):\n\t\treturn a\n',
			'class C:\n\t@staticmethod\n\tdef s(self, a, b, c, d):\n\t\treturn a\n',
			'def top(self, a, b, c, d):\n\treturn a\n',
			'class C:\n\tdef __init__(self, a, b, c, d, e):\n\t\tself.a = a\n',
		)
		for src in bad:
			self.assertTrue(code_params_ops.dfh_check_python_params('scripts/bad.py', src), src)
	# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		self.assertEqual([], code_params_ops.dfh_check_python_params('scripts/ok.py', 'def wrap(*args, **kwargs):\n\treturn args\n'))
		self.assertEqual([], code_params_ops.dfh_check_python_params('scripts/ok.py', 'def mix(a, /, b, *, c, d=1):\n\treturn a\n'))
		bad = (
			'def f(a, b, c, d, *args):\n\treturn a\n',
			'def f(a, b, c, d, **kwargs):\n\treturn a\n',
			'def f(a, /, b, c, *, d, e=1):\n\treturn a\n',
			'if True:\n\tdef hidden(a, b, c, d, e):\n\t\treturn a\n',
			'class C:\n\tdef outer(self):\n\t\tdef inner(self, a, b, c, d):\n\t\t\treturn a\n\t\treturn inner\n',
		)
		for src in bad:
			self.assertTrue(code_params_ops.dfh_check_python_params('scripts/smuggle.py', src), src)
	# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		# 2026-12-27
		# "Harden Python CODE-4 parameter taxonomy for overload, unittest patch, and override":
		# https://github.com/dmitry-ai/harness/issues/1080
		ok = (
			'from typing import override\nclass Sub(Base):\n\t@override\n\tdef run(self, a, b, c, d, e, f):\n\t\treturn a\n',
			'import typing as t\nclass Sub(Base):\n\t@t.override\n\tdef run(self, a, b, c, d, e):\n\t\treturn a\n',
			'from typing_extensions import override as ov\nclass Sub(Base):\n\t@ov\n\tdef run(self, a, b, c, d, e):\n\t\treturn a\n',
			'from dataclasses import dataclass\n@dataclass(frozen=True)\nclass Spec:\n\ta: int\n\tb: int\n\tc: int\n\td: int\n\te: int\n\tf: int\n',
		)
		for src in ok:
			self.assertEqual([], code_params_ops.dfh_check_python_params('scripts/ex.py', src), src)
		self.assertTrue(code_params_ops.dfh_check_python_params('scripts/bad.py', 'from typing import override\n@override\ndef top(a, b, c, d, e):\n\treturn a\n'))
		self.assertTrue(code_params_ops.dfh_check_python_params('scripts/bad.py', 'from .typing import override\nclass Sub:\n\t@override\n\tdef run(self, a, b, c, d, e):\n\t\treturn a\n'))
	# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		ok = (
			"import pytest\n@pytest.mark.parametrize('a, b, c, d, e', [(1, 2, 3, 4, 5)])\ndef test_m(a, b, c, d, e, tmp_path):\n\treturn a\n",
			"from pytest import mark\n@mark.parametrize(['a', 'b'], [(1, 2)])\n@mark.parametrize(argnames=('c', 'd', 'e'), argvalues=[(3, 4, 5)])\ndef test_s(a, b, c, d, e, x, y):\n\treturn a\n",
			"import pytest as pt\nclass T:\n\t@pt.mark.parametrize('a, b, c, d, e', [(1, 2, 3, 4, 5)])\n\tdef t1(self, a, b, c, d, e):\n\t\treturn a\n",
		)
		for src in ok:
			self.assertEqual([], code_params_ops.dfh_check_python_params('tests/1\u201320/1.py', src, is_test=True), src)
		bad = "import pytest\n@pytest.mark.parametrize('a, b', [(1, 2)])\ndef test_bad(a, b, x1, x2, x3, x4, x5):\n\treturn a\n"
		self.assertTrue(code_params_ops.dfh_check_python_params('tests/1\u201320/1.py', bad, is_test=True))
		self.assertTrue(code_params_ops.dfh_check_python_params('scripts/prod.py', ok[0], is_test=False))
	# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		self.assertEqual([], code_params_ops.dfh_check_python_params('scripts/lam.py', 'F = lambda a, b, c, d: a\n'))
		base = 'F = lambda a, b, c, d, e: a\n'
		self.assertTrue(code_params_ops.dfh_check_python_params('scripts/lam.py', base))
		self.assertEqual([], code_params_ops.dfh_check_python_params('scripts/lam.py', base + 'X = 1\n', baseline_source=base))
		self.assertEqual([], code_params_ops.dfh_check_python_params('scripts/lam.py', 'F = lambda a, b, c, d: a\n', baseline_source=base))
		self.assertTrue(code_params_ops.dfh_check_python_params('scripts/lam.py', 'F = lambda a, b, c, d, e, f: a\n', baseline_source=base))
		self.assertTrue(code_params_ops.dfh_check_python_params('scripts/lam.py', base + 'G = lambda a, b, c, d, e: a\n', baseline_source=base))
	# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		base = 'def legacy(a, b, c, d, e, f):\n\treturn a\ndef compact(a, b, c, d):\n\treturn a\n'
		self.assertEqual([], code_params_ops.dfh_check_python_params('scripts/old.py', base + 'X = 1\n', baseline_source=base))
		self.assertEqual([], code_params_ops.dfh_check_python_params('scripts/old.py', base.replace(', f)', ')'), baseline_source=base))
		self.assertTrue(any(('ratchet' in e.lower() for e in code_params_ops.dfh_check_python_params('scripts/old.py', base.replace(', f)', ', f, g)'), baseline_source=base))))
		self.assertTrue(code_params_ops.dfh_check_python_params('scripts/old.py', base.replace('compact(a, b, c, d)', 'compact(a, b, c, d, e)'), baseline_source=base))
		self.assertTrue(code_params_ops.dfh_check_python_params('scripts/old.py', base + 'def fresh(a, b, c, d, e):\n\treturn a\n', baseline_source=base))
		# 2026-12-27
		# "Harden Python CODE-4 parameter taxonomy for overload, unittest patch, and override":
		# https://github.com/dmitry-ai/harness/issues/1080
		base_ov = 'from typing import override\nclass Sub(Base):\n\t@override\n\tdef run(self, a, b, c, d, e):\n\t\treturn a\n'
		self.assertTrue(code_params_ops.dfh_check_python_params('scripts/old.py', 'class Sub:\n\tdef run(self, a, b, c, d, e):\n\t\treturn a\n', baseline_source=base_ov))
	# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		big_body = '\n'.join((f'\ta = a + {i}' for i in range(25)))
		legacy_big = f'def giant(a, b, c, d, e):\n{big_body}\n\treturn a\n'
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			(repo / '.git').mkdir()
			fp = repo / 'scripts/big.py'
			fp.parent.mkdir(parents=True)
			fp.write_text(legacy_big, encoding='utf-8')
			gate = CodeSizePreToolGate()
			with patch.object(Enforcement, 'git_head_text', return_value=legacy_big):
				self.assertIsNone(gate.check('edit_file', {'Path': str(fp), 'Target': 'a = a + 0', 'Replacement': 'a = a + 1'}, {'cwd': str(repo)}))
				self.assertIn('parameters', str(gate.check('edit_file', {'Path': str(fp), 'Target': 'def giant(a, b, c, d, e):', 'Replacement': 'def giant(a, b, c, d, e, f):'}, {'cwd': str(repo)}) or ''))
			with patch.object(Enforcement, 'git_head_text', return_value=None):
				self.assertIn('parameters', str(gate.check('write_file', {'Path': str(fp), 'Content': 'def bad(a, b, c, d, e):\n\treturn a\n'}, {'cwd': str(repo)}) or ''))
				self.assertTrue(any(('parameters' in e for e in CodeSizeStagedGate(repo, ['scripts/big.py'], use_index=False).verify())))
		self.assertEqual(4, CodeSizeChecker.PROD_FUNC_PARAMS_LIMIT)
		self.assertEqual(4, CodeSizeChecker.TEST_FUNC_PARAMS_LIMIT)
	# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		all_roots = [r for p in hook_budget_ops.HOOK_TRANSITIVE_POLICIES.values() for r in p['roots']]
		self.assertEqual([], hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(self._WT, all_roots))
		self.assertIn('4', (self._WT / 'rules/11-code-formatting.md').read_text(encoding='utf-8'))
		self.assertIn('@override', (self._WT / 'rules/11-code-formatting.md').read_text(encoding='utf-8'))
	# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		cls_ok = "import pytest\n@pytest.mark.parametrize('a, b, c, d, e', [(1, 2, 3, 4, 5)])\nclass TestX:\n\tdef test_y(self, a, b, c, d, e):\n\t\treturn a\n"
		self.assertEqual([], code_params_ops.dfh_check_python_params('tests/1\u201320/1.py', cls_ok, is_test=True))
		self.assertTrue(code_params_ops.dfh_check_python_params('scripts/prod.py', cls_ok, is_test=False))
		cls_nest = cls_ok + '\t\tdef inner(a, b, c, d, e):\n\t\t\treturn a\n'
		self.assertTrue(code_params_ops.dfh_check_python_params('tests/1\u201320/1.py', cls_nest, is_test=True))
		bad_lams = (
			'def f(x):\n\tmatch x:\n\t\tcase y if (lambda a, b, c, d, e: a)(1, 2, 3, 4, 5):\n\t\t\treturn y\n',
			'class C(make(lambda a, b, c, d, e: a)):\n\tpass\n',
			'class C(metaclass=(lambda a, b, c, d, e: type)):\n\tpass\n',
			'try:\n\tpass\nexcept (lambda a, b, c, d, e: Exception)(1, 2, 3, 4, 5):\n\tpass\n',
		)
		for src in bad_lams:
			self.assertTrue(code_params_ops.dfh_check_python_params('scripts/lam2.py', src), src)
	# 2026-12-27
	# "Harden Python CODE-4 parameter taxonomy for overload, unittest patch, and override":
	# https://github.com/dmitry-ai/harness/issues/1080
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		ov_ok = 'from typing import TYPE_CHECKING, overload, override\nclass Sub(Base):\n\tif TYPE_CHECKING:\n\t\t@overload\n\t\tdef run(self, a, b, c, d, e: int) -> int: ...\n\t@overload\n\tdef run(self, a, b, c, d, e: str) -> str: ...\n\t@override\n\tdef run(self, a, b, c, d, e):\n\t\treturn a\n'
		self.assertEqual([], code_params_ops.dfh_check_python_params('scripts/ovl.py', ov_ok))
		base_leg = 'def leg(a, b, c, d, e):\n\treturn a\n'
		ovl_leg = 'from typing import overload\n@overload\ndef leg(a, b, c, d, e: int) -> int: ...\n@overload\ndef leg(a, b, c, d, e: str) -> str: ...\ndef leg(a, b, c, d, e):\n\treturn a\n'
		self.assertEqual([], code_params_ops.dfh_check_python_params('scripts/leg.py', ovl_leg, baseline_source=base_leg))
		self.assertTrue(code_params_ops.dfh_check_python_params('scripts/leg.py', ovl_leg.replace('e: int', 'e: int, f: int'), baseline_source=base_leg))
		self.assertTrue(code_params_ops.dfh_check_python_params('scripts/smug.py', 'from typing import overload\n@overload\ndef f(a, b, c, d, e: int) -> int: ...\ndef f(*args):\n\treturn args\n'))
		self.assertTrue(code_params_ops.dfh_check_python_params('scripts/stub.pyi', 'from typing_extensions import overload\n@overload\ndef s(a, b, c, d, e: int) -> int: ...\n'))
	# 2026-12-27
	# "Harden Python CODE-4 parameter taxonomy for overload, unittest patch, and override":
	# https://github.com/dmitry-ai/harness/issues/1080
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		ok = (
			"from unittest.mock import patch\nclass T:\n\t@patch('a.b')\n\t@patch.object(Obj, 'fn')\n\tdef t1(self, m1, m2, a, b, c, d):\n\t\treturn a\n",
			"from unittest import mock\nimport unittest.mock as um\n@mock.patch('a.b')\n@um.patch.object(Obj, 'fn')\ndef test_x(m1, m2, a, b, c, d):\n\treturn a\n",
		)
		for src in ok:
			self.assertEqual([], code_params_ops.dfh_check_python_params('tests/1\u201320/1.py', src, is_test=True), src)
		bad = (
			"from unittest.mock import patch\n@patch('a.b', new=1)\ndef test_n(a, b, c, d, e):\n\treturn a\n",
			"from unittest.mock import patch\n@patch('a.b', 1)\ndef test_p(a, b, c, d, e):\n\treturn a\n",
			"from unittest.mock import patch\n@patch.object(Obj, 'fn', 1)\ndef test_po(a, b, c, d, e):\n\treturn a\n",
			"from unittest.mock import patch\n@patch.dict(env, {})\ndef test_d(a, b, c, d, e):\n\treturn a\n",
			"from unittest.mock import patch\n@patch('a.b')\ndef test_kw(*, a, b, c, d, e):\n\treturn a\n",
		)
		for src in bad:
			self.assertTrue(code_params_ops.dfh_check_python_params('tests/1\u201320/1.py', src, is_test=True), src)
		self.assertTrue(code_params_ops.dfh_check_python_params('scripts/prod.py', ok[0], is_test=False))
	# 2026-12-27
	# "Harden Python CODE-4 parameter taxonomy for overload, unittest patch, and override":
	# https://github.com/dmitry-ai/harness/issues/1080
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		bad = (
			'from typing import override\nclass NoBase:\n\t@override\n\tdef run(self, a, b, c, d, e):\n\t\treturn a\n',
			'from typing import override\nclass ObjOnly(object):\n\t@override\n\tdef run(self, a, b, c, d, e):\n\t\treturn a\n',
			'from typing import override\nclass Sub(Base):\n\t@override\n\tdef __priv(self, a, b, c, d, e):\n\t\treturn a\n',
			'from typing import override\nclass Outer(Base):\n\tclass Inner:\n\t\t@override\n\t\tdef run(self, a, b, c, d, e):\n\t\t\treturn a\n',
		)
		for src in bad:
			self.assertTrue(code_params_ops.dfh_check_python_params('scripts/ag.py', src), src)
		dunder_ok = 'from typing import override\nclass Sub(Base):\n\t@override\n\tdef __call__(self, a, b, c, d, e):\n\t\treturn a\n'
		self.assertEqual([], code_params_ops.dfh_check_python_params('scripts/ag.py', dunder_ok))
	# 2026-12-28
	# "Harden Python CODE-4 parameter taxonomy in code_params_ops":
	# https://github.com/dmitry-ai/harness/issues/1136
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		pep698_ok = 'from typing import Protocol, overload, override\nclass Sub(Protocol):\n\t@override\n\t@overload\n\tdef run(self, a, b, c, d, e: int) -> int: ...\n\t@overload\n\tdef run(self, a, b, c, d, e: str) -> str: ...\n'
		self.assertEqual([], code_params_ops.dfh_check_python_params('scripts/proto.py', pep698_ok))
		pep698_bad = 'from typing import Protocol, overload, override\nclass Sub(Protocol):\n\t@overload\n\tdef run(self, a, b, c, d, e: int) -> int: ...\n\t@override\n\t@overload\n\tdef run(self, a, b, c, d, e: str) -> str: ...\n'
		self.assertTrue(code_params_ops.dfh_check_python_params('scripts/proto.py', pep698_bad))
		cls_patch_ok = "from unittest.mock import patch\nimport unittest\n@patch('a.b')\n@patch.object(Obj, 'fn')\nclass T(unittest.TestCase):\n\tdef test_ok(self, m1, m2, a, b, c, d):\n\t\treturn a\n"
		self.assertEqual([], code_params_ops.dfh_check_python_params('tests/1\u201320/1.py', cls_patch_ok, is_test=True))
		self.assertTrue(code_params_ops.dfh_check_python_params('scripts/prod.py', cls_patch_ok, is_test=False))
		cls_helper_bad = "from unittest.mock import patch\nimport unittest\n@patch('a.b')\nclass T(unittest.TestCase):\n\tdef _helper(self, a, b, c, d, e):\n\t\treturn a\n"
		self.assertTrue(code_params_ops.dfh_check_python_params('tests/1\u201320/1.py', cls_helper_bad, is_test=True))
		cls_t1_bad = "from unittest.mock import patch\nimport unittest\n@patch('a.b')\nclass T(unittest.TestCase):\n\tdef t1(self, a, b, c, d, e):\n\t\treturn a\n"
		self.assertTrue(code_params_ops.dfh_check_python_params('tests/1\u201320/1.py', cls_t1_bad, is_test=True))
	# 2026-12-28
	# "Harden Python CODE-4 parameter taxonomy in code_params_ops":
	# https://github.com/dmitry-ai/harness/issues/1136
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		bad_obj = (
			'import builtins\nfrom typing import override\nclass Fake(builtins.object):\n\t@override\n\tdef run(self, a, b, c, d, e):\n\t\treturn a\n',
			'import builtins as bi\nfrom typing import override\nclass Fake(bi.object):\n\t@override\n\tdef run(self, a, b, c, d, e):\n\t\treturn a\n',
			'from builtins import object as Obj\nfrom typing import override\nclass Fake(Obj):\n\t@override\n\tdef run(self, a, b, c, d, e):\n\t\treturn a\n',
		)
		for src in bad_obj:
			self.assertTrue(code_params_ops.dfh_check_python_params('scripts/f1.py', src), src)
		bad_star = (
			"from unittest.mock import patch\n@patch(*('os.getcwd', fn))\ndef test_star(a, b, c, d, e):\n\treturn a\n",
			"from unittest.mock import patch\n@patch('a.b', **kw)\ndef test_kwstar(a, b, c, d, e):\n\treturn a\n",
		)
		for src in bad_star:
			self.assertTrue(code_params_ops.dfh_check_python_params('tests/1\u201320/1.py', src, is_test=True), src)
