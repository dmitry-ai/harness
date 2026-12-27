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
	__HYPHEN_RE = re.compile(r'(\d+(?:\.\d+)*)\s+-\s+\d+(?:\.\d+)*')
	__VER_COMP_RE = re.compile(r'^(>=|>|\^|~|==|=)?(\d+)(?:\.(\d+|[*xX]))?(?:\.(?:\d+|[*xX]))?(?:-[A-Za-z0-9.]+)?$')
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
			methods = cls.__parse_class_methods(toks, span[0], span[1]) if j < n else {}
			r = ({'aliases': dict(aliases), 'extends': ext, 'methods': methods, 'name': name, 'span': span}, end)
		return r
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :meth:`PhpTestAnalyzer.__parse_class()`
	@staticmethod
	def __parse_class_methods(toks: Sequence[tuple[str, str]], start: int, end: int) -> dict[str, tuple[int, int]]:
		methods: dict[str, tuple[int, int]] = {}
		i = start
		while i < end:
			if 'ID' == toks[i][0] and 'function' == toks[i][1].lower() and i + 1 < end and 'ID' == toks[i + 1][0]:
				mname, j = (toks[i + 1][1].lower(), i + 2)
				while j < end and toks[j][1] not in ('{', ';'):
					j += 1
				if j < end and '{' == toks[j][1]:
					m_end = PhpLexer.skip_balanced(toks, j + 1, '{', '}')
					methods[mname] = (j + 1, min(end, m_end - 1))
					i = m_end
					continue
			i += 1
		return methods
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
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :meth:`Df.Apps.Magento.Aspect.PhpTestHygieneCheck.PhpTestHygieneCheck.__scope_has_source_grep()`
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
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :meth:`Df.Apps.Magento.Aspect.PhpTestHygieneCheck.PhpTestHygieneCheck.__locate_package()`
	@classmethod
	def parse_min_php(cls, constraint: str, pkg_name: str) -> tuple[int, int] | None:
		lows = [b for br in re.split(r'\|\|?', constraint or '') if None is not (b := cls.__parse_branch_min(br))]
		return min(lows) if lows else ((7, 1) if pkg_name.startswith('mage2pro/') else None)
	# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
	# @used-by :meth:`Df.Apps.Magento.Aspect.PhpTestHygieneCheck.PhpTestHygieneCheck.evaluate()`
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