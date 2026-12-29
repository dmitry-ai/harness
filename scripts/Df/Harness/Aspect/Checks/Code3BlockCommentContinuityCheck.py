# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Core.lib.fs import df_path_suffix
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Gate.IssueCommentScanner import IssueCommentScanner
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
import re
# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
class Code3BlockCommentContinuityCheck:
	ASPECT_ID = 'code3.block_comment_continuity'
	RULE_REF = 'CODE-3'
	__DOC_HISTORY_RE = re.compile(r'(?:\b20\d{2}-\d{2}-\d{2}\b|https://github\.com/[^/\s]+/[^/\s]+/issues/\d+)')
	__JS_TEMPLATE_SUFFIXES = frozenset({'.cjs', '.js', '.jsx', '.mjs', '.ts', '.tsx'})
	__PRAGMA_RE = re.compile(r'^(?://|#)\s*(?:@?ts-|eslint-|noinspection\b|phpcs:|phpstan-|psalm-)', re.I)
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__issue_comment_style_specs()`
	# @used-by tests/121–140/126.py::T126::t4
	# @used-by tests/81–100/83.py::T83::t15
	# @used-by tests/81–100/83.py::T83::t4
	# @used-by tests/81–100/83.py::T83::t7
	# @used-by tests/81–100/83.py::T83::t8
	# @used-by tests/81–100/83.py::T83::t9
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		rel = IssueCommentScanner.rel_for_context(ctx)
		suf = df_path_suffix(rel)
		out: list[Violation] = []
		if suf in IssueCommentScanner.BLOCK_DOC_SUFFIXES and IssueCommentScanner.is_governed_rel(rel) and (not NonPyCodeStyleSpecification.is_upstream_magento_core_file(ctx)):
			text = ctx.raw_text()
			lines, meta = (text.splitlines(), (suf, rel))
			docs, line_cmts = self.__collect_docblocks(lines, self.scan_c_comments(text, suf))
			for st, en, blk in docs:
				for hit in (self.__check_before(lines, (st, blk), line_cmts, meta), self.__check_after(lines, en, line_cmts, meta)):
					if None is not hit:
						out.append(hit)
		return tuple(out)
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :meth:`Code3BlockCommentContinuityCheck.evaluate()`
	@classmethod
	def __check_after(cls, lines: list[str], end_ln: int, line_cmts: set[int], meta: tuple[str, str]) -> Violation | None:
		suf, rel = meta
		idx, r = (end_ln, None)
		while idx < len(lines) and (not lines[idx].strip()):
			idx += 1
		if idx < len(lines) and (idx + 1) in line_cmts and cls.__is_splitting_line_comment(lines[idx], suf):
			r = Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-3 ({rel}:{idx + 1}): line comment immediately follows closing */ of block doc-comment; merge chronological entry inside /** ... */', line=idx + 1, fingerprint=f'after_docblock:{lines[idx].strip()}')
		return r
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :meth:`Code3BlockCommentContinuityCheck.evaluate()`
	@classmethod
	def __check_before(cls, lines: list[str], doc: tuple[int, str], line_cmts: set[int], meta: tuple[str, str]) -> Violation | None:
		start_ln, block_text = doc
		suf, rel = meta
		r = None
		if None is not cls.__DOC_HISTORY_RE.search(block_text):
			idx = start_ln - 2
			while 0 <= idx and (not lines[idx].strip()):
				idx -= 1
			if 0 <= idx and (idx + 1) in line_cmts and cls.__is_splitting_line_comment(lines[idx], suf):
				r = Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-3 ({rel}:{idx + 1}): line comment immediately precedes /** ... */ doc-comment with chronological history; merge entry inside /** ... */', line=idx + 1, fingerprint=f'before_docblock:{lines[idx].strip()}')
		return r
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :meth:`Code3BlockCommentContinuityCheck.evaluate()`
	@staticmethod
	def __collect_docblocks(lines: list[str], spans: list[tuple[int, int, str, str]]) -> tuple[list[tuple[int, int, str]], set[int]]:
		docs: list[tuple[int, int, str]] = []
		line_cmts: set[int] = set()
		for st, en, kind, txt in spans:
			if 'line' == kind:
				line_cmts.add(st)
			elif 'docblock' == kind:
				head = lines[st - 1].lstrip('\ufeff').strip()
				tail = lines[en - 1].rstrip()
				if head.startswith('/**') and (not head.startswith('/***')) and tail.endswith('*/'):
					docs.append((st, en, txt))
		return (docs, line_cmts)
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :meth:`Code3BlockCommentContinuityCheck.__check_after()`
	# @used-by :meth:`Code3BlockCommentContinuityCheck.__check_before()`
	@classmethod
	def __is_splitting_line_comment(cls, raw: str, suffix: str) -> bool:
		s = raw.lstrip('\ufeff').strip()
		return IssueCommentScanner.is_line_comment(s, suffix) and (not IssueCommentScanner.is_author_line(raw)) and (None is cls.__PRAGMA_RE.match(s))
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :meth:`Code3BlockCommentContinuityCheck.scan_c_comments()`
	@staticmethod
	def __next_php_open(src: str, i: int, ln: int) -> tuple[int, int]:
		n = len(src)
		r = (n, ln)
		while -1 != (pos := src.find('<?', i)):
			ln += src.count('\n', i, pos)
			if '<?php' == src[pos:pos + 5].lower() and (pos + 5 == n or src[pos + 5].isspace()):
				r = (pos + 5, ln)
				break
			if '<?=' == src[pos:pos + 3]:
				r = (pos + 3, ln)
				break
			i = pos + 2
		return r
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :meth:`Code3BlockCommentContinuityCheck.__step_lex()`
	@staticmethod
	def __scan_block(src: str, i: int, ln: int) -> tuple[int, int, tuple[int, int, str, str]]:
		end = src.find('*/', i + 2)
		nxt = len(src) if -1 == end else end + 2
		txt = src[i:nxt]
		en_ln = ln + txt.count('\n')
		kind = 'docblock' if txt.startswith('/**') and (not txt.startswith('/***')) else 'block'
		return (nxt, en_ln, (ln, en_ln, kind, txt))
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :meth:`Code3BlockCommentContinuityCheck.__step_lex()`
	@staticmethod
	def __scan_heredoc(src: str, i: int, ln: int) -> tuple[int, int]:
		nl, n = (src.find('\n', i + 3), len(src))
		label = src[i + 3:nl].strip().strip('\'"') if -1 != nl else ''
		if not label or (not label.replace('_', '').isalnum()):
			r = (i + 3, ln)
		else:
			pos, found = (nl + 1, -1)
			while pos < n:
				ln_end = src.find('\n', pos)
				raw_ln = src[pos:n if -1 == ln_end else ln_end]
				line = raw_ln.lstrip(' \t')
				if line.startswith(label) and (len(line) == len(label) or not (line[len(label)].isalnum() or '_' == line[len(label)])):
					found = pos + (len(raw_ln) - len(line)) + len(label)
					break
				pos = n if -1 == ln_end else ln_end + 1
			nxt = found if -1 != found else n
			r = (nxt, ln + src.count('\n', i, nxt))
		return r
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :meth:`Code3BlockCommentContinuityCheck.__step_lex()`
	@staticmethod
	def __scan_line(src: str, i: int, ln: int, is_php: bool) -> tuple[int, int, tuple[int, int, str, str]]:
		nl = src.find('\n', i)
		close = src.find('?>', i) if is_php else -1
		nxt = close if -1 != close and (-1 == nl or close < nl) else (len(src) if -1 == nl else nl)
		return (nxt, ln, (ln, ln, 'line', src[i:nxt]))
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :meth:`Code3BlockCommentContinuityCheck.__step_lex()`
	@staticmethod
	def __scan_quoted(src: str, i: int, ln: int) -> tuple[int, int]:
		q, j, n = (src[i], i + 1, len(src))
		while j < n:
			if '\\' == src[j] and j + 1 < n:
				j += 2
			elif q == src[j]:
				j += 1
				break
			else:
				j += 1
		return (j, ln + src.count('\n', i, j))
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :meth:`Code3BlockCommentContinuityCheck.scan_c_comments()`
	@classmethod
	def __step_lex(cls, src: str, i: int, ln: int, flags: tuple[bool, bool, bool]) -> tuple[int, int, tuple[int, int, str, str] | None]:
		is_php, is_js, is_sql = flags
		ch, two, item = (src[i], src[i:i + 2], None)
		if '/*' == two:
			i, ln, item = cls.__scan_block(src, i, ln)
		elif ('//' == two and (not is_sql)) or ('--' == two and is_sql) or (is_php and '#' == ch and '#[' != two):
			i, ln, item = cls.__scan_line(src, i, ln, is_php)
		elif ch in ("'", '"') or (is_js and '`' == ch):
			i, ln = cls.__scan_quoted(src, i, ln)
		elif is_php and '<<<' == src[i:i + 3]:
			i, ln = cls.__scan_heredoc(src, i, ln)
		else:
			i, ln = (i + 1, ln + (1 if '\n' == ch else 0))
		return (i, ln, item)
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code3IssueCommentWrapCheck.Code3IssueCommentWrapCheck.__iter_comment_lines()`
	@classmethod
	def iter_c_comment_lines(cls, source: str, lines: list[str], suffix: str) -> list[tuple[int, str]]:
		out: list[tuple[int, str]] = []
		seen: set[int] = set()
		for st, en, kind, _ in cls.scan_c_comments(source, suffix):
			if 'line' == kind:
				raw = lines[st - 1]
				if st not in seen and IssueCommentScanner.is_line_comment(raw.lstrip('\ufeff').strip(), suffix):
					seen.add(st)
					out.append((st, raw))
			else:
				for ln in range(st, en + 1):
					raw = lines[ln - 1]
					s = raw.lstrip('\ufeff').strip()
					if ln not in seen and (ln != st or s.startswith('/*')) and (ln != en or s.endswith('*/')):
						seen.add(ln)
						out.append((ln, raw))
		return out
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :meth:`Code3BlockCommentContinuityCheck.evaluate()`
	# @used-by :meth:`Code3BlockCommentContinuityCheck.iter_c_comment_lines()`
	@classmethod
	def scan_c_comments(cls, source: str, suffix: str) -> list[tuple[int, int, str, str]]:
		src = (source or '').replace('\r\n', '\n').replace('\r', '\n')
		is_phtml = '.phtml' == suffix
		flags = (suffix in ('.php', '.phtml'), suffix in cls.__JS_TEMPLATE_SUFFIXES, '.sql' == suffix)
		out: list[tuple[int, int, str, str]] = []
		n = len(src)
		i, ln = cls.__next_php_open(src, 0, 1) if is_phtml else (0, 1)
		while i < n:
			if is_phtml and '?>' == src[i:i + 2]:
				i, ln = cls.__next_php_open(src, i + 2, ln)
				continue
			i, ln, item = cls.__step_lex(src, i, ln, flags)
			if None is not item:
				out.append(item)
		return out
