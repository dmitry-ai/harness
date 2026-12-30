# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from typing import Any
from Df.Apps.Magento.Common.CoreHelperCatalog import CoreHelperCatalog
from Df.Apps.Magento.Common.PhpLexer import PhpLexer
import re
# 2026-12-30
# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
# https://github.com/dmitry-ai/harness/issues/1437
class CoreHelperIdiomMatcher:
	__DIRECT_STDLIB = frozenset({'array_unique', 'asort', 'json_decode', 'json_encode', 'ksort', 'sort', 'str_ends_with', 'str_starts_with', 'uasort', 'usort'})
	__DOC_VAR_RE = re.compile(r'@var\s+([\\A-Za-z_][\\A-Za-z0-9_|]*)(?:\s+(\$[A-Za-z_][A-Za-z0-9_]*))?')
	__EQ_OPS = (('=', '=', '='), ('=', '='))
	__NEQ_OPS = (('!', '=', '='), ('!', '='))
	__NON_CLASS_HINTS = frozenset({'array', 'as', 'bool', 'callable', 'case', 'clone', 'echo', 'float', 'instanceof', 'int', 'mixed', 'new', 'null', 'object', 'print', 'private', 'protected', 'public', 'return', 'static', 'string', 'throw', 'var', 'void', 'yield'})
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperIdiomMatcher.__collect_var_types()`
	@classmethod
	def __bind_type_before_var(cls, toks: Sequence[tuple[str, str]], var_i: int, aliases: Mapping[str, str], vtypes: dict[str, str]) -> None:
		j, parts = (var_i - 1, [])
		while 0 <= j and toks[j][0] in ('ID', 'NS'):
			parts.append(toks[j][1])
			j -= 1
		if (raw := ''.join(reversed(parts)).lstrip('\\')) and raw.lower() not in cls.__NON_CLASS_HINTS:
			vtypes[toks[var_i][1]] = (aliases[h] + raw[len(h):]) if (h := raw.split('\\', 1)[0]) in aliases else raw
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperIdiomMatcher.match_source()`
	@staticmethod
	def __call_end(toks: Sequence[tuple[str, str]], fn_idx: int) -> int:
		end = PhpLexer.skip_balanced(toks, fn_idx + 2, '(', ')') if fn_idx + 1 < len(toks) and '(' == toks[fn_idx + 1][1] else -1
		return end if 0 <= end <= len(toks) else -1
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperIdiomMatcher.match_source()`
	@classmethod
	def __collect_var_types(cls, toks: Sequence[tuple[str, str]], aliases: Mapping[str, str]) -> dict[str, str]:
		vtypes: dict[str, str] = {}
		for i, (k, v) in enumerate(toks):
			if 'DOC' == k:
				cls.__record_doc_var_types(toks, i, aliases, vtypes)
			elif 'VAR' == k:
				if 0 < i and toks[i - 1][0] in ('ID', 'NS'):
					cls.__bind_type_before_var(toks, i, aliases, vtypes)
				if i + 3 < len(toks) and '=' == toks[i + 1][1] and 'df_o' == toks[i + 2][1].lower() and '(' == toks[i + 3][1] and None is not (svc := CoreHelperCatalog.extract_class_arg(toks, i + 4, aliases)):
					vtypes[v] = svc
		return vtypes
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperIdiomMatcher.match_source()`
	@staticmethod
	def __exempt_set(toks: Sequence[tuple[str, str]], exempt_domains: frozenset[str]) -> frozenset[str]:
		return exempt_domains | {f'__fn__:{toks[i + 1][1].lower()}' for i in range(len(toks) - 1) if 'ID' == toks[i][0] and 'function' == toks[i][1].lower() and 'ID' == toks[i + 1][0]}
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperIdiomMatcher.__match_array_map()`
	# @used-by :meth:`CoreHelperIdiomMatcher.__match_conditional_stdlib()`
	# @used-by :meth:`CoreHelperIdiomMatcher.__match_df_o()`
	# @used-by :meth:`CoreHelperIdiomMatcher.__match_method()`
	# @used-by :meth:`CoreHelperIdiomMatcher.__match_stdlib()`
	# @used-by :meth:`CoreHelperIdiomMatcher.__match_strpos()`
	@staticmethod
	def __filter_exempt(helpers: Sequence[str], catalog: Mapping[str, Any], exempt_domains: frozenset[str]) -> list[str]:
		fns, doms = (catalog.get('functions') or {}, {e for e in exempt_domains if not e.startswith('__fn__:')})
		is_ex = lambda d: bool(doms) and any((d == e or d.startswith(e + '/') or e.startswith(d + '/') for e in doms))
		return [] if exempt_domains and any((f'__fn__:{n.lower()}' in exempt_domains or is_ex(str((fns.get(n) or {}).get('domain') or '').lower()) for n in helpers)) else list(helpers)
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperIdiomMatcher.__match_array_map()`
	# @used-by :meth:`CoreHelperIdiomMatcher.__match_conditional_stdlib()`
	# @used-by :meth:`CoreHelperIdiomMatcher.__match_df_o()`
	# @used-by :meth:`CoreHelperIdiomMatcher.__match_method()`
	# @used-by :meth:`CoreHelperIdiomMatcher.__match_stdlib()`
	# @used-by :meth:`CoreHelperIdiomMatcher.__match_strpos()`
	@staticmethod
	def __fmt_cands(cands: Sequence[str]) -> str:
		return ' / '.join((f'{c}()' for c in cands[:3]))
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperIdiomMatcher.__match_conditional_stdlib()`
	@classmethod
	def __is_array_key_null_check(cls, toks: Sequence[tuple[str, str]], end: int) -> bool:
		clause = cls.__slice_conjunction(toks, end + 2) if end + 1 < len(toks) and '&' == toks[end][1] and '&' == toks[end + 1][1] else ()
		return any(('null' == val.lower() and cls.__matches_null_neq(clause, j) for j, (_, val) in enumerate(clause)))
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperIdiomMatcher.__match_conditional_stdlib()`
	# @used-by :meth:`CoreHelperIdiomMatcher.__match_strpos()`
	@classmethod
	def __is_compared_with(cls, toks: Sequence[tuple[str, str]], idx: int, end: int, target_val: str) -> bool:
		ops = cls.__EQ_OPS if '0' == target_val else cls.__NEQ_OPS
		lhs, rhs = (idx - 1 if 0 < idx and 'NS' == toks[idx - 1][0] else idx, end + 1 if end < len(toks) and ')' == toks[end][1] else end)
		has_l = any((0 <= (st := lhs - len(op) - 1) and target_val == toks[st][1].lower() and tuple((toks[st + 1 + j][1] for j in range(len(op)))) == op for op in ops))
		has_r = lambda pos: any((pos + len(op) < len(toks) and tuple((toks[pos + j][1] for j in range(len(op)))) == op and target_val == toks[pos + len(op)][1].lower() for op in ops))
		return has_l or has_r(end) or (rhs != end and has_r(rhs))
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperIdiomMatcher.__match_array_map()`
	@staticmethod
	def __is_csv_trim_pipeline(toks: Sequence[tuple[str, str]], idx: int, end: int) -> bool:
		inner = toks[idx + 2:max(idx + 2, end - 1)]
		return bool(inner) and 'STR' == inner[0][0] and 'trim' == inner[0][1].strip('\'"').lower() and any(('ID' == inner[j][0] and 'explode' == inner[j][1].lower() and '(' == inner[j + 1][1] and 'STR' == inner[j + 2][0] and ',' == inner[j + 2][1].strip('\'"') for j in range(1, len(inner) - 2)))
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperIdiomMatcher.__match_stdlib()`
	@classmethod
	def __match_array_map(cls, rel: str, toks: Sequence[tuple[str, str]], span: tuple[int, int], state: tuple[Mapping[str, Any], frozenset[str]]) -> tuple[str, str] | None:
		(idx, end), (cat, ex) = (span, state)
		sw, inner = (cat.get('stdlib_wrappers') or {}, toks[idx + 2:max(idx + 2, end - 1)])
		if cls.__is_csv_trim_pipeline(toks, idx, end):
			key, msg = ('csv_explode', "manual array_map('trim', explode(',', ...))")
		elif bool(inner) and 'STR' == inner[0][0] and 'intval' == inner[0][1].strip('\'"').lower():
			key, msg = ('intval_map', "array_map('intval', ...)")
		else:
			key, msg = ('', '')
		cands = cls.__filter_exempt(sw.get(key, ()), cat, ex) if key else []
		return (f'reuse:{cands[0]}', f'MAGENTO-5 ({rel}): reuse {cls.__fmt_cands(cands)} from mage2pro/core instead of {msg}') if cands else None
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperIdiomMatcher.__match_stdlib()`
	@classmethod
	def __match_conditional_stdlib(cls, rel: str, toks: Sequence[tuple[str, str]], span: tuple[int, int], state: tuple[Mapping[str, Any], frozenset[str]]) -> tuple[str, str] | None:
		(i, end), (cat, ex) = (span, state)
		low, sw = (toks[i][1].lower(), cat.get('stdlib_wrappers') or {})
		if 'array_key_exists' == low and cls.__is_array_key_null_check(toks, end):
			key, msg = ('array_key_exists', 'manual array_key_exists + null check')
		elif 'strcasecmp' == low and cls.__is_compared_with(toks, i, end, '0'):
			key, msg = ('strcasecmp', 'strcasecmp() === 0')
		else:
			key, msg = ('', '')
		cands = cls.__filter_exempt(sw.get(key, ()), cat, ex) if key else []
		return (f'reuse:{cands[0]}', f'MAGENTO-5 ({rel}): reuse {cls.__fmt_cands(cands)} from mage2pro/core instead of {msg}') if cands else None
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperIdiomMatcher.match_source()`
	@classmethod
	def __match_df_o(cls, rel: str, toks: Sequence[tuple[str, str]], i: int, state: tuple[Mapping[str, str], Mapping[str, Any], frozenset[str]]) -> tuple[str, str] | None:
		aliases, cat, ex = state
		svc = CoreHelperCatalog.extract_class_arg(toks, i + 2, aliases)
		cands = cls.__filter_exempt((cat.get('service_facades') or {}).get(svc, ()), cat, ex) if None is not svc else []
		return (f'reuse:service:{svc}', f'MAGENTO-5 ({rel}): reuse {cls.__fmt_cands(cands)} from mage2pro/core instead of direct df_o({svc}::class)') if cands else None
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperIdiomMatcher.match_source()`
	@classmethod
	def __match_method(cls, rel: str, toks: Sequence[tuple[str, str]], i: int, state: tuple[Mapping[str, str], Mapping[str, str], Mapping[str, Any], frozenset[str]]) -> tuple[str, str] | None:
		aliases, vtypes, cat, ex = state
		recv, meth = (cls.__resolve_receiver_type(toks, i - 1, aliases, vtypes), toks[i][1])
		cands = cls.__filter_exempt((cat.get('method_facades') or {}).get(f'{recv}::{meth}', ()), cat, ex) if None is not recv else []
		return (f'reuse:method:{recv}::{meth}', f'MAGENTO-5 ({rel}): reuse {cls.__fmt_cands(cands)} from mage2pro/core instead of raw ->{meth}() on {recv}') if cands else None
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperIdiomMatcher.match_source()`
	@classmethod
	def __match_stdlib(cls, rel: str, toks: Sequence[tuple[str, str]], span: tuple[int, int], state: tuple[Mapping[str, Any], frozenset[str]]) -> tuple[str, str] | None:
		(cat, ex), low = (state, toks[span[0]][1].lower())
		if low in cls.__DIRECT_STDLIB:
			cands = cls.__filter_exempt((cat.get('stdlib_wrappers') or {}).get(low, ()), cat, ex)
			r: tuple[str, str] | None = (f'reuse:{low}', f'MAGENTO-5 ({rel}): reuse {cls.__fmt_cands(cands)} from mage2pro/core instead of raw {low}()') if cands else None
		else:
			r = cls.__match_array_map(rel, toks, span, state) if 'array_map' == low else (cls.__match_strpos(rel, toks, span, state) if low in ('stripos', 'strpos') else cls.__match_conditional_stdlib(rel, toks, span, state))
		return r
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperIdiomMatcher.__match_stdlib()`
	@classmethod
	def __match_strpos(cls, rel: str, toks: Sequence[tuple[str, str]], span: tuple[int, int], state: tuple[Mapping[str, Any], frozenset[str]]) -> tuple[str, str] | None:
		(i, end), (cat, ex) = (span, state)
		low, sw = (toks[i][1].lower(), cat.get('stdlib_wrappers') or {})
		if 'strpos' == low and cls.__is_compared_with(toks, i, end, '0'):
			key, msg = ('str_starts_with', '0 === strpos()')
		elif cls.__is_compared_with(toks, i, end, 'false'):
			key, msg = (low, f'false !== {low}()')
		else:
			key, msg = ('', '')
		cands = cls.__filter_exempt(sw.get(key, ()), cat, ex) if key else []
		return (f'reuse:{cands[0]}', f'MAGENTO-5 ({rel}): reuse {cls.__fmt_cands(cands)} from mage2pro/core instead of {msg}') if cands else None
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperIdiomMatcher.__is_array_key_null_check()`
	@classmethod
	def __matches_null_neq(cls, clause: Sequence[tuple[str, str]], j: int) -> bool:
		return any((j + len(op) < len(clause) and tuple((clause[j + 1 + k][1] for k in range(len(op)))) == op for op in cls.__NEQ_OPS)) or any((0 <= j - len(op) and tuple((clause[j - len(op) + k][1] for k in range(len(op)))) == op for op in cls.__NEQ_OPS))
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperIdiomMatcher.__resolve_receiver_type()`
	@staticmethod
	def __open_paren_before(toks: Sequence[tuple[str, str]], close_i: int) -> int:
		depth, j = (0, close_i)
		while 0 <= j and 0 != (depth := depth + (1 if ')' == toks[j][1] else (-1 if '(' == toks[j][1] else 0))):
			j -= 1
		return j
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperIdiomMatcher.__collect_var_types()`
	@classmethod
	def __record_doc_var_types(cls, toks: Sequence[tuple[str, str]], doc_i: int, aliases: Mapping[str, str], vtypes: dict[str, str]) -> None:
		for m in cls.__DOC_VAR_RE.finditer(toks[doc_i][1]):
			raw_t = m.group(1).split('|', 1)[0].lstrip('\\')
			fq = (aliases[h] + raw_t[len(h):]) if (h := raw_t.split('\\', 1)[0]) in aliases else raw_t
			if fq and (vn := (m.group(2) or next((toks[j][1] for j in range(doc_i + 1, min(len(toks), doc_i + 5)) if 'VAR' == toks[j][0]), None))):
				vtypes[vn] = fq
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperIdiomMatcher.__match_method()`
	@classmethod
	def __resolve_receiver_type(cls, toks: Sequence[tuple[str, str]], arrow_i: int, aliases: Mapping[str, str], vtypes: Mapping[str, str]) -> str | None:
		if 0 < arrow_i and 'VAR' == toks[arrow_i - 1][0]:
			r: str | None = vtypes.get(toks[arrow_i - 1][1])
		elif 2 < arrow_i and 'ID' == toks[arrow_i - 1][0] and '->' == toks[arrow_i - 2][1] and '$this' == toks[arrow_i - 3][1]:
			r = vtypes.get('$' + toks[arrow_i - 1][1])
		elif 3 < arrow_i and ')' == toks[arrow_i - 1][1]:
			op_i = cls.__open_paren_before(toks, arrow_i - 1)
			r = CoreHelperCatalog.extract_class_arg(toks, op_i + 1, aliases) if 0 < op_i and 'df_o' == toks[op_i - 1][1].lower() else None
		else:
			r = None
		return r
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`CoreHelperIdiomMatcher.__is_array_key_null_check()`
	@staticmethod
	def __slice_conjunction(toks: Sequence[tuple[str, str]], start: int) -> list[tuple[str, str]]:
		out, depth = ([], 0)
		for j in range(start, min(len(toks), start + 24)):
			v = toks[j][1]
			if 0 == depth and (v in (')', ']', ';', '{', '}', ',') or ('|' == v and j + 1 < len(toks) and '|' == toks[j + 1][1])):
				break
			depth += 1 if v in ('(', '[') else (-1 if v in (')', ']') else 0)
			out.append(toks[j])
		return out
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoCoreReuseCheck.MagentoCoreReuseCheck.evaluate()`
	# @used-by tests/181–200/199.py::T199::t3
	@classmethod
	def match_source(cls, rel: str, raw: str, catalog: Mapping[str, Any], *, exempt_domains: frozenset[str]=frozenset()) -> list[tuple[str, str]]:
		toks, _ = PhpLexer.tokenize(raw)
		aliases, eff_ex = (CoreHelperCatalog.parse_use_aliases(toks), cls.__exempt_set(toks, exempt_domains))
		vtypes, out = (cls.__collect_var_types(toks, aliases), [])
		for i, (kind, val) in enumerate(toks):
			if 'ID' == kind and 0 <= (end := cls.__call_end(toks, i)):
				prev = toks[i - 1][1] if 0 < i else ''
				hit = cls.__match_method(rel, toks, i, (aliases, vtypes, catalog, eff_ex)) if '->' == prev else (None if '::' == prev or 'function' == prev.lower() else (cls.__match_df_o(rel, toks, i, (aliases, catalog, eff_ex)) if 'df_o' == val.lower() else cls.__match_stdlib(rel, toks, (i, end), (catalog, eff_ex))))
				if None is not hit:
					out.append(hit)
		return out