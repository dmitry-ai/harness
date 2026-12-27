# 2026-10-11 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-11-27 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
from Df.Harness.Research.HtmlReferences import HtmlReferences as HTMLReferences
from Df.Harness.Research.LinkAuditor import LinkAuditor
from Df.Harness.Research.MarkdownHeadingParser import MarkdownHeadingParser
from Df.Harness.Research.NetworkLinkChecker import NetworkLinkChecker
from Df.Harness.Research.Page import Page
from Df.Harness.lib.markdown import dfh_decode_file_uri
from Df.Harness.lib.research import dfh_bare_urls, dfh_document_urls, dfh_markdown_link, dfh_readable_reference
# @used-by :func:`Df.Harness.lib.completion_links.dfh_authored_nonquote_hrefs()`
# @used-by :mod:`agent_tools.links`
def _bare_urls(text: str):
	return dfh_bare_urls(text)
# @used-by :meth:`Df.Harness.Gate.RepoLinkGate.RepoLinkGate.__collect_block_targets()`
# @used-by :mod:`agent_tools.links`
def _document_urls(text: str):
	return dfh_document_urls(text)
# 2026-12-23 "Unify composite answer envelopes and completion checks on GateEngine": https://github.com/dmitry-ai/harness/issues/860
# @used-by :func:`Df.Harness.lib.completion_links.dfh_response_link_issues()`
# @used-by :meth:`Df.Harness.Workflow.AnswerRecorder.AnswerRecorder.record()`
# @used-by :meth:`Df.Harness.Workflow.FinalizeStageRunner.FinalizeStageRunner.run()`
# @used-by :mod:`agent_tools.links`
def chat_reply_link_issues(content: str, *, root: Path | None=None, policy=None) -> list[str]:
	return LinkAuditor.chat_reply_link_issues(content, root=root, policy=policy)
# @used-by :meth:`Df.Harness.Cli.Dispatcher.Dispatcher.__run_validate_links()`
# @used-by :mod:`agent_tools.links`
def check_network(urls: list[str], *, anchors: bool=False, timeout: float=15, fetcher=None) -> list[dict]:
	return NetworkLinkChecker(urls, anchors=anchors, timeout=timeout, fetcher=fetcher).check()
# @used-by :meth:`Df.Harness.Analysis.LocalSourceResolver.LocalSourceResolver.resolve()`
# @used-by :mod:`agent_tools.links`
def decode_file_uri(reference: str, *, reject_remote: bool=False) -> str:
	return dfh_decode_file_uri(reference, reject_remote=reject_remote)
# @used-by :mod:`agent_tools.links`
def fetch_page(url: str, timeout: float=15) -> Page:
	return NetworkLinkChecker.fetch_page(url, timeout=timeout)
# @used-by :func:`Df.Harness.lib.completion_links.dfh_response_link_issues()`
# @used-by :meth:`Df.Harness.Gate.RepoLinkResolver.RepoLinkResolver.__validate_doc_or_json_anchor()`
# @used-by :mod:`agent_tools.links`
def heading_anchors(content: str) -> set[str]:
	return MarkdownHeadingParser(content).parse()[1]
# @used-by :meth:`Df.Harness.Analysis.Renderer.Renderer.render()`
# @used-by :meth:`Df.Harness.Project.KbPopulator.KbPopulator.render_evidence_md()`
# @used-by :meth:`Df.Harness.Project.KbPopulator.KbPopulator.render_projects_md()`
# @used-by :meth:`Df.Harness.Upwork.DocxExtractor.DocxExtractor.__render_link()`
# @used-by :meth:`Df.Harness.Upwork.KbProjectMdFormatter.KbProjectMdFormatter.__site_text()`
# @used-by :meth:`Df.Harness.Upwork.PdfExtractor.PdfExtractor.__text_element_raw()`
# @used-by :meth:`Df.Harness.Workflow.ProgressPublisher.ProgressPublisher.publish()`
# @used-by :mod:`agent_tools.links`
def markdown_link(label: str | None, target: str | Path) -> str:
	return dfh_markdown_link(label, target)
# @used-by :meth:`Df.Harness.Analysis.SavedSourceLoader.SavedSourceLoader.__markdown_section()`
# @used-by :mod:`agent_tools.links`
def parse_markdown_headings(content: str) -> tuple[list[dict], set[str], set[str], str]:
	return MarkdownHeadingParser(content).parse()
# 2026-11-27 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
readable_link_issues = LinkAuditor.readable_link_issues
# @used-by :meth:`Df.Harness.Upwork.PdfExtractor.PdfExtractor.__text_element_raw()`
# @used-by :mod:`agent_tools.links`
def readable_reference(value: str | Path) -> str:
	return dfh_readable_reference(value)
# @used-by :func:`Df.Harness.lib.completion_links.dfh_response_link_issues()`
# @used-by :meth:`Df.Harness.Cli.Dispatcher.Dispatcher.__run_validate_links()`
# @used-by :meth:`Df.Harness.Gate.RepoLinkResolver.RepoLinkResolver.__validate_doc_or_json_anchor()`
# @used-by :mod:`agent_tools.links`
def references(content: str, include_code: bool=False) -> tuple[list[str], list[str]]:
	return LinkAuditor.references(content, include_code=include_code)
# @used-by :mod:`agent_tools.links`
# @used-by tests/41–60/47.py
def validate_content(content: str, *, local_anchors: bool=False, unique_urls: bool=False, include_code: bool=False, readable_links: bool=False) -> list[str]:
	return LinkAuditor.validate_content(content, local_anchors=local_anchors, unique_urls=unique_urls, include_code=include_code, readable_links=readable_links)
# @used-by :func:`Df.Harness.lib.journal_integrity_ops.dfh_validate_step_cli()`
# @used-by :meth:`Df.Harness.Cli.Dispatcher.Dispatcher.__run_validate_links()`
# @used-by :meth:`Df.Harness.Gate.RulesAuditChecker.RulesAuditChecker.check_links_and_blind_references()`
# @used-by :meth:`Df.Harness.Workflow.KbAuditor.KbAuditor.issues()`
# @used-by :mod:`agent_tools.links`
# @used-by tests/41–60/41.py
# @used-by tests/41–60/60.py
# @used-by tests/41–60/60.py::T60::t2
# @used-by tests/61–80/61.py
# @used-by tests/61–80/61.py::T61::t2
# @used-by tests/61–80/61.py::T61::t6
# @used-by tests/61–80/61.py::T61::t7
def validate_file(file_path: Path, **options) -> list[str]:
	return LinkAuditor(file_path, **options).validate_file()
__all__ = ['HTMLReferences', 'Page', '_bare_urls', '_document_urls', 'chat_reply_link_issues', 'check_network', 'decode_file_uri', 'fetch_page', 'heading_anchors', 'markdown_link', 'parse_markdown_headings', 'readable_link_issues', 'readable_reference', 'references', 'validate_content', 'validate_file']