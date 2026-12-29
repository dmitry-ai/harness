# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Core.lib.fs import df_path_suffix
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Gate.IssueCommentScanner import IssueCommentScanner
import difflib
import re
# 2026-12-29 "Xref-removal no-comment": https://github.com/dmitry-ai/harness/issues/1211
class Code3XrefRemovalNoCommentCheck:
	ASPECT_ID = 'code3.xref_removal_no_comment'
	RULE_REF = 'CODE-3'
	__NON_XREF_TAG_RE = re.compile(r'(?:^|\s)@(?!used-by\b|uses\b|see\b|link\b)[A-Za-z_-]+', re.I)
	__STRIP_LEAD_RE = re.compile(r'^(?:/\*\*|/\*|\*+|<!--|//[/!]?|#(?!\[)|--|rem(?:\s+|$)|::|\')[ \t]*', re.I)
	__STRIP_TRAIL_RE = re.compile(r'[ \t]*(?:\*/|-->)$')
	__XML_CMT_RE = re.compile(r'<!--.*?-->', re.S)
	__XREF_BODY_RE = re.compile(r'^(?:-\s*)?@(?:used-by|uses|see)(?:\s+|$)', re.I)
	# 2026-12-29 "Xref-removal no-comment": https://github.com/dmitry-ai/harness/issues/1211
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__issue_comment_style_specs()`
	# @used-by tests/81–100/83.py::T83::t12
	# @used-by tests/81–100/83.py::T83::t13
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		rel = IssueCommentScanner.rel_for_context(ctx)
		base = ctx.baseline_text()
		cur = ctx.raw_text()
		r: tuple[Violation, ...] = ()
		if None is not base and base != cur and self.is_target_rel(rel, content=cur) and self.__is_comment_only_diff(rel, base, cur):
			hit = self.__first_forbidden_added(*self.__diff_lines(base, cur))
			if None is not hit:
				ln, raw = hit
				r = (Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f'CODE-3 ({rel}:{ln}): do not add an issue or explanatory comment when the only change is removing cross-reference annotations (@used-by/@uses/@see)', line=ln, fingerprint=f'xref_rm_cmt:{raw.strip()}'),)
		return r
	# 2026-12-29 "Xref-removal no-comment": https://github.com/dmitry-ai/harness/issues/1211
	# @used-by :meth:`Code3XrefRemovalNoCommentCheck.evaluate()`
	@staticmethod
	def __diff_lines(base_text: str, cur_text: str) -> tuple[list[str], list[tuple[int, str]]]:
		old_l = [ln.rstrip() for ln in base_text.splitlines()]
		new_l = [ln.rstrip() for ln in cur_text.splitlines()]
		deleted: list[str] = []
		added: list[tuple[int, str]] = []
		for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, old_l, new_l).get_opcodes():
			if 'equal' != tag:
				deleted.extend((old_l[i] for i in range(i1, i2) if old_l[i].strip()))
				added.extend(((j + 1, new_l[j]) for j in range(j1, j2) if new_l[j].strip()))
		return (deleted, added)
	# 2026-12-29 "Xref-removal no-comment": https://github.com/dmitry-ai/harness/issues/1211
	# @used-by :meth:`Code3XrefRemovalNoCommentCheck.evaluate()`
	@classmethod
	def __first_forbidden_added(cls, deleted: list[str], added: list[tuple[int, str]]) -> tuple[int, str] | None:
		del_bodies = [cls.__strip_comment_body(raw) for raw in deleted]
		has_xref = any((cls.__is_xref_body(b) for b in del_bodies))
		r: tuple[int, str] | None = None
		if has_xref and all(((not b) or cls.__is_xref_body(b) for b in del_bodies)):
			for ln, raw in added:
				body = cls.__strip_comment_body(raw)
				if body and (not cls.__is_xref_body(body)):
					r = (ln, raw)
					break
		return r
	# 2026-12-29 "Xref-removal no-comment": https://github.com/dmitry-ai/harness/issues/1211
	# @used-by :meth:`Code3XrefRemovalNoCommentCheck.evaluate()`
	@classmethod
	def __is_comment_only_diff(cls, rel: str, base_text: str, cur_text: str) -> bool:
		if df_path_suffix(rel) in IssueCommentScanner.XML_SUFFIXES:
			r = ' '.join(cls.__XML_CMT_RE.sub('', base_text).split()) == ' '.join(cls.__XML_CMT_RE.sub('', cur_text).split())
		else:
			from Df.Harness.Tdd.CommentDiff import CommentDiff
			r = CommentDiff.is_comment_only(rel, base_text, cur_text)
		return r
	# 2026-12-29 "Xref-removal no-comment": https://github.com/dmitry-ai/harness/issues/1211
	# @used-by :meth:`Code3XrefRemovalNoCommentCheck.__first_forbidden_added()`
	@classmethod
	def __is_xref_body(cls, body: str) -> bool:
		return None is not cls.__XREF_BODY_RE.match(body) and None is cls.__NON_XREF_TAG_RE.search(body)
	# 2026-12-29 "Xref-removal no-comment": https://github.com/dmitry-ai/harness/issues/1211
	# @used-by :meth:`Code3XrefRemovalNoCommentCheck.__first_forbidden_added()`
	@classmethod
	def __strip_comment_body(cls, raw: str) -> str:
		s = cls.__STRIP_TRAIL_RE.sub('', raw.lstrip('\ufeff').strip()).strip()
		return cls.__STRIP_LEAD_RE.sub('', s).strip()
	# 2026-12-29 "Xref-removal no-comment": https://github.com/dmitry-ai/harness/issues/1211
	# @used-by :meth:`Code3XrefRemovalNoCommentCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Gate.IssueCommentPreToolGate.IssueCommentPreToolGate.__resolve_extra_target()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__needs_head_baseline()`
	@staticmethod
	def is_target_rel(rel: str, *, content: str | None=None) -> bool:
		parts = Path(str(rel or '').replace('\\', '/')).parts
		r = False
		if rel and (not any((p.casefold() in ('\ua616', '\ua66e', '.git') for p in parts))):
			if IssueCommentScanner.is_governed_rel(rel):
				r = True
			else:
				from Df.Harness.Tdd.CommentDiff import CommentDiff
				r = None is not CommentDiff.detect_language(rel, content=content)
		return r