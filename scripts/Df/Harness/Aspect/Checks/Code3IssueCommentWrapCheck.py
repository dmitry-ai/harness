# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Core.lib.fs import df_path_suffix
from Df.Harness.Aspect.Checks.Code3BlockCommentContinuityCheck import Code3BlockCommentContinuityCheck
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Gate.IssueCommentScanner import IssueCommentScanner
from agent_tools.shell_audit import _GITHUB_ISSUE_URL_RE
import io
import re
import tokenize
# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
class Code3IssueCommentWrapCheck:
	ASPECT_ID = 'code3.issue_comment_wrap'
	MAX_BODY_CHARS = 100
	MAX_LINE_CHARS = 115
	RULE_REF = 'CODE-3'
	TAB_WIDTH = 4
	__BARE_PUNCT_RE = re.compile(r'[\s:\-"\'/*,.;()<>]+')
	__DIRECTIVE_RE = re.compile(r'^(?:RATCHET-OK\b|@(?:link|param|return|see|used-by|uses|var)\b|noqa\b|phpcs:|phpstan-|psalm-|pylint:|type:)', re.I)
	__LEAD_CMT_RE = re.compile(r'^(?:/\*\*|/\*|\*|<!--|#|//|--|rem\b|::|\')\s*', re.I)
	__TRAIL_CMT_RE = re.compile(r'\s*(?:\*/|-->)$')
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :meth:`Code3IssueCommentWrapCheck.evaluate()`
	@classmethod
	def __comment_body(cls, raw: str) -> str:
		s = raw.lstrip('\ufeff').strip()
		s = cls.__TRAIL_CMT_RE.sub('', s)
		s = cls.__LEAD_CMT_RE.sub('', s)
		return s.strip()
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :meth:`Code3IssueCommentWrapCheck.evaluate()`
	@classmethod
	def __is_wrappable_issue_line(cls, body: str) -> bool:
		r = False
		if None is not IssueCommentScanner.ISO_DATE_RE.search(body) and None is not _GITHUB_ISSUE_URL_RE.search(body) and (None is cls.__DIRECTIVE_RE.match(body)):
			rem = _GITHUB_ISSUE_URL_RE.sub('', body)
			r = bool(cls.__BARE_PUNCT_RE.sub('', rem))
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
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__issue_comment_style_specs()`
	# @used-by tests/81–100/83.py::T83::t3
	# @used-by tests/81–100/83.py::T83::t8
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		rel = IssueCommentScanner.rel_for_context(ctx)
		out: list[Violation] = []
		if IssueCommentScanner.is_governed_rel(rel):
			text = ctx.raw_text()
			lines, suf = (text.splitlines(), df_path_suffix(rel))
			for ln, raw in self.__iter_comment_lines(text, lines, suf):
				if not IssueCommentScanner.is_author_line(raw):
					body = self.__comment_body(raw)
					vis_len = len(raw.expandtabs(self.TAB_WIDTH))
					if self.__is_wrappable_issue_line(body) and (self.MAX_BODY_CHARS < len(body) or self.MAX_LINE_CHARS < vis_len):
						out.append(Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f'CODE-3 ({rel}:{ln}): single-line issue comment ({len(body)} body / {vis_len} visual chars) exceeds wrap limit ({self.MAX_BODY_CHARS}/{self.MAX_LINE_CHARS}); wrap date, title, and URL across 3 lines', line=ln, fingerprint=f'wrap:{raw.strip()}'))
		return tuple(out)
