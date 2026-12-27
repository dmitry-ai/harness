# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping, Sequence
from typing import Any
from Df.Apps.Magento.Common.PhpLexer import PhpLexer
import hashlib
import json
import subprocess
# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
class PhpAstAbiExtractor:
	__BUILTINS = frozenset({'array', 'bool', 'callable', 'false', 'float', 'int', 'iterable', 'mixed', 'never', 'null', 'object', 'parent', 'self', 'static', 'string', 'true', 'void'})
	__MODIFIERS = frozenset({'abstract', 'final', 'private', 'protected', 'public', 'readonly', 'static'})
	__TYPE_KW = frozenset({'class', 'enum', 'interface', 'trait'})
	__TYPE_OR_MOD = __TYPE_KW | __MODIFIERS
	# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
	# @used-by :meth:`PhpAstAbiExtractor.__parse_member()`
	@staticmethod
	def __add_if(bucket: list[Any], item: Any, nxt: int) -> int:
		if None is not item:
			bucket.append(item)
		return nxt
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`PhpAstAbiExtractor.__parse_member()`
	# @used-by :meth:`PhpAstAbiExtractor.__parse_one_param()`
	# @used-by :meth:`PhpAstAbiExtractor.__try_parse_type()`
	@classmethod
	def __collect_modifiers(cls, toks: Sequence[tuple[str, str]], i: int) -> tuple[set[str], str, list[str], int]:
		# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
		return PhpLexer.collect_attrs_and_mods(toks, i, cls.__MODIFIERS)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`PhpAstAbiExtractor.__parse_member()`
	@classmethod
	def __consume_const(cls, toks: Sequence[tuple[str, str]], i: int, mods: set[str], attrs: Sequence[str]=()) -> tuple[dict[str, Any] | None, int]:
		raw: list[str] = []
		while i < len(toks) and ';' != toks[i][1]:
			raw.append(toks[i][1])
			i += 1
		vis = cls.__visibility(mods)
		# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
		entry = None if 'private' == vis or (not raw) else {'attrs': list(attrs), 'final': 'final' in mods, 'tokens': raw, 'visibility': vis}
		return (entry, i + 1 if i < len(toks) else i)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`PhpAstAbiExtractor.__step_top_decl()`
	@staticmethod
	def __consume_namespace(toks: Sequence[tuple[str, str]], i: int) -> tuple[str, int]:
		parts: list[str] = []
		while i < len(toks) and toks[i][1] not in (';', '{'):
			if toks[i][0] in ('ID', 'NS'):
				parts.append(toks[i][1])
			i += 1
		return (''.join(parts).strip('\\'), i + 1 if i < len(toks) and ';' == toks[i][1] else i)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`PhpAstAbiExtractor.__parse_member()`
	@classmethod
	def __consume_trait_use(cls, toks: Sequence[tuple[str, str]], i: int, ns: str, uses: Mapping[str, str]) -> tuple[list[str], list[str], int]:
		names, cur = ([], [])
		while i < len(toks) and toks[i][1] not in (';', '{'):
			if ',' == toks[i][1] and cur:
				names.append(cls.__resolve_fqcn(''.join(cur), ns, uses))
				cur = []
			elif toks[i][0] in ('ID', 'NS'):
				cur.append(toks[i][1])
			i += 1
		if cur:
			names.append(cls.__resolve_fqcn(''.join(cur), ns, uses))
		# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
		adpts, end = PhpLexer.parse_trait_adaptations(toks, i) if i < len(toks) and '{' == toks[i][1] else ([], i + 1 if i < len(toks) else i)
		return (names, adpts, end)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`PhpAstAbiExtractor.__step_top_decl()`
	@classmethod
	def __consume_use_stmt(cls, toks: Sequence[tuple[str, str]], i: int, uses: dict[str, str]) -> int:
		skip_non_cls = i < len(toks) and 'ID' == toks[i][0] and toks[i][1].lower() in ('const', 'function')
		items: list[tuple[str, str]] = []
		while i < len(toks) and ';' != toks[i][1]:
			if not skip_non_cls:
				items.append(toks[i])
			i += 1
		if items:
			cls.__register_use_tokens(items, uses)
		return i + 1 if i < len(toks) else i
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`PhpAstAbiExtractor.__step_top_decl()`
	@staticmethod
	def __is_ns_decl(toks: Sequence[tuple[str, str]], i: int) -> bool:
		return 'ID' == toks[i][0] and 'namespace' == toks[i][1].lower() and (i + 1 >= len(toks) or 'NS' != toks[i + 1][0])
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`PhpAstAbiExtractor.__parse_type_body()`
	@classmethod
	def __parse_member(cls, toks: Sequence[tuple[str, str]], i: int, doc: str, ns: str, uses: Mapping[str, str], keep_doc: bool, out: dict[str, list[Any]]) -> tuple[int, bool]:
		# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
		mods, m_doc, attrs, j = cls.__collect_modifiers(toks, i)
		eff_doc, bad = (m_doc or doc, False)
		kw = toks[j][1].lower() if j < len(toks) and 'ID' == toks[j][0] else ''
		if 'use' == kw and (not mods):
			tr, adpts, nxt = cls.__consume_trait_use(toks, j + 1, ns, uses)
			out['traits'].extend(tr)
			out['trait_adaptations'].extend(adpts)
		elif 'const' == kw:
			nxt = cls.__add_if(out['constants'], *cls.__consume_const(toks, j + 1, mods, attrs))
		elif 'case' == kw and (not mods):
			nxt = cls.__add_if(out['enum_cases'], *PhpLexer.parse_enum_case(toks, j + 1, attrs))
		elif 'function' == kw:
			m_ent, nxt, bad = cls.__parse_method(toks, j + 1, mods, eff_doc, ns, uses, keep_doc, attrs)
			cls.__add_if(out['methods'], m_ent, nxt)
		else:
			props, nxt = PhpLexer.parse_typed_property(toks, j, mods, attrs, lambda raw_t: cls.__resolve_type_expr(raw_t, ns, uses))
			out['properties'].extend(props)
		return (nxt, bad)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`PhpAstAbiExtractor.__parse_member()`
	@classmethod
	def __parse_method(cls, toks: Sequence[tuple[str, str]], i: int, mods: set[str], doc: str, ns: str, uses: Mapping[str, str], keep_doc: bool, attrs: Sequence[str]=()) -> tuple[dict[str, Any] | None, int, bool]:
		by_ref = i < len(toks) and '&' == toks[i][1]
		idx = i + 1 if by_ref else i
		name = toks[idx][1] if idx < len(toks) and 'ID' == toks[idx][0] else ''
		lp = idx + 1 if name else idx
		if not name or lp >= len(toks) or '(' != toks[lp][1]:
			r: tuple[dict[str, Any] | None, int, bool] = (None, lp, True)
		else:
			p_end = PhpLexer.skip_balanced(toks, lp + 1, '(', ')')
			params = [cls.__parse_one_param(seg, ns, uses) for seg in PhpLexer.split_comma_groups(toks[lp + 1:min(len(toks), p_end - 1)])]
			ret, j = cls.__parse_return_type(toks, min(p_end, len(toks)), ns, uses)
			j, b_bad = cls.__skip_method_body(toks, j)
			vis = cls.__visibility(mods)
			# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
			entry = {'abstract': 'abstract' in mods, 'attrs': list(attrs), 'by_ref': by_ref, 'docblock': PhpLexer.normalize_docblock(doc) if keep_doc and doc else '', 'final': 'final' in mods, 'name': name, 'params': params, 'return_type': ret, 'static': 'static' in mods, 'visibility': vis} if '__construct' == name.lower() or 'private' != vis else None
			r = (entry, j, p_end > len(toks) or b_bad)
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`PhpAstAbiExtractor.__parse_method()`
	@classmethod
	def __parse_one_param(cls, seg: Sequence[tuple[str, str]], ns: str, uses: Mapping[str, str]) -> dict[str, Any]:
		# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
		mods, _, attrs, k = cls.__collect_modifiers(seg, 0)
		var_idx = next((idx for idx in range(k, len(seg)) if 'VAR' == seg[idx][0]), -1)
		pre_raw, tail = (seg[k:var_idx], seg[var_idx + 1:]) if -1 != var_idx else (seg[k:], ())
		type_raw, by_ref, variadic = PhpLexer.peel_param_prefix(pre_raw)
		eq_idx = next((idx for idx, t in enumerate(tail) if '=' == t[1]), -1)
		vis = next((m for m in ('private', 'protected', 'public') if m in mods), '')
		dflt = [v for _, v in tail[eq_idx + 1:]] if -1 != eq_idx else []
		return {'attrs': attrs, 'by_ref': by_ref, 'default': dflt, 'has_default': -1 != eq_idx, 'name': seg[var_idx][1] if -1 != var_idx else '', 'promoted_visibility': vis, 'readonly': 'readonly' in mods, 'type': cls.__resolve_type_expr(type_raw, ns, uses), 'variadic': variadic}
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`PhpAstAbiExtractor.__parse_method()`
	@classmethod
	def __parse_return_type(cls, toks: Sequence[tuple[str, str]], i: int, ns: str, uses: Mapping[str, str]) -> tuple[str, int]:
		if i < len(toks) and ':' == toks[i][1]:
			i += 1
			buf: list[str] = []
			while i < len(toks) and toks[i][1] not in ('{', ';'):
				buf.append(toks[i][1])
				i += 1
			r = (cls.__resolve_type_expr(''.join(buf), ns, uses), i)
		else:
			r = ('', i)
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`PhpAstAbiExtractor.extract_abi()`
	@classmethod
	def __parse_tokens(cls, toks: Sequence[tuple[str, str]], is_api: bool) -> tuple[list[dict[str, Any]], bool]:
		# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
		st: dict[str, Any] = {'attrs': [], 'bad': False, 'doc': '', 'is_api': is_api, 'ns': '', 'types': [], 'uses': {}}
		i = 0
		while i < len(toks):
			k, v = toks[i]
			if 'DOC' == k:
				st['doc'], i = (v, i + 1)
			elif 'ATTR' == k:
				_, cur_doc, cur_a, i = PhpLexer.collect_attrs_and_mods(toks, i, frozenset())
				st['attrs'].extend(cur_a)
				if cur_doc:
					st['doc'] = cur_doc
			else:
				i = cls.__step_top_decl(toks, i, st)
		return (st['types'], bool(st['bad']))
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`PhpAstAbiExtractor.__try_parse_type()`
	@classmethod
	def __parse_type_body(cls, toks: Sequence[tuple[str, str]], i: int, ns: str, uses: Mapping[str, str], keep_doc: bool) -> tuple[dict[str, Any], int, bool]:
		# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
		out: dict[str, list[Any]] = {'constants': [], 'enum_cases': [], 'methods': [], 'properties': [], 'trait_adaptations': [], 'traits': []}
		doc, bad = ('', False)
		while i < len(toks) and '}' != toks[i][1]:
			if 'DOC' == toks[i][0]:
				doc, i = (toks[i][1], i + 1)
			else:
				i, m_bad = cls.__parse_member(toks, i, doc, ns, uses, keep_doc, out)
				bad, doc = (bad or m_bad, '')
		body = {'constants': out['constants'], 'enum_cases': sorted(out['enum_cases'], key=lambda c: c['name']), 'methods': sorted(out['methods'], key=lambda m: m['name'].lower()), 'properties': sorted(out['properties'], key=lambda p: p['name']), 'trait_adaptations': sorted(set(out['trait_adaptations'])), 'traits': sorted(set(out['traits']))}
		return (body, i + 1 if i < len(toks) else i, bad or i >= len(toks) or '}' != toks[i][1])
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`PhpAstAbiExtractor.__try_parse_type()`
	@classmethod
	def __parse_type_header(cls, toks: Sequence[tuple[str, str]], i: int, ns: str, uses: Mapping[str, str]) -> tuple[list[str], list[str], int]:
		buckets: dict[str, list[str]] = {'extends': [], 'implements': []}
		mode, cur = ('', [])
		while i < len(toks) and '{' != toks[i][1]:
			k, v = toks[i]
			low = v.lower() if 'ID' == k else ''
			if low in buckets or ',' == v:
				if cur and mode:
					buckets[mode].append(cls.__resolve_fqcn(''.join(cur), ns, uses))
				mode, cur = (low if low in buckets else mode, [])
			elif k in ('ID', 'NS') and mode:
				cur.append(v)
			i += 1
		if cur and mode:
			buckets[mode].append(cls.__resolve_fqcn(''.join(cur), ns, uses))
		return (sorted(buckets['extends']), sorted(buckets['implements']), i)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`PhpAstAbiExtractor.__consume_use_stmt()`
	@staticmethod
	def __register_use_tokens(items: Sequence[tuple[str, str]], uses: dict[str, str]) -> None:
		raw = ''.join((v if 'as' != v.lower() else ' as ' for _, v in items)).strip()
		if '{' in raw and '}' in raw:
			pref, inner = (raw.split('{', 1)[0].strip().strip('\\'), raw.split('{', 1)[1].rsplit('}', 1)[0])
			clauses = [f'{pref}\\{c.strip()}' for c in inner.split(',') if c.strip()]
		else:
			clauses = [c.strip() for c in raw.split(',') if c.strip()]
		for clause in clauses:
			parts = clause.split(' as ')
			fqcn = parts[0].strip().lstrip('\\')
			alias = parts[1].strip() if 2 == len(parts) and parts[1].strip() else fqcn.rsplit('\\', 1)[-1]
			if fqcn and alias:
				uses[alias.lower()] = fqcn
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`PhpAstAbiExtractor.__consume_trait_use()`
	# @used-by :meth:`PhpAstAbiExtractor.__parse_type_header()`
	# @used-by :meth:`PhpAstAbiExtractor.__resolve_type_expr()`
	@classmethod
	def __resolve_fqcn(cls, raw: str, ns: str, uses: Mapping[str, str]) -> str:
		clean, low = (str(raw or '').strip(), str(raw or '').strip().lower())
		if not clean or low in cls.__BUILTINS:
			r = low
		elif clean.startswith('\\'):
			r = clean.lstrip('\\')
		else:
			head, *rest = clean.split('\\', 1)
			mapped = uses.get(head.lower())
			r = (f'{mapped}\\{rest[0]}' if rest else mapped) if None is not mapped else (f'{ns}\\{clean}' if ns else clean)
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`PhpAstAbiExtractor.__parse_member()`
	# @used-by :meth:`PhpAstAbiExtractor.__parse_one_param()`
	# @used-by :meth:`PhpAstAbiExtractor.__parse_return_type()`
	@classmethod
	def __resolve_type_expr(cls, expr: str, ns: str, uses: Mapping[str, str]) -> str:
		out, cur = ([], [])
		for ch in str(expr or ''):
			if ch in ('?', '|', '&', '(', ')'):
				if cur:
					out.append(cls.__resolve_fqcn(''.join(cur), ns, uses))
					cur = []
				out.append(ch)
			elif not ch.isspace():
				cur.append(ch)
		if cur:
			out.append(cls.__resolve_fqcn(''.join(cur), ns, uses))
		return ''.join(out)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`PhpAstAbiExtractor.__parse_method()`
	@staticmethod
	def __skip_method_body(toks: Sequence[tuple[str, str]], i: int) -> tuple[int, bool]:
		if i < len(toks) and ';' == toks[i][1]:
			r = (i + 1, False)
		elif i < len(toks) and '{' == toks[i][1]:
			end = PhpLexer.skip_balanced(toks, i + 1, '{', '}')
			r = (min(end, len(toks)), end > len(toks))
		else:
			r = (i, True)
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`PhpAstAbiExtractor.__parse_tokens()`
	@classmethod
	def __step_top_decl(cls, toks: Sequence[tuple[str, str]], i: int, st: dict[str, Any]) -> int:
		k, v = toks[i]
		if cls.__is_ns_decl(toks, i):
			st['ns'], nxt = cls.__consume_namespace(toks, i + 1)
			st['uses'], st['doc'], st['attrs'] = ({}, '', [])
		elif 'ID' == k and 'use' == v.lower() and (i + 1 >= len(toks) or '(' != toks[i + 1][1]):
			nxt, st['doc'], st['attrs'] = (cls.__consume_use_stmt(toks, i + 1, st['uses']), '', [])
		elif 'ID' == k and v.lower() in cls.__TYPE_OR_MOD:
			# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
			t_entry, nxt, t_bad = cls.__try_parse_type(toks, i, st['doc'], st['ns'], st['uses'], st['is_api'], st['attrs'])
			st['bad'], st['doc'], st['attrs'] = (st['bad'] or t_bad, '', [])
			if None is not t_entry:
				st['types'].append(t_entry)
		else:
			nxt, st['doc'], st['attrs'] = (i + 1, '', [])
		return nxt
	# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
	# @used-by :meth:`PhpAstAbiExtractor.extract_abi()`
	@staticmethod
	def __tokenize(source: str, php_tokenizer: Callable[[str], Any] | None) -> tuple[list[tuple[str, str]], bool]:
		if None is php_tokenizer:
			r = PhpLexer.tokenize(source)
		else:
			try:
				raw = php_tokenizer(source)
				r = (list(raw[0]), bool(raw[1])) if isinstance(raw, tuple) and 2 == len(raw) and isinstance(raw[1], bool) else (list(raw), False)
			except (FileNotFoundError, OSError, subprocess.SubprocessError, ValueError):
				r = PhpLexer.tokenize(source)
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`PhpAstAbiExtractor.__step_top_decl()`
	@classmethod
	def __try_parse_type(cls, toks: Sequence[tuple[str, str]], i: int, doc: str, ns: str, uses: Mapping[str, str], is_api: bool, lead_attrs: Sequence[str]=()) -> tuple[dict[str, Any] | None, int, bool]:
		mods, m_doc, m_attrs, j = cls.__collect_modifiers(toks, i)
		eff_doc = m_doc or doc
		kind = toks[j][1].lower() if j < len(toks) and 'ID' == toks[j][0] else ''
		if kind not in cls.__TYPE_KW or j + 1 >= len(toks) or 'ID' != toks[j + 1][0]:
			r: tuple[dict[str, Any] | None, int, bool] = (None, max(i + 1, j + 1), False)
		else:
			fqcn = f'{ns}\\{toks[j + 1][1]}' if ns else toks[j + 1][1]
			# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
			h_idx = j + 2
			backing = toks[h_idx + 1][1].lower() if h_idx + 1 < len(toks) and ':' == toks[h_idx][1] and 'ID' == toks[h_idx + 1][0] else ''
			ext, impl, k = cls.__parse_type_header(toks, h_idx + (2 if backing else 0), ns, uses)
			if k >= len(toks) or '{' != toks[k][1]:
				r = (None, k, True)
			else:
				keep_doc = is_api or 'interface' == kind
				body, end, b_bad = cls.__parse_type_body(toks, k + 1, ns, uses, keep_doc)
				entry = {'attrs': [*lead_attrs, *m_attrs], 'backing_type': backing, 'docblock': PhpLexer.normalize_docblock(eff_doc) if keep_doc and eff_doc else '', 'extends': ext, 'fqcn': fqcn, 'implements': impl, 'kind': kind, 'modifiers': sorted(mods), **body}
				r = (entry, end, b_bad)
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`PhpAstAbiExtractor.__consume_const()`
	# @used-by :meth:`PhpAstAbiExtractor.__parse_method()`
	@staticmethod
	def __visibility(mods: set[str]) -> str:
		return 'private' if 'private' in mods else ('protected' if 'protected' in mods else 'public')
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`Df.Apps.Magento.Deploy.DeployGoalResolver.DeployGoalResolver.__php_abi_changed()`
	# @used-by tests/1–20/14.py::T14::t1
	# @used-by tests/1–20/14.py::T14::t15
	# @used-by tests/1–20/14.py::T14::t2
	# @used-by tests/1–20/14.py::T14::t8
	# @used-by tests/21–40/39.py::T39::t4
	# @used-by tests/21–40/39.py::T39::t7
	@classmethod
	def diff_abi(cls, old_source: str | None, new_source: str | None, *, rel_path: str='', php_tokenizer: Callable[[str], Any] | None=None) -> dict[str, Any]:
		# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
		old_a = cls.extract_abi(old_source or '', rel_path=rel_path, php_tokenizer=php_tokenizer) if None is not old_source else {'abi_sha256': '', 'parse_incomplete': False, 'types': []}
		new_a = cls.extract_abi(new_source or '', rel_path=rel_path, php_tokenizer=php_tokenizer) if None is not new_source else {'abi_sha256': '', 'parse_incomplete': False, 'types': []}
		old_names, new_names = ({t['fqcn'] for t in old_a['types']}, {t['fqcn'] for t in new_a['types']})
		incomplete = bool(old_a['parse_incomplete']) or bool(new_a['parse_incomplete'])
		changed = incomplete or old_a['abi_sha256'] != new_a['abi_sha256']
		return {'abi_changed': changed, 'new_sha256': new_a['abi_sha256'], 'old_sha256': old_a['abi_sha256'], 'parse_incomplete': incomplete, 'types_added': sorted(new_names - old_names), 'types_removed': sorted(old_names - new_names)}
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`Df.Apps.Magento.Aspect.PhpDiAbiCompatibilityCheck.PhpDiAbiCompatibilityCheck.evaluate()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.DeployGoalResolver.DeployGoalResolver.__php_abi_changed()`
	# @used-by :meth:`PhpAstAbiExtractor.diff_abi()`
	# @used-by tests/1–20/14.py::T14::t15
	# @used-by tests/1–20/14.py::T14::t2
	# @used-by tests/21–40/39.py::T39::t4
	# @used-by tests/21–40/39.py::T39::t7
	# @used-by tests/21–40/39.py::T39::t9
	@classmethod
	def extract_abi(cls, source: str, *, rel_path: str='', php_tokenizer: Callable[[str], Any] | None=None) -> dict[str, Any]:
		norm_rel = str(rel_path or '').replace('\\', '/').lower()
		is_api = '/api/' in f'/{norm_rel}' and norm_rel.endswith('interface.php')
		# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
		toks, lex_bad = cls.__tokenize(source, php_tokenizer)
		types, parse_bad = cls.__parse_tokens(toks, is_api)
		types_sorted = sorted(types, key=lambda t: t['fqcn'])
		digest = hashlib.sha256(json.dumps(types_sorted, ensure_ascii=False, separators=(',', ':'), sort_keys=True).encode('utf-8')).hexdigest()
		return {'abi_sha256': digest, 'parse_incomplete': lex_bad or parse_bad, 'types': types_sorted}