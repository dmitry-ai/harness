# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
import re
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
# @used-by :func:`dfh_check_doc_grounding_and_links()`
def _format_grounding_issues(issues: list[str]) -> str:
	from Df.Core.lib.array.other.unique_fast import dfa_unique_fast
	unique = dfa_unique_fast(issues)
	return unique[0] if 1 == len(unique) else f'{len(unique)} grounding issues: ' + '; '.join(unique)
# 2026-11-29 "Enforce one-way legacy ratchet on edits to existing Markdown files in MarkdownSlopGate and ResponseAuditor": https://github.com/dmitry-ai/harness/issues/470
# @used-by :func:`dfh_check_doc_grounding_and_links()`
def _raw_doc_grounding_and_links(proj_root: Path, content: str, p_obj: Path, *, dedupe: bool) -> list[str]:
	from Df.Harness.Grounding.LocalSourceAuditor import LocalSourceAuditor
	from agent_tools.repo_link_gate import file_repo_link_issues, is_skipped_repo_link_doc
	issues = list(LocalSourceAuditor(proj_root, content, doc_path=p_obj, dedupe=dedupe).run())
	if not is_skipped_repo_link_doc(p_obj):
		issues.extend(file_repo_link_issues(p_obj, content, repo_root=proj_root))
	return issues
# 2026-11-29 "Enforce one-way legacy ratchet on edits to existing Markdown files in MarkdownSlopGate and ResponseAuditor": https://github.com/dmitry-ai/harness/issues/470
# 2026-12-22 "Honor explicit SCOPE-1 Markdown table permission across DOC-4 gates": https://github.com/dmitry-ai/harness/issues/831
# @used-by :func:`dfh_check_markdown_content()`
def _slop_violation(content: str, baseline: str | None, *, allow_markdown_tables: bool=False) -> str | None:
	from Df.Harness.Grounding.MarkdownRatchet import MarkdownRatchet
	slop = dfh_markdown_slop_issues(content, allow_markdown_tables=allow_markdown_tables)
	if slop and None is not baseline:
		slop = MarkdownRatchet.new_slop_issues(dfh_markdown_slop_issues(baseline, allow_markdown_tables=allow_markdown_tables), slop)
	return re.sub('^DOC-4\\s+', '', slop[0]) if slop else None
# 2026-11-29 "Enforce one-way legacy ratchet on edits to existing Markdown files in MarkdownSlopGate and ResponseAuditor": https://github.com/dmitry-ai/harness/issues/470
# @used-by :func:`dfh_check_markdown_content()`
def dfh_check_doc_grounding_and_links(proj_root: Path, content: str, p_obj: Path, *, baseline: str | None=None) -> str | None:
	from Df.Harness.Grounding.MarkdownRatchet import MarkdownRatchet
	issues = _raw_doc_grounding_and_links(proj_root, content, p_obj, dedupe=(None is baseline))
	if issues and None is not baseline:
		issues = MarkdownRatchet.new_grounding_issues(_raw_doc_grounding_and_links(proj_root, baseline, p_obj, dedupe=False), issues)
	return _format_grounding_issues(issues) if issues else None
# 2026-11-29 "Enforce one-way legacy ratchet on edits to existing Markdown files in MarkdownSlopGate and ResponseAuditor": https://github.com/dmitry-ai/harness/issues/470
# 2026-12-06 "Consolidate doc4-anti-slop-gate into RulesServerGate and skip scratch root scan": https://github.com/dmitry-ai/harness/issues/557
# 2026-12-22 "Honor explicit SCOPE-1 Markdown table permission across DOC-4 gates": https://github.com/dmitry-ai/harness/issues/831
# @used-by unused
def dfh_check_markdown_content(content, path=None, *, baseline: str | None=None, allow_markdown_tables: bool=False) -> str | None:
	r: str | None = None
	if content and isinstance(content, str):
		r = _slop_violation(content, baseline, allow_markdown_tables=allow_markdown_tables)
		if None is r and path:
			path_str = str(path)
			p_obj = Path(path_str)
			norm_p = path_str.replace('\\', '/').lower()
			if not dfh_is_request_journal_file(norm_p) and (not dfh_is_scratch_draft_file(norm_p)) and '/source/' not in norm_p and 'source.md' != p_obj.name.lower():
				proj_root = dfh_infer_project_root(p_obj)
				# 2026-12-08 "Add RecoveryExemptionPolicy and migrate StallCircuitGate to ActiveTurnPointer": https://github.com/dmitry-ai/harness/issues/639
				r = dfh_check_doc_grounding_and_links(proj_root, content, p_obj, baseline=baseline)
	return r
# @used-by :func:`dfh_check_markdown_content()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Link6RepoBlobCheck.Link6RepoBlobCheck.__collect_file_issues()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Verify1LocalNumbersCheck.Verify1LocalNumbersCheck.evaluate()`
def dfh_infer_project_root(target: Path) -> Path:
	from Df.Harness.lib.path_resolve import dfh_resolve_project_root
	resolved = dfh_resolve_project_root(target)
	markers = ('\ua616', '_/\ua616', '\ua66e', '\U0001f56e')
	if resolved != target.resolve().parent or any(((resolved / m).is_dir() for m in markers)):
		r = resolved
	else:
		cwd_res = dfh_resolve_project_root(Path.cwd().resolve())
		r = cwd_res if any(((cwd_res / m).is_dir() for m in markers)) else resolved
	return r
# @used-by unused
def dfh_is_abbreviation_end(text: str) -> bool:
	from Df.Harness.lib.hook_runtime_ops import ABBR_RE
	return bool(ABBR_RE.search(text.rstrip()))
# @used-by :func:`dfh_check_markdown_content()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Link6RepoBlobCheck.Link6RepoBlobCheck.__collect_file_issues()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Verify1LocalNumbersCheck.Verify1LocalNumbersCheck.__should_skip()`
# @used-by :meth:`Df.Harness.Hook.MarkdownSlopGate.MarkdownSlopGate.check_violation()`
def dfh_is_request_journal_file(norm_p: str) -> bool:
	return '/req/' in norm_p or bool(re.search('(?:^|/)\\ua66e/(?:[^/]+/)?\\u227b/', norm_p))
# @used-by :func:`dfh_check_markdown_content()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Link6RepoBlobCheck.Link6RepoBlobCheck.__collect_file_issues()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Verify1LocalNumbersCheck.Verify1LocalNumbersCheck.__should_skip()`
def dfh_is_scratch_draft_file(norm_p: str) -> bool:
	return '/data/scratch/' in norm_p
# 2026-12-22 "Honor explicit SCOPE-1 Markdown table permission across DOC-4 gates": https://github.com/dmitry-ai/harness/issues/831
# 2026-12-23 "Unify composite answer envelopes and completion checks on GateEngine": https://github.com/dmitry-ai/harness/issues/860
# @used-by :func:`_slop_violation()`
# @used-by :meth:`Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.markdown_slop_issues()`
# @used-by tests/21–40/26.py::T26::t3
# @used-by tests/61–80/61.py
# @used-by tests/61–80/61.py::T61::t8
def dfh_markdown_slop_issues(content: str, *, allow_markdown_tables: bool=False) -> list[str]:
	from Df.Harness.Aspect.AspectCatalog import AspectCatalog
	from Df.Harness.Aspect.GateEngine import GateEngine
	from Df.Harness.Aspect.StageAdapter import StageAdapter
	from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
	ids = ('doc4.single_sentence', 'doc4.hard_break') if allow_markdown_tables else AspectCatalog.ANSWER_DOC4_ASPECT_IDS
	tgt, ctx = StageAdapter.for_answer_prepare(content or '', surface='chat_reply')
	res = GateEngine(AspectCatalog.sub_registry(ids)).evaluate(ctx.stage, tgt, ctx, TurnAspectPolicy.empty())
	return [v.message for v in res['violations']]
# 2026-11-29 "Enforce one-way legacy ratchet on edits to existing Markdown files in MarkdownSlopGate and ResponseAuditor": https://github.com/dmitry-ai/harness/issues/470
# @used-by unused
def dfh_resolve_markdown_content(name: str, args: dict, path: str):
	return dfh_resolve_markdown_content_with_baseline(name, args, path)[0]
# 2026-11-29 "Enforce one-way legacy ratchet on edits to existing Markdown files in MarkdownSlopGate and ResponseAuditor": https://github.com/dmitry-ai/harness/issues/470
# @used-by :func:`dfh_resolve_markdown_content()`
# @used-by :meth:`Df.Harness.Hook.MarkdownSlopGate.MarkdownSlopGate.check_violation()`
def dfh_resolve_markdown_content_with_baseline(name: str, args: dict, path: str) -> tuple[str | None, str | None]:
	p_file = Path(path)
	raw_doc: str | None = None
	if p_file.is_file():
		try:
			raw_doc = p_file.read_text(encoding='utf-8')
		except OSError:
			raw_doc = None
	if 'write_file' == name:
		r = (args.get('Content'), raw_doc)
	else:
		rep, target_str = (args.get('Replacement'), args.get('Target'))
		if None is not raw_doc and isinstance(target_str, str) and target_str and isinstance(rep, str) and (target_str in raw_doc):
			r = (raw_doc.replace(target_str, rep), raw_doc)
		else:
			r = (rep, None)
	return r