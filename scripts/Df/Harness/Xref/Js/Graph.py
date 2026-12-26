# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
from Df.Harness.Xref.Js.ScopeEnv import ScopeEnv
from Df.Harness.Xref.Js.Tags import Tags
from Df.Harness.Xref.Js.TypeResolver import TypeResolver
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class Graph:
	# @used-by :func:`agent_tools.xref.js_graph.build_js_call_graph()`
	# @used-by :meth:`Df.Harness.Xref.Js.Syncer.Syncer.check_repo()`
	# @used-by :meth:`Df.Harness.Xref.Js.Syncer.Syncer.sync()`
	# @used-by tests/1–20/13.py::T13::_js_graph
	# @used-by tests/1–20/13.py::T13::t12
	def __init__(self, repo_index: dict) -> None:
		self.__repo_index = repo_index
		# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
		self.__res = TypeResolver(repo_index)
		repo_index['_js_res'] = self.__res
		self.__env = ScopeEnv(self.__res, repo_index)
	# @used-by :func:`agent_tools.xref.js_graph.build_js_call_graph()`
	# @used-by :meth:`Df.Harness.Xref.Js.Syncer.Syncer.check_repo()`
	# @used-by :meth:`Df.Harness.Xref.Js.Syncer.Syncer.sync()`
	# @used-by tests/1–20/13.py::T13::_js_graph
	# @used-by tests/1–20/13.py::T13::t12
	def build(self) -> dict[str, set[str]]:
		used_by: dict[str, set[str]] = {}
		for finfo in self.__repo_index['files'].values():
			# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
			Graph.__scan_js_file_calls(finfo, self.__env, self.__res, self.__repo_index, used_by)
		Graph.__add_js_uses_edges(self.__repo_index, used_by)
		Graph.__add_js_override_edges(self.__repo_index, self.__res, used_by)
		return used_by
	# @used-by :meth:`Graph.__add_js_override_edges()`
	# @used-by :meth:`Graph.__add_js_uses_edges()`
	# @used-by :meth:`Graph.__link_js_class_member()`
	# @used-by :meth:`Graph.__record_imported_member_call()`
	# @used-by :meth:`Graph.__record_js_word_ref()`
	# @used-by :meth:`Graph.__scan_js_inline_require()`
	@staticmethod
	def __add_js_edge(used_by: dict[str, set[str]], target_key: str, caller_key: str) -> None:
		if target_key != caller_key:
			used_by.setdefault(target_key, set()).add(caller_key)
	# @used-by :meth:`Graph.build()`
	@staticmethod
	def __add_js_override_edges(repo_index: dict, res: TypeResolver, used_by: dict[str, set[str]]) -> None:
		for finfo in repo_index['files'].values():
			rel = finfo['rel_path']
			for dinfo in finfo['defs']:
				# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
				ov = Graph.find_overridden_method(finfo, dinfo, repo_index, res=res)
				if None is not ov:
					qn = dinfo['qualname']
					Graph.__add_js_edge(used_by, ov, f'{rel}::{qn}')
	# @used-by :meth:`Graph.build()`
	@staticmethod
	def __add_js_uses_edges(repo_index: dict, used_by: dict[str, set[str]]) -> None:
		for finfo in repo_index['files'].values():
			# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
			if '@uses' in finfo['source']:
				for item in Tags.collect_file_uses(finfo):
					if item['link_target']:
						ok, tkey = Tags.resolve_link(item['link_target'], item['note'], finfo['rel_path'], repo_index)
						if ok and None is not tkey and tkey in repo_index['symbols']:
							Graph.__add_js_edge(used_by, tkey, item['caller_key'])
	# @used-by :meth:`Graph.__scan_js_file_calls()`
	@staticmethod
	def __def_and_export_spans(finfo: dict) -> list[tuple[int, int]]:
		spans = list(finfo['export_spans'])
		spans.extend(((dinfo['body_start'], dinfo['body_end']) for dinfo in finfo['defs']))
		return sorted(spans)
	# @used-by :meth:`Graph.__link_js_super()`
	# @used-by :meth:`Graph.__record_imported_member_call()`
	# @used-by :meth:`Graph.__record_js_member_call()`
	# @used-by :meth:`Graph.__record_js_new_expr()`
	# @used-by :meth:`Graph.__record_obj_member_call()`
	@staticmethod
	def __link_js_class_member(cls_ref: tuple[str, str], member: str, repo_index: dict, caller_key: str, used_by: dict[str, set[str]], *, res: TypeResolver | None=None, seen: set[tuple[str, str]] | None=None) -> None:
		# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
		visited = seen if None is not seen else set()
		if cls_ref not in visited:
			visited.add(cls_ref)
			c_rel, c_name = cls_ref
			skey = f'{c_rel}::{c_name}#{member}'
			if skey in repo_index['symbols']:
				Graph.__add_js_edge(used_by, skey, caller_key)
			else:
				finfo = repo_index['files'].get(c_rel)
				cinfo = finfo['classes'].get(c_name) if finfo else None
				if None is not cinfo and cinfo['base']:
					resolver = res if None is not res else (repo_index.get('_js_res') or repo_index.setdefault('_js_res', TypeResolver(repo_index)))
					b_ref = resolver.resolve_class(cinfo['base'], finfo, finfo['imports'])
					if None is not b_ref:
						Graph.__link_js_class_member(b_ref, member, repo_index, caller_key, used_by, res=resolver, seen=visited)
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`Graph.__record_js_member_call()`
	@staticmethod
	def __link_js_super(finfo: dict, cls_name: str, prop: str, loc_imp: dict[str, tuple[str, str]], res: TypeResolver, repo_index: dict, caller_key: str, used_by: dict[str, set[str]]) -> None:
		cinfo = finfo['classes'].get(cls_name)
		b_ref = res.resolve_class(cinfo['base'], finfo, loc_imp) if cinfo and cinfo['base'] else None
		if None is not b_ref:
			Graph.__link_js_class_member(b_ref, prop, repo_index, caller_key, used_by, res=res)
	# 2026-12-25 "Implement Sound Lexical Xref AST type resolver and Tier-0 comment-drift guard": https://github.com/dmitry-ai/harness/issues/922
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`Graph.__record_obj_member_call()`
	@staticmethod
	def __record_imported_member_call(obj_name: str, prop: str, finfo: dict, loc_imp: dict[str, tuple[str, str]], res: TypeResolver, repo_index: dict, caller_key: str, used_by: dict[str, set[str]]) -> None:
		_, orig = loc_imp[obj_name]
		c_ref = None if '*' == orig else res.resolve_class(obj_name, finfo, loc_imp)
		if None is not c_ref:
			Graph.__link_js_class_member(c_ref, prop, repo_index, caller_key, used_by, res=res)
		elif orig in ('*', 'default'):
			ns_skey = res.resolve_ns_callable(obj_name, prop, finfo, loc_imp)
			if None is not ns_skey:
				Graph.__add_js_edge(used_by, ns_skey, caller_key)
			elif '*' == orig and None is not (ns_cls := res.resolve_class(obj_name, finfo, loc_imp)):
				Graph.__link_js_class_member(ns_cls, prop, repo_index, caller_key, used_by, res=res)
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`Graph.__scan_js_token_at()`
	@staticmethod
	def __record_js_member_call(toks: list[tuple[str, str, int]], dot_i: int, finfo: dict, cls_name: str | None, loc_imp: dict[str, tuple[str, str]], vtypes: dict[str, tuple], res: TypeResolver, repo_index: dict, caller_key: str, used_by: dict[str, set[str]]) -> None:
		if 0 < dot_i and dot_i + 1 < len(toks) and 'word' == toks[dot_i + 1][0]:
			prop = toks[dot_i + 1][1]
			prev_i = dot_i - 2 if 1 < dot_i and '?' == toks[dot_i - 1][1] else dot_i - 1
			prev = toks[prev_i][1] if 0 <= prev_i else ''
			if 'super' == prev and None is not cls_name:
				Graph.__link_js_super(finfo, cls_name, prop, loc_imp, res, repo_index, caller_key, used_by)
			elif (recv_t := res.resolve_receiver(toks, dot_i, finfo, cls_name, loc_imp, vtypes))[0]:
				for c_ref in recv_t[0]:
					Graph.__link_js_class_member(c_ref, prop, repo_index, caller_key, used_by, res=res)
			elif 0 <= prev_i and 'word' == toks[prev_i][0] and (0 == prev_i or '.' != toks[prev_i - 1][1]):
				Graph.__record_obj_member_call(prev, prop, finfo, loc_imp, res, repo_index, caller_key, used_by)
	# @used-by :meth:`Graph.__scan_js_token_at()`
	@staticmethod
	def __record_js_new_expr(toks: list[tuple[str, str, int]], idx: int, finfo: dict, loc_imp: dict[str, tuple[str, str]], res: TypeResolver, repo_index: dict, caller_key: str, used_by: dict[str, set[str]]) -> None:
		n = len(toks)
		if idx + 1 < n and 'word' == toks[idx + 1][0]:
			raw = toks[idx + 1][1]
			# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
			c_ref = res.resolve_ns_class(raw, toks[idx + 3][1], finfo, loc_imp) if idx + 3 < n and '.' == toks[idx + 2][1] and 'word' == toks[idx + 3][0] else res.resolve_class(raw, finfo, loc_imp)
			if None is not c_ref:
				Graph.__link_js_class_member(c_ref, 'constructor', repo_index, caller_key, used_by, res=res)
	# @used-by :meth:`Graph.__scan_js_token_at()`
	@staticmethod
	def __record_js_word_ref(toks: list[tuple[str, str, int]], idx: int, finfo: dict, loc_imp: dict[str, tuple[str, str]], res: TypeResolver, repo_index: dict, caller_key: str, used_by: dict[str, set[str]]) -> None:
		name = toks[idx][1]
		prev = toks[idx - 1][1] if 0 < idx else ''
		# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
		if prev not in ('.', 'class', 'const', 'function', 'let', 'var') and (name in finfo['top_names'] or name in loc_imp):
			skey = res.resolve_callable(name, finfo, loc_imp)
			if None is not skey:
				Graph.__add_js_edge(used_by, skey, caller_key)
	# @used-by :meth:`Graph.__record_js_member_call()`
	@staticmethod
	def __record_obj_member_call(obj_name: str, prop: str, finfo: dict, loc_imp: dict[str, tuple[str, str]], res: TypeResolver, repo_index: dict, caller_key: str, used_by: dict[str, set[str]]) -> None:
		# 2026-12-25 "Implement Sound Lexical Xref AST type resolver and Tier-0 comment-drift guard": https://github.com/dmitry-ai/harness/issues/922
		# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
		if obj_name in loc_imp:
			Graph.__record_imported_member_call(obj_name, prop, finfo, loc_imp, res, repo_index, caller_key, used_by)
		elif obj_name in finfo['classes']:
			Graph.__link_js_class_member((finfo['rel_path'], obj_name), prop, repo_index, caller_key, used_by, res=res)
	# @used-by :meth:`Graph.build()`
	@staticmethod
	def __scan_js_file_calls(finfo: dict, env: ScopeEnv, res: TypeResolver, repo_index: dict, used_by: dict[str, set[str]]) -> None:
		rel, toks = (finfo['rel_path'], finfo['tokens'])
		spans, top_caller = (Graph.__def_and_export_spans(finfo), f'{rel}::*module*')
		# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
		top_imp, top_vtypes = env.collect_scope_env(finfo, 0, len(toks), None, None)
		i, n, sp_i = (0, len(toks), 0)
		while i < n:
			while sp_i < len(spans) and spans[sp_i][1] < i:
				sp_i += 1
			if sp_i < len(spans) and spans[sp_i][0] <= i:
				i = spans[sp_i][1] + 1
			else:
				Graph.__scan_js_token_at(toks, i, finfo, None, top_imp, top_vtypes, res, repo_index, top_caller, used_by)
				i += 1
		for dinfo in finfo['defs']:
			Graph.__scan_js_scope(toks, dinfo['body_start'], dinfo['body_end'] + 1, finfo, dinfo, env, res, repo_index, f"{rel}::{dinfo['qualname']}", used_by)
	# @used-by :meth:`Graph.__scan_js_token_at()`
	@staticmethod
	def __scan_js_inline_require(toks: list[tuple[str, str, int]], idx: int, finfo: dict, repo_index: dict, caller_key: str, used_by: dict[str, set[str]]) -> None:
		n = len(toks)
		if idx + 3 < n and 'require' == toks[idx][1] and '(' == toks[idx + 1][1] and 'str' == toks[idx + 2][0] and ')' == toks[idx + 3][1]:
			t_rel = Tags.resolve_module_path(finfo['rel_path'], toks[idx + 2][1][1:-1], repo_index['files'])
			if None is not t_rel:
				tf = repo_index['files'][t_rel]
				if idx + 5 < n and '.' == toks[idx + 4][1] and 'word' == toks[idx + 5][0]:
					mapped = tf['exports'].get(toks[idx + 5][1], toks[idx + 5][1])
					if f'{t_rel}::{mapped}' in repo_index['symbols']:
						Graph.__add_js_edge(used_by, f'{t_rel}::{mapped}', caller_key)
				elif tf['default_export'] and f"{t_rel}::{tf['default_export']}" in repo_index['symbols']:
					Graph.__add_js_edge(used_by, f"{t_rel}::{tf['default_export']}", caller_key)
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`Graph.__scan_js_file_calls()`
	@staticmethod
	def __scan_js_scope(toks: list[tuple[str, str, int]], start: int, end: int, finfo: dict, dinfo: dict, env: ScopeEnv, res: TypeResolver, repo_index: dict, caller_key: str, used_by: dict[str, set[str]]) -> None:
		loc_imp, vtypes = env.collect_scope_env(finfo, start, end, dinfo['class_name'], dinfo)
		for i in range(start, min(end, len(toks))):
			if 'word' == toks[i][0] or '.' == toks[i][1]:
				Graph.__scan_js_token_at(toks, i, finfo, dinfo['class_name'], loc_imp, vtypes, res, repo_index, caller_key, used_by)
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`Graph.__scan_js_file_calls()`
	# @used-by :meth:`Graph.__scan_js_scope()`
	@staticmethod
	def __scan_js_token_at(toks: list[tuple[str, str, int]], i: int, finfo: dict, cls_name: str | None, loc_imp: dict[str, tuple[str, str]], vtypes: dict[str, tuple], res: TypeResolver, repo_index: dict, caller_key: str, used_by: dict[str, set[str]]) -> None:
		kind, text, _ = toks[i]
		if '.' == text:
			Graph.__record_js_member_call(toks, i, finfo, cls_name, loc_imp, vtypes, res, repo_index, caller_key, used_by)
		elif 'new' == text:
			Graph.__record_js_new_expr(toks, i, finfo, loc_imp, res, repo_index, caller_key, used_by)
		elif 'require' == text:
			Graph.__scan_js_inline_require(toks, i, finfo, repo_index, caller_key, used_by)
		elif 'word' == kind:
			Graph.__record_js_word_ref(toks, i, finfo, loc_imp, res, repo_index, caller_key, used_by)
	# @used-by :func:`agent_tools.xref.js_graph.find_js_overridden_method()`
	# @used-by :meth:`Df.Harness.Xref.Js.Syncer.Syncer.__check_js_override()`
	# @used-by :meth:`Df.Harness.Xref.Js.Syncer.Syncer.__sync_js_def_edit()`
	# @used-by :meth:`Graph.__add_js_override_edges()`
	# @used-by tests/1–20/13.py::T13::t12
	@staticmethod
	def find_overridden_method(finfo: dict, dinfo: dict, repo_index: dict, *, res: TypeResolver | None=None) -> str | None:
		r: str | None = None
		if dinfo['is_method'] and 'constructor' != dinfo['name'] and dinfo['class_name']:
			cinfo = finfo['classes'].get(dinfo['class_name'])
			seen: set[tuple[str, str]] = set()
			cur_f, cur_base = (finfo, cinfo['base'] if cinfo else None)
			# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
			resolver = res if None is not res else (repo_index.get('_js_res') or (repo_index.setdefault('_js_res', TypeResolver(repo_index)) if cur_base else None))
			while cur_base and None is not resolver:
				b_ref = resolver.resolve_class(cur_base, cur_f, cur_f['imports'])
				if None is b_ref or b_ref in seen:
					break
				seen.add(b_ref)
				b_rel, b_cls = b_ref
				cand = f"{b_rel}::{b_cls}#{dinfo['name']}"
				if cand in repo_index['symbols']:
					r = cand
					break
				cur_f = repo_index['files'][b_rel]
				cur_base = cur_f['classes'][b_cls]['base']
		return r