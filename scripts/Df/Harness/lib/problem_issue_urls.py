# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
from __future__ import annotations
from collections.abc import Callable, Mapping
from typing import Any
from Df.Harness.lib.shell import dfh_parse_issue_url
# @used-by :func:`dfh_normalize_problem_issue_urls()`
def _iter_raw_issue_urls(issue_url: str | list[str] | tuple[str, ...] | None) -> list[str]:
	if None is issue_url:
		r: list[str] = []
	elif isinstance(issue_url, str):
		clean = issue_url.strip()
		r = [clean] if clean else []
	else:
		r = [str(u).strip() for u in issue_url if None is not u and str(u).strip()]
	return r
# @used-by :func:`dfh_normalize_problem_issue_urls()`
def _parse_unique_issue_urls(raw_urls: list[str]) -> list[str]:
	cleaned: list[str] = []
	seen: set[str] = set()
	for raw in raw_urls:
		parsed = dfh_parse_github_issue_url(raw)
		if None is parsed:
			raise ValueError(f'DOC-5: Invalid GitHub Issue URL: {raw!r}')
		norm = parsed[2].lower()
		if norm in seen:
			raise ValueError(f'DOC-5 / DUPLICATE_PROBLEM_ISSUE: GitHub issue {parsed[2]} is duplicated in --issue arguments')
		seen.add(norm)
		cleaned.append(parsed[2])
	return cleaned
# @used-by :meth:`Df.Harness.Aspect.Providers.HeadingTreeProvider.HeadingTreeProvider.effective_problem_issue_urls()`
# @used-by :meth:`Df.Harness.Completion.BlockedReportPolicySpecification.BlockedReportPolicySpecification.__section_issue_urls()`
# @used-by :meth:`Df.Harness.Completion.BlockedReportScopeSpecification.BlockedReportScopeSpecification.__extract_json_fence_issue_urls()`
# @used-by :meth:`Df.Harness.Issue.OrphanTurnIssueSpecification.OrphanTurnIssueSpecification.metadata_fence_issue_urls()`
# @used-by :meth:`Df.Harness.Issue.ProblemBlockTargetResolver.ProblemBlockTargetResolver.__classify_block()`
# @used-by tests/21–40/33.py
def dfh_extract_metadata_issue_urls(meta: Mapping[str, Any] | None) -> list[str]:
	out: list[str] = []
	seen: set[str] = set()
	if isinstance(meta, Mapping):
		raw_items: list[Any] = [meta.get('Issue')]
		extra = meta.get('Additional Issues')
		if isinstance(extra, list):
			raw_items.extend(extra)
		for item in raw_items:
			if isinstance(item, str) and (clean := item.strip()):
				low = clean.rstrip('/').lower()
				if low not in seen:
					seen.add(low)
					out.append(clean)
	return out
# @used-by :meth:`Df.Harness.Meta.Builders.Builders.build_problem()`
def dfh_normalize_problem_issue_urls(issue_url: str | list[str] | tuple[str, ...] | None, *, allow_no_issue: bool, null_guard: Callable[[], None] | None=None) -> tuple[str | None, list[str]]:
	raw_urls = _iter_raw_issue_urls(issue_url)
	if not raw_urls:
		if not allow_no_issue:
			raise ValueError('DOC-5: problem-metadata requires --issue <GitHub Issue URL> or explicit --no-issue for a non-GitHub workspace')
		if None is not null_guard:
			null_guard()
		r: tuple[str | None, list[str]] = (None, [])
	else:
		if allow_no_issue:
			raise ValueError('DOC-5: --no-issue cannot be combined with --issue')
		cleaned = _parse_unique_issue_urls(raw_urls)
		r = (cleaned[0], cleaned[1:])
	return r
# @used-by :func:`_parse_unique_issue_urls()`
# @used-by :meth:`Df.Harness.Grounding.ProblemIssueSpecification.ProblemIssueSpecification.parse_issue_url()`
# @used-by :meth:`Df.Harness.Issue.ProblemBlockTargetResolver.ProblemBlockTargetResolver.__classify_issue_urls()`
def dfh_parse_github_issue_url(url: object) -> tuple[str, int, str] | None:
	r: tuple[str, int, str] | None = None
	if isinstance(url, str):
		clean = url.strip().rstrip('/')
		if clean.lower().startswith('https://github.com/'):
			clean = 'https://github.com/' + clean[len('https://github.com/'):]
		parsed = dfh_parse_issue_url(clean)
		if None is not parsed:
			r = (parsed[0], parsed[1], f'https://github.com/{parsed[0]}/issues/{parsed[1]}')
	return r
# @used-by :meth:`Df.Harness.Grounding.ProblemIssueSpecification.ProblemIssueSpecification.__check_one_issue()`
def dfh_unpack_metadata_issue_fields(issue: object, additional: object, *, prefix: str='') -> tuple[list[tuple[str, object]], list[str]]:
	items: list[tuple[str, object]] = []
	errs: list[str] = []
	if None is not issue:
		items.append(('Issue', issue))
	if None is not additional:
		if not isinstance(additional, list):
			errs.append(f'{prefix}DOC-5 / df-analysis: Problem metadata "Additional Issues" must be a JSON array of GitHub issue URLs')
		elif not additional:
			errs.append(f'{prefix}DOC-5 / df-analysis: Problem metadata "Additional Issues" must be omitted when empty or contain at least one GitHub issue URL')
		else:
			if None is issue:
				errs.append(f'{prefix}DOC-5 / df-analysis: Problem metadata "Additional Issues" requires a non-null primary "Issue" URL')
			for extra in additional:
				items.append(('Additional Issues', extra))
	return (items, errs)
