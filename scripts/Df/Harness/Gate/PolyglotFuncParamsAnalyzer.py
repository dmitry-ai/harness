# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from Df.Core.lib.fs import df_path_suffix
from Df.Harness.Gate.JsFuncParamsScanner import JsFuncParamsScanner
from Df.Harness.Gate.PhpFuncParamsScanner import PhpFuncParamsScanner
from Df.Harness.Xref.Java.Lexer import Lexer as JavaLexer
from Df.Harness.Xref.Java.Model import Model as JavaModel
import re
# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
class PolyglotFuncParamsAnalyzer:
	JS_EXTS = frozenset({'.cjs', '.js', '.jsx', '.mjs', '.ts', '.tsx'})
	PROD_FUNC_PARAMS_LIMIT = 4
	# 2026-12-27
	# "Decompose PHP header scanner for polyglot CODE-4 taxonomy hardening":
	# https://github.com/dmitry-ai/harness/issues/1083
	__JAVA_DI_ANNS = frozenset({'Autowired', 'Bean', 'ConstructorProperties', 'Inject', 'JsonCreator', 'Produces', 'Provides'})
	__JAVA_DOC_OV_RE = re.compile(r'(?:@override\b|\{@inheritdoc\b)', re.I)
	__JAVA_LAMBDA_PREV = frozenset({'(', ')', ',', ':', '=', '?', '{', 'return', 'yield'})
	# 2026-12-27
	# "Decompose PHP header scanner for polyglot CODE-4 taxonomy hardening":
	# https://github.com/dmitry-ai/harness/issues/1083
	__JAVA_OBJ_BASES = frozenset({'Object', 'java.lang.Object'})
	__JAVA_TEST_ANNS = frozenset({'ParameterizedTest'})
	__PHP_EXTS = frozenset({'.php', '.phtml'})
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`PolyglotFuncParamsAnalyzer.check_analyzed()`
	@classmethod
	def __check_fns(cls, rel_label: str, cur_fns: dict[str, dict[str, Any]], base_fns: dict[str, dict[str, Any]]) -> list[str]:
		errs, lim = ([], cls.PROD_FUNC_PARAMS_LIMIT)
		for qname, info in cur_fns.items():
			if info['exempt']:
				continue
			binfo = base_fns.get(qname)
			eff = max(lim, binfo['params']) if (None is not binfo and (not binfo['exempt']) and binfo['params'] > lim) else lim
			cnt, ln = (info['params'], info['lineno'])
			if cnt > eff:
				kind = 'legacy ratchet' if eff > lim else 'limit'
				errs.append(f'CODE-4: Function {rel_label}:{qname} (line {ln}) has {cnt} parameters, exceeding {kind} ({eff}); group arguments into a Value Object or Parameter Object')
		return errs
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`PolyglotFuncParamsAnalyzer.check_analyzed()`
	@classmethod
	def __check_lambdas(cls, rel_label: str, cur_lams: dict[str, list[tuple[int, int]]], base_lams: dict[str, list[tuple[int, int]]]) -> list[str]:
		errs, lim = ([], cls.PROD_FUNC_PARAMS_LIMIT)
		for scope, items in cur_lams.items():
			over = sorted(((c, ln) for c, ln in items if c > lim), key=lambda x: (-x[0], x[1]))
			b_over = sorted((c for c, _ in base_lams.get(scope, ()) if c > lim), reverse=True)
			for idx, (cnt, ln) in enumerate(over):
				eff = b_over[idx] if idx < len(b_over) else lim
				if cnt > eff:
					kind = 'legacy ratchet' if eff > lim else 'limit'
					errs.append(f'CODE-4: Closure/lambda in {rel_label}:{scope} (line {ln}) has {cnt} parameters, exceeding {kind} ({eff}); pass a structured Parameter Object')
		return errs
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`PolyglotFuncParamsAnalyzer.__extract_java()`
	# @used-by :meth:`PolyglotFuncParamsAnalyzer.__scan_java_lambdas()`
	@staticmethod
	def __count_java_params(toks: list[tuple[str, str, int]], open_p: int, close_p: int) -> int:
		segs, seg_s, depth = ([], open_p + 1, 0)
		for k in range(open_p + 1, close_p + 1):
			t = toks[k][1] if k < close_p else ','
			if ',' == t and 0 == depth:
				if seg_s < k:
					segs.append((seg_s, k))
				seg_s = k + 1
			elif t in ('(', '<', '[', '{'):
				depth += 1
			elif t in (')', '>', ']', '}') and 0 < depth:
				depth -= 1
		if segs and 'this' == toks[segs[0][1] - 1][1]:
			segs = segs[1:]
		return len(segs)
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`PolyglotFuncParamsAnalyzer.analyze_source()`
	@classmethod
	def __extract_java(cls, rel_path: str, source: str) -> dict[str, Any]:
		finfo = JavaModel.index_file(rel_path, source or '')
		toks, funcs, lams, seen = (finfo['tokens'], {}, {}, {})
		for dinfo in finfo['defs']:
			p_open = cls.__find_java_method_paren(toks, dinfo['lineno'], dinfo['body_start'], dinfo['name'])
			if -1 == p_open:
				continue
			p_close = JavaLexer.match_delim(toks, p_open, '(', ')')
			cnt = cls.__count_java_params(toks, p_open, p_close)
			qname = f"{dinfo['type_qual']}.{dinfo['name']}"
			seq = seen.get(qname, 0) + 1
			seen[qname] = seq
			key = qname if 1 == seq else f'{qname}#{seq}'
			funcs[key] = {'exempt': cls.__is_java_exempt(finfo, dinfo, p_open), 'lineno': dinfo['lineno'], 'params': cnt}
		# 2026-12-28
		# "Extract Java EnumConstScanner to harden Java CODE-4 checks":
		# https://github.com/dmitry-ai/harness/issues/1167
		cls.__scan_java_lambdas(toks, finfo['defs'], lams)
		return {'functions': funcs, 'lambdas': lams}
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`PolyglotFuncParamsAnalyzer.__extract_java()`
	@staticmethod
	def __find_java_method_paren(toks: list[tuple[str, str, int]], lineno: int, body_start: int, mname: str) -> int:
		r = -1
		for i in range(min(body_start, len(toks)) - 1, 0, -1):
			if toks[i][2] < lineno:
				break
			if '(' == toks[i][1] and mname == toks[i - 1][1] and lineno == toks[i - 1][2]:
				r = i
				break
		return r
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`PolyglotFuncParamsAnalyzer.__is_java_exempt()`
	@classmethod
	def __has_javadoc_override(cls, lines: list[str], anchor_line: int) -> bool:
		end_idx, r = (anchor_line - 2, False)
		if 0 <= end_idx and lines[end_idx].strip().endswith('*/'):
			st = end_idx
			while 0 <= st and (not lines[st].strip().startswith('/*')):
				st -= 1
			if 0 <= st and lines[st].strip().startswith('/**'):
				r = bool(cls.__JAVA_DOC_OV_RE.search('\n'.join(lines[st:end_idx + 1])))
		return r
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`PolyglotFuncParamsAnalyzer.__extract_java()`
	@classmethod
	def __is_java_exempt(cls, finfo: dict[str, Any], dinfo: dict[str, Any], p_open: int) -> bool:
		# 2026-12-27
		# "Decompose PHP header scanner for polyglot CODE-4 taxonomy hardening":
		# https://github.com/dmitry-ai/harness/issues/1083
		tinfo = finfo['types'].get(dinfo['type_fqn'], {})
		# 2026-12-28
		# "Extract Java EnumConstScanner to harden Java CODE-4 checks":
		# https://github.com/dmitry-ai/harness/issues/1167
		has_ov_ann, has_di_ann, has_test_ann, is_priv, is_static = cls.__java_header_info(finfo['tokens'], p_open)
		has_super = any((b not in cls.__JAVA_OBJ_BASES for b in tinfo.get('bases', ())))
		can_ov = has_super and (not is_priv) and (not is_static) and (not dinfo['is_ctor'])
		ov_ok = can_ov and (dinfo['has_override'] or has_ov_ann or cls.__has_javadoc_override(finfo['lines'], dinfo['doc_anchor_line']))
		test_ok = has_test_ann and cls.__is_java_test_path(finfo['rel_path'])
		return ov_ok or ('record' == tinfo.get('kind', '') and dinfo['is_ctor']) or has_di_ann or test_ok
	# 2026-12-27
	# "Decompose PHP header scanner for polyglot CODE-4 taxonomy hardening":
	# https://github.com/dmitry-ai/harness/issues/1083
	# @used-by :meth:`PolyglotFuncParamsAnalyzer.__is_java_exempt()`
	@staticmethod
	def __is_java_test_path(rel_path: str) -> bool:
		from Df.Harness.Tdd.CodeClassifier import CodeClassifier
		return CodeClassifier.is_test_file(rel_path)
	# 2026-12-27
	# "Decompose PHP header scanner for polyglot CODE-4 taxonomy hardening":
	# https://github.com/dmitry-ai/harness/issues/1083
	# @used-by :meth:`PolyglotFuncParamsAnalyzer.__is_java_exempt()`
	@classmethod
	def __java_header_info(cls, toks: list[tuple[str, str, int]], p_open: int) -> tuple[bool, bool, bool, bool, bool]:
		# 2026-12-28
		# "Extract Java EnumConstScanner to harden Java CODE-4 checks":
		# https://github.com/dmitry-ai/harness/issues/1167
		i, has_ov, has_di, has_test, mods = (cls.__java_header_start(toks, p_open), False, False, False, set())
		while i < p_open:
			if '@' == toks[i][1] and i + 1 < p_open and 'word' == toks[i + 1][0]:
				j = i + 1
				while j + 2 < p_open and '.' == toks[j + 1][1] and 'word' == toks[j + 2][0]:
					j += 2
				ann = toks[j][1]
				has_ov = has_ov or 'Override' == ann
				has_di = has_di or ann in cls.__JAVA_DI_ANNS
				has_test = has_test or ann in cls.__JAVA_TEST_ANNS
				i = JavaLexer.skip_annotation(toks, i, p_open)
			else:
				mods.add(toks[i][1] if 'word' == toks[i][0] else '')
				i += 1
		return (has_ov, has_di, has_test, 'private' in mods, 'static' in mods)
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`PolyglotFuncParamsAnalyzer.__java_header_info()`
	@staticmethod
	def __java_header_start(toks: list[tuple[str, str, int]], p_open: int) -> int:
		start, pdepth = (p_open - 1, 0)
		while 0 <= start:
			t = toks[start][1]
			if ')' == t:
				pdepth += 1
			elif '(' == t and 0 < pdepth:
				pdepth -= 1
			elif 0 == pdepth and t in (';', '{', '}'):
				break
			start -= 1
		return start + 1
	# 2026-12-28
	# "Extract Java EnumConstScanner to harden Java CODE-4 checks":
	# https://github.com/dmitry-ai/harness/issues/1167
	# @used-by :meth:`PolyglotFuncParamsAnalyzer.__scan_java_lambdas()`
	@staticmethod
	def __java_lambda_scope(defs: list[dict[str, Any]], idx: int) -> str:
		best = max((d for d in defs if d['body_start'] < idx < d['body_end']), key=lambda d: d['body_start'], default=None)
		return f"{best['type_qual']}.{best['sig']}" if None is not best else '<lambda>'
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`PolyglotFuncParamsAnalyzer.__extract_java()`
	@classmethod
	def __scan_java_lambdas(cls, toks: list[tuple[str, str, int]], defs: list[dict[str, Any]], lams: dict[str, list[tuple[int, int]]]) -> None:
		n = len(toks)
		for i, (_, txt, ln) in enumerate(toks):
			prev = toks[i - 1][1] if 0 < i else ''
			ok_prev = prev in cls.__JAVA_LAMBDA_PREV or (2 <= i and '-' == toks[i - 2][1] and '>' == prev)
			if '(' == txt and ok_prev:
				cl = JavaLexer.match_delim(toks, i, '(', ')')
				if cl + 2 < n and '-' == toks[cl + 1][1] and '>' == toks[cl + 2][1]:
					# 2026-12-28
					# "Extract Java EnumConstScanner to harden Java CODE-4 checks":
					# https://github.com/dmitry-ai/harness/issues/1167
					lams.setdefault(cls.__java_lambda_scope(defs, i), []).append((cls.__count_java_params(toks, i, cl), ln))
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`Df.Harness.Arch.PreflightSourceGuards.PreflightSourceGuards.__check_nonpy()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code4FuncParamsCheck.Code4FuncParamsCheck.evaluate()`
	# @used-by :meth:`PolyglotFuncParamsAnalyzer.check()`
	# @used-by :meth:`PolyglotFuncParamsAnalyzer.check_analyzed()`
	@classmethod
	def analyze_source(cls, rel_path: str, source: str, *, js_tokens: Sequence[tuple[str, str, int]] | None=None) -> dict[str, Any]:
		suf = df_path_suffix(rel_path)
		if suf in cls.__PHP_EXTS:
			r = PhpFuncParamsScanner.extract(rel_path, source)
		elif suf in cls.JS_EXTS:
			r = JsFuncParamsScanner.extract(source, tokens=js_tokens)
		elif '.java' == suf:
			r = cls.__extract_java(rel_path, source)
		else:
			r = {'functions': {}, 'lambdas': {}}
		return r
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by tests/41–60/45.py::T45::t1
	# @used-by tests/41–60/45.py::T45::t10
	# @used-by tests/41–60/45.py::T45::t11
	# @used-by tests/41–60/45.py::T45::t12
	# @used-by tests/41–60/45.py::T45::t13
	# @used-by tests/41–60/45.py::T45::t14
	# @used-by tests/41–60/45.py::T45::t15
	# @used-by tests/41–60/45.py::T45::t16
	# @used-by tests/41–60/45.py::T45::t17
	# @used-by tests/41–60/45.py::T45::t18
	# @used-by tests/41–60/45.py::T45::t19
	# @used-by tests/41–60/45.py::T45::t2
	# @used-by tests/41–60/45.py::T45::t20
	# @used-by tests/41–60/45.py::T45::t21
	# @used-by tests/41–60/45.py::T45::t22
	# @used-by tests/41–60/45.py::T45::t23
	# @used-by tests/41–60/45.py::T45::t24
	# @used-by tests/41–60/45.py::T45::t25
	# @used-by tests/41–60/45.py::T45::t26
	# @used-by tests/41–60/45.py::T45::t3
	# @used-by tests/41–60/45.py::T45::t4
	# @used-by tests/41–60/45.py::T45::t5
	# @used-by tests/41–60/45.py::T45::t6
	@classmethod
	def check(cls, rel_path: str, source: str, *, baseline_source: str | None=None, js_tokens: Sequence[tuple[str, str, int]] | None=None) -> list[str]:
		cur = cls.analyze_source(rel_path, source, js_tokens=js_tokens)
		return cls.check_analyzed(rel_path, cur, baseline_source=baseline_source) if cls.has_over_limit(cur) else []
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`Df.Harness.Arch.PreflightSourceGuards.PreflightSourceGuards.__check_nonpy()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code4FuncParamsCheck.Code4FuncParamsCheck.evaluate()`
	# @used-by :meth:`PolyglotFuncParamsAnalyzer.check()`
	@classmethod
	def check_analyzed(cls, rel_path: str, cur: dict[str, Any], *, baseline_source: str | None=None) -> list[str]:
		rel_label = Path(rel_path).as_posix()
		base = cls.analyze_source(rel_path, baseline_source) if None is not baseline_source else {'functions': {}, 'lambdas': {}}
		return cls.__check_fns(rel_label, cur['functions'], base['functions']) + cls.__check_lambdas(rel_label, cur['lambdas'], base['lambdas'])
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`Df.Harness.Arch.PreflightSourceGuards.PreflightSourceGuards.__check_nonpy()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code4FuncParamsCheck.Code4FuncParamsCheck.evaluate()`
	# @used-by :meth:`PolyglotFuncParamsAnalyzer.check()`
	@classmethod
	def has_over_limit(cls, cur: dict[str, Any]) -> bool:
		lim = cls.PROD_FUNC_PARAMS_LIMIT
		return any(((not i['exempt']) and i['params'] > lim for i in cur['functions'].values())) or any((c > lim for items in cur['lambdas'].values() for c, _ in items))