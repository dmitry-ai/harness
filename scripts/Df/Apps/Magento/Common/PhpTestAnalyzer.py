# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from typing import Any
from Df.Apps.Magento.Common.PhpLexer import PhpLexer
import re
# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
class PhpTestAnalyzer:
	EXPR_LEAD_KW = frozenset({'and', 'as', 'case', 'clone', 'die', 'echo', 'else', 'elseif', 'exit', 'from', 'include', 'include_once', 'match', 'new', 'or', 'print', 'require', 'require_once', 'return', 'throw', 'xor', 'yield'})
	NON_CALL_PREV = frozenset({'::', '->', 'const', 'function', 'new', 'use'})
	# 2026-12-27 "Strict mage2pro PHPUnit hygiene": https://github.com/dmitry-ai/harness/issues/1076
	__CLASS_DECL_RE = re.compile(r'(?<!::)\bclass\s+([A-Za-z_]\w*)\b')
	__HYPHEN_RE = re.compile(r'(\d+(?:\.\d+)*)\s+-\s+\d+(?:\.\d+)*')
	__LEX_MASK_RE = re.compile(r"<<<[ \t]*(['\"]?)([A-Za-z_]\w*)\1[ \t]*\n(?:[\s\S]*?\n)?[ \t]*\2(?![A-Za-z0-9_])|/\*[\s\S]*?(?:\*/|$)|//[^\n]*|#(?!\[)[^\n]*|'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"")
	__MEMBER_ID_RE = re.compile(r'\bfunction\s+([A-Za-z_]\w*)|\bconst\s+([A-Za-z_]\w*)|(\$[A-Za-z_]\w*)')
	__NEW_CLASS_RE = re.compile(r'\bnew\s+class\b')
	__STUB_FNS = frozenset({'createconfiguredstub', 'createmock', 'createstub'})
	__TEST_TAG_RE = re.compile(r'(?:^|[\s*])@test(?:\s|$|\*/)')
	__VAR_TAG_RE = re.compile(r'@var\s+([^\s*]+)\s+(\$[A-Za-z_]\w*)')
	__VER_COMP_RE = re.compile(r'^(>=|>|\^|~|==|=)?(\d+)(?:\.(\d+|[*xX]))?(?:\.(?:\d+|[*xX]))?(?:-[A-Za-z0-9.]+)?$')
	# 2026-12-27 "Strict mage2pro PHPUnit hygiene": https://github.com/dmitry-ai/harness/issues/1076
	# @used-by :meth:`PhpTestAnalyzer.__close_spacing_brace()`
	@classmethod
	def __check_class_gaps(cls, raw_lines: Sequence[str], code_lines: Sequence[str], close_ln: int, active: dict[str, Any]) -> list[tuple[str, str, int, int]]:
		out: list[tuple[str, str, int, int]] = []
		ends: list[int] = active['ends']
		if close_ln > active['open_ln'] and 1 < len(ends):
			spans = [(active['open_ln'] + 1 if 0 == k else ends[k - 1] + 1, ln) for k, ln in enumerate(ends)]
			labels = [cls.__member_label(code_lines, s, e, k) for k, (s, e) in enumerate(spans)]
			for idx, end_ln in enumerate(ends[:-1]):
				nxt = end_ln + 1
				while nxt < close_ln and (not raw_lines[nxt - 1].strip()):
					nxt += 1
				gap = 0 if ends[idx + 1] == end_ln else nxt - end_ln - 1
				if 1 != gap:
					out.append((active['name'], f'{labels[idx]}->{labels[idx + 1]}', nxt, gap))
		return out
	# 2026-12-27 "Strict mage2pro PHPUnit hygiene": https://github.com/dmitry-ai/harness/issues/1076
	# @used-by :meth:`PhpTestAnalyzer.find_stub_var_overwrites()`
	@classmethod
	def __check_stub_doc(cls, doc: str, var_name: str, need: str, ctx: tuple[str, dict[str, str]]) -> bool:
		ns, aliases = ctx
		r = False
		for m in cls.__VAR_TAG_RE.finditer(doc or ''):
			if var_name == m.group(2):
				parts = [cls.resolve_name(p, ns, aliases) for p in m.group(1).split('&') if p.strip()]
				if not any((p == need or p.endswith(f'\\{need}') for p in parts)):
					r = True
					break
		return r
	# 2026-12-27 "Strict mage2pro PHPUnit hygiene": https://github.com/dmitry-ai/harness/issues/1076
	# @used-by :meth:`PhpTestAnalyzer.__step_spacing_chars()`
	@classmethod
	def __close_spacing_brace(cls, ln: int, st: dict[str, Any], sink: tuple[Sequence[str], Sequence[str], list[tuple[str, str, int, int]]]) -> None:
		act = st['active']
		if None is not act:
			if st['depth'] == act['body_depth'] + 1:
				act['ends'].append(ln)
			elif st['depth'] == act['body_depth']:
				sink[2].extend(cls.__check_class_gaps(sink[0], sink[1], ln, act))
				st['active'] = None
		st['depth'] = max(0, st['depth'] - 1)
	# 2026-12-27 "Strict mage2pro PHPUnit hygiene": https://github.com/dmitry-ai/harness/issues/1076
	# @used-by :meth:`PhpTestAnalyzer.find_stub_var_overwrites()`
	@classmethod
	def __match_stub_assign(cls, toks: Sequence[tuple[str, str]], i: int) -> tuple[str, str, int] | None:
		r: tuple[str, str, int] | None = None
		if 'VAR' == toks[i][0] and ('OP', '=') == toks[i + 1] and 'ID' == toks[i + 4][0] and ('OP', '(') == toks[i + 5]:
			recv, fn = ((toks[i + 2][1].lower(), toks[i + 3][1]), toks[i + 4][1].lower())
			if recv in (('self', '::'), ('$this', '->')) and fn in cls.__STUB_FNS:
				semi = PhpLexer.skip_balanced(toks, i + 6, '(', ')')
				while semi < len(toks) and ';' != toks[semi][1]:
					semi += 1
				r = (toks[i][1], 'mockobject' if 'createmock' == fn else 'stub', semi)
		return r
	# 2026-12-27 "Strict mage2pro PHPUnit hygiene": https://github.com/dmitry-ai/harness/issues/1076
	# @used-by :meth:`PhpTestAnalyzer.__check_class_gaps()`
	@classmethod
	def __member_label(cls, code_lines: Sequence[str], start_ln: int, end_ln: int, idx: int) -> str:
		seg = ' '.join((ln.strip() for ln in code_lines[max(0, start_ln - 1):end_ln] if ln.strip()))
		m = cls.__MEMBER_ID_RE.search(seg)
		return (m.group(1) or m.group(2) or m.group(3)).lower() if None is not m else f'#{idx}'
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :meth:`PhpTestAnalyzer.parse_min_php()`
	@classmethod
	def __parse_branch_min(cls, branch: str) -> tuple[int, int] | None:
		clean = re.sub(r'([<>!=~^])\s+(?=\d)', r'\1', cls.__HYPHEN_RE.sub(r'\1', branch))
		bounds: list[tuple[int, int]] = []
		for tok in re.split(r'[\s,]+', clean.strip()):
			if tok and (not tok.startswith(('<', '!='))):
				m = cls.__VER_COMP_RE.match(tok.lstrip('vV'))
				if None is not m:
					mn = m.group(3)
					bounds.append((int(m.group(2)), 0 if mn in (None, '*', 'x', 'X') else int(mn)))
		return max(bounds) if bounds else None
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :meth:`PhpTestAnalyzer.parse_structure()`
	@classmethod
	def __parse_class(cls, toks: Sequence[tuple[str, str]], i: int, ns: str, aliases: dict[str, str]) -> tuple[dict[str, Any] | None, int]:
		n = len(toks)
		if i + 1 >= n or 'ID' != toks[i + 1][0]:
			r: tuple[dict[str, Any] | None, int] = (None, i + 1)
		else:
			name, j, ext = (toks[i + 1][1], i + 2, '')
			while j < n and '{' != toks[j][1]:
				if 'ID' == toks[j][0] and 'extends' == toks[j][1].lower():
					raw_ext, j = cls.read_qualified(toks, j + 1)
					ext = cls.resolve_name(raw_ext, ns, aliases)
				else:
					j += 1
			end = PhpLexer.skip_balanced(toks, j + 1, '{', '}') if j < n and '{' == toks[j][1] else j
			span = (j + 1, min(n, end - 1)) if j < n else (j, j)
			# 2026-12-27 "Strict mage2pro PHPUnit hygiene": https://github.com/dmitry-ai/harness/issues/1076
			methods, meta = cls.__parse_class_methods(toks, span[0], span[1]) if j < n else ({}, [])
			r = ({'aliases': dict(aliases), 'extends': ext, 'method_meta': meta, 'methods': methods, 'name': name, 'ns': ns, 'span': span}, end)
		return r
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# 2026-12-27 "Strict mage2pro PHPUnit hygiene": https://github.com/dmitry-ai/harness/issues/1076
	# @used-by :meth:`PhpTestAnalyzer.__parse_class()`
	@classmethod
	def __parse_class_methods(cls, toks: Sequence[tuple[str, str]], start: int, end: int) -> tuple[dict[str, tuple[int, int]], list[dict[str, Any]]]:
		methods, meta, st = ({}, [], {'doc': '', 'i': start, 'vis': 'public'})
		while st['i'] < end:
			cls.__step_class_token(toks, end, st, (methods, meta))
		return (methods, meta)
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :meth:`PhpTestAnalyzer.__parse_use_stmt()`
	@classmethod
	def __parse_use_items(cls, toks: Sequence[tuple[str, str]], i: int, end_tok: str, ctx: tuple[str, dict[str, str]]) -> int:
		prefix, aliases = ctx
		n = len(toks)
		while i < n and end_tok != toks[i][1]:
			fqn, i = cls.read_qualified(toks, i)
			if i < n and '{' == toks[i][1]:
				i = cls.__parse_use_items(toks, i + 1, '}', (f'{prefix}{fqn}', aliases))
			elif fqn:
				full = f'{prefix}{fqn}'.lstrip('\\')
				alias = full.rsplit('\\', 1)[-1]
				if i + 1 < n and 'ID' == toks[i][0] and 'as' == toks[i][1].lower() and 'ID' == toks[i + 1][0]:
					alias, i = (toks[i + 1][1], i + 2)
				aliases[alias.lower()] = full.lower()
			elif i < n and end_tok != toks[i][1]:
				i += 1
		return i + 1 if i < n else n
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :meth:`PhpTestAnalyzer.parse_structure()`
	@classmethod
	def __parse_use_stmt(cls, toks: Sequence[tuple[str, str]], i: int, aliases: dict[str, str]) -> int:
		n = len(toks)
		if i < n and 'ID' == toks[i][0] and toks[i][1].lower() in ('const', 'function'):
			while i < n and ';' != toks[i][1]:
				i += 1
			r = i + 1
		else:
			r = cls.__parse_use_items(toks, i, ';', ('', aliases))
		return r
	# 2026-12-27 "Strict mage2pro PHPUnit hygiene": https://github.com/dmitry-ai/harness/issues/1076
	# @used-by :meth:`PhpTestAnalyzer.__step_class_token()`
	@classmethod
	def __record_method(cls, toks: Sequence[tuple[str, str]], i: int, end: int, state: tuple[str, str, dict[str, tuple[int, int]], list[dict[str, Any]]]) -> int:
		doc, vis, methods, meta = state
		raw_name, j = (toks[i + 1][1], i + 2)
		while j < end and toks[j][1] not in ('{', ';'):
			j += 1
		if j < end and '{' == toks[j][1]:
			m_end = PhpLexer.skip_balanced(toks, j + 1, '{', '}')
			methods[raw_name.lower()] = (j + 1, min(end, m_end - 1))
			meta.append({'has_test_tag': bool(cls.__TEST_TAG_RE.search(doc)), 'name': raw_name, 'visibility': vis})
			r = m_end
		else:
			r = j + 1
		return r
	# 2026-12-27 "Strict mage2pro PHPUnit hygiene": https://github.com/dmitry-ai/harness/issues/1076
	# @used-by :meth:`PhpTestAnalyzer.__parse_class_methods()`
	@classmethod
	def __step_class_token(cls, toks: Sequence[tuple[str, str]], end: int, st: dict[str, Any], out: tuple[dict[str, tuple[int, int]], list[dict[str, Any]]]) -> None:
		i = st['i']
		k, v = toks[i]
		low = v.lower()
		if 'DOC' == k:
			st['doc'], st['i'] = (v, i + 1)
		elif 'ATTR' == k:
			st['i'] = PhpLexer.skip_balanced(toks, i + 1, '[', ']')
		elif 'ID' == k and low in ('private', 'protected', 'public'):
			st['vis'], st['i'] = (low, i + 1)
		elif 'ID' == k and 'function' == low and i + 1 < end and 'ID' == toks[i + 1][0]:
			st['i'] = cls.__record_method(toks, i, end, (st['doc'], st['vis'], out[0], out[1]))
			st['doc'], st['vis'] = ('', 'public')
		elif v in (';', '{', '}'):
			st['i'] = PhpLexer.skip_balanced(toks, i + 1, '{', '}') if '{' == v else i + 1
			st['doc'], st['vis'] = ('', 'public')
		else:
			st['i'] = i + 1
	# 2026-12-27 "Strict mage2pro PHPUnit hygiene": https://github.com/dmitry-ai/harness/issues/1076
	# @used-by :meth:`PhpTestAnalyzer.find_member_spacing_issues()`
	@classmethod
	def __step_spacing_chars(cls, code: str, ln: int, st: dict[str, Any], sink: tuple[Sequence[str], Sequence[str], list[tuple[str, str, int, int]]]) -> None:
		for ch in code:
			act = st['active']
			if '{' == ch:
				st['depth'] += 1
				if None is act and st['pending']:
					st['active'], st['pending'] = ({'body_depth': st['depth'], 'ends': [], 'name': st['pending'], 'open_ln': ln}, '')
			elif '}' == ch:
				cls.__close_spacing_brace(ln, st, sink)
			elif ';' == ch and None is not act and st['depth'] == act['body_depth']:
				act['ends'].append(ln)
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :meth:`Df.Apps.Magento.Aspect.PhpTestHygieneCheck.PhpTestHygieneCheck.__scope_has_source_grep()`
	# @used-by :meth:`Df.Apps.Magento.Common.PhpTestStrictRules.PhpTestStrictRules.__collect_preload_items()`
	# @used-by :meth:`Df.Apps.Magento.Common.PhpTestStrictRules.PhpTestStrictRules.__strict_bootstrap_items()`
	# @used-by :meth:`PhpTestAnalyzer.collect_calls()`
	@classmethod
	def classify_call(cls, toks: Sequence[tuple[str, str]], i: int) -> str:
		prev = toks[i - 1] if 0 < i else ('', '')
		if 'OP' == prev[0] and prev[1] in ('->', '::'):
			r = 'member'
		elif 'NS' == prev[0]:
			b = toks[i - 2] if 1 < i else ('', '')
			is_ns_qual = 'ID' == b[0] and b[1].lower() not in cls.EXPR_LEAD_KW
			r = '' if is_ns_qual or b[1].lower() in cls.NON_CALL_PREV else 'global'
		else:
			r = 'global' if prev[1].lower() not in cls.NON_CALL_PREV else ''
		return r
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :meth:`Df.Apps.Magento.Aspect.PhpTestHygieneCheck.PhpTestHygieneCheck.__arg_reads_php()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.PhpTestHygieneCheck.PhpTestHygieneCheck.__has_om_restore()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.PhpTestHygieneCheck.PhpTestHygieneCheck.__scope_has_source_grep()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.PhpTestHygieneCheck.PhpTestHygieneCheck.evaluate()`
	# @used-by :meth:`Df.Apps.Magento.Common.PhpTestStrictRules.PhpTestStrictRules.__has_runtime_ref()`
	# @used-by :meth:`Df.Apps.Magento.Common.PhpTestStrictRules.PhpTestStrictRules.__strict_methods_and_setup()`
	@classmethod
	def collect_calls(cls, toks: Sequence[tuple[str, str]]) -> tuple[set[str], set[str]]:
		global_calls, member_calls = (set(), set())
		for i, (k, v) in enumerate(toks):
			if 'ID' == k and i + 1 < len(toks) and '(' == toks[i + 1][1]:
				kind = cls.classify_call(toks, i)
				if 'member' == kind:
					member_calls.add(v.lower())
				elif 'global' == kind:
					global_calls.add(v.lower())
		return (global_calls, member_calls)
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :meth:`Df.Apps.Magento.Aspect.PhpTestHygieneCheck.PhpTestHygieneCheck.__check_php_version()`
	@staticmethod
	def collect_guarded_functions(toks: Sequence[tuple[str, str]]) -> set[str]:
		guarded: set[str] = set()
		for i in range(len(toks) - 2):
			if 'ID' == toks[i][0] and 'function_exists' == toks[i][1].lower() and '(' == toks[i + 1][1] and 'STR' == toks[i + 2][0]:
				guarded.add(toks[i + 2][1].strip('\'"').lstrip('\\').lower())
		return guarded
	# 2026-12-27 "Strict mage2pro PHPUnit hygiene": https://github.com/dmitry-ai/harness/issues/1076
	# @used-by :meth:`Df.Apps.Magento.Common.PhpTestStrictRules.PhpTestStrictRules.__strict_method_body()`
	@staticmethod
	def collect_this_calls(toks: Sequence[tuple[str, str]]) -> list[str]:
		return [toks[i + 2][1].lower() for i in range(len(toks) - 3) if ('VAR', '$this') == toks[i] and ('OP', '->') == toks[i + 1] and 'ID' == toks[i + 2][0] and ('OP', '(') == toks[i + 3]]
	# 2026-12-27 "Strict mage2pro PHPUnit hygiene": https://github.com/dmitry-ai/harness/issues/1076
	# @used-by :meth:`Df.Apps.Magento.Common.PhpTestStrictRules.PhpTestStrictRules.__strict_method_body()`
	@staticmethod
	def count_set_accessible_calls(toks: Sequence[tuple[str, str]]) -> int:
		return sum((1 for i in range(len(toks) - 2) if ('OP', '->') == toks[i] and 'ID' == toks[i + 1][0] and 'setaccessible' == toks[i + 1][1].lower() and ('OP', '(') == toks[i + 2]))
	# 2026-12-27 "Strict mage2pro PHPUnit hygiene": https://github.com/dmitry-ai/harness/issues/1076
	# @used-by :meth:`Df.Apps.Magento.Common.PhpTestStrictRules.PhpTestStrictRules.__strict_spacing_items()`
	@classmethod
	def find_member_spacing_issues(cls, raw_text: str, target_classes: set[str]) -> list[tuple[str, str, int, int]]:
		norm = str(raw_text or '').replace('\r\n', '\n').replace('\r', '\n')
		raw_lines = norm.splitlines()
		code_lines = cls.__LEX_MASK_RE.sub(lambda m: ' ' + '\n' * m.group(0).count('\n'), norm).splitlines()
		st: dict[str, Any] = {'active': None, 'depth': 0, 'pending': ''}
		out: list[tuple[str, str, int, int]] = []
		for ln, code in enumerate(code_lines, 1):
			if None is st['active'] and (not st['pending']) and (not cls.__NEW_CLASS_RE.search(code)):
				m = cls.__CLASS_DECL_RE.search(code)
				if None is not m and m.group(1).lower() in target_classes:
					st['pending'] = m.group(1)
			cls.__step_spacing_chars(code, ln, st, (raw_lines, code_lines, out))
		return out
	# 2026-12-27 "Strict mage2pro PHPUnit hygiene": https://github.com/dmitry-ai/harness/issues/1076
	# @used-by :meth:`Df.Apps.Magento.Common.PhpTestStrictRules.PhpTestStrictRules.__strict_method_body()`
	@classmethod
	def find_stub_var_overwrites(cls, toks: Sequence[tuple[str, str]], ns: str, aliases: dict[str, str]) -> list[tuple[str, str]]:
		out, n = ([], len(toks))
		for i in range(n - 5):
			hit = cls.__match_stub_assign(toks, i)
			if None is not hit:
				var_name, need, semi = hit
				for k in (i - 1, semi + 1):
					if 0 <= k < n and 'DOC' == toks[k][0] and cls.__check_stub_doc(toks[k][1], var_name, need, (ns, aliases)):
						out.append((var_name, need))
						break
		return out
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :meth:`Df.Apps.Magento.Aspect.PhpTestHygieneCheck.PhpTestHygieneCheck.__locate_package()`
	# @used-by :meth:`Df.Apps.Magento.Sync.Mage2ProWorkspaceSynchronizer.Mage2ProWorkspaceSynchronizer.__check_php_compat()`
	# @used-by :meth:`Df.Apps.Magento.Sync.Mage2ProWorkspaceSynchronizer.Mage2ProWorkspaceSynchronizer.__detect_store_php()`
	@classmethod
	def parse_min_php(cls, constraint: str, pkg_name: str) -> tuple[int, int] | None:
		lows = [b for br in re.split(r'\|\|?', constraint or '') if None is not (b := cls.__parse_branch_min(br))]
		return min(lows) if lows else ((7, 1) if pkg_name.startswith('mage2pro/') else None)
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :meth:`Df.Apps.Magento.Aspect.PhpTestHygieneCheck.PhpTestHygieneCheck.evaluate()`
	# @used-by :meth:`Df.Apps.Magento.Common.PhpTestStrictRules.PhpTestStrictRules.collect_strict_raw()`
	@classmethod
	def parse_structure(cls, toks: Sequence[tuple[str, str]]) -> tuple[list[dict[str, Any]], dict[str, str]]:
		ns, aliases, classes, i, n = ('', {}, [], 0, len(toks))
		while i < n:
			k, v = toks[i]
			low = v.lower() if 'ID' == k else ''
			if 'namespace' == low and (i + 1 >= n or 'NS' != toks[i + 1][0]):
				ns, i = cls.read_qualified(toks, i + 1)
				aliases = {}
			elif 'use' == low and (0 == i or ')' != toks[i - 1][1]):
				i = cls.__parse_use_stmt(toks, i + 1, aliases)
			elif 'class' == low and (0 == i or toks[i - 1][1].lower() not in ('::', 'new')):
				info, i = cls.__parse_class(toks, i, ns, aliases)
				if None is not info:
					classes.append(info)
			else:
				i += 1
		return (classes, aliases)
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :meth:`PhpTestAnalyzer.__parse_class()`
	# @used-by :meth:`PhpTestAnalyzer.__parse_use_items()`
	# @used-by :meth:`PhpTestAnalyzer.parse_structure()`
	@staticmethod
	def read_qualified(toks: Sequence[tuple[str, str]], i: int) -> tuple[str, int]:
		parts: list[str] = []
		while i < len(toks) and toks[i][0] in ('ID', 'NS'):
			if parts and toks[i][0] == toks[i - 1][0]:
				break
			parts.append(toks[i][1])
			i += 1
		return (''.join(parts), i)
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :meth:`Df.Apps.Magento.Aspect.PhpTestHygieneCheck.PhpTestHygieneCheck.__has_om_restore()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.PhpTestHygieneCheck.PhpTestHygieneCheck.__has_om_set_instance()`
	# @used-by :meth:`Df.Apps.Magento.Common.PhpTestStrictRules.PhpTestStrictRules.__has_runtime_ref()`
	# @used-by :meth:`PhpTestAnalyzer.__check_stub_doc()`
	# @used-by :meth:`PhpTestAnalyzer.__parse_class()`
	@staticmethod
	def resolve_name(raw: str, ns: str, aliases: dict[str, str]) -> str:
		s = str(raw or '').strip()
		if not s:
			r = ''
		elif s.startswith('\\'):
			r = s.lstrip('\\').lower()
		else:
			head, *tail = s.split('\\', 1)
			mapped = aliases.get(head.lower())
			if None is not mapped:
				r = f'{mapped}\\{tail[0].lower()}' if tail else mapped
			else:
				r = f"{ns.strip('\\').lower()}\\{s.lower()}" if ns else s.lower()
		return r
	# 2026-12-27 "Strict mage2pro PHPUnit hygiene": https://github.com/dmitry-ai/harness/issues/1076
	# @used-by :meth:`Df.Apps.Magento.Common.PhpTestStrictRules.PhpTestStrictRules.__strict_method_calls()`
	@staticmethod
	def strip_anon_classes(toks: Sequence[tuple[str, str]]) -> list[tuple[str, str]]:
		out, i, n = ([], 0, len(toks))
		while i < n:
			if 'ID' == toks[i][0] and 'new' == toks[i][1].lower():
				j = i + 1
				while j < n and ('ATTR' == toks[j][0] or ('ID' == toks[j][0] and 'readonly' == toks[j][1].lower())):
					j = PhpLexer.skip_balanced(toks, j + 1, '[', ']') if 'ATTR' == toks[j][0] else j + 1
				if j < n and 'ID' == toks[j][0] and 'class' == toks[j][1].lower():
					while j < n and '{' != toks[j][1]:
						j += 1
					i = PhpLexer.skip_balanced(toks, j + 1, '{', '}') if j < n else n
					continue
			out.append(toks[i])
			i += 1
		return out