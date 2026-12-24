# 2026-11-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections import Counter
import re
# 2026-11-29 "Enforce one-way legacy ratchet on edits to existing Markdown files in MarkdownSlopGate and ResponseAuditor": https://github.com/dmitry-ai/harness/issues/470
# @used-by :func:`Df.Harness.lib.hook_markdown_ops._slop_violation()`
# @used-by :func:`Df.Harness.lib.hook_markdown_ops.dfh_check_doc_grounding_and_links()`
# @used-by :meth:`Df.Harness.Grounding.ResponseAuditor.ResponseAuditor.__audit_touched_text()`
# @used-by :meth:`test_markdown_ratchet.MarkdownRatchetTests.test_markdown_ratchet_prioritizes_new_slop_and_preserves_grounding_multiplicity()`
class MarkdownRatchet:
	__LINE_PREFIX_RE = re.compile(r'^DOC-4\s+Line\s+\d+:\s*')
	__LINE_SUFFIX_RE = re.compile(r'\s*\(line\s+\d+\)$')
	# @used-by :meth:`MarkdownRatchet.new_slop_issues()`
	@classmethod
	def __new_cat_items(cls, before_items: list[str], after_items: list[str]) -> list[str]:
		excess = len(after_items) - len(before_items)
		if 0 >= excess:
			r: list[str] = []
		else:
			rem = Counter((cls.__norm_slop(item) for item in before_items))
			fresh: list[str] = []
			fallback: list[str] = []
			for item in after_items:
				key = cls.__norm_slop(item)
				if 0 < rem[key]:
					rem[key] -= 1
					fallback.append(item)
				else:
					fresh.append(item)
			r = (fresh + fallback)[:excess]
		return r
	# @used-by :meth:`MarkdownRatchet.new_grounding_issues()`
	@classmethod
	def __norm_grounding(cls, msg: str) -> str:
		return cls.__LINE_SUFFIX_RE.sub('', msg)
	# @used-by :meth:`MarkdownRatchet.__new_cat_items()`
	# @used-by :meth:`MarkdownRatchet.__slop_category()`
	@classmethod
	def __norm_slop(cls, msg: str) -> str:
		return cls.__LINE_PREFIX_RE.sub('', msg)
	# @used-by :meth:`MarkdownRatchet.new_slop_issues()`
	@classmethod
	def __slop_category(cls, msg: str) -> str:
		if 'Markdown table detected' in msg:
			r = 'table'
		elif 'run-on text without a CommonMark hard line break' in msg:
			r = 'run_on'
		elif 'multiple sentences detected' in msg:
			r = 'multi_sentence'
		else:
			r = cls.__norm_slop(msg)
		return r
	# @used-by :func:`Df.Harness.lib.hook_markdown_ops.dfh_check_doc_grounding_and_links()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.LinkLocalTargetCheck.LinkLocalTargetCheck.__audit_touched_text()`
	# @used-by :meth:`Df.Harness.Grounding.ResponseAuditor.ResponseAuditor.__audit_touched_text()`
	# @used-by :meth:`test_markdown_ratchet.MarkdownRatchetTests.test_markdown_ratchet_prioritizes_new_slop_and_preserves_grounding_multiplicity()`
	@classmethod
	def new_grounding_issues(cls, before_issues: list[str], after_issues: list[str]) -> list[str]:
		rem = Counter((cls.__norm_grounding(m) for m in before_issues))
		r: list[str] = []
		for msg in after_issues:
			key = cls.__norm_grounding(msg)
			if 0 < rem[key]:
				rem[key] -= 1
			else:
				r.append(msg)
		return r
	# @used-by :func:`Df.Harness.lib.hook_markdown_ops._slop_violation()`
	# @used-by :meth:`test_markdown_ratchet.MarkdownRatchetTests.test_markdown_ratchet_prioritizes_new_slop_and_preserves_grounding_multiplicity()`
	@classmethod
	def new_slop_issues(cls, before_issues: list[str], after_issues: list[str]) -> list[str]:
		before_by_cat: dict[str, list[str]] = {}
		after_by_cat: dict[str, list[str]] = {}
		for msg in before_issues:
			before_by_cat.setdefault(cls.__slop_category(msg), []).append(msg)
		for msg in after_issues:
			after_by_cat.setdefault(cls.__slop_category(msg), []).append(msg)
		r: list[str] = []
		for cat, items in after_by_cat.items():
			r.extend(cls.__new_cat_items(before_by_cat.get(cat, []), items))
		return r
