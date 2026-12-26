# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable
from Df.Harness.Xref.Js.Lexer import Lexer
from Df.Harness.Xref.Js.Tags import Tags
# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
class TypeResolver:
	EMPTY: tuple[frozenset[tuple[str, str]], dict[str, tuple]] = (frozenset(), {})
	__CTRL_WORDS = frozenset({'catch', 'for', 'if', 'switch', 'while', 'with'})
	__NON_CALL_KW = frozenset({'await', 'case', 'delete', 'else', 'return', 'throw', 'typeof', 'void', 'yield'})
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`Df.Harness.Xref.Js.Graph.Graph.__init__()`
	# @used-by :meth:`Df.Harness.Xref.Js.Graph.Graph.__link_js_class_member()`
	# @used-by :meth:`Df.Harness.Xref.Js.Graph.Graph.find_overridden_method()`
	def __init__(self, repo_index: dict) -> None:
		self.__idx = repo_index
		self.cls_fields: dict[tuple[str, str], dict[str, tuple]] = {}
		self.fn_params: dict[str, dict[str, tuple]] = {}
		self.top_vars: dict[str, dict[str, tuple]] = {}
		self.__ret_cache: dict[str, tuple] = {}
		self.__ret_active: set[str] = set()
		self.__reexports: dict[str, dict[str, tuple[str, str]]] = {}
		self.__collect_env: Callable[..., tuple[dict[str, tuple[str, str]], dict[str, tuple]]] | None = None
		for finfo in repo_index['files'].values():
			self.__index_reexports(finfo)
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__init__()`
	def bind_scope_collector(self, fn: Callable[..., tuple[dict[str, tuple[str, str]], dict[str, tuple]]]) -> None:
		self.__collect_env = fn
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__prepare()`
	def clear_return_cache(self) -> None:
		self.__ret_cache.clear()
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__bind_call_args()`
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__bind_destruct_defaults()`
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__bind_one_param()`
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__bind_prop_assign()`
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__bind_var_assign()`
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__propagate_token_at()`
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__scan_ctor_body()`
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__scan_obj_assign()`
	# @used-by :meth:`TypeResolver.__eval_chain_end()`
	# @used-by :meth:`TypeResolver.__eval_obj_literal()`
	# @used-by :meth:`TypeResolver.__infer_def_return()`
	def eval_rhs(self, toks: list[tuple[str, str, int]], start: int, end: int, finfo: dict, cls_name: str | None, loc_imp: dict[str, tuple[str, str]], vtypes: dict[str, tuple], seen: set[int]) -> tuple:
		s, e = TypeResolver.__unwrap_rhs(toks, start, end)
		branches = TypeResolver.split_rhs_branches(toks, s, e)
		if 1 < len(branches):
			r = TypeResolver.EMPTY
			for bs, be in branches:
				r = TypeResolver.join(r, self.eval_rhs(toks, bs, be, finfo, cls_name, loc_imp, vtypes, seen))
		else:
			r = self.__eval_single_rhs(toks, s, e, finfo, cls_name, loc_imp, vtypes, seen) if s < e else TypeResolver.EMPTY
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`Df.Harness.Xref.Js.Graph.Graph.__record_js_word_ref()`
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__propagate_token_at()`
	# @used-by :meth:`TypeResolver.__eval_call_or_new()`
	def resolve_callable(self, name: str, finfo: dict, loc_imp: dict[str, tuple[str, str]]) -> str | None:
		rel = finfo['rel_path']
		hit = None if f'{rel}::{name}' in self.__idx['symbols'] or name not in loc_imp else self.__resolve_import_target(rel, loc_imp[name][0], loc_imp[name][1], False)
		return f'{rel}::{name}' if f'{rel}::{name}' in self.__idx['symbols'] else (f'{hit[0]}::{hit[1]}' if None is not hit else None)
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`Df.Harness.Xref.Js.Graph.Graph.__link_js_class_member()`
	# @used-by :meth:`Df.Harness.Xref.Js.Graph.Graph.__link_js_super()`
	# @used-by :meth:`Df.Harness.Xref.Js.Graph.Graph.__record_imported_member_call()`
	# @used-by :meth:`Df.Harness.Xref.Js.Graph.Graph.__record_js_new_expr()`
	# @used-by :meth:`Df.Harness.Xref.Js.Graph.Graph.find_overridden_method()`
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__parse_ts_type()`
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__propagate_new()`
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__resolve_jsdoc_type()`
	# @used-by :meth:`TypeResolver.__eval_call_or_new()`
	# @used-by :meth:`TypeResolver.__eval_member_call_ret()`
	# @used-by :meth:`TypeResolver.__eval_single_rhs()`
	# @used-by :meth:`TypeResolver.__lookup_cls_field()`
	def resolve_class(self, raw_name: str, finfo: dict, loc_imp: dict[str, tuple[str, str]]) -> tuple[str, str] | None:
		rel = finfo['rel_path']
		return (rel, raw_name) if raw_name in finfo['classes'] else (self.__resolve_import_target(rel, loc_imp[raw_name][0], loc_imp[raw_name][1], True) if raw_name in loc_imp else None)
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`Df.Harness.Xref.Js.Graph.Graph.__record_imported_member_call()`
	# @used-by :meth:`TypeResolver.__eval_member_call_ret()`
	def resolve_ns_callable(self, ns: str, prop: str, finfo: dict, loc_imp: dict[str, tuple[str, str]]) -> str | None:
		hit = self.__resolve_import_target(finfo['rel_path'], loc_imp[ns][0], prop, False) if ns in loc_imp and loc_imp[ns][1] in ('*', 'default') else None
		return f'{hit[0]}::{hit[1]}' if None is not hit else None
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`Df.Harness.Xref.Js.Graph.Graph.__record_js_new_expr()`
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__parse_ts_type()`
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__propagate_new()`
	# @used-by :meth:`TypeResolver.__eval_call_or_new()`
	# @used-by :meth:`TypeResolver.__eval_single_rhs()`
	def resolve_ns_class(self, ns: str, prop: str, finfo: dict, loc_imp: dict[str, tuple[str, str]]) -> tuple[str, str] | None:
		return self.__resolve_import_target(finfo['rel_path'], loc_imp[ns][0], prop, True) if ns in loc_imp else None
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`Df.Harness.Xref.Js.Graph.Graph.__record_js_member_call()`
	# @used-by :meth:`TypeResolver.__eval_member_call_ret()`
	# @used-by :meth:`TypeResolver.__eval_word_end()`
	def resolve_receiver(self, toks: list[tuple[str, str, int]], dot_i: int, finfo: dict, cls_name: str | None, loc_imp: dict[str, tuple[str, str]], vtypes: dict[str, tuple], *, seen: set[int] | None=None) -> tuple:
		return self.__eval_chain_end(toks, dot_i - 2 if 1 < dot_i and '?' == toks[dot_i - 1][1] else dot_i - 1, finfo, cls_name, loc_imp, vtypes, seen if None is not seen else set())
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.__eval_call_or_new()`
	# @used-by :meth:`TypeResolver.__eval_member_call_ret()`
	# @used-by :meth:`TypeResolver.__lookup_cls_field()`
	def resolve_return(self, sym_key: str) -> tuple:
		if sym_key not in self.__ret_cache and sym_key not in self.__ret_active and sym_key in self.__idx['symbols']:
			self.__ret_active.add(sym_key)
			self.__ret_cache[sym_key] = self.__infer_def_return(sym_key)
			self.__ret_active.discard(sym_key)
		return self.__ret_cache.get(sym_key, TypeResolver.EMPTY)
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.__eval_chain_end()`
	def __eval_call_or_new(self, toks: list[tuple[str, str, int]], open_p: int, finfo: dict, cls_name: str | None, loc_imp: dict[str, tuple[str, str]], vtypes: dict[str, tuple], seen: set[int]) -> tuple:
		r = TypeResolver.EMPTY
		if 1 < open_p and 'word' == toks[open_p - 1][0] and 'new' == toks[open_p - 2][1]:
			c_ref = self.resolve_class(toks[open_p - 1][1], finfo, loc_imp)
			r = TypeResolver.cls_type(c_ref) if None is not c_ref else TypeResolver.EMPTY
		elif 3 < open_p and 'word' == toks[open_p - 1][0] and '.' == toks[open_p - 2][1] and 'word' == toks[open_p - 3][0] and 'new' == toks[open_p - 4][1]:
			c_ref = self.resolve_ns_class(toks[open_p - 3][1], toks[open_p - 1][1], finfo, loc_imp)
			r = TypeResolver.cls_type(c_ref) if None is not c_ref else TypeResolver.EMPTY
		elif 0 < open_p and 'word' == toks[open_p - 1][0]:
			mname = toks[open_p - 1][1]
			r = self.__eval_member_call_ret(toks, open_p - 2, mname, finfo, cls_name, loc_imp, vtypes, seen) if 1 < open_p and '.' == toks[open_p - 2][1] else (self.resolve_return(skey) if None is not (skey := self.resolve_callable(mname, finfo, loc_imp)) else TypeResolver.EMPTY)
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.__eval_single_rhs()`
	# @used-by :meth:`TypeResolver.resolve_receiver()`
	def __eval_chain_end(self, toks: list[tuple[str, str, int]], end_i: int, finfo: dict, cls_name: str | None, loc_imp: dict[str, tuple[str, str]], vtypes: dict[str, tuple], seen: set[int]) -> tuple:
		r = TypeResolver.EMPTY
		if 0 <= end_i < len(toks) and end_i not in seen:
			seen.add(end_i)
			if ')' == toks[end_i][1] and 0 <= (open_p := TypeResolver.match_open_back(toks, end_i, '(', ')')):
				r = self.__eval_call_or_new(toks, open_p, finfo, cls_name, loc_imp, vtypes, seen) if 0 < open_p and 'word' == toks[open_p - 1][0] and toks[open_p - 1][1] not in TypeResolver.__NON_CALL_KW else self.eval_rhs(toks, open_p + 1, end_i, finfo, cls_name, loc_imp, vtypes, seen)
			elif 'word' == toks[end_i][0]:
				r = self.__eval_word_end(toks, end_i, finfo, cls_name, loc_imp, vtypes, seen)
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.__eval_call_or_new()`
	def __eval_member_call_ret(self, toks: list[tuple[str, str, int]], dot_i: int, mname: str, finfo: dict, cls_name: str | None, loc_imp: dict[str, tuple[str, str]], vtypes: dict[str, tuple], seen: set[int]) -> tuple:
		recv_t = self.resolve_receiver(toks, dot_i, finfo, cls_name, loc_imp, vtypes, seen=seen)
		c_refs, r = (set(recv_t[0]), TypeResolver.EMPTY)
		if not c_refs and 0 < dot_i and 'word' == toks[dot_i - 1][0] and (2 > dot_i or '.' != toks[dot_i - 2][1]):
			if None is not (static_cls := self.resolve_class(toks[dot_i - 1][1], finfo, loc_imp)):
				c_refs.add(static_cls)
			elif None is not (ns_skey := self.resolve_ns_callable(toks[dot_i - 1][1], mname, finfo, loc_imp)):
				r = self.resolve_return(ns_skey)
		for c_ref in c_refs:
			if f'{c_ref[0]}::{c_ref[1]}#{mname}' in self.__idx['symbols']:
				r = TypeResolver.join(r, self.resolve_return(f'{c_ref[0]}::{c_ref[1]}#{mname}'))
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.__eval_single_rhs()`
	def __eval_obj_literal(self, toks: list[tuple[str, str, int]], open_b: int, close_b: int, finfo: dict, cls_name: str | None, loc_imp: dict[str, tuple[str, str]], vtypes: dict[str, tuple], seen: set[int]) -> tuple:
		fields: dict[str, tuple] = {}
		for s_i, e_i in TypeResolver.split_top_spans(toks, open_b + 1, close_b, ','):
			if s_i < e_i and 'word' == toks[s_i][0]:
				key = toks[s_i][1]
				val = self.eval_rhs(toks, s_i + 2, e_i, finfo, cls_name, loc_imp, vtypes, seen) if s_i + 2 < e_i and ':' == toks[s_i + 1][1] else vtypes.get(key, TypeResolver.EMPTY)
				if val[0] or val[1]:
					fields[key] = TypeResolver.join(fields.get(key, TypeResolver.EMPTY), val)
		return (frozenset(), fields) if fields else TypeResolver.EMPTY
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.eval_rhs()`
	def __eval_single_rhs(self, toks: list[tuple[str, str, int]], s: int, e: int, finfo: dict, cls_name: str | None, loc_imp: dict[str, tuple[str, str]], vtypes: dict[str, tuple], seen: set[int]) -> tuple:
		if toks[s][1] in ('class', 'function') or (0 < s and -1 != (ai := Lexer.find_arrow_after_eq(toks, s - 1)) and ai < e):
			r = TypeResolver.EMPTY
		elif '{' == toks[s][1] and Lexer.match_delim(toks, s, '{', '}') == e - 1:
			r = self.__eval_obj_literal(toks, s, e - 1, finfo, cls_name, loc_imp, vtypes, seen)
		elif 'new' == toks[s][1] and ((e == s + 2 and 'word' == toks[s + 1][0]) or (e == s + 4 and 'word' == toks[s + 1][0] and '.' == toks[s + 2][1] and 'word' == toks[s + 3][0])):
			c_ref = self.resolve_ns_class(toks[s + 1][1], toks[s + 3][1], finfo, loc_imp) if e == s + 4 else self.resolve_class(toks[s + 1][1], finfo, loc_imp)
			r = TypeResolver.cls_type(c_ref) if None is not c_ref else TypeResolver.EMPTY
		else:
			r = self.__eval_chain_end(toks, e - 1, finfo, cls_name, loc_imp, vtypes, seen)
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.__eval_chain_end()`
	def __eval_word_end(self, toks: list[tuple[str, str, int]], end_i: int, finfo: dict, cls_name: str | None, loc_imp: dict[str, tuple[str, str]], vtypes: dict[str, tuple], seen: set[int]) -> tuple:
		if 1 < end_i and '.' == toks[end_i - 1][1] and (2 > end_i or '.' != toks[end_i - 2][1]):
			r = self.__lookup_prop(self.resolve_receiver(toks, end_i - 1, finfo, cls_name, loc_imp, vtypes, seen=seen), toks[end_i][1], set())
		else:
			r = TypeResolver.cls_type((finfo['rel_path'], cls_name)) if 'this' == toks[end_i][1] and None is not cls_name else vtypes.get(toks[end_i][1], TypeResolver.EMPTY)
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.__init__()`
	def __index_reexports(self, finfo: dict) -> None:
		toks, reexp, i, n = (finfo['tokens'], self.__reexports.setdefault(finfo['rel_path'], {}), 0, len(finfo['tokens']))
		while i < n:
			if 'export' == toks[i][1] and i + 1 < n and '{' == toks[i + 1][1]:
				i = TypeResolver.__parse_esm_reexport(toks, i + 1, reexp)
			elif 'for' == toks[i][1] and i + 7 < n and '(' == toks[i + 1][1] and toks[i + 2][1] in ('const', 'let') and 'word' == toks[i + 3][0] and 'of' == toks[i + 4][1] and '[' == toks[i + 5][1]:
				i = TypeResolver.__parse_lazy_reexport(toks, i, reexp)
			else:
				i = (Lexer.match_delim(toks, i, '{', '}') + 1) if '{' == toks[i][1] else i + 1
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.resolve_return()`
	def __infer_def_return(self, sym_key: str) -> tuple:
		sym = self.__idx['symbols'][sym_key]
		finfo = self.__idx['files'][sym['rel_path']]
		toks, b_s, b_e = (finfo['tokens'], sym['body_start'], sym['body_end'])
		loc_imp, vtypes = self.__collect_env(finfo, b_s, b_e + 1, sym['class_name'], sym) if None is not self.__collect_env else (finfo['imports'], {})
		if b_s < len(toks) and '{' != toks[b_s][1]:
			re_i = TypeResolver.stmt_end(toks, b_s, min(b_e + 1, len(toks)), {';', '}'})
			r = self.eval_rhs(toks, b_s, re_i, finfo, sym['class_name'], loc_imp, vtypes, set())
		else:
			r, i = (TypeResolver.EMPTY, b_s + 1)
			while i < b_e:
				if 'return' == toks[i][1] and i + 1 < b_e and toks[i + 1][2] == toks[i][2]:
					re_i = TypeResolver.stmt_end(toks, i + 1, b_e, {';', '}'})
					r = TypeResolver.join(r, self.eval_rhs(toks, i + 1, re_i, finfo, sym['class_name'], loc_imp, vtypes, set()))
					i = max(i + 1, re_i)
				else:
					nxt = TypeResolver.skip_nested_body(toks, i, b_e)
					i = max(i + 1, nxt) if -1 != nxt else i + 1
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.__lookup_prop()`
	def __lookup_cls_field(self, c_ref: tuple[str, str], prop: str, seen: set[tuple[str, str]]) -> tuple:
		r = TypeResolver.EMPTY
		if c_ref not in seen:
			seen.add(c_ref)
			r = self.cls_fields.get(c_ref, {}).get(prop, TypeResolver.EMPTY)
			if not (r[0] or r[1]) and f'{c_ref[0]}::{c_ref[1]}#{prop}' in self.__idx['symbols']:
				r = self.resolve_return(f'{c_ref[0]}::{c_ref[1]}#{prop}')
			if not (r[0] or r[1]):
				cf = self.__idx['files'].get(c_ref[0])
				cinfo = cf['classes'].get(c_ref[1]) if cf else None
				if None is not cinfo and cinfo['base'] and None is not (b_ref := self.resolve_class(cinfo['base'], cf, cf['imports'])):
					r = self.__lookup_cls_field(b_ref, prop, seen)
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.__eval_word_end()`
	def __lookup_prop(self, recv_t: tuple, prop: str, seen: set[tuple[str, str]]) -> tuple:
		r = recv_t[1].get(prop, TypeResolver.EMPTY)
		for c_ref in recv_t[0]:
			r = TypeResolver.join(r, self.__lookup_cls_field(c_ref, prop, seen))
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.resolve_callable()`
	# @used-by :meth:`TypeResolver.resolve_class()`
	# @used-by :meth:`TypeResolver.resolve_ns_callable()`
	# @used-by :meth:`TypeResolver.resolve_ns_class()`
	def __resolve_import_target(self, from_rel: str, spec: str, orig: str, want_class: bool) -> tuple[str, str] | None:
		cur_rel, cur_orig, seen, r = (Tags.resolve_module_path(from_rel, spec, self.__idx['files']), orig, set(), None)
		while None is not cur_rel and (cur_rel, cur_orig) not in seen and 6 > len(seen):
			seen.add((cur_rel, cur_orig))
			tf = self.__idx['files'].get(cur_rel)
			if None is tf:
				break
			mapped = tf['default_export'] if cur_orig in ('default', '*') else tf['exports'].get(cur_orig, cur_orig)
			if mapped and ((mapped in tf['classes']) if want_class else (f'{cur_rel}::{mapped}' in self.__idx['symbols'])):
				r = (cur_rel, mapped)
				break
			reexp = self.__reexports.get(cur_rel, {}).get(cur_orig) or (tf['imports'].get(mapped) if mapped else None)
			if None is reexp:
				break
			cur_rel, cur_orig = (Tags.resolve_module_path(cur_rel, reexp[0], self.__idx['files']), reexp[1])
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.__index_reexports()`
	@staticmethod
	def __parse_esm_reexport(toks: list[tuple[str, str, int]], open_b: int, reexp: dict[str, tuple[str, str]]) -> int:
		cb, n = (Lexer.match_delim(toks, open_b, '{', '}'), len(toks))
		r = cb + 1
		if cb + 2 < n and 'from' == toks[cb + 1][1] and 'str' == toks[cb + 2][0]:
			spec, r = (Lexer.unquote(toks[cb + 2][1]), cb + 3)
			for s_i, e_i in TypeResolver.split_top_spans(toks, open_b + 1, cb, ','):
				if s_i < e_i and 'word' == toks[s_i][0]:
					alias = toks[s_i + 2][1] if s_i + 2 < e_i and 'as' == toks[s_i + 1][1] and 'word' == toks[s_i + 2][0] else toks[s_i][1]
					reexp[alias] = (spec, toks[s_i][1])
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.__index_reexports()`
	@staticmethod
	def __parse_lazy_reexport(toks: list[tuple[str, str, int]], idx: int, reexp: dict[str, tuple[str, str]]) -> int:
		vname, arr_e, cp, n = (toks[idx + 3][1], Lexer.match_delim(toks, idx + 5, '[', ']'), Lexer.match_delim(toks, idx + 1, '(', ')'), len(toks))
		r = cp + 1
		if cp + 1 < n and '{' == toks[cp + 1][1]:
			be = Lexer.match_delim(toks, cp + 1, '{', '}')
			names = [Lexer.unquote(toks[j][1]) for j in range(idx + 6, arr_e) if 'str' == toks[j][0] and Lexer.unquote(toks[j][1]).isidentifier()]
			for k in range(cp + 2, max(cp + 2, be - 5)):
				if 'require' == toks[k][1] and '(' == toks[k + 1][1] and 'str' == toks[k + 2][0] and ')' == toks[k + 3][1] and '[' == toks[k + 4][1] and vname == toks[k + 5][1]:
					reexp.update({nm: (Lexer.unquote(toks[k + 2][1]), nm) for nm in names})
					break
			r = be + 1
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.eval_rhs()`
	@staticmethod
	def __unwrap_rhs(toks: list[tuple[str, str, int]], start: int, end: int) -> tuple[int, int]:
		s, e = (start + 1 if start < end and 'await' == toks[start][1] else start, end)
		while s + 1 < e and '(' == toks[s][1] and Lexer.match_delim(toks, s, '(', ')') == e - 1:
			s, e = (s + 1, e - 1)
		return (s, e)
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__parse_ts_type()`
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__resolve_jsdoc_type()`
	# @used-by :meth:`TypeResolver.__eval_call_or_new()`
	# @used-by :meth:`TypeResolver.__eval_single_rhs()`
	# @used-by :meth:`TypeResolver.__eval_word_end()`
	@staticmethod
	def cls_type(c_ref: tuple[str, str]) -> tuple:
		return (frozenset((c_ref,)), {})
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__bind_decl_var()`
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__bind_destruct_defaults()`
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__bind_one_param()`
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__bind_prop_assign()`
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__bind_var_assign()`
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__jsdoc_var_type()`
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__merge_map()`
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__parse_ts_type()`
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__seed_jsdoc_params()`
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.collect_scope_env()`
	# @used-by :meth:`TypeResolver.__eval_member_call_ret()`
	# @used-by :meth:`TypeResolver.__eval_obj_literal()`
	# @used-by :meth:`TypeResolver.__infer_def_return()`
	# @used-by :meth:`TypeResolver.__lookup_prop()`
	# @used-by :meth:`TypeResolver.eval_rhs()`
	@staticmethod
	def join(a: tuple, b: tuple) -> tuple:
		if not (a[0] or a[1]):
			r = b
		elif not (b[0] or b[1]):
			r = a
		else:
			r = (a[0] | b[0], {k: TypeResolver.join(a[1][k], b[1][k]) if k in a[1] and k in b[1] else (b[1][k] if k in b[1] else a[1][k]) for k in a[1].keys() | b[1].keys()})
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__param_range()`
	# @used-by :meth:`TypeResolver.__eval_chain_end()`
	@staticmethod
	def match_open_back(toks: list[tuple[str, str, int]], close_i: int, open_ch: str, close_ch: str) -> int:
		depth, j, r = (0, close_i, -1)
		while 0 <= j:
			depth += 1 if close_ch == toks[j][1] else (-1 if open_ch == toks[j][1] else 0)
			if 0 == depth:
				r = j
				break
			j -= 1
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.__infer_def_return()`
	@staticmethod
	def skip_nested_body(toks: list[tuple[str, str, int]], i: int, lim: int) -> int:
		t, r = (toks[i][1], -1)
		if '=>' == t:
			r = (Lexer.match_delim(toks, i + 1, '{', '}') + 1) if i + 1 < lim and '{' == toks[i + 1][1] else TypeResolver.stmt_end(toks, i + 1, lim, {',', ';', ')', '}', ']'})
		elif t in ('class', 'function') and (0 == i or '.' != toks[i - 1][1]) and (i + 1 >= lim or ':' != toks[i + 1][1]):
			j = Lexer.skip_ts_type_until(toks, i + 1, {'{'})
			r = Lexer.match_delim(toks, j, '{', '}') + 1 if j < lim else lim
		elif 'word' == toks[i][0] and t not in TypeResolver.__CTRL_WORDS and i + 1 < lim and '(' == toks[i + 1][1] and 0 < i and toks[i - 1][1] in ('{', ',', ';', 'async', 'get', 'set'):
			p_e = Lexer.match_delim(toks, i + 1, '(', ')')
			r = (Lexer.match_delim(toks, p_e + 1, '{', '}') + 1) if p_e + 1 < lim and '{' == toks[p_e + 1][1] else -1
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.eval_rhs()`
	@staticmethod
	def split_rhs_branches(toks: list[tuple[str, str, int]], start: int, end: int) -> list[tuple[int, int]]:
		depth, i, cur, base, out = (0, start, start, 0, [])
		while i < end:
			t = toks[i][1]
			if 0 == depth and i + 1 < end and (('|' == t and '|' == toks[i + 1][1]) or ('?' == t and '?' == toks[i + 1][1])):
				out.append((cur, i))
				cur, i = (i + 2, i + 2)
			elif 0 == depth and '?' == t and (i + 1 >= end or toks[i + 1][1] not in ('.', '?')):
				del out[base:]
				cur, i = (i + 1, i + 1)
			elif 0 == depth and ':' == t:
				out.append((cur, i))
				base, cur, i = (len(out), i + 1, i + 1)
			else:
				depth += 1 if t in ('(', '[', '{') else (-1 if t in (')', ']', '}') and 0 < depth else 0)
				i += 1
		out.append((cur, end))
		return out
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__bind_call_args()`
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__bind_destruct_defaults()`
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__bind_param_defaults()`
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__parse_param_slots()`
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__parse_ts_type()`
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__scan_obj_assign()`
	# @used-by :meth:`TypeResolver.__eval_obj_literal()`
	# @used-by :meth:`TypeResolver.__parse_esm_reexport()`
	@staticmethod
	def split_top_spans(toks: list[tuple[str, str, int]], start: int, end: int, sep: str) -> list[tuple[int, int]]:
		depth, i, cur, out = (0, start, start, [])
		while i < end:
			t = toks[i][1]
			if 0 == depth and sep == t:
				if cur < i:
					out.append((cur, i))
				cur = i + 1
			else:
				depth += 1 if t in ('(', '[', '{') else (-1 if t in (')', ']', '}') and 0 < depth else 0)
			i += 1
		return out + ([(cur, end)] if cur < end else [])
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__bind_prop_assign()`
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__bind_var_assign()`
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__propagate_token_at()`
	# @used-by :meth:`Df.Harness.Xref.Js.ScopeEnv.ScopeEnv.__scan_ctor_body()`
	# @used-by :meth:`TypeResolver.__infer_def_return()`
	# @used-by :meth:`TypeResolver.skip_nested_body()`
	@staticmethod
	def stmt_end(toks: list[tuple[str, str, int]], start: int, end: int, stops: set[str]) -> int:
		depth, i, use_asi = (0, start, ';' in stops)
		while i < end:
			t = toks[i][1]
			if 0 == depth and ((t in stops or t in (')', ']', '}')) or (use_asi and i > start and toks[i][2] > toks[i - 1][2] and toks[i - 1][1] not in Lexer.ASI_PREV and t not in Lexer.ASI_NEXT)):
				break
			depth += 1 if t in ('(', '[', '{') else (-1 if t in (')', ']', '}') and 0 < depth else 0)
			i += 1
		return i