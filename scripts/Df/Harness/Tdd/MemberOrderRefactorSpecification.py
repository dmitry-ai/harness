# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Core.lib.fs import df_path_suffix
from Df.Core.lib.text.source import df_match_delim
import ast
import re
# 2026-12-29
# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
# https://github.com/dmitry-ai/harness/issues/1247
class MemberOrderRefactorSpecification:
	__JAVA_EXTS = frozenset({'.java'})
	__JS_EXTS = frozenset({'.cjs', '.js', '.jsx', '.mjs', '.ts', '.tsx'})
	__JS_LEX_CFG = {'line_slash': True, 'nl_significant': True, 'regex_slash': True, 'shebang_code': True, 'template_tick': True}
	__JS_MODS = frozenset({'*', 'abstract', 'accessor', 'async', 'declare', 'get', 'override', 'private', 'protected', 'public', 'readonly', 'set', 'static'})
	__JS_SKIP = frozenset({'case', 'catch', 'class', 'const', 'default', 'do', 'else', 'export', 'extends', 'finally', 'for', 'function', 'if', 'implements', 'import', 'let', 'new', 'return', 'static', 'switch', 'throw', 'try', 'var', 'while', 'with'})
	__PY_CODING_RE = re.compile(r'coding[:=]\s*[-\w.]+')
	__PY_EXTS = frozenset({'.py'})
	__PY_STATIC_DECS = frozenset({'classmethod', 'staticmethod'})
	__SUPPORTED_EXTS = __PY_EXTS | __JS_EXTS | __JAVA_EXTS
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`MemberOrderRefactorSpecification.__java_parts()`
	# @used-by :meth:`MemberOrderRefactorSpecification.__js_parts()`
	@classmethod
	def __build_token_skeleton(cls, src: str, toks: list[tuple[str, str, int]], spans: list[tuple[int, int, str, bool]]) -> tuple[tuple[tuple[str, str, bool, bool], ...], dict[tuple[str, int, bool], list[tuple[tuple[str, str, bool, bool], ...]]]]:
		gaps = cls.__tag_token_gaps(src, toks)
		if None is gaps:
			r: tuple[tuple[tuple[str, str, bool, bool], ...], dict[tuple[str, int, bool], list[tuple[tuple[str, str, bool, bool], ...]]]] = ((), {})
		else:
			enc = lambda lo, hi: tuple(((toks[j][0], toks[j][1], j > lo and toks[j][2] > toks[j - 1][2], j > lo and gaps[j]) for j in range(lo, hi)))
			skel, methods, pos, run_id = ([], {}, 0, 0)
			for start, end, scope, is_static in cls.__filter_outer_spans(spans):
				if pos < start:
					skel.extend(enc(pos, start))
					run_id += 1
				asi_hz = bool(skel) and '__METHOD__' != skel[-1][0] and skel[-1][1] not in ('{', '}', ';')
				skel.append(('__METHOD__', scope, asi_hz and toks[start][1] in ('*', '['), False))
				methods.setdefault((scope, run_id, is_static), []).append(enc(start, end))
				pos = end
			skel.extend(enc(pos, len(toks)))
			r = (tuple(skel), methods)
		return r
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`MemberOrderRefactorSpecification.__build_token_skeleton()`
	@staticmethod
	def __filter_outer_spans(spans: list[tuple[int, int, str, bool]]) -> list[tuple[int, int, str, bool]]:
		out, last_end = ([], -1)
		for span in sorted(spans, key=lambda x: (x[0], -x[1])):
			if span[0] >= last_end and span[0] < span[1]:
				out.append(span)
				last_end = span[1]
		return out
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`MemberOrderRefactorSpecification.__java_parts()`
	@staticmethod
	def __java_def_span(toks: list[tuple[str, str, int]], dinfo: dict[str, Any]) -> tuple[int, int, str, bool] | None:
		lineno, body_start, body_end, mname = (int(dinfo['lineno']), int(dinfo['body_start']), int(dinfo['body_end']), str(dinfo['name']))
		p_open = -1
		for i in range(min(body_start, len(toks)) - 1, 0, -1):
			if toks[i][2] < lineno:
				break
			if '(' == toks[i][1] and mname == toks[i - 1][1] and lineno == toks[i - 1][2]:
				p_open = i
				break
		if -1 == p_open:
			r: tuple[int, int, str, bool] | None = None
		else:
			start = MemberOrderRefactorSpecification.__java_header_start(toks, p_open)
			r = (start, min(len(toks), body_end + 1), str(dinfo['type_fqn']), any(('word' == toks[k][0] and 'static' == toks[k][1] for k in range(start, p_open))))
		return r
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`MemberOrderRefactorSpecification.__java_def_span()`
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
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`MemberOrderRefactorSpecification.is_member_order_only()`
	@classmethod
	def __java_parts(cls, rel_path: str, source: str) -> tuple[tuple[tuple[str, str, bool, bool], ...], dict[tuple[str, int, bool], list[tuple[tuple[str, str, bool, bool], ...]]]]:
		from Df.Harness.Xref.Java.Model import Model as JavaModel
		finfo = JavaModel.index_file(rel_path, source)
		toks = finfo['tokens']
		return cls.__build_token_skeleton(source, toks, [sp for dinfo in finfo['defs'] if (not dinfo.get('is_anon')) and None is not (sp := cls.__java_def_span(toks, dinfo))])
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`MemberOrderRefactorSpecification.__js_parts()`
	@staticmethod
	def __js_advance_delim(st: dict[str, Any], kind: str, txt: str, i: int) -> bool:
		r = True
		if 'punct' == kind and '{' == txt:
			st['p_stack'].append(st['p_depth'])
			st['p_depth'] = 0
			st['stack'].append(st['body_opens'].get(i, ('block', '')))
		elif 'punct' == kind and '}' == txt and st['stack']:
			st['stack'].pop()
			st['p_depth'] = st['p_stack'].pop()
		elif 'punct' == kind and txt in ('(', ')'):
			st['p_depth'] = st['p_depth'] + 1 if '(' == txt else max(0, st['p_depth'] - 1)
		else:
			r = False
		return r
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`MemberOrderRefactorSpecification.__js_parts()`
	@staticmethod
	def __js_find_class_brace(toks: list[tuple[str, str, int]], idx: int) -> tuple[str, int]:
		n, j = (len(toks), idx + 1)
		cname = toks[j][1] if j < n and 'word' == toks[j][0] and toks[j][1] not in ('extends', 'implements') else '<anon>'
		while j < n and '{' != toks[j][1]:
			t = toks[j][1]
			j = df_match_delim(toks, j, t, ')' if '(' == t else '>') + 1 if t in ('(', '<') else j + 1
		return (cname, j if j < n else -1)
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`MemberOrderRefactorSpecification.__js_step_member()`
	@classmethod
	def __js_member_start(cls, toks: list[tuple[str, str, int]], idx: int) -> tuple[int, bool, bool]:
		j, is_ambient, is_static = (idx - 2 if 0 < idx and toks[idx - 1][1] in ('#', '*') else idx - 1, False, False)
		while 0 <= j:
			t = toks[j][1]
			if t in cls.__JS_MODS and (0 == j or '.' != toks[j - 1][1]):
				is_ambient, is_static, j = (is_ambient or 'declare' == t, is_static or 'static' == t, j - 1)
			else:
				nxt = cls.__js_step_back_dec(toks, j)
				if -2 == nxt:
					break
				j = nxt
		return (j + 1, is_ambient, is_static)
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`MemberOrderRefactorSpecification.is_member_order_only()`
	@classmethod
	def __js_parts(cls, source: str) -> tuple[tuple[tuple[str, str, bool, bool], ...], dict[tuple[str, int, bool], list[tuple[tuple[str, str, bool, bool], ...]]]]:
		toks = cls.__js_tokenize(source)
		if None is toks:
			r: tuple[tuple[tuple[str, str, bool, bool], ...], dict[tuple[str, int, bool], list[tuple[tuple[str, str, bool, bool], ...]]]] = ((), {})
		else:
			st: dict[str, Any] = {'body_opens': {}, 'p_depth': 0, 'p_stack': [], 'seq': 0, 'spans': [], 'stack': []}
			for i, (kind, txt, _) in enumerate(toks):
				if cls.__js_advance_delim(st, kind, txt, i):
					continue
				if 'word' == kind and 'class' == txt and (0 == i or '.' != toks[i - 1][1]):
					cname, br = cls.__js_find_class_brace(toks, i)
					if -1 != br and br not in st['body_opens']:
						st['seq'] += 1
						st['body_opens'][br] = ('class', f"{cname}#{st['seq']}")
				elif 'word' == kind and 0 == st['p_depth'] and st['stack'] and 'class' == st['stack'][-1][0]:
					cls.__js_step_member(st, toks, i)
			r = cls.__build_token_skeleton(source, toks, st['spans'])
		return r
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`MemberOrderRefactorSpecification.__js_member_start()`
	@staticmethod
	def __js_step_back_dec(toks: list[tuple[str, str, int]], j: int) -> int:
		from Df.Harness.Gate.JsTypeContextTracker import JsTypeContextTracker
		k = JsTypeContextTracker.back_match_delim(toks, j, '(', ')') - 1 if ')' == toks[j][1] else j
		if 0 <= k and 'word' == toks[k][0]:
			while 2 <= k and '.' == toks[k - 1][1] and 'word' == toks[k - 2][0]:
				k -= 2
		return k - 2 if 1 <= k and '@' == toks[k - 1][1] else -2
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`MemberOrderRefactorSpecification.__js_parts()`
	@classmethod
	def __js_step_member(cls, st: dict[str, Any], toks: list[tuple[str, str, int]], i: int) -> None:
		from Df.Harness.Gate.JsTypeContextTracker import JsTypeContextTracker
		name, n = (toks[i][1], len(toks))
		if name not in cls.__JS_SKIP and JsTypeContextTracker.is_class_member_start(toks, i):
			start, is_ambient, is_static = cls.__js_member_start(toks, i)
			if not is_ambient:
				j = i + 2 if i + 1 < n and '?' == toks[i + 1][1] else i + 1
				j = df_match_delim(toks, j, '<', '>') + 1 if j < n and '<' == toks[j][1] else j
				if j < n and '(' == toks[j][1]:
					p_close = df_match_delim(toks, j, '(', ')')
					brace_i = JsTypeContextTracker.skip_ret_type(toks, p_close + 1, set(), for_arrow=False)
					if brace_i < n and '{' == toks[brace_i][1]:
						end_i = df_match_delim(toks, brace_i, '{', '}') + 1
						st['spans'].append((start, end_i, st['stack'][-1][1], is_static))
						st['body_opens'][brace_i] = ('block', '')
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`MemberOrderRefactorSpecification.__js_tokenize()`
	@staticmethod
	def __js_tok_kind(t: str) -> str:
		return 'shebang' if t.startswith('#!') else ('str' if t[0] in ("'", '"', '`') else ('regex' if 1 < len(t) and '/' == t[0] else ('word' if t[0].isalpha() or t[0] in ('_', '$') else 'punct')))
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`MemberOrderRefactorSpecification.__js_parts()`
	@classmethod
	def __js_tokenize(cls, source: str) -> list[tuple[str, str, int]] | None:
		from Df.Harness.Tdd.CLikeCommentLexer import CLikeCommentLexer
		res = CLikeCommentLexer(source, cls.__JS_LEX_CFG).lex()
		if None is res:
			r: list[tuple[str, str, int]] | None = None
		else:
			raw, toks, line, i, n = (res[0], [], 1, 0, len(res[0]))
			while i < n:
				t = raw[i]
				if '\n' == t:
					line, i = (line + 1, i + 1)
				elif '=' == t and i + 1 < n and '>' == raw[i + 1]:
					toks.append(('punct', '=>', line))
					i += 2
				else:
					toks.append((cls.__js_tok_kind(t), t, line))
					i += 1
			r = toks
		return r
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`MemberOrderRefactorSpecification.__py_node_eq()`
	@classmethod
	def __py_class_eq(cls, old_cls: ast.ClassDef, new_cls: ast.ClassDef) -> bool:
		hdr = lambda n: (n.name, *(tuple((ast.dump(x, include_attributes=False) for x in xs)) for xs in (n.bases, n.keywords, n.decorator_list, getattr(n, 'type_params', ()))))
		if hdr(old_cls) != hdr(new_cls):
			r = False
		else:
			oruns, nruns = (cls.__py_class_runs(old_cls.body), cls.__py_class_runs(new_cls.body))
			r = len(oruns) == len(nruns) and all((ok == nk and (cls.__py_run_eq(ov, nv) if ok else cls.__py_node_eq(ov, nv)) for (ok, ov), (nk, nv) in zip(oruns, nruns)))
		return r
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`MemberOrderRefactorSpecification.__py_class_eq()`
	@staticmethod
	def __py_class_runs(body: list[ast.stmt]) -> list[tuple[bool, Any]]:
		runs: list[tuple[bool, Any]] = []
		for stmt in body:
			if not isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
				runs.append((False, stmt))
			elif runs and runs[-1][0]:
				runs[-1][1].append(stmt)
			else:
				runs.append((True, [stmt]))
		return runs
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`MemberOrderRefactorSpecification.is_member_order_only()`
	@classmethod
	def __py_equivalent(cls, old_text: str, new_text: str) -> bool:
		ctrl = lambda s: tuple(((i, ln) for i, ln in enumerate(s.splitlines()[:2], 1) if (1 == i and ln.startswith('#!')) or (ln.lstrip().startswith('#') and None is not cls.__PY_CODING_RE.search(ln))))
		try:
			r = ctrl(old_text) == ctrl(new_text) and cls.__py_seq_eq(ast.parse(old_text).body, ast.parse(new_text).body)
		except SyntaxError:
			r = False
		return r
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`MemberOrderRefactorSpecification.has_py_header_conflict()`
	@staticmethod
	def __py_header_names(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> set[str]:
		args = fn.args
		anns = [a.annotation for a in (*args.posonlyargs, *args.args, *args.kwonlyargs, args.vararg, args.kwarg) if None is not a and None is not a.annotation]
		roots = [*fn.decorator_list, *getattr(fn, 'type_params', ()), *args.defaults, *(x for x in args.kw_defaults if None is not x), *anns, *([fn.returns] if None is not fn.returns else [])]
		return {n.id for root in roots for n in ast.walk(root) if isinstance(n, ast.Name)}
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`MemberOrderRefactorSpecification.__py_run_eq()`
	# @used-by :meth:`MemberOrderRefactorSpecification.has_py_header_conflict()`
	@classmethod
	def __py_is_static(cls, node: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
		return any(((d.id if isinstance(d, ast.Name) else (d.attr if isinstance(d, ast.Attribute) else '')) in cls.__PY_STATIC_DECS for d in node.decorator_list))
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`MemberOrderRefactorSpecification.__py_class_eq()`
	# @used-by :meth:`MemberOrderRefactorSpecification.__py_seq_eq()`
	@classmethod
	def __py_node_eq(cls, a: Any, b: Any) -> bool:
		if type(a) is not type(b):
			r = False
		elif isinstance(a, ast.ClassDef):
			r = cls.__py_class_eq(a, b)
		elif not isinstance(a, ast.AST):
			r = cls.__py_seq_eq(a, b) if isinstance(a, list) else a == b
		else:
			r = ast.dump(a, include_attributes=False) == ast.dump(b, include_attributes=False) or all((cls.__py_node_eq(getattr(a, f), getattr(b, f)) for f in a._fields))
		return r
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`MemberOrderRefactorSpecification.__py_class_eq()`
	@classmethod
	def __py_run_eq(cls, old_run: list[ast.FunctionDef | ast.AsyncFunctionDef], new_run: list[ast.FunctionDef | ast.AsyncFunctionDef]) -> bool:
		if cls.__py_seq_eq(old_run, new_run):
			r = True
		elif cls.has_py_header_conflict(old_run):
			r = False
		else:
			part = lambda run, st: [m for m in run if st == cls.__py_is_static(m)]
			r = cls.__py_seq_eq(part(old_run, False), part(new_run, False)) and cls.__py_seq_eq(part(old_run, True), part(new_run, True))
		return r
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`MemberOrderRefactorSpecification.__py_equivalent()`
	# @used-by :meth:`MemberOrderRefactorSpecification.__py_node_eq()`
	# @used-by :meth:`MemberOrderRefactorSpecification.__py_run_eq()`
	@classmethod
	def __py_seq_eq(cls, old_items: list[Any], new_items: list[Any]) -> bool:
		return len(old_items) == len(new_items) and all((cls.__py_node_eq(a, b) for a, b in zip(old_items, new_items)))
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`MemberOrderRefactorSpecification.__tag_token_gaps()`
	@staticmethod
	def __skip_ws_comments(src: str, pos: int) -> int:
		n = len(src)
		while 0 <= pos < n:
			if src[pos] in ' \t\r\n':
				pos += 1
			elif src.startswith('//', pos):
				nl = src.find('\n', pos + 2)
				pos = n if -1 == nl else nl + 1
			elif src.startswith('/*', pos):
				end = src.find('*/', pos + 2)
				pos = -1 if -1 == end else end + 2
			else:
				break
		return pos
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`MemberOrderRefactorSpecification.is_member_order_only()`
	@staticmethod
	def __strictly_reduces_violations(rel: str, old_text: str, new_text: str) -> bool:
		from Df.Harness.Gate.PolyglotMemberStaticOrderAnalyzer import PolyglotMemberStaticOrderAnalyzer
		old_v, new_v = (PolyglotMemberStaticOrderAnalyzer.analyze_source(rel, old_text), PolyglotMemberStaticOrderAnalyzer.analyze_source(rel, new_text))
		return sum((len(v) for v in old_v.values())) > sum((len(v) for v in new_v.values())) and all((len(new_v.get(k, ())) <= len(old_v.get(k, ())) for k in set(old_v) | set(new_v)))
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`MemberOrderRefactorSpecification.__build_token_skeleton()`
	@classmethod
	def __tag_token_gaps(cls, src: str, toks: list[tuple[str, str, int]]) -> list[bool] | None:
		gaps, pos, prev = ([], 0, 0)
		for _, txt, _ in toks:
			pos = cls.__skip_ws_comments(src, pos)
			if 0 > pos or (not src.startswith(txt, pos)):
				gaps = []
				break
			gaps.append(pos > prev)
			prev = pos = pos + len(txt)
		return gaps if len(gaps) == len(toks) else None
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`Df.Harness.Gate.PythonMemberOrderFixer.PythonMemberOrderFixer.__reorder_class()`
	# @used-by :meth:`MemberOrderRefactorSpecification.__py_run_eq()`
	@classmethod
	def has_py_header_conflict(cls, methods: list[ast.FunctionDef | ast.AsyncFunctionDef]) -> bool:
		seen_static: list[tuple[str, set[str]]] = []
		r = False
		for fn in methods:
			names = cls.__py_header_names(fn)
			if cls.__py_is_static(fn):
				seen_static.append((fn.name, names))
			elif any((sname == fn.name or sname in names or fn.name in snames for sname, snames in seen_static)):
				r = True
				break
		return r
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`Df.Harness.Arch.DiffCohesionSpecification.DiffCohesionSpecification.__active_prod_files()`
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__is_comment_only_staged()`
	# @used-by :meth:`Df.Harness.Arch.TriggerClassifier.TriggerClassifier.classify_code_change()`
	# @used-by :meth:`Df.Harness.Gate.PythonMemberOrderFixer.PythonMemberOrderFixer.fix_python_source()`
	# @used-by :meth:`Df.Harness.Git.DiffPlanePuritySpecification.DiffPlanePuritySpecification.__classify_one()`
	# @used-by :meth:`Df.Harness.Tdd.DiffExecutability.DiffExecutability.__classify_modified_entry()`
	# @used-by :meth:`Df.Harness.Tdd.DiffExecutability.DiffExecutability.__classify_modified_text()`
	# @used-by tests/121–140/131.py::T131::t1
	# @used-by tests/121–140/131.py::T131::t11
	# @used-by tests/121–140/131.py::T131::t12
	# @used-by tests/121–140/131.py::T131::t2
	# @used-by tests/121–140/131.py::T131::t3
	# @used-by tests/121–140/131.py::T131::t4
	# @used-by tests/121–140/131.py::T131::t8
	# @used-by tests/121–140/131.py::T131::t9
	@classmethod
	def is_member_order_only(cls, path: str | Path, old_text: str | None, new_text: str | None) -> bool:
		rel = str(path or '').replace('\\', '/')
		suf = df_path_suffix(rel)
		has_cand = isinstance(old_text, str) and ('class ' in old_text and ('@staticmethod' in old_text or '@classmethod' in old_text) if suf in cls.__PY_EXTS else ('class' in old_text and 'static' in old_text if suf in cls.__JS_EXTS else 'static' in old_text))
		if (not has_cand) or (not isinstance(new_text, str)) or old_text == new_text or suf not in cls.__SUPPORTED_EXTS or (not cls.__strictly_reduces_violations(rel, old_text, new_text)):
			r = False
		elif suf in cls.__PY_EXTS:
			r = cls.__py_equivalent(old_text, new_text)
		else:
			op, np = (cls.__js_parts(old_text), cls.__js_parts(new_text)) if suf in cls.__JS_EXTS else (cls.__java_parts(rel, old_text), cls.__java_parts(rel, new_text))
			r = bool(op[1]) and op == np
		return r