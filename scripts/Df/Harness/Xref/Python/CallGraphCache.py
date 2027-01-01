# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable
from contextlib import contextmanager
from pathlib import Path
import ast
import hashlib
import json
import os
import sqlite3
import tempfile
# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
# https://github.com/dmitry-ai/harness/issues/1568
class CallGraphCache:
	SCHEMA_VERSION = 1
	__DDL = ('CREATE TABLE IF NOT EXISTS stat_cache (repo_key TEXT NOT NULL, rel_path TEXT NOT NULL, mtime_ns INTEGER NOT NULL, size INTEGER NOT NULL, content_sha256 TEXT NOT NULL, PRIMARY KEY (repo_key, rel_path))', 'CREATE TABLE IF NOT EXISTS symbol_cache (rel_path TEXT NOT NULL, module TEXT NOT NULL, content_sha256 TEXT NOT NULL, export_sig TEXT NOT NULL, meta_json TEXT NOT NULL, PRIMARY KEY (rel_path, module, content_sha256))', 'CREATE TABLE IF NOT EXISTS edge_cache (rel_path TEXT NOT NULL, module TEXT NOT NULL, content_sha256 TEXT NOT NULL, dep_sig TEXT NOT NULL, dep_modules_json TEXT NOT NULL, edges_json TEXT NOT NULL, PRIMARY KEY (rel_path, module, content_sha256))')
	# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
	# https://github.com/dmitry-ai/harness/issues/1568
	# @used-by :meth:`Df.Harness.Xref.Python.Model.Model.build_repo_index()`
	# @used-by tests/81–100/87.py::T87::t11
	# @used-by tests/81–100/87.py::T87::t12
	def __init__(self, repo_root: Path) -> None:
		self.__repo_root = Path(repo_root).resolve()
		self.__repo_key = self.__repo_root.as_posix().lower()
		self.__db_path = CallGraphCache.cache_path(self.__repo_root)
		self.__enabled = CallGraphCache.__is_safe_path(self.__db_path)
		self.__stats: dict[str, tuple[int, int, str]] = {}
		self.__syms: dict[tuple[str, str, str], tuple[str, str]] = {}
		self.__edges: dict[tuple[str, str, str], tuple[str, str, str]] = {}
		self.__p_stats: list[tuple[str, str, int, int, str]] = []
		self.__p_syms: list[tuple[str, str, str, str, str]] = []
		self.__p_edges: list[tuple[str, str, str, str, str, str]] = []
		if self.__enabled:
			self.__load()
	# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
	# https://github.com/dmitry-ai/harness/issues/1568
	# @used-by :meth:`Df.Harness.Xref.Python.Graph.Graph.__scan_cached_files()`
	# @used-by tests/81–100/87.py::T87::t11
	# @used-by tests/81–100/87.py::T87::t12
	def flush(self) -> None:
		if self.__enabled and (self.__p_stats or self.__p_syms or self.__p_edges):
			try:
				self.__db_path.parent.mkdir(parents=True, exist_ok=True)
				needs_reset = False
				with self.__connect() as conn:
					if self.__ensure_schema(conn):
						self.__commit_pending(conn)
					else:
						needs_reset = True
				if needs_reset:
					self.__reset_db()
			# 2027-01-01 "Preserve SQLite CallGraphCache on transient locked or busy OperationalError":
			# https://github.com/dmitry-ai/harness/issues/1628
			except (OSError, sqlite3.Error) as exc:
				if not CallGraphCache.__is_transient_lock_error(exc):
					self.__reset_db()
			finally:
				self.__p_stats.clear()
				self.__p_syms.clear()
				self.__p_edges.clear()
	# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
	# https://github.com/dmitry-ai/harness/issues/1568
	# @used-by :meth:`Df.Harness.Xref.Python.Graph.Graph.__scan_cached_files()`
	def get_edges(self, finfo: dict, mod_sigs: dict[str, str]) -> list[tuple[str, str, str]] | None:
		r: list[tuple[str, str, str]] | None = None
		row = self.__edges.get((finfo['rel_path'], finfo['module'], finfo.get('_content_sha', ''))) if self.__enabled else None
		if None is not row:
			try:
				dep_mods = json.loads(row[1])
				if isinstance(dep_mods, list) and row[0] == CallGraphCache.compute_dep_sig(dep_mods, mod_sigs):
					raw = json.loads(row[2])
					if isinstance(raw, list):
						r = [(str(t), str(c), str(k)) for t, c, k in raw]
			except (TypeError, ValueError):
				r = None
		return r
	# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
	# https://github.com/dmitry-ai/harness/issues/1568
	# @used-by :meth:`Df.Harness.Xref.Python.Model.Model.build_repo_index()`
	# @used-by tests/81–100/87.py::T87::t11
	# @used-by tests/81–100/87.py::T87::t12
	def load_or_index(self, rel_mod: tuple[str, str], src: str, stat_sig: tuple[int, int] | None, index_fn: Callable[[str, str, str], dict]) -> dict:
		rel, mod = rel_mod
		sha = hashlib.sha256((src or '').encode('utf-8')).hexdigest()
		if None is not stat_sig and self.__stats.get(rel) != (stat_sig[0], stat_sig[1], sha):
			self.__stats[rel] = (stat_sig[0], stat_sig[1], sha)
			self.__p_stats.append((self.__repo_key, rel, stat_sig[0], stat_sig[1], sha))
		hit = self.__syms.get((rel, mod, sha)) if self.__enabled else None
		if None is not hit:
			r = CallGraphCache.__hydrate_meta((rel, mod, sha), src, hit[0], hit[1])
		else:
			r = index_fn(rel, mod, src)
			esig = CallGraphCache.compute_export_sig(r)
			mjson = CallGraphCache.__encode_meta(r)
			r['_ast_loaded'], r['_content_sha'], r['_export_sig'] = (True, sha, esig)
			self.__syms[(rel, mod, sha)] = (esig, mjson)
			self.__p_syms.append((rel, mod, sha, esig, mjson))
		return r
	# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
	# https://github.com/dmitry-ai/harness/issues/1568
	# @used-by :meth:`Df.Harness.Xref.Python.Graph.Graph.__scan_cached_files()`
	def put_edges(self, finfo: dict, deps: tuple[list[str], str], used_by: dict[str, set[tuple[str, str]]]) -> None:
		if self.__enabled and (sha := finfo.get('_content_sha', '')):
			dep_mods, dep_sig = deps
			flat = sorted(([tgt, ck, kd] for tgt, callers in used_by.items() for ck, kd in callers))
			dj, ej = (json.dumps(dep_mods, separators=(',', ':')), json.dumps(flat, separators=(',', ':')))
			self.__edges[(finfo['rel_path'], finfo['module'], sha)] = (dep_sig, dj, ej)
			self.__p_edges.append((finfo['rel_path'], finfo['module'], sha, dep_sig, dj, ej))
	# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
	# https://github.com/dmitry-ai/harness/issues/1568
	# @used-by :meth:`CallGraphCache.flush()`
	def __commit_pending(self, conn: sqlite3.Connection) -> None:
		conn.execute('BEGIN IMMEDIATE')
		try:
			if self.__p_stats:
				conn.executemany('INSERT OR REPLACE INTO stat_cache VALUES (?,?,?,?,?)', self.__p_stats)
			if self.__p_syms:
				conn.executemany('INSERT OR REPLACE INTO symbol_cache VALUES (?,?,?,?,?)', self.__p_syms)
			if self.__p_edges:
				conn.executemany('INSERT OR REPLACE INTO edge_cache VALUES (?,?,?,?,?,?)', self.__p_edges)
			conn.commit()
		except sqlite3.Error:
			conn.rollback()
			raise
	# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
	# https://github.com/dmitry-ai/harness/issues/1568
	# @used-by :meth:`CallGraphCache.__read_tables()`
	# @used-by :meth:`CallGraphCache.__reset_db()`
	# @used-by :meth:`CallGraphCache.flush()`
	@contextmanager
	def __connect(self):
		conn = sqlite3.connect(str(self.__db_path), timeout=3.0, isolation_level=None)
		try:
			conn.execute('PRAGMA busy_timeout=3000')
			sync = 'OFF' if CallGraphCache.__should_skip_fsync(self.__db_path) else 'FULL'
			conn.execute(f'PRAGMA synchronous={sync}')
			yield conn
		finally:
			conn.close()
	# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
	# https://github.com/dmitry-ai/harness/issues/1568
	# @used-by :meth:`CallGraphCache.__read_tables()`
	# @used-by :meth:`CallGraphCache.__reset_db()`
	# @used-by :meth:`CallGraphCache.flush()`
	def __ensure_schema(self, conn: sqlite3.Connection) -> bool:
		ver = int(conn.execute('PRAGMA user_version').fetchone()[0])
		if CallGraphCache.SCHEMA_VERSION == ver:
			r = True
		elif 0 == ver:
			conn.execute('PRAGMA journal_mode=WAL')
			conn.execute('BEGIN IMMEDIATE')
			try:
				for ddl in CallGraphCache.__DDL:
					conn.execute(ddl)
				conn.execute(f'PRAGMA user_version = {CallGraphCache.SCHEMA_VERSION}')
				conn.commit()
			except sqlite3.Error:
				conn.rollback()
				raise
			r = True
		else:
			r = False
		return r
	# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
	# https://github.com/dmitry-ai/harness/issues/1568
	# @used-by :meth:`CallGraphCache.__init__()`
	def __load(self) -> None:
		try:
			if self.__db_path.is_file() and (not self.__read_tables()):
				self.__reset_db()
		# 2027-01-01 "Preserve SQLite CallGraphCache on transient locked or busy OperationalError":
		# https://github.com/dmitry-ai/harness/issues/1628
		except (OSError, sqlite3.Error, ValueError) as exc:
			if not CallGraphCache.__is_transient_lock_error(exc):
				self.__reset_db()
			else:
				self.__stats.clear()
				self.__syms.clear()
				self.__edges.clear()
	# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
	# https://github.com/dmitry-ai/harness/issues/1568
	# @used-by :meth:`CallGraphCache.__load()`
	def __read_tables(self) -> bool:
		r = False
		with self.__connect() as conn:
			if self.__ensure_schema(conn):
				for rel, mt, sz, sha in conn.execute('SELECT rel_path, mtime_ns, size, content_sha256 FROM stat_cache WHERE repo_key = ?', (self.__repo_key,)):
					self.__stats[rel] = (int(mt), int(sz), str(sha))
				for rel, mod, sha, esig, mjson in conn.execute('SELECT rel_path, module, content_sha256, export_sig, meta_json FROM symbol_cache'):
					self.__syms[(rel, mod, sha)] = (esig, mjson)
				for rel, mod, sha, dsig, dj, ej in conn.execute('SELECT rel_path, module, content_sha256, dep_sig, dep_modules_json, edges_json FROM edge_cache'):
					self.__edges[(rel, mod, sha)] = (dsig, dj, ej)
				r = True
		return r
	# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
	# https://github.com/dmitry-ai/harness/issues/1568
	# @used-by :meth:`CallGraphCache.__load()`
	# @used-by :meth:`CallGraphCache.flush()`
	def __reset_db(self) -> None:
		self.__stats.clear()
		self.__syms.clear()
		self.__edges.clear()
		if CallGraphCache.__is_safe_path(self.__db_path):
			try:
				for suf in ('', '-wal', '-shm'):
					p = Path(f'{self.__db_path}{suf}')
					if not p.is_symlink():
						p.unlink(missing_ok=True)
				self.__db_path.parent.mkdir(parents=True, exist_ok=True)
				with self.__connect() as conn:
					self.__ensure_schema(conn)
			except (OSError, sqlite3.Error):
				self.__enabled = False
		else:
			self.__enabled = False
	# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
	# https://github.com/dmitry-ai/harness/issues/1568
	# @used-by :meth:`CallGraphCache.__class_sig()`
	# @used-by :meth:`CallGraphCache.compute_export_sig()`
	@staticmethod
	def __bindings_sig(bindings: dict) -> list:
		return [[k, [[kd, ast.dump(nd, include_attributes=False), ix] for kd, nd, ix in vs]] for k, vs in sorted(bindings.items())]
	# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
	# https://github.com/dmitry-ai/harness/issues/1568
	# @used-by :meth:`CallGraphCache.compute_export_sig()`
	@staticmethod
	def __class_sig(cqn: str, ci: dict) -> list:
		ip = [[p, ast.dump(a, include_attributes=False) if None is not a else ''] for p, a in sorted(ci['init_params'].items())]
		return [cqn, ci['name'], ci['is_nested'], ci['bases'], ci['decorators'], sorted(ci['methods']), sorted(ci['attrs'].items()), sorted(ci['desc_attrs'].items()), sorted(ci['init_imports'].items()), ci.get('init_recv', 'self'), ip, CallGraphCache.__bindings_sig(ci['field_nodes']), CallGraphCache.__bindings_sig(ci['init_locals'])]
	# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
	# https://github.com/dmitry-ai/harness/issues/1568
	# @used-by :meth:`CallGraphCache.compute_export_sig()`
	@staticmethod
	def __def_sig(dinfo: dict) -> list:
		node = dinfo.get('node')
		ret = ast.dump(node.returns, include_attributes=False) if None is not node and None is not node.returns else ''
		inferred = None is not node and ((not ret) or ('Any' in ret) or ('object' in ret))
		body = ast.dump(node, include_attributes=False) if inferred else (ast.dump(node.args, include_attributes=False) if None is not node else '')
		return [dinfo['qualname'], dinfo.get('accessor') or '', dinfo['kind'], dinfo['is_method'], dinfo['is_nested'], dinfo['class_qualname'] or '', dinfo['recv_kind'], dinfo['recv_param'] or '', dinfo['decorators'], sorted(dinfo['local_imports'].items()), ret, body]
	# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
	# https://github.com/dmitry-ai/harness/issues/1568
	# @used-by :meth:`CallGraphCache.collect_dep_modules()`
	@staticmethod
	def __direct_edges(finfo: dict, by_mod: dict[str, dict], memo: dict[str, tuple[tuple[str, ...], tuple[str, ...]]]) -> tuple[tuple[str, ...], tuple[str, ...]]:
		mod = finfo['module']
		if mod not in memo:
			matched, unres = (set(), set())
			for tgt in CallGraphCache.__import_targets(finfo):
				hits = CallGraphCache.__matched_modules(tgt, by_mod)
				if hits:
					matched.update(hits)
				elif tgt:
					unres.add(tgt)
					if '.' in tgt:
						unres.add(tgt.rsplit('.', 1)[0])
			memo[mod] = (tuple(matched), tuple(unres))
		return memo[mod]
	# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
	# https://github.com/dmitry-ai/harness/issues/1568
	# @used-by :meth:`CallGraphCache.load_or_index()`
	@staticmethod
	def __encode_meta(finfo: dict) -> str:
		cls_out = {k: {'attrs': c['attrs'], 'bases': c['bases'], 'decorators': c['decorators'], 'desc_attrs': c['desc_attrs'], 'init_imports': c['init_imports'], 'init_recv': c['init_recv'], 'is_nested': c['is_nested'], 'lineno': c['lineno'], 'methods': sorted(c['methods']), 'name': c['name'], 'qualname': c['qualname']} for k, c in finfo['classes'].items()}
		defs_out = [{k: v for k, v in d.items() if k not in ('node', 'symbol_key')} for d in finfo['defs']]
		return json.dumps({'aliases': finfo['aliases'], 'classes': cls_out, 'defs': defs_out, 'imports': finfo['imports'], 'is_pkg': finfo['is_pkg'], 'syntax_error': finfo['syntax_error'], 'top_names': sorted(finfo['top_names'])}, separators=(',', ':'))
	# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
	# https://github.com/dmitry-ai/harness/issues/1568
	# @used-by :meth:`CallGraphCache.load_or_index()`
	@staticmethod
	def __hydrate_meta(key: tuple[str, str, str], src: str, export_sig: str, meta_json: str) -> dict:
		rel, mod, sha = key
		data = json.loads(meta_json)
		classes = {k: {**c, 'field_nodes': {}, 'init_locals': {}, 'init_params': {}, 'methods': set(c['methods'])} for k, c in data['classes'].items()}
		defs = [{**d, 'node': None} for d in data['defs']]
		return {'_ast_loaded': False, '_content_sha': sha, '_export_sig': export_sig, 'aliases': data['aliases'], 'classes': classes, 'defs': defs, 'imports': data['imports'], 'is_pkg': data['is_pkg'], 'lines': (src or '').splitlines(), 'module': mod, 'rel_path': rel, 'source': src or '', 'syntax_error': data['syntax_error'], 'top_names': set(data['top_names']), 'top_nodes': {}, 'tree': None}
	# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
	# https://github.com/dmitry-ai/harness/issues/1568
	# @used-by :meth:`CallGraphCache.__direct_edges()`
	# @used-by :meth:`CallGraphCache.hydrate_closure()`
	@staticmethod
	def __import_targets(finfo: dict) -> list[str]:
		out = list(finfo['imports'].values())
		for d in finfo['defs']:
			out.extend(d['local_imports'].values())
		for c in finfo['classes'].values():
			out.extend(c['init_imports'].values())
		return out
	# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
	# https://github.com/dmitry-ai/harness/issues/1568
	# @used-by :meth:`CallGraphCache.__init__()`
	# @used-by :meth:`CallGraphCache.__reset_db()`
	@staticmethod
	def __is_safe_path(path: Path) -> bool:
		return not any((p.is_symlink() for p in (path, path.parent, path.parent.parent) if p.exists() or p.is_symlink()))
	# 2027-01-01 "Preserve SQLite CallGraphCache on transient locked or busy OperationalError":
	# https://github.com/dmitry-ai/harness/issues/1628
	# @used-by :meth:`CallGraphCache.__load()`
	# @used-by :meth:`CallGraphCache.flush()`
	@staticmethod
	def __is_transient_lock_error(exc: BaseException) -> bool:
		msg = str(exc).lower()
		return isinstance(exc, sqlite3.OperationalError) and ('locked' in msg or 'busy' in msg)
	# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
	# https://github.com/dmitry-ai/harness/issues/1568
	# @used-by :meth:`CallGraphCache.__direct_edges()`
	# @used-by :meth:`CallGraphCache.hydrate_closure()`
	@staticmethod
	def __matched_modules(target: str, by_module: dict[str, dict]) -> list[str]:
		parts, hits = (target.split('.'), [])
		for i in range(1, len(parts) + 1):
			cand = '.'.join(parts[:i])
			if cand in by_module:
				hits.append(cand)
		return hits
	# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
	# https://github.com/dmitry-ai/harness/issues/1568
	# @used-by :meth:`CallGraphCache.hydrate_closure()`
	@staticmethod
	def __reparse_into(cur: dict, repo_index: dict, index_fn: Callable[[str, str, str], dict]) -> None:
		rel, mod = (cur['rel_path'], cur['module'])
		fresh = index_fn(rel, mod, cur['source'])
		cur.update({k: fresh[k] for k in ('aliases', 'classes', 'defs', 'imports', 'top_names', 'top_nodes', 'tree')})
		cur['_ast_loaded'] = True
		repo_index['classes'].update({f'{mod}.{cqn}': {**ci, 'module': mod, 'rel_path': rel} for cqn, ci in cur['classes'].items()})
		for dinfo in cur['defs']:
			base_key, acc = (f"{mod}.{dinfo['qualname']}", dinfo.get('accessor'))
			dinfo['symbol_key'] = skey = f'{base_key}#{acc}' if acc else base_key
			repo_index['symbols'][skey] = {**dinfo, 'module': mod, 'rel_path': rel}
	# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
	# https://github.com/dmitry-ai/harness/issues/1568
	# @used-by :meth:`CallGraphCache.__connect()`
	@staticmethod
	def __should_skip_fsync(path: Path) -> bool:
		r = False
		if '1' == os.environ.get('HARNESS_TEST_NO_FSYNC'):
			try:
				r = path.resolve().is_relative_to(Path(tempfile.gettempdir()).resolve())
			except (OSError, ValueError):
				r = False
		return r
	# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
	# https://github.com/dmitry-ai/harness/issues/1568
	# @used-by :meth:`CallGraphCache.__init__()`
	# @used-by tests/241–260/255.py::T255::t7
	# @used-by tests/81–100/87.py::T87::t10
	# @used-by tests/81–100/87.py::T87::t11
	# @used-by tests/81–100/87.py::T87::t12
	# @used-by tests/81–100/87.py::T87::t8
	@staticmethod
	def cache_path(repo_root: Path) -> Path:
		root = Path(repo_root).resolve()
		# 2027-01-02
		# "Route CallGraphCache to V3 local xref contour without depth truncation (Slice S2)":
		# https://github.com/dmitry-ai/harness/issues/1667
		base = next((p for p in (root, *root.parents) if (p / 'ꘖ').is_dir()), root)
		return base / ('ꘖ/Ⰿ/♙/xref/xref-py-graph.sqlite' if (s := base / 'ꘖ/Ⰿ/♕/.v3-layout.json').is_file() and (not any((x.is_symlink() or (hasattr(x, 'is_junction') and x.is_junction()) for x in (base / 'ꘖ', base / 'ꘖ/Ⰿ', base / 'ꘖ/Ⰿ/♕', s)))) else 'ꘖ/data/caches/xref-py-graph.sqlite')
	# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
	# https://github.com/dmitry-ai/harness/issues/1568
	# @used-by :meth:`Df.Harness.Xref.Python.Graph.Graph.__scan_cached_files()`
	@staticmethod
	def collect_dep_modules(finfo: dict, repo_index: dict, local_used_by: dict[str, set[tuple[str, str]]]) -> list[str]:
		by_mod, syms = (repo_index['by_module'], repo_index['symbols'])
		memo = repo_index.setdefault('_dep_memo', {})
		visited, deps, queue = ({finfo['module']}, set(), [finfo])
		while queue:
			matched, unres = CallGraphCache.__direct_edges(queue.pop(), by_mod, memo)
			deps.update(matched)
			deps.update(unres)
			for m in matched:
				if m not in visited:
					visited.add(m)
					queue.append(by_mod[m])
		deps.update((syms[tk]['module'] for tk in local_used_by if tk in syms))
		deps.discard(finfo['module'])
		return sorted(deps)
	# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
	# https://github.com/dmitry-ai/harness/issues/1568
	# @used-by :meth:`CallGraphCache.get_edges()`
	# @used-by :meth:`Df.Harness.Xref.Python.Graph.Graph.__scan_cached_files()`
	@staticmethod
	def compute_dep_sig(dep_mods: list[str], mod_sigs: dict[str, str]) -> str:
		raw = '\n'.join((f'{m}={mod_sigs.get(m, "")}' for m in dep_mods))
		return hashlib.sha256(raw.encode('utf-8')).hexdigest()
	# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
	# https://github.com/dmitry-ai/harness/issues/1568
	# @used-by :meth:`CallGraphCache.load_or_index()`
	@staticmethod
	def compute_export_sig(finfo: dict) -> str:
		payload = {'aliases': sorted(finfo['aliases'].items()), 'classes': [CallGraphCache.__class_sig(k, finfo['classes'][k]) for k in sorted(finfo['classes'])], 'defs': [CallGraphCache.__def_sig(d) for d in sorted(finfo['defs'], key=lambda x: (x['qualname'], x.get('accessor') or ''))], 'imports': sorted(finfo['imports'].items()), 'is_pkg': finfo['is_pkg'], 'module': finfo['module'], 'syntax_error': finfo['syntax_error'], 'top_names': sorted(finfo['top_names']), 'top_nodes': CallGraphCache.__bindings_sig(finfo['top_nodes'])}
		return hashlib.sha256(json.dumps(payload, separators=(',', ':')).encode('utf-8')).hexdigest()
	# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
	# https://github.com/dmitry-ai/harness/issues/1568
	# @used-by :meth:`Df.Harness.Xref.Python.Graph.Graph.__scan_cached_files()`
	# @used-by :meth:`Df.Harness.Xref.Python.Graph.Graph.build()`
	@staticmethod
	def hydrate_closure(repo_index: dict, dirty_finfos: list[dict], index_fn: Callable[[str, str, str], dict]) -> None:
		by_mod, seen, queue = (repo_index['by_module'], set(), list(dirty_finfos))
		while queue:
			cur = queue.pop()
			if cur['rel_path'] in seen:
				continue
			seen.add(cur['rel_path'])
			if None is cur['tree'] and None is cur['syntax_error']:
				CallGraphCache.__reparse_into(cur, repo_index, index_fn)
			for tgt in CallGraphCache.__import_targets(cur):
				for m in CallGraphCache.__matched_modules(tgt, by_mod):
					if by_mod[m]['rel_path'] not in seen:
						queue.append(by_mod[m])