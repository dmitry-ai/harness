# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Xref.Java.Lexer import Lexer
from Df.Harness.Xref.Java.Tags import Tags
# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
from Df.Harness.Xref.Java.TypeResolver import TypeResolver
import re
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class Graph:
	__OBJECT_METHODS = frozenset({'clone', 'equals', 'finalize', 'hashCode', 'toString'})
	__PLUGIN_CLS_RE = re.compile(r'(?:implementation|class)\s*=\s*"([A-Za-z0-9_$.]+)"')
	# @used-by :func:`agent_tools.xref.java_graph.build_java_call_graph()`
	# @used-by :meth:`Df.Harness.Xref.Java.Syncer.Syncer.check_repo()`
	# @used-by :meth:`Df.Harness.Xref.Java.Syncer.Syncer.sync()`
	# @used-by tests/1–20/13.py::T13::_java_index_and_graph
	# @used-by tests/1–20/13.py::T13::t11
	def __init__(self, repo_index: dict) -> None:
		self.__repo_index = repo_index
		# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
		self.__res = repo_index.get('_java_res') or repo_index.setdefault('_java_res', TypeResolver(repo_index))
	# @used-by :func:`agent_tools.xref.java_graph.build_java_call_graph()`
	# @used-by :meth:`Df.Harness.Xref.Java.Syncer.Syncer.check_repo()`
	# @used-by :meth:`Df.Harness.Xref.Java.Syncer.Syncer.sync()`
	# @used-by tests/1–20/13.py::T13::_java_index_and_graph
	# @used-by tests/1–20/13.py::T13::t11
	def build(self) -> dict[str, set[str]]:
		used_by: dict[str, set[str]] = {}
		for finfo in self.__repo_index['files'].values():
			# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
			Graph.__scan_java_file(finfo, self.__res, self.__repo_index, used_by)
		Graph.__add_java_uses_edges(self.__repo_index, used_by)
		Graph.__add_java_override_edges(self.__repo_index, self.__res, used_by)
		Graph.__add_external_entry_edges(self.__repo_index, used_by)
		return used_by
	# @used-by :meth:`Graph.build()`
	@staticmethod
	def __add_external_entry_edges(repo_index: dict, used_by: dict[str, set[str]]) -> None:
		root = repo_index['repo_root']
		# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
		plugin_classes = Graph.__scan_plugin_xml_classes(root) if root.is_dir() else set()
		build_ps1_text = (root / 'build.ps1').read_text(encoding='utf-8', errors='replace') if root.is_dir() and (root / 'build.ps1').is_file() else ''
		for skey, sinfo in repo_index['symbols'].items():
			if sinfo['type_fqn'] in plugin_classes and (sinfo['has_override'] or (sinfo['is_ctor'] and 0 == sinfo['param_count'])):
				Graph.__add_java_edge(used_by, skey, 'META-INF/plugin.xml')
			if 'main' == sinfo['name'] and sinfo['type_fqn'] in build_ps1_text:
				Graph.__add_java_edge(used_by, skey, 'build.ps1')
			if sinfo['is_empty_private_ctor'] and not used_by.get(skey):
				Graph.__add_java_edge(used_by, skey, 'non-instantiable utility class')
	# @used-by :meth:`Graph.__add_external_entry_edges()`
	# @used-by :meth:`Graph.__add_java_uses_edges()`
	# @used-by :meth:`Graph.__add_see_override_edges()`
	# @used-by :meth:`Graph.__link_java_method()`
	# @used-by :meth:`Graph.__record_java_def_override()`
	@staticmethod
	def __add_java_edge(used_by: dict[str, set[str]], target_key: str, caller_key: str) -> None:
		if target_key != caller_key:
			used_by.setdefault(target_key, set()).add(caller_key)
	# @used-by :meth:`Graph.build()`
	@staticmethod
	def __add_java_override_edges(repo_index: dict, res: TypeResolver, used_by: dict[str, set[str]]) -> None:
		for finfo in repo_index['files'].values():
			for dinfo in finfo['defs']:
				# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
				Graph.__record_java_def_override(finfo, dinfo, res, repo_index, used_by)
	# @used-by :meth:`Graph.build()`
	@staticmethod
	def __add_java_uses_edges(repo_index: dict, used_by: dict[str, set[str]]) -> None:
		for finfo in repo_index['files'].values():
			# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
			if '@uses' in finfo['source']:
				for item in Tags.collect_file_uses(finfo):
					if item['link_target']:
						ok, tkey = Tags.resolve_target(item['link_target'], finfo, repo_index)
						if ok and None is not tkey and tkey in repo_index['symbols']:
							Graph.__add_java_edge(used_by, tkey, item['caller_key'])
	# @used-by :meth:`Graph.__record_java_def_override()`
	@staticmethod
	def __add_see_override_edges(finfo: dict, dinfo: dict, skey: str, repo_index: dict, used_by: dict[str, set[str]]) -> None:
		hdr = Tags(finfo['lines'], dinfo['doc_anchor_line'], finfo['rel_path']).parse_javadoc_block()
		for entry in hdr['see']:
			ok, ref = Tags.resolve_target(entry['raw_value'], finfo, repo_index)
			if ok and None is not ref:
				Graph.__add_java_edge(used_by, skey, ref)
	# @used-by :meth:`Graph.find_overridden_method()`
	@staticmethod
	def __infer_external_override(dinfo: dict, bases: list[str], finfo: dict) -> str | None:
		sig = dinfo['sig']
		if dinfo['name'] in Graph.__OBJECT_METHODS:
			r: str | None = f'java.lang.Object#{sig}'
		elif 1 == len(bases):
			base = bases[0]
			fqn = finfo['imports'].get(base, base)
			r = f'{fqn}#{sig}'
		else:
			r = None
		return r
	# @used-by :meth:`Graph.__record_java_call()`
	@staticmethod
	def __link_enclosing_or_static(dinfo: dict, mname: str, argc: int, finfo: dict, res: TypeResolver, repo_index: dict, caller_key: str, used_by: dict[str, set[str]]) -> None:
		cur, found = (dinfo['type_fqn'], False)
		while (not found) and '.' in cur:
			cur = cur.rsplit('.', 1)[0]
			if cur in repo_index['types']:
				found = Graph.__link_java_method(cur, mname, argc, res, repo_index, caller_key, used_by)
		if not found:
			for si in finfo['static_imports']:
				if si.endswith(f'.{mname}') or si.endswith('.*'):
					tfqn = si.rsplit('.', 1)[0]
					if tfqn in repo_index['types'] and Graph.__link_java_method(tfqn, mname, argc, res, repo_index, caller_key, used_by):
						break
	# @used-by :meth:`Graph.__link_java_method()`
	@staticmethod
	def __link_java_base_method(type_fqn: str, mname: str, arg_count: int | None, res: TypeResolver, repo_index: dict, caller_key: str, used_by: dict[str, set[str]], visited: set[str]) -> bool:
		r = False
		tinfo = repo_index['types'].get(type_fqn)
		if None is not tinfo:
			finfo = repo_index['files'].get(tinfo['rel_path'])
			for base in tinfo['bases']:
				# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
				bfqn = res.resolve_type(base, finfo, current_type_fqn=type_fqn) if finfo else None
				if None is not bfqn and Graph.__link_java_method(bfqn, mname, arg_count, res, repo_index, caller_key, used_by, visited):
					r = True
					break
		return r
	# @used-by :meth:`Graph.__link_enclosing_or_static()`
	# @used-by :meth:`Graph.__link_java_base_method()`
	# @used-by :meth:`Graph.__link_super_method()`
	# @used-by :meth:`Graph.__record_java_call()`
	# @used-by :meth:`Graph.__record_qualified_call()`
	# @used-by :meth:`Graph.__scan_java_token()`
	@staticmethod
	def __link_java_method(type_fqn: str, mname: str, arg_count: int | None, res: TypeResolver, repo_index: dict, caller_key: str, used_by: dict[str, set[str]], seen: set[str] | None=None) -> bool:
		visited = seen if None is not seen else set()
		if type_fqn in visited:
			r = False
		else:
			visited.add(type_fqn)
			# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
			hits = res.matching_methods(type_fqn, mname, arg_count)
			if hits:
				for h in hits:
					Graph.__add_java_edge(used_by, h, caller_key)
				r = True
			else:
				r = Graph.__link_java_base_method(type_fqn, mname, arg_count, res, repo_index, caller_key, used_by, visited)
		return r
	# @used-by :meth:`Graph.__record_qualified_call()`
	@staticmethod
	def __link_super_method(dinfo: dict, mname: str, argc: int, finfo: dict, res: TypeResolver, repo_index: dict, caller_key: str, used_by: dict[str, set[str]]) -> None:
		tinfo = repo_index['types'].get(dinfo['type_fqn'])
		for base in (tinfo['bases'] if tinfo else ()):
			# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
			bfqn = res.resolve_type(base, finfo, current_type_fqn=dinfo['type_fqn'])
			if None is not bfqn:
				Graph.__link_java_method(bfqn, mname, argc, res, repo_index, caller_key, used_by)
	# 2026-12-25 "Implement Sound Lexical Xref AST type resolver and Tier-0 comment-drift guard": https://github.com/dmitry-ai/harness/issues/922
	# @used-by :meth:`Graph.__scan_java_file()`
	@staticmethod
	def __method_param_start(toks: list[tuple[str, str, int]], body_start: int) -> int:
		j, r = (body_start - 1, body_start)
		while 0 < j and toks[j][1] not in (')', '{', '}', ';'):
			j -= 1
		if 0 < j and ')' == toks[j][1]:
			depth = 0
			while 0 <= j:
				depth += 1 if ')' == toks[j][1] else (-1 if '(' == toks[j][1] else 0)
				if 0 == depth:
					r = j
					break
				j -= 1
		return r
	# @used-by :meth:`Graph.__scan_java_token()`
	@staticmethod
	def __record_java_call(toks: list[tuple[str, str, int]], i: int, dinfo: dict, finfo: dict, vtypes: dict[str, tuple[str | None, str | None]], res: TypeResolver, repo_index: dict, caller_key: str, used_by: dict[str, set[str]]) -> None:
		mname = toks[i][1]
		p_close = Lexer.match_delim(toks, i + 1, '(', ')')
		argc = Lexer.count_top_args(toks, i + 1, p_close)
		prev = toks[i - 1][1] if 0 < i else ''
		# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
		ctor_fqn = res.resolve_ctor_call(toks, i, finfo, dinfo['type_fqn'])
		if None is not ctor_fqn:
			Graph.__link_java_method(ctor_fqn, ctor_fqn.rsplit('.', 1)[-1], argc, res, repo_index, caller_key, used_by)
		elif '.' == prev and 1 < i:
			Graph.__record_qualified_call(toks, i - 2, mname, argc, dinfo, finfo, vtypes, res, repo_index, caller_key, used_by)
		elif '::' != prev and 'new' != prev:
			if not Graph.__link_java_method(dinfo['type_fqn'], mname, argc, res, repo_index, caller_key, used_by):
				Graph.__link_enclosing_or_static(dinfo, mname, argc, finfo, res, repo_index, caller_key, used_by)
	# @used-by :meth:`Graph.__add_java_override_edges()`
	@staticmethod
	def __record_java_def_override(finfo: dict, dinfo: dict, res: TypeResolver, repo_index: dict, used_by: dict[str, set[str]]) -> None:
		skey = dinfo['symbol_key']
		# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
		ov = Graph.find_overridden_method(finfo, dinfo, repo_index, res=res)
		if None is not ov:
			if ov in repo_index['symbols']:
				Graph.__add_java_edge(used_by, ov, dinfo['enclosing_res'] if dinfo['is_anon'] else skey)
			if not dinfo['is_anon']:
				Graph.__add_java_edge(used_by, skey, ov)
		elif dinfo['has_override'] and (not dinfo['is_anon']):
			Graph.__add_see_override_edges(finfo, dinfo, skey, repo_index, used_by)
		if dinfo['is_anon'] and dinfo['enclosing_res']:
			Graph.__add_java_edge(used_by, skey, dinfo['enclosing_res'])
	# 2026-12-25 "Implement Sound Lexical Xref AST type resolver and Tier-0 comment-drift guard": https://github.com/dmitry-ai/harness/issues/922
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`Graph.__record_java_call()`
	@staticmethod
	def __record_qualified_call(toks: list[tuple[str, str, int]], recv_i: int, mname: str, argc: int, dinfo: dict, finfo: dict, vtypes: dict[str, tuple[str | None, str | None]], res: TypeResolver, repo_index: dict, caller_key: str, used_by: dict[str, set[str]]) -> None:
		recv = toks[recv_i][1]
		if 'this' == recv:
			Graph.__link_java_method(dinfo['type_fqn'], mname, argc, res, repo_index, caller_key, used_by)
		elif 'super' == recv:
			Graph.__link_super_method(dinfo, mname, argc, finfo, res, repo_index, caller_key, used_by)
		else:
			recv_t = res.resolve_expr_type(toks, recv_i, finfo, dinfo, vtypes)
			if None is not recv_t[0]:
				Graph.__link_java_method(recv_t[0], mname, argc, res, repo_index, caller_key, used_by)
	# @used-by :meth:`Graph.build()`
	@staticmethod
	def __scan_java_file(finfo: dict, res: TypeResolver, repo_index: dict, used_by: dict[str, set[str]]) -> None:
		toks = finfo['tokens']
		# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
		scope_vtypes: dict[str, dict[str, tuple[str | None, str | None]]] = {}
		for dinfo in finfo['defs']:
			if '{' == toks[dinfo['body_start']][1]:
				caller = dinfo['enclosing_res'] if dinfo['is_anon'] else dinfo['symbol_key']
				p_start = Graph.__method_param_start(toks, dinfo['body_start'])
				base_v = scope_vtypes.get(dinfo['enclosing_res']) if dinfo['is_anon'] else None
				vtypes = res.collect_var_types(toks, p_start, dinfo['body_end'], finfo, dinfo, base_v)
				if not dinfo['is_anon']:
					scope_vtypes[dinfo['symbol_key']] = vtypes
				for i in range(dinfo['body_start'] + 1, dinfo['body_end']):
					Graph.__scan_java_token(toks, i, dinfo, finfo, vtypes, res, repo_index, caller, used_by)
	# @used-by :meth:`Graph.__scan_java_file()`
	@staticmethod
	def __scan_java_token(toks: list[tuple[str, str, int]], i: int, dinfo: dict, finfo: dict, vtypes: dict[str, tuple[str | None, str | None]], res: TypeResolver, repo_index: dict, caller_key: str, used_by: dict[str, set[str]]) -> None:
		if 'word' == toks[i][0] and i + 1 < len(toks) and '(' == toks[i + 1][1]:
			Graph.__record_java_call(toks, i, dinfo, finfo, vtypes, res, repo_index, caller_key, used_by)
		elif '::' == toks[i][1] and 0 < i and i + 1 < len(toks) and 'word' == toks[i + 1][0]:
			# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
			tfqn = res.resolve_expr_type(toks, i - 1, finfo, dinfo, vtypes)[0]
			if None is not tfqn:
				Graph.__link_java_method(tfqn, toks[i + 1][1], None, res, repo_index, caller_key, used_by)
	# @used-by :meth:`Graph.__add_external_entry_edges()`
	@staticmethod
	def __scan_plugin_xml_classes(repo_root: Path) -> set[str]:
		found: set[str] = set()
		for pxml in repo_root.rglob('plugin.xml'):
			if 'META-INF' == pxml.parent.name:
				found.update(Graph.__PLUGIN_CLS_RE.findall(pxml.read_text(encoding='utf-8', errors='replace')))
		return found
	# @used-by :func:`agent_tools.xref.java_graph.find_java_overridden_method()`
	# @used-by :meth:`Df.Harness.Xref.Java.Syncer.Syncer.__check_java_override()`
	# @used-by :meth:`Df.Harness.Xref.Java.Syncer.Syncer.__sync_java_def_edit()`
	# @used-by :meth:`Graph.__record_java_def_override()`
	# @used-by tests/1–20/13.py::T13::t13
	@staticmethod
	def find_overridden_method(finfo: dict, dinfo: dict, repo_index: dict, *, res: TypeResolver | None=None) -> str | None:
		r: str | None = None
		if not dinfo['is_ctor']:
			tinfo = repo_index['types'].get(dinfo['type_fqn'])
			bases = tinfo['bases'] if tinfo else []
			# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
			if bases:
				resolver = res if None is not res else (repo_index.get('_java_res') or repo_index.setdefault('_java_res', TypeResolver(repo_index)))
				for base in bases:
					bfqn = resolver.resolve_type(base, finfo, current_type_fqn=dinfo['type_fqn'])
					if None is not bfqn and (hits := resolver.matching_methods(bfqn, dinfo['name'], dinfo['param_count'])):
						r = hits[0]
						break
			if None is r and dinfo['has_override']:
				r = Graph.__infer_external_override(dinfo, bases, finfo)
		return r