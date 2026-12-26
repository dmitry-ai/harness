# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Xref.Js.Imports import Imports
from Df.Harness.Xref.Js.Lexer import Lexer
from Df.Harness.Xref.Js.Tags import Tags
from Df.Harness.Xref.Js.TypeResolver import TypeResolver
import re
# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
class ScopeEnv:
	__JSDOC_PARAM_RE = re.compile(r'@param\s+\{([^}]+)\}\s+(?:\[)?([A-Za-z_$][A-Za-z0-9_$]*)')
	__JSDOC_TYPE_RE = re.compile(r'@type\s+\{([^}]+)\}')
	__TS_PARAM_MODS = frozenset({'private', 'protected', 'public', 'readonly'})
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`Df.Harness.Xref.Js.Graph.Graph.__init__()`
	def __init__(self, res: TypeResolver, repo_index: dict) -> None:
		self.__res, self.__idx, self.__mutated = (res, repo_index, False)
		self.__scope_cache: dict[tuple[str, int, int], tuple[dict[str, tuple[str, str]], dict[str, tuple]]] = {}
		res.bind_scope_collector(self.collect_scope_env)
		self.__prepare()
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`Df.Harness.Xref.Js.Graph.Graph.__scan_js_file_calls()`
	# @used-by :meth:`Df.Harness.Xref.Js.Graph.Graph.__scan_js_scope()`
	# @used-by :meth:`ScopeEnv.__collect_cls_fields()`
	# @used-by :meth:`ScopeEnv.__init__()`
	# @used-by :meth:`ScopeEnv.__propagate_file_calls()`
	def collect_scope_env(self, finfo: dict, start: int, end: int, cls_name: str | None, dinfo: dict | None) -> tuple[dict[str, tuple[str, str]], dict[str, tuple]]:
		ckey = (finfo['rel_path'], start, end)
		if ckey not in self.__scope_cache:
			skips = ScopeEnv.__top_skip_spans(finfo) if None is dinfo else ()
			loc_imp = ScopeEnv.__collect_local_requires(finfo, start, end, skips)
			vtypes = dict(self.__res.top_vars.get(finfo['rel_path'], {}))
			if None is not dinfo:
				for k, v in self.__res.fn_params.get(f"{finfo['rel_path']}::{dinfo['qualname']}", {}).items():
					vtypes[k] = TypeResolver.join(vtypes.get(k, TypeResolver.EMPTY), v)
				self.__seed_jsdoc_params(finfo, dinfo, loc_imp, vtypes)
				self.__bind_param_defaults(finfo, dinfo, loc_imp, vtypes)
			self.__scan_scope_vars(finfo['tokens'], start, end, finfo, cls_name, loc_imp, vtypes, skips)
			self.__scope_cache[ckey] = (loc_imp, vtypes)
		return self.__scope_cache[ckey]
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`ScopeEnv.__propagate_new()`
	# @used-by :meth:`ScopeEnv.__propagate_token_at()`
	def __bind_call_args(self, toks: list[tuple[str, str, int]], open_p: int, close_p: int, target_skey: str, finfo: dict, cls_name: str | None, loc_imp: dict[str, tuple[str, str]], vtypes: dict[str, tuple]) -> None:
		if None is not (t_sym := self.__idx['symbols'].get(target_skey)):
			slots = ScopeEnv.__parse_param_slots(self.__idx['files'][t_sym['rel_path']]['tokens'], t_sym)
			pmap = self.__res.fn_params.setdefault(target_skey, {})
			for slot, (a_s, a_e) in zip(slots, TypeResolver.split_top_spans(toks, open_p + 1, close_p, ',')):
				aval = self.__res.eval_rhs(toks, a_s, a_e, finfo, cls_name, loc_imp, vtypes, set())
				if slot[0] and (aval[0] or aval[1]):
					self.__merge_map(pmap, slot[0], aval)
				elif aval[1]:
					for key, local in slot[1].items():
						if key in aval[1]:
							self.__merge_map(pmap, local, aval[1][key])
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`ScopeEnv.__scan_var_at()`
	def __bind_decl_var(self, toks: list[tuple[str, str, int]], i: int, lim: int, finfo: dict, cls_name: str | None, loc_imp: dict[str, tuple[str, str]], vtypes: dict[str, tuple]) -> int:
		vname, j = (toks[i + 1][1], i + 2)
		if j < lim and ':' == toks[j][1]:
			ann, j = self.__parse_ts_type(toks, j + 1, lim, finfo, loc_imp)
			if ann[0] or ann[1]:
				vtypes[vname] = TypeResolver.join(vtypes.get(vname, TypeResolver.EMPTY), ann)
		return self.__bind_var_assign(toks, vname, j + 1, lim, finfo, cls_name, loc_imp, vtypes, decl_ln=toks[i][2]) if j < lim and ScopeEnv.__is_assign_op(toks, j, lim) else max(i + 2, j)
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`ScopeEnv.__bind_param_defaults()`
	def __bind_destruct_defaults(self, toks: list[tuple[str, str, int]], open_b: int, close_b: int, finfo: dict, cls_name: str | None, loc_imp: dict[str, tuple[str, str]], vtypes: dict[str, tuple]) -> None:
		for s_i, e_i in TypeResolver.split_top_spans(toks, open_b + 1, close_b, ','):
			if s_i < e_i and 'word' == toks[s_i][0]:
				k, vname = ((s_i + 3, toks[s_i + 2][1]) if s_i + 2 < e_i and ':' == toks[s_i + 1][1] and 'word' == toks[s_i + 2][0] else (s_i + 1, toks[s_i][1]))
				if k < e_i and ScopeEnv.__is_assign_op(toks, k, e_i) and any((val := self.__res.eval_rhs(toks, k + 1, e_i, finfo, cls_name, loc_imp, vtypes, set()))):
					vtypes[vname] = TypeResolver.join(vtypes.get(vname, TypeResolver.EMPTY), val)
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`ScopeEnv.__bind_param_defaults()`
	def __bind_one_param(self, toks: list[tuple[str, str, int]], k: int, e_i: int, finfo: dict, cls_name: str | None, loc_imp: dict[str, tuple[str, str]], vtypes: dict[str, tuple]) -> None:
		pname, j = (toks[k][1], k + 2 if k + 1 < e_i and '?' == toks[k + 1][1] else k + 1)
		if j < e_i and ':' == toks[j][1]:
			ann, j = self.__parse_ts_type(toks, j + 1, e_i, finfo, loc_imp)
			if ann[0] or ann[1]:
				vtypes[pname] = TypeResolver.join(vtypes.get(pname, TypeResolver.EMPTY), ann)
		if j < e_i and ScopeEnv.__is_assign_op(toks, j, e_i) and any((val := self.__res.eval_rhs(toks, j + 1, e_i, finfo, cls_name, loc_imp, vtypes, set()))):
			vtypes[pname] = TypeResolver.join(vtypes.get(pname, TypeResolver.EMPTY), val)
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`ScopeEnv.collect_scope_env()`
	def __bind_param_defaults(self, finfo: dict, dinfo: dict, loc_imp: dict[str, tuple[str, str]], vtypes: dict[str, tuple]) -> None:
		toks = finfo['tokens']
		p_s, p_e = ScopeEnv.__param_range(toks, dinfo)
		for s_i, e_i in TypeResolver.split_top_spans(toks, p_s, p_e, ','):
			k = s_i
			while k < e_i and toks[k][1] in ScopeEnv.__TS_PARAM_MODS:
				k += 1
			if k < e_i and '{' == toks[k][1]:
				self.__bind_destruct_defaults(toks, k, min(Lexer.match_delim(toks, k, '{', '}'), e_i), finfo, dinfo['class_name'], loc_imp, vtypes)
			elif k < e_i and 'word' == toks[k][0]:
				self.__bind_one_param(toks, k, e_i, finfo, dinfo['class_name'], loc_imp, vtypes)
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`ScopeEnv.__scan_var_at()`
	def __bind_prop_assign(self, toks: list[tuple[str, str, int]], i: int, lim: int, finfo: dict, cls_name: str | None, loc_imp: dict[str, tuple[str, str]], vtypes: dict[str, tuple]) -> int:
		rhs_e = TypeResolver.stmt_end(toks, i + 4, lim, {';'})
		if any((val := self.__res.eval_rhs(toks, i + 4, rhs_e, finfo, cls_name, loc_imp, vtypes, set()))):
			vtypes[toks[i][1]] = TypeResolver.join(vtypes.get(toks[i][1], TypeResolver.EMPTY), (frozenset(), {toks[i + 2][1]: val}))
		return max(i + 4, rhs_e)
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`ScopeEnv.__bind_decl_var()`
	# @used-by :meth:`ScopeEnv.__scan_var_at()`
	def __bind_var_assign(self, toks: list[tuple[str, str, int]], name: str, rhs_s: int, lim: int, finfo: dict, cls_name: str | None, loc_imp: dict[str, tuple[str, str]], vtypes: dict[str, tuple], *, decl_ln: int | None=None) -> int:
		rhs_e = TypeResolver.stmt_end(toks, rhs_s, lim, {';'})
		val = TypeResolver.join(self.__jsdoc_var_type(finfo, decl_ln, loc_imp) if None is not decl_ln else TypeResolver.EMPTY, self.__res.eval_rhs(toks, rhs_s, rhs_e, finfo, cls_name, loc_imp, vtypes, set()))
		if val[0] or val[1]:
			vtypes[name] = TypeResolver.join(vtypes.get(name, TypeResolver.EMPTY), val)
		return max(rhs_s, rhs_e)
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`ScopeEnv.__prepare()`
	def __collect_cls_fields(self, finfo: dict) -> None:
		for dinfo in finfo['defs']:
			if dinfo['is_method'] and 'constructor' == dinfo['name'] and dinfo['class_name']:
				loc_imp, vtypes = self.collect_scope_env(finfo, dinfo['body_start'], dinfo['body_end'] + 1, dinfo['class_name'], dinfo)
				self.__scan_ctor_body(finfo['tokens'], dinfo, (finfo['rel_path'], dinfo['class_name']), finfo, loc_imp, vtypes)
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`ScopeEnv.__bind_var_assign()`
	def __jsdoc_var_type(self, finfo: dict, lineno: int, loc_imp: dict[str, tuple[str, str]]) -> tuple:
		r = TypeResolver.EMPTY
		if '@type' in finfo['source']:
			for line in finfo['lines'][max(0, lineno - 3):min(len(finfo['lines']), lineno)]:
				if None is not (m := ScopeEnv.__JSDOC_TYPE_RE.search(line)):
					r = TypeResolver.join(r, self.__resolve_jsdoc_type(m.group(1), finfo, loc_imp))
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`ScopeEnv.__bind_call_args()`
	# @used-by :meth:`ScopeEnv.__prepare()`
	# @used-by :meth:`ScopeEnv.__propagate_token_at()`
	# @used-by :meth:`ScopeEnv.__scan_ctor_body()`
	# @used-by :meth:`ScopeEnv.__scan_obj_assign()`
	def __merge_map(self, target: dict[str, tuple], key: str, val: tuple) -> None:
		prev = target.get(key, TypeResolver.EMPTY)
		nxt = TypeResolver.join(prev, val)
		if nxt != prev:
			target[key], self.__mutated = (nxt, True)
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`ScopeEnv.__bind_decl_var()`
	# @used-by :meth:`ScopeEnv.__bind_one_param()`
	def __parse_ts_type(self, toks: list[tuple[str, str, int]], start: int, lim: int, finfo: dict, loc_imp: dict[str, tuple[str, str]]) -> tuple[tuple, int]:
		end_i, r = (ScopeEnv.__ts_type_end(toks, start, lim), TypeResolver.EMPTY)
		for s_i, e_i in TypeResolver.split_top_spans(toks, start, end_i, '|'):
			if s_i < e_i and 'word' == toks[s_i][0] and toks[e_i - 1][1] not in ('[', ']'):
				c_ref = self.__res.resolve_ns_class(toks[s_i][1], toks[s_i + 2][1], finfo, loc_imp) if s_i + 2 < e_i and '.' == toks[s_i + 1][1] and 'word' == toks[s_i + 2][0] else self.__res.resolve_class(toks[s_i][1], finfo, loc_imp)
				if None is not c_ref:
					r = TypeResolver.join(r, TypeResolver.cls_type(c_ref))
		return (r, end_i)
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`ScopeEnv.__init__()`
	def __prepare(self) -> None:
		files = list(self.__idx['files'].values())
		for _ in range(2):
			self.__mutated = False
			self.__scope_cache.clear()
			self.__res.clear_return_cache()
			for finfo in files:
				tv = self.__res.top_vars.setdefault(finfo['rel_path'], {})
				self.__scan_scope_vars(finfo['tokens'], 0, len(finfo['tokens']), finfo, None, finfo['imports'], fresh := dict(tv), ScopeEnv.__top_skip_spans(finfo), top_only=True)
				for k, v in fresh.items():
					self.__merge_map(tv, k, v)
				self.__collect_cls_fields(finfo)
			for finfo in files:
				self.__propagate_file_calls(finfo)
			if not self.__mutated:
				break
		if self.__mutated:
			self.__scope_cache.clear()
			self.__res.clear_return_cache()
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`ScopeEnv.__prepare()`
	def __propagate_file_calls(self, finfo: dict) -> None:
		toks, tv = (finfo['tokens'], self.__res.top_vars.setdefault(finfo['rel_path'], {}))
		top_lets, scopes = (ScopeEnv.__collect_top_lets(finfo), [(0, len(toks), None, None, ScopeEnv.__top_skip_spans(finfo))] + [(d['body_start'], d['body_end'] + 1, d['class_name'], d, ()) for d in finfo['defs']])
		for start, end, cls_name, dinfo, skips in scopes:
			loc_imp, vtypes = self.collect_scope_env(finfo, start, end, cls_name, dinfo)
			i, lim, sp_i = (start, min(end, len(toks)), 0)
			while i < lim:
				if skips:
					nxt, sp_i = ScopeEnv.__skip_past(i, skips, sp_i)
					if nxt > i:
						i = nxt
						continue
				if 'word' == toks[i][0]:
					self.__propagate_token_at(toks, i, lim, finfo, cls_name, dinfo, loc_imp, vtypes, top_lets, tv)
				i += 1
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`ScopeEnv.__propagate_token_at()`
	def __propagate_new(self, toks: list[tuple[str, str, int]], i: int, finfo: dict, cls_name: str | None, loc_imp: dict[str, tuple[str, str]], vtypes: dict[str, tuple]) -> None:
		n = len(toks)
		if i + 2 < n and 'word' == toks[i + 1][0]:
			is_ns = i + 4 < n and '.' == toks[i + 2][1] and 'word' == toks[i + 3][0] and '(' == toks[i + 4][1]
			c_ref = self.__res.resolve_ns_class(toks[i + 1][1], toks[i + 3][1], finfo, loc_imp) if is_ns else (self.__res.resolve_class(toks[i + 1][1], finfo, loc_imp) if '(' == toks[i + 2][1] else None)
			open_p = i + 4 if is_ns else i + 2
			if None is not c_ref and open_p < n and '(' == toks[open_p][1]:
				self.__bind_call_args(toks, open_p, Lexer.match_delim(toks, open_p, '(', ')'), f'{c_ref[0]}::{c_ref[1]}#constructor', finfo, cls_name, loc_imp, vtypes)
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`ScopeEnv.__propagate_file_calls()`
	def __propagate_token_at(self, toks: list[tuple[str, str, int]], i: int, end: int, finfo: dict, cls_name: str | None, dinfo: dict | None, loc_imp: dict[str, tuple[str, str]], vtypes: dict[str, tuple], top_lets: set[str], tv: dict[str, tuple]) -> None:
		t = toks[i][1]
		if 'new' == t:
			self.__propagate_new(toks, i, finfo, cls_name, loc_imp, vtypes)
		elif i + 1 < end and '(' == toks[i + 1][1] and (t in finfo['top_names'] or t in loc_imp) and (0 == i or toks[i - 1][1] not in ('.', 'new', 'function')):
			if None is not (skey := self.__res.resolve_callable(t, finfo, loc_imp)):
				self.__bind_call_args(toks, i + 1, Lexer.match_delim(toks, i + 1, '(', ')'), skey, finfo, cls_name, loc_imp, vtypes)
		elif None is not dinfo and t in top_lets and i + 2 < end and ScopeEnv.__is_assign_op(toks, i + 1, end) and (0 == i or toks[i - 1][1] not in ('.', 'const', 'let')):
			if any((val := self.__res.eval_rhs(toks, i + 2, TypeResolver.stmt_end(toks, i + 2, end, {';'}), finfo, cls_name, loc_imp, vtypes, set()))):
				self.__merge_map(tv, t, val)
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`ScopeEnv.__jsdoc_var_type()`
	# @used-by :meth:`ScopeEnv.__seed_jsdoc_params()`
	def __resolve_jsdoc_type(self, raw: str, finfo: dict, loc_imp: dict[str, tuple[str, str]]) -> tuple:
		clean = raw.strip().lstrip('?!').split('|')[0].strip()
		c_ref = self.__res.resolve_class(clean, finfo, loc_imp) if clean.isidentifier() else None
		return TypeResolver.cls_type(c_ref) if None is not c_ref else TypeResolver.EMPTY
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`ScopeEnv.__collect_cls_fields()`
	def __scan_ctor_body(self, toks: list[tuple[str, str, int]], dinfo: dict, c_ref: tuple[str, str], finfo: dict, loc_imp: dict[str, tuple[str, str]], vtypes: dict[str, tuple]) -> None:
		cmap, i, end = (self.__res.cls_fields.setdefault(c_ref, {}), dinfo['body_start'], dinfo['body_end'])
		while i < end:
			if 'this' == toks[i][1] and i + 3 < end and '.' == toks[i + 1][1] and 'word' == toks[i + 2][0] and ScopeEnv.__is_assign_op(toks, i + 3, end):
				rhs_e = TypeResolver.stmt_end(toks, i + 4, end, {';'})
				if any((val := self.__res.eval_rhs(toks, i + 4, rhs_e, finfo, c_ref[1], loc_imp, vtypes, set()))):
					self.__merge_map(cmap, toks[i + 2][1], val)
				i = max(i + 4, rhs_e)
			elif 'Object' == toks[i][1] and i + 6 < end and '.' == toks[i + 1][1] and 'assign' == toks[i + 2][1] and '(' == toks[i + 3][1] and 'this' == toks[i + 4][1] and ',' == toks[i + 5][1] and '{' == toks[i + 6][1]:
				cb = Lexer.match_delim(toks, i + 6, '{', '}')
				self.__scan_obj_assign(toks, i + 6, cb, c_ref, finfo, loc_imp, vtypes)
				i = cb + 1
			else:
				i += 1
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`ScopeEnv.__scan_ctor_body()`
	def __scan_obj_assign(self, toks: list[tuple[str, str, int]], open_b: int, close_b: int, c_ref: tuple[str, str], finfo: dict, loc_imp: dict[str, tuple[str, str]], vtypes: dict[str, tuple]) -> None:
		cmap = self.__res.cls_fields.setdefault(c_ref, {})
		for s_i, e_i in TypeResolver.split_top_spans(toks, open_b + 1, close_b, ','):
			if s_i < e_i and 'word' == toks[s_i][0] and any((val := self.__res.eval_rhs(toks, s_i + 2, e_i, finfo, c_ref[1], loc_imp, vtypes, set()) if s_i + 2 < e_i and ':' == toks[s_i + 1][1] else vtypes.get(toks[s_i][1], TypeResolver.EMPTY))):
				self.__merge_map(cmap, toks[s_i][1], val)
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`ScopeEnv.__prepare()`
	# @used-by :meth:`ScopeEnv.collect_scope_env()`
	def __scan_scope_vars(self, toks: list[tuple[str, str, int]], start: int, end: int, finfo: dict, cls_name: str | None, loc_imp: dict[str, tuple[str, str]], vtypes: dict[str, tuple], skip_spans: tuple[tuple[int, int], ...] | list[tuple[int, int]]=(), *, top_only: bool=False) -> None:
		i, lim, sp_i = (start, min(end, len(toks)), 0)
		while i < lim:
			if skip_spans:
				nxt, sp_i = ScopeEnv.__skip_past(i, skip_spans, sp_i)
				if nxt > i:
					i = nxt
					continue
			if top_only and '{' == toks[i][1]:
				i = Lexer.match_delim(toks, i, '{', '}') + 1
			else:
				i = self.__scan_var_at(toks, i, lim, finfo, cls_name, loc_imp, vtypes) if 'word' == toks[i][0] else i + 1
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`ScopeEnv.__scan_scope_vars()`
	def __scan_var_at(self, toks: list[tuple[str, str, int]], i: int, lim: int, finfo: dict, cls_name: str | None, loc_imp: dict[str, tuple[str, str]], vtypes: dict[str, tuple]) -> int:
		t, r = (toks[i][1], i + 1)
		if t in ('const', 'let') and i + 1 < lim and 'word' == toks[i + 1][0]:
			r = self.__bind_decl_var(toks, i, lim, finfo, cls_name, loc_imp, vtypes)
		elif 'word' == toks[i][0] and i + 3 < lim and '.' == toks[i + 1][1] and 'word' == toks[i + 2][0] and ScopeEnv.__is_assign_op(toks, i + 3, lim) and 'this' != t:
			r = self.__bind_prop_assign(toks, i, lim, finfo, cls_name, loc_imp, vtypes)
		elif 'word' == toks[i][0] and i + 2 < lim and ScopeEnv.__is_assign_op(toks, i + 1, lim) and (0 == i or '.' != toks[i - 1][1]):
			r = self.__bind_var_assign(toks, t, i + 2, lim, finfo, cls_name, loc_imp, vtypes)
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`ScopeEnv.collect_scope_env()`
	def __seed_jsdoc_params(self, finfo: dict, dinfo: dict, loc_imp: dict[str, tuple[str, str]], vtypes: dict[str, tuple]) -> None:
		if '@param' in finfo['source']:
			for line in Tags(finfo['lines'], dinfo['lineno'], finfo['rel_path']).parse_jsdoc_block()['desc_lines']:
				for m in ScopeEnv.__JSDOC_PARAM_RE.finditer(line):
					if (val := self.__resolve_jsdoc_type(m.group(1), finfo, loc_imp))[0]:
						vtypes[m.group(2)] = TypeResolver.join(vtypes.get(m.group(2), TypeResolver.EMPTY), val)
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`ScopeEnv.collect_scope_env()`
	@staticmethod
	def __collect_local_requires(finfo: dict, start: int, end: int, skip_spans: tuple[tuple[int, int], ...] | list[tuple[int, int]]) -> dict[str, tuple[str, str]]:
		r, toks = (finfo['imports'], finfo['tokens'])
		if ScopeEnv.__has_require_in(finfo, start, end):
			r, i, lim, sp_i = (dict(r), start, min(end, len(toks)), 0)
			while i + 2 < lim:
				if skip_spans and (nxt := ScopeEnv.__skip_past(i, skip_spans, sp_i))[0] > i:
					i, sp_i = nxt
				elif toks[i][1] in ('const', 'let') and '{' == toks[i + 1][1]:
					i = Imports.parse_destruct_require(toks, i + 1, r)
				elif toks[i][1] in ('const', 'let') and i + 5 < lim and 'word' == toks[i + 1][0] and '=' == toks[i + 2][1] and 'require' == toks[i + 3][1] and '(' == toks[i + 4][1] and 'str' == toks[i + 5][0]:
					r[toks[i + 1][1]], i = ((Lexer.unquote(toks[i + 5][1]), '*'), i + 6)
				else:
					i += 1
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`ScopeEnv.__propagate_file_calls()`
	@staticmethod
	def __collect_top_lets(finfo: dict) -> set[str]:
		if '_top_lets' not in finfo:
			toks, lets, i, n = (finfo['tokens'], set(), 0, len(finfo['tokens']))
			while i < n and 'let' in finfo['source']:
				if '{' == toks[i][1]:
					i = Lexer.match_delim(toks, i, '{', '}') + 1
				elif 'let' == toks[i][1] and i + 1 < n and 'word' == toks[i + 1][0]:
					lets.add(toks[i + 1][1])
					i += 2
				else:
					i += 1
			finfo['_top_lets'] = lets
		return finfo['_top_lets']
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`ScopeEnv.__collect_local_requires()`
	@staticmethod
	def __has_require_in(finfo: dict, start: int, end: int) -> bool:
		if '_req_pos' not in finfo:
			finfo['_req_pos'] = [k for k, tk in enumerate(finfo['tokens']) if 'require' == tk[1]] if 'require' in finfo['source'] else []
		return any((start <= p < end for p in finfo['_req_pos']))
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`ScopeEnv.__bind_decl_var()`
	# @used-by :meth:`ScopeEnv.__bind_destruct_defaults()`
	# @used-by :meth:`ScopeEnv.__bind_one_param()`
	# @used-by :meth:`ScopeEnv.__propagate_token_at()`
	# @used-by :meth:`ScopeEnv.__scan_ctor_body()`
	# @used-by :meth:`ScopeEnv.__scan_var_at()`
	@staticmethod
	def __is_assign_op(toks: list[tuple[str, str, int]], idx: int, lim: int) -> bool:
		prev = toks[idx - 1][1] if 0 < idx else ''
		nxt = toks[idx + 1][1] if idx + 1 < len(toks) else ''
		return idx < lim and '=' == toks[idx][1] and '=' != nxt and prev not in ('=', '!', '<', '>', '+', '-', '*', '/', '%', '&', '|', '^', '?')
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`ScopeEnv.__bind_param_defaults()`
	# @used-by :meth:`ScopeEnv.__parse_param_slots()`
	# @used-by :meth:`ScopeEnv.__top_skip_spans()`
	@staticmethod
	def __param_range(toks: list[tuple[str, str, int]], dinfo: dict) -> tuple[int, int]:
		j, r = (dinfo['body_start'] - 1, (0, 0))
		while 0 <= j and toks[j][2] >= dinfo['lineno']:
			if ')' == toks[j][1]:
				r = (op + 1, j) if 0 <= (op := TypeResolver.match_open_back(toks, j, '(', ')')) else (0, 0)
				break
			j -= 1
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`ScopeEnv.__bind_call_args()`
	@staticmethod
	def __parse_param_slots(toks: list[tuple[str, str, int]], dinfo: dict) -> list[tuple[str | None, dict[str, str]]]:
		p_s, p_e = ScopeEnv.__param_range(toks, dinfo)
		slots: list[tuple[str | None, dict[str, str]]] = []
		for s_i, e_i in TypeResolver.split_top_spans(toks, p_s, p_e, ','):
			k = s_i
			while k < e_i and toks[k][1] in ScopeEnv.__TS_PARAM_MODS:
				k += 1
			if k < e_i and '{' == toks[k][1]:
				cb = Lexer.match_delim(toks, k, '{', '}')
				slots.append((None, {toks[ks][1]: toks[ks + 2][1] if ks + 2 < ke and ':' == toks[ks + 1][1] and 'word' == toks[ks + 2][0] else toks[ks][1] for ks, ke in TypeResolver.split_top_spans(toks, k + 1, min(cb, e_i), ',') if ks < ke and 'word' == toks[ks][0]}))
			else:
				slots.append((toks[k][1], {}) if k < e_i and 'word' == toks[k][0] else (None, {}))
		return slots
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`ScopeEnv.__collect_local_requires()`
	# @used-by :meth:`ScopeEnv.__propagate_file_calls()`
	# @used-by :meth:`ScopeEnv.__scan_scope_vars()`
	@staticmethod
	def __skip_past(i: int, spans: tuple[tuple[int, int], ...] | list[tuple[int, int]], sp_i: int) -> tuple[int, int]:
		while sp_i < len(spans) and spans[sp_i][1] < i:
			sp_i += 1
		return (spans[sp_i][1] + 1, sp_i) if sp_i < len(spans) and spans[sp_i][0] <= i else (i, sp_i)
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`ScopeEnv.__prepare()`
	# @used-by :meth:`ScopeEnv.__propagate_file_calls()`
	# @used-by :meth:`ScopeEnv.collect_scope_env()`
	@staticmethod
	def __top_skip_spans(finfo: dict) -> list[tuple[int, int]]:
		if '_top_skip' not in finfo:
			merged: list[tuple[int, int]] = []
			for s, e in sorted([((p_s - 1 if None is d['class_name'] and 0 < (p_s := ScopeEnv.__param_range(finfo['tokens'], d)[0]) else d['body_start']), d['body_end']) for d in finfo['defs']] + [(c['body_start'], c['body_end']) for c in finfo['classes'].values()] + list(finfo['export_spans'])):
				if merged and s <= merged[-1][1] + 1:
					merged[-1] = (merged[-1][0], max(merged[-1][1], e))
				else:
					merged.append((s, e))
			finfo['_top_skip'] = merged
		return finfo['_top_skip']
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`ScopeEnv.__parse_ts_type()`
	@staticmethod
	def __ts_type_end(toks: list[tuple[str, str, int]], start: int, lim: int) -> int:
		depth, j = (0, start)
		while j < lim:
			t = toks[j][1]
			if 0 == depth and (t in ('=', ';', ',', ')', '}', '{') or (j > start and toks[j][2] > toks[j - 1][2] and toks[j - 1][1] not in ('|', '&', '<', ',', '.') and t not in ('|', '&', '>'))):
				break
			depth += 1 if t in ('(', '[', '{', '<') else (-1 if t in (')', ']', '}', '>') and 0 < depth else 0)
			j += 1
		return j