# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-25 "Implement Sound Lexical Xref AST type resolver and Tier-0 comment-drift guard": https://github.com/dmitry-ai/harness/issues/922
from __future__ import annotations
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
from Df.Harness.Arch.PrePrepareStaticGate import PrePrepareStaticGate
from Df.Harness.Xref.Java.Graph import Graph as JavaGraph
from Df.Harness.Xref.Java.Model import Model as JavaModel
from Df.Harness.Xref.Js.Graph import Graph as JsGraph
from Df.Harness.Xref.Js.Model import Model as JsModel
from Df.Harness.Xref.Python.Graph import Graph
from Df.Harness.Xref.Python.Model import Model
from Df.Harness.Xref.Python.TypeLattice import TypeLattice
_PY_FIXTURES: dict[str, dict[str, str]] = {
	'collisions': {
		'scripts/cache.py': (
			'from dataclasses import dataclass\n'
			'class ActiveSegmentCache:\n'
			'\t@classmethod\n'
			'\tdef clear(cls) -> None:\n'
			'\t\tpass\n'
			'class LazyTranscriptRowProxy:\n'
			'\t@property\n'
			'\tdef span(self) -> tuple[int, int]:\n'
			'\t\treturn (0, 1)\n'
			'@dataclass\n'
			'class ShellToken:\n'
			'\ttext: str\n'
			'\tdef span(self) -> tuple[int, int]:\n'
			'\t\treturn (0, len(self.text))\n'
			'@dataclass\n'
			'class RowWrap:\n'
			'\ttok: ShellToken\n'
		),
		'scripts/use.py': (
			'import os\n'
			'import re\n'
			'from cache import ActiveSegmentCache, LazyTranscriptRowProxy, RowWrap, ShellToken\n'
			'def untyped_stdlib(d: dict[str, int], raw: bytes, row) -> list[str]:\n'
			'\td.clear()\n'
			'\tm = re.match("a", "a")\n'
			'\tif m:\n'
			'\t\tm.span()\n'
			'\t_ = os.path.join("a", "b")\n'
			'\tif isinstance(row, LazyTranscriptRowProxy):\n'
			'\t\t_ = row.span\n'
			'\treturn raw.decode().split()\n'
			'def post_isinstance_no_leak(row) -> None:\n'
			'\tif isinstance(row, LazyTranscriptRowProxy):\n'
			'\t\tpass\n'
			'\t_ = row.span\n'
			'def typed_calls(w: RowWrap) -> tuple[int, int]:\n'
			'\tActiveSegmentCache.clear()\n'
			'\treturn w.tok.span()\n'
		),
	},
	'typed_flow': {
		'scripts/models.py': (
			'from typing import Any, Iterator\n'
			'class CustomError(Exception):\n'
			'\tdef code(self) -> int:\n'
			'\t\treturn 42\n'
			'class CdpSession:\n'
			'\tdef __init__(self) -> None:\n'
			'\t\tpass\n'
			'\tdef __enter__(self):\n'
			'\t\treturn self\n'
			'\tdef __exit__(self, a, b, c) -> bool:\n'
			'\t\treturn False\n'
			'\tdef send(self) -> str:\n'
			'\t\treturn "ok"\n'
			'class Workspace:\n'
			'\tdef ready(self) -> bool:\n'
			'\t\treturn True\n'
			'class Builder:\n'
			'\tdef with_git(self) -> "Builder":\n'
			'\t\treturn self\n'
			'\tdef fluent_unann(self):\n'
			'\t\treturn self\n'
			'\tdef build_workspace(self) -> Workspace:\n'
			'\t\treturn Workspace()\n'
			'class Frame:\n'
			'\t@staticmethod\n'
			'\tdef i(a: Any) -> "Frame":\n'
			'\t\treturn Frame()\n'
			'\tdef line(self) -> int:\n'
			'\t\treturn 1\n'
			'def df_map(xs, fn):\n'
			'\treturn [fn(x) for x in xs]\n'
			'def df_map_k(xs, fn):\n'
			'\treturn [fn(i, x) for i, x in enumerate(xs)]\n'
			'class Trace:\n'
			'\tdef __init__(self, ff: list[Any]) -> None:\n'
			'\t\tself.__frames: list[Any] = list(df_map(ff, lambda f: Frame.i(f)))\n'
			'\tdef __iter__(self) -> Iterator[Any]:\n'
			'\t\treturn self.getIterator()\n'
			'\tdef getIterator(self) -> Iterator[Any]:\n'
			'\t\treturn iter(self.__frames)\n'
		),
		'scripts/flow.py': (
			'import unittest\n'
			'from models import Builder, CdpSession, CustomError, Trace, Workspace, df_map_k\n'
			'def _helper(pp):\n'
			'\treturn pp.ready()\n'
			'class FlowCase(unittest.TestCase):\n'
			'\tdef __inner(self, pp):\n'
			'\t\treturn pp.ready()\n'
			'\tdef run_flow(self, t: Trace) -> list[int]:\n'
			'\t\twith CdpSession() as mux:\n'
			'\t\t\tmux.send()\n'
			'\t\twith self.assertRaises(CustomError) as cm:\n'
			'\t\t\traise CustomError()\n'
			'\t\tcm.exception.code()\n'
			'\t\tws = Builder().with_git().fluent_unann().build_workspace()\n'
			'\t\t_helper(ws)\n'
			'\t\tself.__inner(ws)\n'
			'\t\treturn df_map_k(list(t), lambda i, f: f.line())\n'
		),
	},
	'dunders': {
		'scripts/proto.py': (
			'from importlib.abc import MetaPathFinder\n'
			'from unittest.mock import patch\n'
			'class Box:\n'
			'\tdef __init__(self) -> None:\n'
			'\t\tself.real = 1\n'
			'\tdef __contains__(self, k) -> bool:\n'
			'\t\treturn False\n'
			'\tdef __getitem__(self, k):\n'
			'\t\treturn k\n'
			'\tdef __setitem__(self, k, v) -> None:\n'
			'\t\tpass\n'
			'\tdef __delitem__(self, k) -> None:\n'
			'\t\tpass\n'
			'\tdef __getattr__(self, name: str):\n'
			'\t\treturn name\n'
			'\tdef __enter__(self):\n'
			'\t\treturn self\n'
			'\tdef __exit__(self, a, b, c) -> bool:\n'
			'\t\treturn False\n'
			'\tasync def __aenter__(self):\n'
			'\t\treturn self\n'
			'\tasync def __aexit__(self, a, b, c) -> bool:\n'
			'\t\treturn False\n'
			'\tdef __call__(self) -> "Box":\n'
			'\t\treturn self\n'
			'class Finder(MetaPathFinder):\n'
			'\tdef find_spec(self, fullname, path=None, target=None):\n'
			'\t\treturn None\n'
			'class Later:\n'
			'\t@classmethod\n'
			'\tdef now(cls) -> int:\n'
			'\t\treturn 9\n'
			'def only_store_del() -> None:\n'
			'\tb = Box()\n'
			'\tb.dyn = 1\n'
			'\tdel b.dyn\n'
			'\t_ = b.real\n'
			'async def use_all() -> None:\n'
			'\tb = Box()\n'
			'\t_ = "k" in b\n'
			'\t_ = b["k"]\n'
			'\tb["k"] = 1\n'
			'\tdel b["k"]\n'
			'\t_ = b.missing_attr\n'
			'\tBox()()\n'
			'\twith Box():\n'
			'\t\tpass\n'
			'\tasync with Box():\n'
			'\t\tpass\n'
			'\twith patch("proto.Later", Later):\n'
			'\t\tpass\n'
		),
	},
	'f18_f20': {
		'scripts/lat.py': (
			'from typing import Self\n'
			'import unittest\n'
			'class Alpha:\n'
			'\tdef __init__(self) -> None:\n'
			'\t\tpass\n'
			'\tdef only_a(self) -> None:\n'
			'\t\tpass\n'
			'\t@classmethod\n'
			'\tdef mk_self(cls) -> Self:\n'
			'\t\treturn cls()\n'
			'\t@classmethod\n'
			'\tdef mk_unann(cls):\n'
			'\t\treturn cls()\n'
			'class Sub(Alpha):\n'
			'\tdef only_sub(self) -> None:\n'
			'\t\tpass\n'
			'class Beta:\n'
			'\tdef __init__(self) -> None:\n'
			'\t\tpass\n'
			'\tdef only_b(self) -> None:\n'
			'\t\tpass\n'
			'class CustomErr(Exception):\n'
			'\tdef err_m(self) -> None:\n'
			'\t\tpass\n'
			'class Caller:\n'
			'\tdef only_a(self) -> None:\n'
			'\t\tpass\n'
			'\tdef only_sub(self) -> None:\n'
			'\t\tpass\n'
			'\tdef run(self) -> None:\n'
			'\t\tAlpha.mk_self().only_a()\n'
			'\t\tAlpha.mk_unann().only_a()\n'
			'\t\tSub.mk_self().only_sub()\n'
			'class Owner(unittest.TestCase):\n'
			'\tdef __init__(self) -> None:\n'
			'\t\tpass\n'
			'\tdef __call__(self) -> None:\n'
			'\t\tpass\n'
			'\tdef only_o(self) -> None:\n'
			'\t\tpass\n'
			'\t@classmethod\n'
			'\tdef f19_cls_merge(cls, flag: bool) -> None:\n'
			'\t\tif flag:\n'
			'\t\t\tcls = Alpha()\n'
			'\t\tfor item in cls:\n'
			'\t\t\titem.only_o()\n'
			'\t\tcls[0].only_o()\n'
			'\tdef f19_raises_merge(self, flag: bool) -> None:\n'
			'\t\twith self.assertRaises(CustomErr) as cm:\n'
			'\t\t\traise CustomErr()\n'
			'\t\tif flag:\n'
			'\t\t\tcm = Alpha()\n'
			'\t\tcm[0].err_m()\n'
			'\t@classmethod\n'
			'\tdef f19_ctor_alias(cls) -> None:\n'
			'\t\tctor = cls\n'
			'\t\tctor()\n'
			'def f19_cls_alias() -> None:\n'
			'\tc = Owner\n'
			'\tc2 = c\n'
			'\tc2()\n'
			'def f20_union_ctor(flag: bool) -> None:\n'
			'\tif flag:\n'
			'\t\tc = Alpha\n'
			'\telse:\n'
			'\t\tc = Beta\n'
			'\tx = c()\n'
			'\tx.only_a()\n'
			'\tx.only_b()\n'
		),
	},
	'f21_f23': {
		'scripts/hints.py': (
			'class Alpha:\n'
			'\tdef only_a(self) -> None:\n'
			'\t\tpass\n'
			'class Other:\n'
			'\t@staticmethod\n'
			'\tdef helper(v) -> None:\n'
			'\t\tv.only_a()\n'
			'class Owner:\n'
			'\tdef __init__(self) -> None:\n'
			'\t\tpass\n'
			'\tdef only_o(self) -> None:\n'
			'\t\tpass\n'
			'\t@staticmethod\n'
			'\tdef helper(v) -> None:\n'
			'\t\tv.only_a()\n'
			'\tdef run_f21(self) -> None:\n'
			'\t\tc = Other\n'
			'\t\tc.helper(Alpha())\n'
			'\tdef load_check(self, mod, nm) -> object:\n'
			'\t\tcls = getattr(mod, nm)\n'
			'\t\treturn cls\n'
			'\tdef load_inst(self, mod, nm) -> object:\n'
			'\t\tcls = getattr(mod, nm)\n'
			'\t\treturn cls()\n'
			'def call_f22(mod) -> None:\n'
			'\to = Owner()\n'
			'\to.load_check(mod, "X").only_o()\n'
			'\to.load_inst(mod, "X").only_o()\n'
			'class LocalSpec:\n'
			'\t@staticmethod\n'
			'\tdef __spans(s: str) -> str:\n'
			'\t\treturn s\n'
			'\t@staticmethod\n'
			'\tdef hit(s: str) -> str:\n'
			'\t\tcls = LocalSpec\n'
			'\t\treturn cls.__spans(s)\n'
			'def make_a() -> Alpha:\n'
			'\treturn Alpha()\n'
			'def f23_walrus_and_with(cm) -> None:\n'
			'\t_ = x.only_a() if (x := Alpha()) else 0\n'
			'\t_ = make_a if (make_a := 1) else 0\n'
			'\twith cm as (a, make_a):\n'
			'\t\t_ = make_a\n'
		),
	},
	'r4_edge': {
		'scripts/edge.py': (
			'class Alpha:\n'
			'\tdef only_a(self) -> None:\n'
			'\t\tpass\n'
			'\tdef __call__(self) -> "Beta":\n'
			'\t\treturn Beta()\n'
			'class Beta:\n'
			'\tdef clr(self) -> None:\n'
			'\t\tpass\n'
			'class ErrA(Exception):\n'
			'\tdef err_a(self) -> None:\n'
			'\t\tpass\n'
			'def wrap(fn):\n'
			'\treturn fn\n'
			'def helper() -> int:\n'
			'\treturn 1\n'
			'def h2() -> int:\n'
			'\treturn 2\n'
			'def h3() -> int:\n'
			'\treturn 3\n'
			'def make_a() -> Alpha:\n'
			'\treturn Alpha()\n'
			'helper = wrap(helper)\n'
			'class Foo:\n'
			'\th2 = staticmethod(h2)\n'
			'if True:\n'
			'\t_x = h3()\n'
			'\th3 = None\n'
			'def store_only() -> None:\n'
			'\tmake_a = 1\n'
			'\tdel make_a\n'
			'def shadow_and_chain(list, next, t: list[Alpha]) -> None:\n'
			'\t_ = list(t)[0].only_a()\n'
			'\t_ = next(t).only_a()\n'
			'\tmake_a()().clr()\n'
			'def lambda_mask() -> None:\n'
			'\t_ = (lambda make_a: make_a)(1)\n'
			'def try_post_deleted() -> None:\n'
			'\ttry:\n'
			'\t\traise ErrA()\n'
			'\texcept ErrA as e:\n'
			'\t\tpass\n'
			'\te.err_a()\n'
			'def try_inside_ok() -> None:\n'
			'\ttry:\n'
			'\t\traise ErrA()\n'
			'\texcept ErrA as e:\n'
			'\t\te.err_a()\n'
			'def match_and_slice_tup(val, tp: tuple[Alpha, Beta]) -> None:\n'
			'\tmatch val:\n'
			'\t\tcase [make_a, *h3]:\n'
			'\t\t\t_ = (make_a, h3)\n'
			'\t\tcase {"k": h2, **helper}:\n'
			'\t\t\t_ = (h2, helper)\n'
			'\t_ = tp[1:][0].only_a()\n'
			'def slice_uniform_list(xs: list[Alpha]) -> None:\n'
			'\t_ = xs[1:][0].only_a()\n'
		),
	},
}
_JAVA_FILES: dict[str, str] = {
	'p/Outer.java': (
		'package p;\n'
		'public class Outer {\n'
		'\tpublic static class Inner { public void ping() {} }\n'
		'\tprivate Inner fld;\n'
		'\tpublic void use(Inner p, Object unk) { fld.ping(); p.ping(); unk.onlyOne(); }\n'
		'}\n'
	),
	'p/Mode.java': (
		'package p;\n'
		'public enum Mode {\n'
		'\tFAST;\n'
		'\tpublic void label() {}\n'
		'\tpublic void use() { Mode.FAST.label(); }\n'
		'}\n'
	),
	'q/Other.java': (
		'package q;\n'
		'public class Other { public void onlyOne() {} public void explicitWin() {} }\n'
	),
	'p/Other.java': (
		'package p;\n'
		'public class Other { public void explicitWin() {} }\n'
	),
	'p/Client.java': (
		'package p;\n'
		'import q.Other;\n'
		'public class Client { public void go(Other o) { o.explicitWin(); } }\n'
	),
}
_JS_FILES: dict[str, str] = {
	'lib.js': (
		'export const cfg = {};\n'
		'export function run() { return 1; }\n'
		'export function nsFn() { return 2; }\n'
	),
	'cjs_cls.js': (
		'class CjsA { static mk() { return 1; } onlyCjs() { return 2; } }\n'
		'module.exports = CjsA;\n'
	),
	'app.js': (
		"import { cfg } from './lib.js';\n"
		"import * as ns from './lib.js';\n"
		"const CjsA = require('./cjs_cls.js');\n"
		'export function main(unk) {\n'
		'\tcfg.run();\n'
		'\tns.nsFn();\n'
		'\tCjsA.mk();\n'
		'\tunk.onlyCjs();\n'
		'}\n'
	),
}
# @used-by :meth:`SoundLexicalXrefTests.test_04_pre_prepare_static_gate_rejects_undeclared_xref_comment_drift()`
# @used-by :meth:`SoundLexicalXrefTests.test_08_pre_prepare_static_gate_preserves_df_apps_and_blocks_comment_drift()`
# @used-by :meth:`SoundLexicalXrefTests.test_09_p2_top_aliases_nested_defs_with_raise_mapping_cm_init_and_finally()`
@contextmanager
def _inmem_git_repo(base_files: dict[str, str]):
	with tempfile.TemporaryDirectory() as td:
		repo = Path(td).resolve()
		(repo / '.git').mkdir()
		for rel, txt in base_files.items():
			p = repo / rel
			p.parent.mkdir(parents=True, exist_ok=True)
			p.write_text(txt, encoding='utf-8')
		# @used-by :func:`_inmem_git_repo()`
		def _git_lines(repo_p: Path, *args: str) -> list[str]:
			if 'rev-parse' == args[0]:
				r = ['0000000000000000000000000000000000000001']
			elif 'diff' == args[0]:
				r = sorted([rel for rel, txt in base_files.items() if (repo_p / rel).is_file() and (repo_p / rel).read_text(encoding='utf-8') != txt])
			else:
				r = sorted([p.relative_to(repo_p).as_posix() for p in repo_p.rglob('*') if p.is_file() and '.git' not in p.parts and p.relative_to(repo_p).as_posix() not in base_files])
			return r
		# @used-by :func:`_inmem_git_repo()`
		def _git_show(_repo_p: Path, _ref: str, norm: str) -> str | None:
			return base_files.get(norm)
		with patch.object(PrePrepareStaticGate, '_PrePrepareStaticGate__git_lines', staticmethod(_git_lines)), patch.object(PrePrepareStaticGate, '_PrePrepareStaticGate__git_show_text', staticmethod(_git_show)):
			yield repo
# @used-by :meth:`SoundLexicalXrefTests.test_01_untyped_stdlib_and_dataclass_field_collisions_emit_no_false_edges()`
# @used-by :meth:`SoundLexicalXrefTests.test_02_typed_context_fluent_iter_mapper_and_one_hop_helper_flow()`
# @used-by :meth:`SoundLexicalXrefTests.test_03_datamodel_dunders_metapathfinder_mock_patch_and_polyglot_no_fallback()`
# @used-by :meth:`SoundLexicalXrefTests.test_05_f18_f19_f20_type_lattice_class_aliases_and_receiver_binding()`
# @used-by :meth:`SoundLexicalXrefTests.test_06_f21_f22_f23_helper_hints_getattr_walrus_and_with_tuple_kill()`
# @used-by :meth:`SoundLexicalXrefTests.test_07_self_rebindings_shadowing_slices_try_match_and_callable_chains()`
# @used-by :meth:`SoundLexicalXrefTests.test_09_p2_top_aliases_nested_defs_with_raise_mapping_cm_init_and_finally()`
# @used-by :meth:`SoundLexicalXrefTests.test_10_f03_negated_isinstance_with_raise()`
def _py_graph(files: dict[str, str]) -> dict[str, set[tuple[str, str]]]:
	with tempfile.TemporaryDirectory() as td:
		r = Graph(Model(Path(td), overrides_map=files).build_repo_index()).build()
	return r
# @used-by :meth:`SoundLexicalXrefTests.test_01_untyped_stdlib_and_dataclass_field_collisions_emit_no_false_edges()`
# @used-by :meth:`SoundLexicalXrefTests.test_02_typed_context_fluent_iter_mapper_and_one_hop_helper_flow()`
# @used-by :meth:`SoundLexicalXrefTests.test_03_datamodel_dunders_metapathfinder_mock_patch_and_polyglot_no_fallback()`
# @used-by :meth:`SoundLexicalXrefTests.test_05_f18_f19_f20_type_lattice_class_aliases_and_receiver_binding()`
# @used-by :meth:`SoundLexicalXrefTests.test_06_f21_f22_f23_helper_hints_getattr_walrus_and_with_tuple_kill()`
# @used-by :meth:`SoundLexicalXrefTests.test_07_self_rebindings_shadowing_slices_try_match_and_callable_chains()`
# @used-by :meth:`SoundLexicalXrefTests.test_09_p2_top_aliases_nested_defs_with_raise_mapping_cm_init_and_finally()`
# @used-by :meth:`SoundLexicalXrefTests.test_10_f03_negated_isinstance_with_raise()`
def _callers(graph: dict[str, set[tuple[str, str]]], sym: str) -> set[str]:
	return {k for k, _ in graph.get(sym, set())}
# @used-by :mod:`unittest`
class SoundLexicalXrefTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_untyped_stdlib_and_dataclass_field_collisions_emit_no_false_edges(self) -> None:
		g = _py_graph(_PY_FIXTURES['collisions'])
		self.assertEqual({'use.typed_calls'}, _callers(g, 'cache.ActiveSegmentCache.clear'))
		self.assertEqual({'use.typed_calls'}, _callers(g, 'cache.ShellToken.span'))
		self.assertEqual({'use.untyped_stdlib'}, _callers(g, 'cache.LazyTranscriptRowProxy.span'))
		self.assertNotIn('use.post_isinstance_no_leak', _callers(g, 'cache.LazyTranscriptRowProxy.span'))
	# @used-by :mod:`unittest`
	def test_02_typed_context_fluent_iter_mapper_and_one_hop_helper_flow(self) -> None:
		g = _py_graph(_PY_FIXTURES['typed_flow'])
		self.assertIn('flow.FlowCase.run_flow', _callers(g, 'models.CdpSession.send'))
		self.assertIn('flow.FlowCase.run_flow', _callers(g, 'models.CdpSession.__enter__'))
		self.assertIn('flow.FlowCase.run_flow', _callers(g, 'models.CdpSession.__exit__'))
		self.assertIn('flow.FlowCase.run_flow', _callers(g, 'models.CustomError.code'))
		self.assertIn('flow.FlowCase.run_flow', _callers(g, 'models.Builder.build_workspace'))
		self.assertIn('flow.FlowCase.run_flow', _callers(g, 'models.Trace.__iter__'))
		self.assertIn('flow.FlowCase.run_flow', _callers(g, 'models.Frame.line'))
		self.assertEqual({'flow._helper', 'flow.FlowCase.__inner'}, _callers(g, 'models.Workspace.ready'))
	# @used-by :mod:`unittest`
	def test_03_datamodel_dunders_metapathfinder_mock_patch_and_polyglot_no_fallback(self) -> None:
		g = _py_graph(_PY_FIXTURES['dunders'])
		for d in ('__contains__', '__getitem__', '__setitem__', '__delitem__', '__enter__', '__exit__', '__aenter__', '__aexit__', '__call__'):
			self.assertIn('proto.use_all', _callers(g, f'proto.Box.{d}'), d)
		self.assertEqual({'proto.use_all'}, _callers(g, 'proto.Box.__getattr__'))
		self.assertTrue(bool(_callers(g, 'proto.Finder.find_spec')))
		self.assertIn('proto.use_all', _callers(g, 'proto.Later.now'))
		with tempfile.TemporaryDirectory() as td:
			jroot, jsroot = (Path(td) / 'j', Path(td) / 'js')
			for rel, txt in _JAVA_FILES.items():
				p = jroot / rel
				p.parent.mkdir(parents=True, exist_ok=True)
				p.write_text(txt, encoding='utf-8')
			jg = JavaGraph(JavaModel(jroot).build_repo_index()).build()
			self.assertIn('p.Outer#use(Inner, Object)', jg.get('p.Outer.Inner#ping()', set()))
			self.assertIn('p.Mode#use()', jg.get('p.Mode#label()', set()))
			self.assertIn('p.Client#go(Other)', jg.get('q.Other#explicitWin()', set()))
			self.assertNotIn('p.Client#go(Other)', jg.get('p.Other#explicitWin()', set()))
			self.assertNotIn('p.Outer#use(Inner, Object)', jg.get('q.Other#onlyOne()', set()))
			for rel, txt in _JS_FILES.items():
				p = jsroot / rel
				p.parent.mkdir(parents=True, exist_ok=True)
				p.write_text(txt, encoding='utf-8')
			jsg = JsGraph(JsModel(jsroot).build_repo_index()).build()
			self.assertNotIn('app.js::main', jsg.get('lib.js::run', set()))
			self.assertIn('app.js::main', jsg.get('lib.js::nsFn', set()))
			self.assertIn('app.js::main', jsg.get('cjs_cls.js::CjsA#mk', set()))
			self.assertNotIn('app.js::main', jsg.get('cjs_cls.js::CjsA#onlyCjs', set()))
	# @used-by :mod:`unittest`
	def test_04_pre_prepare_static_gate_rejects_undeclared_xref_comment_drift(self) -> None:
		with _inmem_git_repo({'scripts/a.py': '# @used-by CLI\ndef fa() -> int:\n\treturn 1\n', 'scripts/b.py': '# @used-by CLI\ndef fb() -> int:\n\treturn 2\n', 'scripts/plain.py': 'def fp() -> int:\n\treturn 3\n'}) as repo:
			(repo / 'scripts/a.py').write_text('# @used-by CLI\ndef fa() -> int:\n\treturn 9\n', encoding='utf-8')
			(repo / 'scripts/plain.py').write_text('# note\ndef fp() -> int:\n\treturn 3\n', encoding='utf-8')
			self.assertEqual([], PrePrepareStaticGate.check_code_diff_files(repo, ['scripts/a.py'], strict=True))
			(repo / 'scripts/b.py').write_text('# note\n# @used-by CLI\ndef fb() -> int:\n\treturn 2\n', encoding='utf-8')
			self.assertEqual([], PrePrepareStaticGate.check_code_diff_files(repo, ['scripts/a.py'], strict=True))
			(repo / 'scripts/b.py').write_text('# @used-by :func:`a.fa()`\ndef fb() -> int:\n\treturn 2\n', encoding='utf-8')
			errs = PrePrepareStaticGate.check_code_diff_files(repo, ['scripts/a.py'], strict=True)
			self.assertTrue(any(('UNDECLARED_XREF_COMMENT_DRIFT' in e for e in errs)), errs)
	# @used-by :mod:`unittest`
	def test_05_f18_f19_f20_type_lattice_class_aliases_and_receiver_binding(self) -> None:
		a = TypeLattice.of_tuple((frozenset(('m.A',)), frozenset(('m.B',))))
		b = TypeLattice.of_class('m.Owner')
		c = TypeLattice.of_raises(('m.Err',))
		self.assertEqual(a.join(b).join(c), a.join(b.join(c)))
		self.assertEqual(frozenset(), b.join(TypeLattice.of_instance('m.A')).elem)
		self.assertEqual(frozenset(), c.join(TypeLattice.of_instance('m.A')).elem)
		g = _py_graph(_PY_FIXTURES['f18_f20'])
		self.assertIn('lat.Caller.run', _callers(g, 'lat.Alpha.only_a'))
		self.assertIn('lat.Caller.run', _callers(g, 'lat.Sub.only_sub'))
		self.assertNotIn('lat.Caller.run', _callers(g, 'lat.Caller.only_a'))
		self.assertNotIn('lat.Caller.run', _callers(g, 'lat.Caller.only_sub'))
		self.assertNotIn('lat.Owner.f19_cls_merge', _callers(g, 'lat.Owner.only_o'))
		self.assertNotIn('lat.Owner.f19_raises_merge', _callers(g, 'lat.CustomErr.err_m'))
		self.assertIn('lat.Owner.f19_ctor_alias', _callers(g, 'lat.Owner.__init__'))
		self.assertIn('lat.f19_cls_alias', _callers(g, 'lat.Owner.__init__'))
		self.assertEqual(set(), _callers(g, 'lat.Owner.__call__'))
		self.assertIn('lat.f20_union_ctor', _callers(g, 'lat.Alpha.__init__'))
		self.assertIn('lat.f20_union_ctor', _callers(g, 'lat.Beta.__init__'))
		self.assertIn('lat.f20_union_ctor', _callers(g, 'lat.Alpha.only_a'))
		self.assertIn('lat.f20_union_ctor', _callers(g, 'lat.Beta.only_b'))
	# @used-by :mod:`unittest`
	def test_06_f21_f22_f23_helper_hints_getattr_walrus_and_with_tuple_kill(self) -> None:
		g = _py_graph(_PY_FIXTURES['f21_f23'])
		self.assertIn('hints.Other.helper', _callers(g, 'hints.Alpha.only_a'))
		self.assertNotIn('hints.Owner.helper', _callers(g, 'hints.Alpha.only_a'))
		self.assertNotIn('hints.call_f22', _callers(g, 'hints.Owner.only_o'))
		self.assertNotIn('hints.Owner.load_inst', _callers(g, 'hints.Owner.__init__'))
		self.assertIn('hints.LocalSpec.hit', _callers(g, 'hints.LocalSpec.__spans'))
		self.assertIn('hints.f23_walrus_and_with', _callers(g, 'hints.Alpha.only_a'))
		self.assertNotIn('hints.f23_walrus_and_with', _callers(g, 'hints.make_a'))
	# @used-by :mod:`unittest`
	def test_07_self_rebindings_shadowing_slices_try_match_and_callable_chains(self) -> None:
		g = _py_graph(_PY_FIXTURES['r4_edge'])
		self.assertIn('edge', _callers(g, 'edge.helper'))
		self.assertIn('edge', _callers(g, 'edge.h2'))
		self.assertIn('edge', _callers(g, 'edge.h3'))
		self.assertNotIn('edge.store_only', _callers(g, 'edge.make_a'))
		self.assertNotIn('edge.shadow_and_chain', _callers(g, 'edge.Alpha.only_a'))
		self.assertIn('edge.shadow_and_chain', _callers(g, 'edge.Beta.clr'))
		self.assertNotIn('edge.lambda_mask', _callers(g, 'edge.make_a'))
		self.assertIn('edge.try_inside_ok', _callers(g, 'edge.ErrA.err_a'))
		self.assertNotIn('edge.try_post_deleted', _callers(g, 'edge.ErrA.err_a'))
		self.assertNotIn('edge.match_and_slice_tup', _callers(g, 'edge.make_a'))
		self.assertNotIn('edge.match_and_slice_tup', _callers(g, 'edge.h2'))
		self.assertNotIn('edge.match_and_slice_tup', _callers(g, 'edge.h3'))
		self.assertNotIn('edge.match_and_slice_tup', _callers(g, 'edge.helper'))
		self.assertNotIn('edge.match_and_slice_tup', _callers(g, 'edge.Alpha.only_a'))
		self.assertIn('edge.slice_uniform_list', _callers(g, 'edge.Alpha.only_a'))
	# @used-by :mod:`unittest`
	def test_08_pre_prepare_static_gate_preserves_df_apps_and_blocks_comment_drift(self) -> None:
		with _inmem_git_repo({'scripts/Df/Apps/Demo/AppMain.py': '# @used-by CLI\nclass AppMain:\n\tdef run(self) -> int:\n\t\treturn 1\n', 'scripts/Df/Apps/Demo/Helper.py': '# @used-by CLI\nclass Helper:\n\tdef ping(self) -> int:\n\t\treturn 2\n'}) as repo:
			(repo / 'scripts/Df/Apps/Demo/AppMain.py').write_text('# @used-by CLI\nclass AppMain:\n\tdef run(self) -> int:\n\t\treturn 5\n', encoding='utf-8')
			(repo / 'scripts/Df/Apps/Demo/Helper.py').write_text('# @used-by :meth:`Df.Apps.Demo.AppMain.AppMain.run()`\nclass Helper:\n\tdef ping(self) -> int:\n\t\treturn 2\n', encoding='utf-8')
			errs = PrePrepareStaticGate.check_code_diff_files(repo, ['scripts/Df/Apps/Demo/AppMain.py'], strict=True)
			self.assertTrue(any(('UNDECLARED_XREF_COMMENT_DRIFT' in e for e in errs)), errs)
	# @used-by :mod:`unittest`
	def test_09_p2_top_aliases_nested_defs_with_raise_mapping_cm_init_and_finally(self) -> None:
		g = _py_graph({
			'scripts/libm.py': 'class Box:\n\tdef __init__(self) -> None:\n\t\tpass\n\tdef __call__(self) -> None:\n\t\tpass\ndef load_config() -> dict:\n\treturn {}\nclass Alpha:\n\tdef only_a(self) -> int:\n\t\treturn 1\nclass Beta:\n\tdef __init__(self) -> None:\n\t\tpass\n\tdef only_b(self) -> int:\n\t\treturn 2\nclass Inner:\n\tdef boom(self) -> None:\n\t\tpass\nclass ValObj:\n\tdef strip(self) -> str:\n\t\treturn ""\n\tdef val_m(self) -> int:\n\t\treturn 3\nclass Sess:\n\tdef send(self) -> None:\n\t\tpass\n\tdef close(self) -> None:\n\t\tpass\nclass CallableObj:\n\tdef __call__(self) -> Beta:\n\t\treturn Beta()\n\tdef only_c(self) -> None:\n\t\tpass\nclass Err(Exception):\n\tpass\n',
			'scripts/use.py': 'from contextlib import AbstractContextManager\nimport libm\nfrom libm import Alpha, Beta, CallableObj, Err, Inner, Sess, ValObj\nBOX_INST = libm.Box()\nCFG = libm.load_config()\ndef f01_use() -> object:\n\tBOX_INST()\n\treturn CFG\ndef f02_outer():\n\tdef inner(x: Alpha) -> Inner:\n\t\tx.only_a()\n\t\treturn Inner()\n\treturn inner\ndef f02_call() -> None:\n\tf02_outer().boom()\ndef f03_with(tc, flag: bool, y: object) -> None:\n\tif flag:\n\t\twith tc.assertRaises(Err):\n\t\t\traise Err()\n\t\tx = Alpha()\n\telse:\n\t\tx = Beta()\n\tx.only_a()\n\tif not isinstance(y, Alpha):\n\t\twith tc.assertRaises(Err):\n\t\t\traise Err()\n\ty.only_a()\ndef open_cm() -> AbstractContextManager[Sess]:\n\traise NotImplementedError()\ndef f04_map_cm(d: dict[str, ValObj]) -> None:\n\tfor k in d:\n\t\tk.strip()\n\td["a"].val_m()\n\td.get("a").val_m()\n\tfor v in d.values():\n\t\tv.val_m()\n\twith open_cm() as sess:\n\t\tsess.send()\n\topen_cm().send()\nclass Holder:\n\tdef __init__(self, Alpha) -> None:\n\t\tself.x = Alpha()\ndef f06_init() -> None:\n\tHolder(object).x.only_a()\nclass Svc:\n\tdef only_b(self) -> int:\n\t\treturn 0\n\tdef helper(self, x) -> int:\n\t\treturn x.only_b()\ndef f07_unbound(s: Svc) -> None:\n\tSvc.helper(s, Beta())\nclass Props:\n\tdef __init__(self) -> None:\n\t\tself.fn = CallableObj()\n\t@property\n\tdef prop_cls(self) -> type[Beta]:\n\t\treturn Beta\n\t@property\n\tdef prop_fn(self) -> CallableObj:\n\t\treturn CallableObj()\ndef f08_props(p: Props) -> None:\n\tp.fn().only_b()\n\tp.prop_cls().only_b()\n\tp.prop_fn().only_b()\n\tp.prop_fn().only_c()\ndef f09_finally() -> None:\n\ttry:\n\t\ts = Sess()\n\t\treturn s.send()\n\tfinally:\n\t\ts.close()\nclass Outer:\n\tclass Nested:\n\t\tREF = libm.load_config\n',
		})
		self.assertEqual(({'use.f01_use'}, {'use'}, {'use'}), (_callers(g, 'libm.Box.__call__'), _callers(g, 'libm.Box.__init__'), _callers(g, 'libm.load_config') - {'use.Outer.Nested'}))
		self.assertIn('use', _callers(g, 'libm.load_config'))
		self.assertEqual((set(), {'use.f02_outer', 'use.f03_with'}), (_callers(g, 'libm.Inner.boom'), _callers(g, 'libm.Alpha.only_a')))
		self.assertEqual((set(), {'use.f04_map_cm'}, {'use.f04_map_cm', 'use.f09_finally'}, {'use.f09_finally'}), (_callers(g, 'libm.ValObj.strip'), _callers(g, 'libm.ValObj.val_m'), _callers(g, 'libm.Sess.send'), _callers(g, 'libm.Sess.close')))
		self.assertEqual((set(), {'use.Svc.helper', 'use.f08_props'}, set()), (_callers(g, 'use.Svc.only_b'), _callers(g, 'libm.Beta.only_b'), _callers(g, 'libm.CallableObj.only_c')))
		with _inmem_git_repo({'scripts/a.py': '# @used-by CLI\ndef fa() -> int:\n\treturn 1\n', 'scripts/plain.py': 'def fp() -> int:\n\treturn 2\n'}) as repo:
			(repo / 'scripts/a.py').write_text('# @used-by CLI\ndef fa() -> int:\n\treturn 7\n', encoding='utf-8')
			(repo / 'scripts/plain.py').write_text('# @used-by :func:`a.fa()`\ndef fp() -> int:\n\treturn 2\n', encoding='utf-8')
			self.assertTrue(any(('UNDECLARED_XREF_COMMENT_DRIFT' in e for e in PrePrepareStaticGate.check_code_diff_files(repo, ['scripts/a.py'], strict=True))))
	# @used-by :mod:`unittest`
	def test_10_f03_negated_isinstance_with_raise(self) -> None:
		g = _py_graph({'scripts/a.py': 'class Alpha:\n\tdef only_a(self) -> int:\n\t\treturn 1\nclass Beta:\n\tdef only_b(self) -> int:\n\t\treturn 2\nclass Err(Exception):\n\tpass\nA_TUP, B_TUP = (Beta(), Beta())\ndef f03_neg(tc, y: object) -> None:\n\tif not isinstance(y, Alpha):\n\t\twith tc.assertRaises(Err):\n\t\t\traise Err()\n\ty.only_a()\ndef f03_bool(z: object) -> None:\n\t_ = isinstance(z, Beta) and z.only_b()\n\tA_TUP.only_b()\n'})
		self.assertEqual(set(), _callers(g, 'a.Alpha.only_a'))
		self.assertEqual({'a.f03_bool'}, _callers(g, 'a.Beta.only_b'))
if '__main__' == __name__:
	unittest.main()
