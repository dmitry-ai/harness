# 2026-10-15 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-11-26 "Move analysis workflow classes into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/380
from Df.Harness.Analysis.EvidenceAuditor import EvidenceAuditor
from Df.Harness.Analysis.HtmlQuoteVerifier import HtmlQuoteVerifier
from Df.Harness.Analysis.JsonPointer import JsonPointer
from Df.Harness.Analysis.LocalSourceResolver import LocalSourceResolver
from Df.Harness.Analysis.SavedQuoteVerifier import SavedQuoteVerifier
from Df.Harness.Analysis.SavedSourceLoader import SavedSourceLoader
from . import evidence_loader
from .research import inside
# @used-by unused
def contains_quote(text, quote, mode='exact'):
	if 'exact' == mode:
		r = quote in text
	elif 'whitespace' != mode:
		raise ValueError('quote_match must be exact or whitespace')
	else:
		r = ' '.join(quote.split()) in ' '.join(text.split())
	return r
# @used-by :func:`agent_tools.review._analysis()`
# @used-by :func:`agent_tools.workflow.check_project()`
# @used-by :mod:`agent_tools.workflow`
def evidence_issues(root, value, *, skip_structural=False):
	return EvidenceAuditor(root, value, skip_structural=skip_structural).issues()
# @used-by :func:`Df.Harness.lib.text_claims.dfh_evidence_inputs()`
# @used-by :meth:`Df.Harness.Text.IntakeSourceEvaluator.IntakeSourceEvaluator.evaluate()`
def local_file(root, reference):
	return LocalSourceResolver(root, reference).resolve()
# @used-by :func:`source_reference()`
def pointer(*parts):
	return JsonPointer.render_pointer(*parts)
# @used-by :func:`Df.Harness.lib.completion_links._validate_fragment()`
# @used-by :meth:`Df.Harness.Gate.RepoLinkResolver.RepoLinkResolver.__validate_doc_or_json_anchor()`
# @used-by :meth:`Df.Harness.Research.LinkAuditor.LinkAuditor.__validate_target_fragment()`
def resolve_pointer(value, fragment, *, decode_uri: bool=True):
	return JsonPointer(value, fragment, decode_uri=decode_uri).resolve()
# @used-by unused
def saved_source(root, source, observation=None, *, need_sections=True):
	return SavedSourceLoader(root, source, observation, need_sections=need_sections, extract_fn=evidence_loader.extract_bytes).load()
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_source_ref()`
def source_reference(root, file, parts=()):
	from .path_registry import project_paths
	kb_dir = project_paths(root, exact_root=True).kb_dir.resolve()
	target = inside(kb_dir, file)
	return target.relative_to(kb_dir).as_posix() + ('#' + pointer(*parts) if parts else '')
# @used-by unused
def verify_html_quote_scope(saved, quote, mode='exact', *, documentation=False, exception=None, observation=None, require_bound_observation=False) -> str:
	return HtmlQuoteVerifier(saved, quote, mode, documentation=documentation, exception=exception, observation=observation, require_bound_observation=require_bound_observation).verify()
# @used-by :func:`agent_tools.claims._verify_quote()`
def verify_saved_quote(root, source, quote, *, mode='exact', expected_hash=None, require_hash=False, observation=None, documentation=False, exception=None, locator=None, require_bound_observation=False, hash_error='Source hash differs from the referenced observation', absent_error='Quote is absent from the referenced source fragment'):
	return SavedQuoteVerifier(root, source, quote, mode=mode, expected_hash=expected_hash, require_hash=require_hash, observation=observation, documentation=documentation, exception=exception, locator=locator, require_bound_observation=require_bound_observation, hash_error=hash_error, absent_error=absent_error, extract_fn=evidence_loader.extract_bytes).verify()