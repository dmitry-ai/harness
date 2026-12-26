# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Xref.Java.Lexer import Lexer
# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
class TypeResolver:
	__CAST_BAD_NEXT = frozenset({'.', ';', ',', ')', ']', '}', '+', '*', '/', '%', '&', '|', '^', '=', '!', '<', '>', '?', ':'})
	__NON_CALL_KW = frozenset({'assert', 'case', 'else', 'new', 'return', 'throw', 'yield'})
	__NON_TYPE_TOKS = frozenset({';', '{', '}', '(', ')', '=', '+', '-', '*', '/', '%', '&', '|', '!', '^', ':'})
	__NO_TYPE_KW = frozenset({'case', 'else', 'import', 'new', 'package', 'return', 'throw', 'var'})
	__OPT_UNWRAP = frozenset({'get', 'orElse', 'orElseGet', 'orElseThrow'})
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`Df.Harness.Xref.Java.Graph.Graph.__init__()`
	# @used-by :meth:`Df.Harness.Xref.Java.Graph.Graph.find_overridden_method()`
	def __init__(self, repo_index: dict) -> None:
		self.__idx = repo_index
		self.__type_cache: dict[tuple[str, str | None, str], str | None] = {}
		self.__type_methods: dict[tuple[str, str], list[dict]] = {}
		for sinfo in repo_index['symbols'].values():
			self.__type_methods.setdefault((sinfo['type_fqn'], sinfo['name']), []).append(sinfo)
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`Df.Harness.Xref.Java.Graph.Graph.__scan_java_file()`
	def collect_var_types(self, toks: list[tuple[str, str, int]], start: int, end: int, finfo: dict, dinfo: dict, base_vtypes: dict[str, tuple[str | None, str | None]] | None=None) -> dict[str, tuple[str | None, str | None]]:
		vtypes = dict(base_vtypes) if None is not base_vtypes else {}
		i, tfqn = (start, dinfo['type_fqn'])
		while i < end:
			if 'var' == toks[i][1] and i + 3 < end and 'word' == toks[i + 1][0] and '=' == toks[i + 2][1]:
				i = self.__bind_var_decl(toks, i, end, finfo, dinfo, vtypes)
			else:
				i = self.__bind_typed_decl(toks, i, end, finfo, tfqn, vtypes)
		return vtypes
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`Df.Harness.Xref.Java.Graph.Graph.__link_java_method()`
	# @used-by :meth:`Df.Harness.Xref.Java.Graph.Graph.find_overridden_method()`
	# @used-by :meth:`TypeResolver.__matching_return_on_type()`
	def matching_methods(self, type_fqn: str, mname: str, arg_count: int | None) -> list[str]:
		return [s['symbol_key'] for s in self.__type_methods.get((type_fqn, mname), ()) if None is arg_count or s['param_count'] == arg_count or (s['is_varargs'] and arg_count >= s['param_count'] - 1)]
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`Df.Harness.Xref.Java.Graph.Graph.__record_java_call()`
	def resolve_ctor_call(self, toks: list[tuple[str, str, int]], name_i: int, finfo: dict, current_type_fqn: str | None) -> str | None:
		s_i, dotted = TypeResolver.__dotted_chain_at(toks, name_i)
		return self.resolve_type(dotted, finfo, current_type_fqn=current_type_fqn) if 0 < s_i and 'new' == toks[s_i - 1][1] else None
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`Df.Harness.Xref.Java.Graph.Graph.__record_qualified_call()`
	# @used-by :meth:`Df.Harness.Xref.Java.Graph.Graph.__scan_java_token()`
	# @used-by :meth:`TypeResolver.__bind_var_decl()`
	# @used-by :meth:`TypeResolver.__resolve_call_expr()`
	# @used-by :meth:`TypeResolver.__resolve_paren_expr()`
	# @used-by :meth:`TypeResolver.__resolve_word_expr()`
	def resolve_expr_type(self, toks: list[tuple[str, str, int]], end_i: int, finfo: dict, dinfo: dict, vtypes: dict[str, tuple[str | None, str | None]], *, seen: set[int] | None=None) -> tuple[str | None, str | None]:
		visited, r = (seen if None is not seen else set(), (None, None))
		if 0 <= end_i < len(toks) and end_i not in visited:
			visited.add(end_i)
			if ')' == toks[end_i][1]:
				r = self.__resolve_paren_expr(toks, end_i, finfo, dinfo, vtypes, visited)
			elif 'word' == toks[end_i][0]:
				r = self.__resolve_word_expr(toks, end_i, finfo, dinfo, vtypes, visited)
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`Df.Harness.Xref.Java.Graph.Graph.__link_java_base_method()`
	# @used-by :meth:`Df.Harness.Xref.Java.Graph.Graph.__link_super_method()`
	# @used-by :meth:`Df.Harness.Xref.Java.Graph.Graph.find_overridden_method()`
	# @used-by :meth:`TypeResolver.__lookup_field_type()`
	# @used-by :meth:`TypeResolver.__lookup_method_return()`
	# @used-by :meth:`TypeResolver.__resolve_new_expr()`
	# @used-by :meth:`TypeResolver.__resolve_simple_word()`
	# @used-by :meth:`TypeResolver.__resolve_word_expr()`
	# @used-by :meth:`TypeResolver.resolve_ctor_call()`
	# @used-by :meth:`TypeResolver.resolve_type_spec()`
	def resolve_type(self, raw_name: str, finfo: dict, *, current_type_fqn: str | None=None) -> str | None:
		ckey = (finfo['rel_path'], current_type_fqn, raw_name)
		if ckey not in self.__type_cache:
			types = self.__idx['types']
			self.__type_cache[ckey] = next((c for c in TypeResolver.__type_name_candidates(raw_name, finfo, finfo['package'], current_type_fqn) if c in types), None)
		return self.__type_cache[ckey]
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.__bind_typed_decl()`
	# @used-by :meth:`TypeResolver.__lookup_field_type()`
	# @used-by :meth:`TypeResolver.__matching_return_on_type()`
	# @used-by :meth:`TypeResolver.__resolve_cast_prefix()`
	def resolve_type_spec(self, raw_spec: str | None, finfo: dict, *, current_type_fqn: str | None=None) -> tuple[str | None, str | None]:
		if not raw_spec:
			r: tuple[str | None, str | None] = (None, None)
		elif '<' in raw_spec and raw_spec.endswith('>'):
			outer, inner = raw_spec[:-1].split('<', 1)
			r = (None, self.resolve_type(inner.strip(), finfo, current_type_fqn=current_type_fqn)) if outer in ('Optional', 'java.util.Optional') else (self.resolve_type(outer.strip(), finfo, current_type_fqn=current_type_fqn), None)
		else:
			r = (self.resolve_type(raw_spec.strip(), finfo, current_type_fqn=current_type_fqn), None)
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.collect_var_types()`
	def __bind_typed_decl(self, toks: list[tuple[str, str, int]], i: int, end: int, finfo: dict, tfqn: str | None, vtypes: dict[str, tuple[str | None, str | None]]) -> int:
		r = i + 1
		if 'word' == toks[i][0] and toks[i][1] not in TypeResolver.__NO_TYPE_KW and (0 == i or '.' != toks[i - 1][1]):
			spec, nxt = TypeResolver.__read_type_ref(toks, i, end)
			if spec and nxt < end and 'word' == toks[nxt][0] and (nxt + 1 >= end or '(' != toks[nxt + 1][1]):
				resolved = self.resolve_type_spec(spec, finfo, current_type_fqn=tfqn)
				if any(resolved):
					vtypes[toks[nxt][1]], r = (resolved, nxt + 1)
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.collect_var_types()`
	def __bind_var_decl(self, toks: list[tuple[str, str, int]], i: int, end: int, finfo: dict, dinfo: dict, vtypes: dict[str, tuple[str | None, str | None]]) -> int:
		rhs_end = TypeResolver.__find_expr_end(toks, i + 3, end)
		val = self.__resolve_cast_prefix(toks, i + 3, rhs_end, finfo, dinfo['type_fqn'])
		val = val if any(val) else self.resolve_expr_type(toks, rhs_end - 1, finfo, dinfo, vtypes)
		if any(val):
			vtypes[toks[i + 1][1]] = val
		return max(i + 3, rhs_end)
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.__lookup_field_type()`
	def __lookup_enclosing_field(self, type_fqn: str, field_name: str, visited: set[str]) -> tuple[str | None, str | None]:
		cur, r = (type_fqn, (None, None))
		while (not any(r)) and '.' in cur:
			cur = cur.rsplit('.', 1)[0]
			if cur in self.__idx['types']:
				r = self.__lookup_field_type(cur, field_name, seen=visited, walk_enclosing=False)
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.__resolve_call_expr()`
	def __lookup_enclosing_or_static_return(self, type_fqn: str, mname: str, argc: int, finfo: dict) -> tuple[str | None, str | None]:
		cur, r = (type_fqn, (None, None))
		while (not any(r)) and '.' in cur:
			cur = cur.rsplit('.', 1)[0]
			if cur in self.__idx['types']:
				r = self.__lookup_method_return(cur, mname, argc)
		if not any(r):
			for si in finfo['static_imports']:
				if si.endswith(f'.{mname}') or si.endswith('.*'):
					tfqn = si.rsplit('.', 1)[0]
					if tfqn in self.__idx['types'] and any((hit := self.__lookup_method_return(tfqn, mname, argc))):
						r = hit
						break
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.__lookup_enclosing_field()`
	# @used-by :meth:`TypeResolver.__resolve_simple_word()`
	# @used-by :meth:`TypeResolver.__resolve_word_expr()`
	def __lookup_field_type(self, type_fqn: str, field_name: str, *, seen: set[str] | None=None, walk_enclosing: bool=True) -> tuple[str | None, str | None]:
		visited, r = (seen if None is not seen else set(), (None, None))
		if type_fqn not in visited and None is not (tinfo := self.__idx['types'].get(type_fqn)):
			visited.add(type_fqn)
			if None is not (finfo := self.__idx['files'].get(tinfo['rel_path'])):
				raw = (tinfo.get('fields') or {}).get(field_name)
				if raw:
					r = self.resolve_type_spec(raw, finfo, current_type_fqn=type_fqn)
				else:
					for base in tinfo['bases']:
						bfqn = self.resolve_type(base, finfo, current_type_fqn=type_fqn)
						if None is not bfqn and any((hit := self.__lookup_field_type(bfqn, field_name, seen=visited, walk_enclosing=False))):
							r = hit
							break
			if walk_enclosing and not any(r):
				r = self.__lookup_enclosing_field(type_fqn, field_name, visited)
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.__lookup_enclosing_or_static_return()`
	# @used-by :meth:`TypeResolver.__resolve_call_expr()`
	# @used-by :meth:`TypeResolver.__resolve_member_call_return()`
	def __lookup_method_return(self, type_fqn: str, mname: str, argc: int, *, seen: set[str] | None=None) -> tuple[str | None, str | None]:
		visited, r = (seen if None is not seen else set(), (None, None))
		if type_fqn not in visited and None is not (tinfo := self.__idx['types'].get(type_fqn)):
			visited.add(type_fqn)
			hit = self.__matching_return_on_type(type_fqn, mname, argc)
			if any(hit):
				r = hit
			elif None is not (finfo := self.__idx['files'].get(tinfo['rel_path'])):
				for base in tinfo['bases']:
					bfqn = self.resolve_type(base, finfo, current_type_fqn=type_fqn)
					if None is not bfqn and any((bhit := self.__lookup_method_return(bfqn, mname, argc, seen=visited))):
						r = bhit
						break
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.__lookup_method_return()`
	def __matching_return_on_type(self, type_fqn: str, mname: str, argc: int) -> tuple[str | None, str | None]:
		r: tuple[str | None, str | None] = (None, None)
		for skey in self.matching_methods(type_fqn, mname, argc):
			sinfo = self.__idx['symbols'][skey]
			if sinfo.get('return_type') and None is not (finfo := self.__idx['files'].get(sinfo['rel_path'])):
				r = self.resolve_type_spec(sinfo['return_type'], finfo, current_type_fqn=type_fqn)
				break
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.__resolve_paren_expr()`
	def __resolve_call_expr(self, toks: list[tuple[str, str, int]], open_i: int, end_i: int, finfo: dict, dinfo: dict, vtypes: dict[str, tuple[str | None, str | None]], seen: set[int]) -> tuple[str | None, str | None]:
		new_hit = self.__resolve_new_expr(toks, open_i, finfo, dinfo['type_fqn'])
		if None is not new_hit:
			r: tuple[str | None, str | None] = (new_hit, None)
		else:
			mname, argc = (toks[open_i - 1][1], Lexer.count_top_args(toks, open_i, end_i))
			if 1 < open_i and '.' == toks[open_i - 2][1]:
				r = self.__resolve_member_call_return(self.resolve_expr_type(toks, open_i - 3, finfo, dinfo, vtypes, seen=seen), mname, argc)
			else:
				r = self.__lookup_method_return(dinfo['type_fqn'], mname, argc)
				r = r if any(r) else self.__lookup_enclosing_or_static_return(dinfo['type_fqn'], mname, argc, finfo)
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.__bind_var_decl()`
	# @used-by :meth:`TypeResolver.__resolve_paren_expr()`
	def __resolve_cast_prefix(self, toks: list[tuple[str, str, int]], start: int, end: int, finfo: dict, current_type_fqn: str | None) -> tuple[str | None, str | None]:
		r: tuple[str | None, str | None] = (None, None)
		if start + 2 < end and '(' == toks[start][1] and 'word' == toks[start + 1][0]:
			c_close = Lexer.match_delim(toks, start, '(', ')')
			if c_close + 1 < end and toks[c_close + 1][1] not in TypeResolver.__CAST_BAD_NEXT:
				spec, nxt = TypeResolver.__read_type_ref(toks, start + 1, c_close)
				if spec and nxt == c_close:
					r = self.resolve_type_spec(spec, finfo, current_type_fqn=current_type_fqn)
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.__resolve_call_expr()`
	def __resolve_member_call_return(self, recv_t: tuple[str | None, str | None], mname: str, argc: int) -> tuple[str | None, str | None]:
		if None is not recv_t[1] and mname in TypeResolver.__OPT_UNWRAP:
			r: tuple[str | None, str | None] = (recv_t[1], None)
		elif None is not recv_t[1] and 'filter' == mname:
			r = recv_t
		else:
			r = self.__lookup_method_return(recv_t[0], mname, argc) if None is not recv_t[0] else (None, None)
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.__resolve_call_expr()`
	# @used-by :meth:`TypeResolver.__resolve_paren_expr()`
	def __resolve_new_expr(self, toks: list[tuple[str, str, int]], open_i: int, finfo: dict, current_type_fqn: str | None) -> str | None:
		j = TypeResolver.__match_open_back(toks, open_i - 1, '<', '>') - 1 if 0 < open_i and '>' == toks[open_i - 1][1] else open_i - 1
		r: str | None = None
		if 0 <= j and 'word' == toks[j][0]:
			s_i, dotted = TypeResolver.__dotted_chain_at(toks, j)
			if 0 < s_i and 'new' == toks[s_i - 1][1]:
				r = self.resolve_type(dotted, finfo, current_type_fqn=current_type_fqn)
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.resolve_expr_type()`
	def __resolve_paren_expr(self, toks: list[tuple[str, str, int]], end_i: int, finfo: dict, dinfo: dict, vtypes: dict[str, tuple[str | None, str | None]], seen: set[int]) -> tuple[str | None, str | None]:
		open_i = TypeResolver.__match_open_back(toks, end_i, '(', ')')
		if 0 > open_i:
			r: tuple[str | None, str | None] = (None, None)
		elif 0 < open_i and 'word' == toks[open_i - 1][0] and toks[open_i - 1][1] not in TypeResolver.__NON_CALL_KW:
			r = self.__resolve_call_expr(toks, open_i, end_i, finfo, dinfo, vtypes, seen)
		elif 0 < open_i and '>' == toks[open_i - 1][1] and (2 > open_i or '-' != toks[open_i - 2][1]) and None is not (nh := self.__resolve_new_expr(toks, open_i, finfo, dinfo['type_fqn'])):
			r = (nh, None)
		else:
			cast_t = self.__resolve_cast_prefix(toks, open_i + 1, end_i, finfo, dinfo['type_fqn'])
			r = cast_t if any(cast_t) else self.resolve_expr_type(toks, end_i - 1, finfo, dinfo, vtypes, seen=seen)
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.__resolve_word_expr()`
	def __resolve_simple_word(self, word: str, finfo: dict, dinfo: dict, vtypes: dict[str, tuple[str | None, str | None]]) -> tuple[str | None, str | None]:
		if 'this' == word:
			r: tuple[str | None, str | None] = (dinfo['type_fqn'], None)
		elif word in vtypes:
			r = vtypes[word]
		else:
			fld = self.__lookup_field_type(dinfo['type_fqn'], word)
			r = fld if any(fld) else (self.resolve_type(word, finfo, current_type_fqn=dinfo['type_fqn']), None)
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.resolve_expr_type()`
	def __resolve_word_expr(self, toks: list[tuple[str, str, int]], end_i: int, finfo: dict, dinfo: dict, vtypes: dict[str, tuple[str | None, str | None]], seen: set[int]) -> tuple[str | None, str | None]:
		_, dotted = TypeResolver.__dotted_chain_at(toks, end_i)
		head = dotted.split('.', 1)[0]
		tfqn = self.resolve_type(dotted, finfo, current_type_fqn=dinfo['type_fqn']) if head not in vtypes and 'this' != head else None
		if None is not tfqn:
			r: tuple[str | None, str | None] = (tfqn, None)
		elif 1 < end_i and '.' == toks[end_i - 1][1]:
			owner_t = self.resolve_expr_type(toks, end_i - 2, finfo, dinfo, vtypes, seen=seen)
			fld = self.__lookup_field_type(owner_t[0], toks[end_i][1], walk_enclosing=False) if None is not owner_t[0] else (None, None)
			oinfo = self.__idx['types'].get(owner_t[0]) if None is not owner_t[0] else None
			r = fld if any(fld) else (owner_t if None is not oinfo and 'enum' == oinfo['kind'] and toks[end_i][1] not in (oinfo.get('fields') or ()) else (None, None))
		else:
			r = self.__resolve_simple_word(toks[end_i][1], finfo, dinfo, vtypes)
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.__resolve_new_expr()`
	# @used-by :meth:`TypeResolver.__resolve_word_expr()`
	# @used-by :meth:`TypeResolver.resolve_ctor_call()`
	@staticmethod
	def __dotted_chain_at(toks: list[tuple[str, str, int]], end_i: int) -> tuple[int, str]:
		s_i, parts = (end_i, [toks[end_i][1]])
		while 1 < s_i and '.' == toks[s_i - 1][1] and 'word' == toks[s_i - 2][0]:
			s_i -= 2
			parts.append(toks[s_i][1])
		return (s_i, '.'.join(reversed(parts)))
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.__bind_var_decl()`
	@staticmethod
	def __find_expr_end(toks: list[tuple[str, str, int]], start: int, end: int) -> int:
		depth, i = (0, start)
		while i < end and not (0 == depth and toks[i][1] in (';', ',', ')')):
			depth += 1 if toks[i][1] in ('(', '[', '{') else (-1 if toks[i][1] in (')', ']', '}') and 0 < depth else 0)
			i += 1
		return i
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.__read_type_ref()`
	@staticmethod
	def __match_generic_end(toks: list[tuple[str, str, int]], start: int, end: int) -> int:
		depth, j, r = (0, start, -1)
		while j < end and toks[j][1] not in TypeResolver.__NON_TYPE_TOKS:
			depth += 1 if '<' == toks[j][1] else (-1 if '>' == toks[j][1] else 0)
			if 0 == depth:
				r = j
				break
			j += 1
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.__resolve_new_expr()`
	# @used-by :meth:`TypeResolver.__resolve_paren_expr()`
	@staticmethod
	def __match_open_back(toks: list[tuple[str, str, int]], close_i: int, open_ch: str, close_ch: str) -> int:
		depth, j, r = (0, close_i, -1)
		while 0 <= j:
			depth += 1 if close_ch == toks[j][1] else (-1 if open_ch == toks[j][1] else 0)
			if 0 == depth:
				r = j
				break
			j -= 1
		return r
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.__bind_typed_decl()`
	# @used-by :meth:`TypeResolver.__resolve_cast_prefix()`
	@staticmethod
	def __read_type_ref(toks: list[tuple[str, str, int]], start: int, end: int) -> tuple[str, int]:
		parts, i = ([toks[start][1]], start + 1)
		while i + 1 < end and '.' == toks[i][1] and 'word' == toks[i + 1][0]:
			parts.append(toks[i + 1][1])
			i += 2
		r = '.'.join(parts)
		if i < end and '<' == toks[i][1] and 0 <= (cg := TypeResolver.__match_generic_end(toks, i, end)):
			if 'Optional' == parts[-1] and i + 1 < cg and 'word' == toks[i + 1][0]:
				inner, _ = TypeResolver.__read_type_ref(toks, i + 1, cg)
				r = f'{r}<{inner}>' if inner else r
			i = cg + 1
		while i + 1 < end and '[' == toks[i][1] and ']' == toks[i + 1][1]:
			r, i = (f'{r}[]', i + 2)
		if i < end and '...' == toks[i][1]:
			r, i = (f'{r}[]', i + 1)
		return (r, i)
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.resolve_type()`
	@staticmethod
	def __type_name_candidates(raw_name: str, finfo: dict, pkg: str, current_type_fqn: str | None) -> list[str]:
		cands, cur = ([], current_type_fqn)
		while cur and cur != pkg:
			cands.extend(([cur, f'{cur}.{raw_name}'] if cur.endswith(f'.{raw_name}') or cur == raw_name else [f'{cur}.{raw_name}']))
			cur = cur.rsplit('.', 1)[0] if '.' in cur else None
		head = raw_name.split('.', 1)[0]
		if head in finfo['imports']:
			cands.append(finfo['imports'][head] + raw_name[len(head):])
		if pkg:
			cands.append(f'{pkg}.{raw_name}')
		cands.extend((f'{wp}.{raw_name}' for wp in TypeResolver.__wildcard_pkgs(finfo)))
		cands.append(raw_name)
		return cands
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`TypeResolver.__type_name_candidates()`
	@staticmethod
	def __wildcard_pkgs(finfo: dict) -> list[str]:
		if '_wildcard_pkgs' not in finfo:
			toks, i, pkgs = (finfo.get('tokens') or (), 0, [])
			while i < len(toks) and toks[i][1] in ('import', 'package'):
				is_imp = 'import' == toks[i][1]
				is_st = is_imp and i + 1 < len(toks) and 'static' == toks[i + 1][1]
				j = i + (2 if is_st else 1)
				while j < len(toks) and ';' != toks[j][1]:
					j += 1
				dotted = ''.join((t[1] for t in toks[i + (2 if is_st else 1):j]))
				if is_imp and (not is_st) and dotted.endswith('.*'):
					pkgs.append(dotted[:-2])
				i = j + 1
			finfo['_wildcard_pkgs'] = pkgs
		return finfo['_wildcard_pkgs']