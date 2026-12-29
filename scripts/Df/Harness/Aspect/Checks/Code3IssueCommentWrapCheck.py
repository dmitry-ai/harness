# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Core.lib.fs import df_path_suffix
from Df.Harness.Aspect.Checks.Code3BlockCommentContinuityCheck import Code3BlockCommentContinuityCheck
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Gate.IssueCommentScanner import IssueCommentScanner
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
from agent_tools.shell_audit import _GITHUB_ISSUE_URL_RE
import io
import re
import tokenize
# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
# 2026-12-28
# "Enforce 106-column 1/2/3-line issue comment wrapping": https://github.com/dmitry-ai/harness/issues/1197
class Code3IssueCommentWrapCheck:
	ASPECT_ID = 'code3.issue_comment_wrap'
	MAX_LINE_CHARS = 106
	RULE_REF = 'CODE-3'
	TAB_WIDTH = 4
	__BARE_PUNCT_RE = re.compile(r'[\s:\-"\'/*,.;()<>]+')
	__DATE_HEAD_RE = re.compile(r'^(20\d{2}-\d{2}-\d{2})\s+(.+)$')
	__DATE_ONLY_RE = re.compile(r'^20\d{2}-\d{2}-\d{2}$')
	__DIRECTIVE_RE = re.compile(r'^(?:RATCHET-OK\b|@(?:link|param|return|see|used-by|uses|var)\b|noqa\b|phpcs:|phpstan-|psalm-|pylint:|type:)', re.I)
	__PARTS_RE = re.compile(r'^(\s*(?:/\*\*|/\*|\*|<!--|#|//|--|rem\b|::|\')[ \t]*)(.*?)([ \t]*(?:\*/|-->))?$', re.I)
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__issue_comment_style_specs()`
	# @used-by tests/121–140/126.py::T126::t4
	# @used-by tests/81–100/83.py::T83::t11
	# @used-by tests/81–100/83.py::T83::t15
	# @used-by tests/81–100/83.py::T83::t3
	# @used-by tests/81–100/83.py::T83::t8
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		rel = IssueCommentScanner.rel_for_context(ctx)
		out: list[Violation] = []
		if IssueCommentScanner.is_governed_rel(rel) and (not NonPyCodeStyleSpecification.is_upstream_magento_core_file(ctx)):
			text = ctx.raw_text()
			lines, suf = (text.splitlines(), df_path_suffix(rel))
			cmts = [(ln, raw, self.__split_prefix(raw)) for ln, raw in self.__iter_comment_lines(text, lines, suf) if not IssueCommentScanner.is_author_line(raw)]
			idx = 0
			while idx < len(cmts):
				viol, idx = self.__eval_group(rel, cmts, idx)
				if None is not viol:
					out.append(viol)
		return tuple(out)
	# 2026-12-28 "Check 2-line issue comment": https://github.com/dmitry-ai/harness/issues/1197
	# @used-by :meth:`Code3IssueCommentWrapCheck.__eval_group()`
	@classmethod
	def __check_pair(cls, rel: str, items: tuple) -> Violation | None:
		(ln0, raw0, p0), (ln1, raw1, p1) = items
		lead, b0, _ = p0
		_, b1, trail1 = p1
		r: Violation | None = None
		if cls.__DATE_ONLY_RE.match(b0) and cls.__is_title_and_url(b1):
			one_line = f'{lead}{b0} {b1}{trail1}'
			if cls.MAX_LINE_CHARS >= cls.__vis_len(one_line):
				r = cls.__viol(rel, ln0, f'2-line issue comment fits on 1 line ({cls.__vis_len(one_line)} <= {cls.MAX_LINE_CHARS} visual chars); collapse into 1 line', f'wrap2:{raw0.strip()}|{raw1.strip()}')
			elif cls.MAX_LINE_CHARS < cls.__vis_len(raw1):
				r = cls.__viol(rel, ln1, f'2nd line of issue comment ({cls.__vis_len(raw1)} visual chars) exceeds {cls.MAX_LINE_CHARS}; wrap title and URL onto separate lines (3-line form)', f'wrap:{raw1.strip()}')
		return r
	# 2026-12-28 "Check 1-line issue comment": https://github.com/dmitry-ai/harness/issues/1197
	# @used-by :meth:`Code3IssueCommentWrapCheck.__eval_group()`
	@classmethod
	def __check_single(cls, rel: str, item: tuple) -> Violation | None:
		ln, raw, (lead, body, trail) = item
		r: Violation | None = None
		vis_len = cls.__vis_len(raw)
		if cls.__is_wrappable_issue_line(body) and cls.MAX_LINE_CHARS < vis_len:
			m = cls.__DATE_HEAD_RE.match(body)
			target = '2 lines (date, then title + URL)' if (None is not m and cls.MAX_LINE_CHARS >= cls.__vis_len(f'{lead}{m.group(1)}') and cls.MAX_LINE_CHARS >= cls.__vis_len(f'{lead}{m.group(2)}{trail}')) else '3 lines (date, title, URL)'
			r = cls.__viol(rel, ln, f'single-line issue comment ({vis_len} visual chars) exceeds {cls.MAX_LINE_CHARS}; wrap across {target}', f'wrap:{raw.strip()}')
		return r
	# 2026-12-28 "Check 3-line issue comment": https://github.com/dmitry-ai/harness/issues/1197
	# @used-by :meth:`Code3IssueCommentWrapCheck.__eval_group()`
	@classmethod
	def __check_triple(cls, rel: str, items: tuple) -> Violation | None:
		(ln0, raw0, p0), (ln1, raw1, p1), (_, raw2, p2) = items
		lead, b0, _ = p0
		b1, b2, trail2 = (p1[1], p2[1], p2[2])
		r: Violation | None = None
		if cls.__DATE_ONLY_RE.match(b0) and cls.__is_title_only(b1) and cls.__is_url_only(b2):
			one_line, two_line = (f'{lead}{b0} {b1} {b2}{trail2}', f'{lead}{b1} {b2}{trail2}')
			fp = f'wrap3:{raw0.strip()}|{raw1.strip()}|{raw2.strip()}'
			if cls.MAX_LINE_CHARS >= cls.__vis_len(one_line):
				r = cls.__viol(rel, ln0, f'3-line issue comment fits on 1 line ({cls.__vis_len(one_line)} <= {cls.MAX_LINE_CHARS} visual chars); collapse into 1 line', fp)
			elif cls.MAX_LINE_CHARS >= cls.__vis_len(two_line):
				r = cls.__viol(rel, ln1, f'title and URL fit on 1 line ({cls.__vis_len(two_line)} <= {cls.MAX_LINE_CHARS} visual chars); collapse to 2-line form', fp)
		return r
	# 2026-12-28 "Evaluate comment wrap group": https://github.com/dmitry-ai/harness/issues/1197
	# @used-by :meth:`Code3IssueCommentWrapCheck.evaluate()`
	@classmethod
	def __eval_group(cls, rel: str, cmts: list[tuple], idx: int) -> tuple[Violation | None, int]:
		cur = cmts[idx]
		nxt = cmts[idx + 1] if idx + 1 < len(cmts) and cls.__joins(cur, cmts[idx + 1]) else None
		trd = cmts[idx + 2] if None is not nxt and idx + 2 < len(cmts) and cls.__joins(nxt, cmts[idx + 2]) else None
		if None is not trd and None is not (v3 := cls.__check_triple(rel, (cur, nxt, trd))):
			r: tuple[Violation | None, int] = (v3, idx + 3)
		elif None is not nxt and cls.__DATE_ONLY_RE.match(cur[2][1]) and cls.__is_title_and_url(nxt[2][1]):
			r = (cls.__check_pair(rel, (cur, nxt)), idx + 2)
		elif None is not trd and cls.__DATE_ONLY_RE.match(cur[2][1]) and cls.__is_title_only(nxt[2][1]) and cls.__is_url_only(trd[2][1]):
			r = (None, idx + 3)
		else:
			r = (cls.__check_single(rel, cur), idx + 1)
		return r
	# 2026-12-28 "Check title+URL line": https://github.com/dmitry-ai/harness/issues/1197
	# @used-by :meth:`Code3IssueCommentWrapCheck.__check_pair()`
	# @used-by :meth:`Code3IssueCommentWrapCheck.__eval_group()`
	@classmethod
	def __is_title_and_url(cls, body: str) -> bool:
		return None is IssueCommentScanner.ISO_DATE_RE.search(body) and None is cls.__DIRECTIVE_RE.match(body) and None is not _GITHUB_ISSUE_URL_RE.search(body) and (not cls.__is_url_only(body))
	# 2026-12-28 "Check title-only line": https://github.com/dmitry-ai/harness/issues/1197
	# @used-by :meth:`Code3IssueCommentWrapCheck.__check_triple()`
	# @used-by :meth:`Code3IssueCommentWrapCheck.__eval_group()`
	@classmethod
	def __is_title_only(cls, body: str) -> bool:
		return bool(body) and (not cls.__DATE_ONLY_RE.match(body)) and None is cls.__DIRECTIVE_RE.match(body) and None is _GITHUB_ISSUE_URL_RE.search(body) and (body.endswith(':') or body[0] in ('"', '\u00ab', "'"))
	# 2026-12-28 "Check URL-only line": https://github.com/dmitry-ai/harness/issues/1197
	# @used-by :meth:`Code3IssueCommentWrapCheck.__check_triple()`
	# @used-by :meth:`Code3IssueCommentWrapCheck.__eval_group()`
	# @used-by :meth:`Code3IssueCommentWrapCheck.__is_title_and_url()`
	@classmethod
	def __is_url_only(cls, body: str) -> bool:
		return None is not _GITHUB_ISSUE_URL_RE.search(body) and (not cls.__BARE_PUNCT_RE.sub('', _GITHUB_ISSUE_URL_RE.sub('', body)))
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :meth:`Code3IssueCommentWrapCheck.__check_single()`
	@classmethod
	def __is_wrappable_issue_line(cls, body: str) -> bool:
		r = False
		if None is not IssueCommentScanner.ISO_DATE_RE.search(body) and None is not _GITHUB_ISSUE_URL_RE.search(body) and (None is cls.__DIRECTIVE_RE.match(body)):
			r = bool(cls.__BARE_PUNCT_RE.sub('', _GITHUB_ISSUE_URL_RE.sub('', body)))
		return r
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :meth:`Code3IssueCommentWrapCheck.evaluate()`
	@classmethod
	def __iter_comment_lines(cls, text: str, lines: list[str], suf: str) -> list[tuple[int, str]]:
		if suf in ('.py', '.pyi'):
			r = cls.__iter_py_comment_lines(text, lines)
		elif suf in IssueCommentScanner.C_BLOCK_SUFFIXES:
			r = Code3BlockCommentContinuityCheck.iter_c_comment_lines(text, lines, suf)
		else:
			r, in_block = ([], False)
			for ln, raw in enumerate(lines, 1):
				s = raw.lstrip('\ufeff').strip()
				is_cmt, in_block = IssueCommentScanner.classify_comment_line(raw, suf, in_block) if s else (False, in_block)
				if is_cmt:
					r.append((ln, raw))
		return r
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :meth:`Code3IssueCommentWrapCheck.__iter_comment_lines()`
	@staticmethod
	def __iter_py_comment_lines(text: str, lines: list[str]) -> list[tuple[int, str]]:
		out: list[tuple[int, str]] = []
		try:
			for tok in tokenize.generate_tokens(io.StringIO(text).readline):
				if tokenize.COMMENT == tok.type:
					ln, col = tok.start
					raw = lines[ln - 1]
					if col == len(raw) - len(raw.lstrip()):
						out.append((ln, raw))
		except (IndentationError, tokenize.TokenError):
			out = [(ln, raw) for ln, raw in enumerate(lines, 1) if raw.lstrip('\ufeff').strip().startswith('#')]
		return out
	# 2026-12-28 "Check adjacent comment join": https://github.com/dmitry-ai/harness/issues/1197
	# @used-by :meth:`Code3IssueCommentWrapCheck.__eval_group()`
	@staticmethod
	def __joins(prev: tuple, nxt: tuple) -> bool:
		return nxt[0] == prev[0] + 1 and (not prev[2][2]) and nxt[2][0] == prev[2][0]
	# 2026-12-28 "Split comment prefix and body": https://github.com/dmitry-ai/harness/issues/1197
	# @used-by :meth:`Code3IssueCommentWrapCheck.evaluate()`
	@classmethod
	def __split_prefix(cls, raw: str) -> tuple[str, str, str]:
		m = cls.__PARTS_RE.match(raw.lstrip('\ufeff'))
		return (m.group(1), m.group(2).strip(), m.group(3) or '') if None is not m else ('', raw.strip(), '')
	# 2026-12-28 "Build wrap violation": https://github.com/dmitry-ai/harness/issues/1197
	# @used-by :meth:`Code3IssueCommentWrapCheck.__check_pair()`
	# @used-by :meth:`Code3IssueCommentWrapCheck.__check_single()`
	# @used-by :meth:`Code3IssueCommentWrapCheck.__check_triple()`
	@classmethod
	def __viol(cls, rel: str, ln: int, detail: str, fp: str) -> Violation:
		return Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-3 ({rel}:{ln}): {detail}', line=ln, fingerprint=fp)
	# 2026-12-28 "Compute tab-expanded visual width": https://github.com/dmitry-ai/harness/issues/1197
	# @used-by :meth:`Code3IssueCommentWrapCheck.__check_pair()`
	# @used-by :meth:`Code3IssueCommentWrapCheck.__check_single()`
	# @used-by :meth:`Code3IssueCommentWrapCheck.__check_triple()`
	@classmethod
	def __vis_len(cls, text: str) -> int:
		return len(text.expandtabs(cls.TAB_WIDTH))