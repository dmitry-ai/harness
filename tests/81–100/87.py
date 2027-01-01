# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
# https://github.com/dmitry-ai/harness/issues/1568
from contextlib import closing
# 2026-12-30
# "Extract XrefChecker self-hosted Python blob into xref_self_host_runner.py":
# https://github.com/dmitry-ai/harness/issues/1380
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
# 2026-12-31
# "Use atomic writes across Xref language syncers": https://github.com/dmitry-ai/harness/issues/1454
from Df.Harness.Config.AtomicWriter import AtomicWriter
from Df.Harness.Gate.XrefChecker import XrefChecker
from Df.Harness.Xref.Java.Syncer import Syncer as JavaSyncer
from Df.Harness.Xref.Js.Syncer import Syncer as JsSyncer
# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
# https://github.com/dmitry-ai/harness/issues/1568
from Df.Harness.Xref.Python.CallGraphCache import CallGraphCache
from Df.Harness.Xref.Python.Graph import Graph
from Df.Harness.Xref.Python.Model import Model
from Df.Harness.Xref.Python.ScopeEnv import ScopeEnv
from Df.Harness.Xref.Python.Syncer import Syncer as PythonSyncer
from Df.Harness.lib import xref_self_host_runner
import Df
# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
# https://github.com/dmitry-ai/harness/issues/1568
import ast
import io
import json
# 2027-01-01 "Preserve SQLite CallGraphCache on transient locked or busy OperationalError":
# https://github.com/dmitry-ai/harness/issues/1628
import os
import sqlite3
import sys
import tempfile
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
	# 2026-12-30
	# "Extract XrefChecker self-hosted Python blob into xref_self_host_runner.py":
	# https://github.com/dmitry-ai/harness/issues/1380
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		seen: list[tuple[list[str], str]] = []
		# @used-by :meth:`T87.t5()`
		def _run(cmd: list[str], **kw: object) -> SimpleNamespace:
			seen.append((list(cmd), str(kw.get('input') or '')))
			return SimpleNamespace(returncode=0, stderr='', stdout='{"file_count": 1, "issue_count": 0, "issues": [], "lang": "python", "valid": true}')
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			with patch('Df.Harness.Gate.XrefChecker.subprocess.run', side_effect=_run):
				res = XrefChecker.run_repo_check(root, lang='python', self_hosted=True, engine_overrides={'scripts/Df/Harness/Xref/Engine.py': '# ov'})
		expected = (Path(__file__).resolve().parents[2] / 'scripts/Df/Harness/lib/xref_self_host_runner.py').resolve()
		self.assertTrue(expected.is_file() and res['valid'] and (not hasattr(XrefChecker, '_XrefChecker__SELF_HOST_CODE')))
		self.assertEqual([sys.executable, '-P', '-X', 'utf8', str(expected)], seen[0][0])
		self.assertTrue('-c' not in seen[0][0] and '-I' not in seen[0][0] and '-P' in seen[0][0])
		pay = json.loads(seen[0][1])
		self.assertEqual(('python', str(root), True), (pay['lang'], pay['repo'], bool(pay['overlay_scripts'])))
	# 2026-12-30
	# "Extract XrefChecker self-hosted Python blob into xref_self_host_runner.py":
	# https://github.com/dmitry-ai/harness/issues/1380
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		sdir = (Path(__file__).resolve().parents[2] / 'scripts').resolve()
		lib_dir = str(Path(xref_self_host_runner.__file__).resolve().parent)
		pay = json.dumps({'files': ['a.py'], 'host_scripts': str(sdir), 'lang': 'python', 'overlay_scripts': '', 'overrides': None, 'repo': str(sdir.parent), 'repo_scripts': ''})
		buf = io.StringIO()
		with patch.object(sys, 'stdin', io.StringIO(pay)), patch.object(sys, 'stdout', buf), patch.object(sys, 'path', [lib_dir, *sys.path]), patch.object(sys, 'meta_path', list(sys.meta_path)), patch.object(Df, '__path__', list(Df.__path__)), patch('Df.Harness.Xref.Engine.Engine.check', return_value={'issue_count': 0, 'valid': True}):
			xref_self_host_runner.main()
			stripped = lib_dir.casefold() not in [str(Path(e).resolve()).casefold() for e in sys.path if e]
		self.assertTrue(stripped)
		self.assertEqual({'issue_count': 0, 'valid': True}, json.loads(buf.getvalue()))
	# 2026-12-31
	# "Use atomic writes across Xref language syncers": https://github.com/dmitry-ai/harness/issues/1454
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		seen: list[tuple[Path, bytes]] = []
		orig_init = AtomicWriter.__init__
		# @used-by :meth:`T87.t7()`
		def _spy(inst: AtomicWriter, path: str | Path, data: bytes, *, mode: str='replace') -> None:
			seen.append((Path(path), data))
			orig_init(inst, path, data, mode=mode)
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / 'a.py').write_bytes(b'def f() -> int:\r\n\treturn 1\r\ndef g() -> int:\r\n\treturn f()\r\n')
			(root / 'a.js').write_bytes(b'function f() { return 1; }\r\nfunction g() { return f(); }\r\n')
			(root / 'A.java').write_bytes(b'public class A {\r\n\tstatic int f() { return 1; }\r\n\tstatic int g() { return f(); }\r\n}\r\n')
			with patch.object(AtomicWriter, '__init__', autospec=True, side_effect=_spy):
				self.assertEqual(['a.py'], PythonSyncer(root).sync(apply=True)['changed_files'])
				self.assertEqual(['a.js'], JsSyncer(root).sync(apply=True)['changed_files'])
				self.assertEqual(['A.java'], JavaSyncer(root).sync(apply=True)['changed_files'])
			self.assertEqual([root / 'a.py', root / 'a.js', root / 'A.java'], [p for p, _ in seen])
			self.assertTrue(all((b'\r' not in raw for _, raw in seen)))
	# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
	# https://github.com/dmitry-ai/harness/issues/1568
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = self._seed_py_repo(Path(td).resolve(), ('class Box:', '\t# @used-by :func:`b.run()`', '\tdef val(self) -> int:', '\t\treturn 1', '# @used-by :func:`b.run()`', 'def make() -> Box:', '\treturn Box()'), ('from a import make', '# @used-by unused', 'def run() -> int:', '\treturn make().val()'))
			cold = Graph(Model(root).build_repo_index(use_cache=False)).build(use_cache=False)
			self.assertEqual(cold, Graph(Model(root).build_repo_index()).build())
			db_p = CallGraphCache.cache_path(root)
			self.assertTrue(db_p.is_file())
			with closing(sqlite3.connect(str(db_p))) as conn:
				self.assertEqual('wal', str(conn.execute('PRAGMA journal_mode').fetchone()[0]).lower())
			with patch.object(ast, 'parse', side_effect=AssertionError('must not parse')), patch.object(ScopeEnv, 'walk_function', side_effect=AssertionError('must not scan')):
				self.assertEqual(cold, Graph(Model(root).build_repo_index()).build())
				self.assertTrue(PythonSyncer.check_repo(root)['valid'])
	# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
	# https://github.com/dmitry-ai/harness/issues/1568
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = self._seed_py_repo(Path(td).resolve(), ('# @used-by :func:`b.run()`', 'def foo() -> int:', '\treturn 1'), ('from a import foo', '# @used-by unused', 'def run() -> int:', '\treturn foo()'))
			self.assertTrue(PythonSyncer.check_repo(root)['valid'])
			(root / 'scripts/a.py').write_text('\n'.join(('# @used-by :func:`b.run()`', 'def bar() -> int:', '\treturn 1', '')), encoding='utf-8')
			self.assertEqual(Graph(Model(root).build_repo_index(use_cache=False)).build(use_cache=False), Graph(Model(root).build_repo_index()).build())
			self.assertFalse(PythonSyncer.check_repo(root)['valid'])
			(root / 'scripts/a.py').write_text('\n'.join(('# @used-by :func:`b.run()`', 'def foo() -> int:', '\treturn 1', '')), encoding='utf-8')
			self.assertTrue(PythonSyncer.check_repo(root)['valid'])
			ov = {'scripts/b.py': '\n'.join(('# @used-by unused', 'def run() -> int:', '\treturn 9', ''))}
			self.assertFalse(PythonSyncer.check_repo(root, overrides_map=ov)['valid'])
	# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
	# https://github.com/dmitry-ai/harness/issues/1568
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = self._seed_py_repo(Path(td).resolve(), ('# @used-by :func:`b.run()`', 'def foo() -> int:', '\treturn 1'), ('from a import foo', '# @used-by unused', 'def run() -> int:', '\treturn foo()'))
			cold = Graph(Model(root).build_repo_index(use_cache=False)).build(use_cache=False)
			db_p = CallGraphCache.cache_path(root)
			db_p.parent.mkdir(parents=True, exist_ok=True)
			db_p.write_bytes(b'not a valid sqlite db')
			self.assertEqual(cold, Graph(Model(root).build_repo_index()).build())
			self.assertTrue(PythonSyncer.check_repo(root)['valid'])
			db_p.unlink(missing_ok=True)
			with closing(sqlite3.connect(str(db_p))) as conn:
				conn.execute('PRAGMA user_version = 999')
				conn.commit()
			self.assertEqual(cold, Graph(Model(root).build_repo_index()).build())
	# 2027-01-01 "Preserve SQLite CallGraphCache on transient locked or busy OperationalError":
	# https://github.com/dmitry-ai/harness/issues/1628
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = self._seed_py_repo(Path(td).resolve(), ('# @used-by :func:`b.run()`', 'def foo() -> int:', '\treturn 1'), ('from a import foo', '# @used-by unused', 'def run() -> int:', '\treturn foo()'))
			Graph(Model(root).build_repo_index()).build()
			db_p = CallGraphCache.cache_path(root)
			base_rows = self._symbol_rows(db_p)
			self.assertGreater(base_rows, 0)
			for msg in ('database is locked', 'database is busy'):
				cache = CallGraphCache(root)
				cache.load_or_index(('scripts/d.py', 'd'), 'def z() -> int:\n\treturn 1\n', (1, 1), lambda r, m, s: Model(root).index_file(r, m, s))
				with patch('Df.Harness.Xref.Python.CallGraphCache.sqlite3.connect', side_effect=sqlite3.OperationalError(msg)):
					cache.flush()
				self.assertEqual(base_rows, self._symbol_rows(db_p))
			seen: list[str] = []
			with patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '0'}), patch('Df.Harness.Xref.Python.CallGraphCache.sqlite3.connect', return_value=SimpleNamespace(close=lambda: None, execute=lambda sql, *_a: seen.append(sql) or (SimpleNamespace(fetchone=lambda: (CallGraphCache.SCHEMA_VERSION,)) if sql.startswith('PRAGMA') else ()))):
				CallGraphCache(root)
			self.assertIn('PRAGMA synchronous=FULL', seen)
	# 2027-01-01 "Preserve SQLite CallGraphCache on transient locked or busy OperationalError":
	# https://github.com/dmitry-ai/harness/issues/1628
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = self._seed_py_repo(Path(td).resolve(), ('# @used-by :func:`b.run()`', 'def foo() -> int:', '\treturn 1'), ('from a import foo', '# @used-by unused', 'def run() -> int:', '\treturn foo()'))
			cold = Graph(Model(root).build_repo_index(use_cache=False)).build(use_cache=False)
			Graph(Model(root).build_repo_index()).build()
			db_p = CallGraphCache.cache_path(root)
			base_rows, orig_conn = (self._symbol_rows(db_p), sqlite3.connect)
			with closing(orig_conn(str(db_p), isolation_level=None)) as real_conn:
				# @used-by :meth:`T87.t12()`
				def _mid_lock(sql: str, *args: object):
					if 'FROM symbol_cache' in sql:
						raise sqlite3.OperationalError('database is locked')
					return real_conn.execute(sql, *args)
				with patch('Df.Harness.Xref.Python.CallGraphCache.sqlite3.connect', return_value=SimpleNamespace(close=lambda: None, commit=real_conn.commit, execute=_mid_lock, executemany=real_conn.executemany, rollback=real_conn.rollback)):
					self.assertEqual(cold, Graph(Model(root).build_repo_index()).build())
			self.assertEqual(base_rows, self._symbol_rows(db_p))
			cache, first = (CallGraphCache(root), [True])
			cache.load_or_index(('scripts/d.py', 'd'), 'def z() -> int:\n\treturn 1\n', (1, 1), lambda r, m, s: Model(root).index_file(r, m, s))
			# @used-by :meth:`T87.t12()`
			def _corrupt(*a: object, **kw: object):
				if first[0]:
					first[0] = False
					raise sqlite3.DatabaseError('database disk image is malformed')
				return orig_conn(*a, **kw)
			with patch('Df.Harness.Xref.Python.CallGraphCache.sqlite3.connect', side_effect=_corrupt):
				cache.flush()
			self.assertEqual(0, self._symbol_rows(db_p))
	# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
	# https://github.com/dmitry-ai/harness/issues/1568
	# @used-by :meth:`T87.t10()`
	# @used-by :meth:`T87.t11()`
	# @used-by :meth:`T87.t12()`
	# @used-by :meth:`T87.t8()`
	# @used-by :meth:`T87.t9()`
	@staticmethod
	def _seed_py_repo(root: Path, a_lines: tuple[str, ...], b_lines: tuple[str, ...]) -> Path:
		(root / 'scripts').mkdir(parents=True, exist_ok=True)
		(root / 'scripts/a.py').write_text('\n'.join((*a_lines, '')), encoding='utf-8')
		(root / 'scripts/b.py').write_text('\n'.join((*b_lines, '')), encoding='utf-8')
		(root / 'scripts/c.py').write_text('\n'.join(('# @used-by unused', 'def solo() -> int:', '\treturn 0', '')), encoding='utf-8')
		return root
	# 2027-01-01 "Preserve SQLite CallGraphCache on transient locked or busy OperationalError":
	# https://github.com/dmitry-ai/harness/issues/1628
	# @used-by :meth:`T87.t11()`
	# @used-by :meth:`T87.t12()`
	@staticmethod
	def _symbol_rows(db_p: Path) -> int:
		with closing(sqlite3.connect(str(db_p))) as conn:
			return int(conn.execute('SELECT COUNT(*) FROM symbol_cache').fetchone()[0])