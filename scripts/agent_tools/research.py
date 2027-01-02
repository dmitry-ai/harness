# 2026-10-15 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-11-27 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
from Df.Harness.Research.BatchCollector import BatchCollector
from Df.Harness.Research.BrowserCollector import BrowserCollector
from Df.Harness.Research.ChallengeClassifier import ChallengeClassifier
from Df.Harness.Research.Collector import Collector
from Df.Harness.Research.DomCapturer import DomCapturer
from Df.Harness.Research.EvidenceQuerier import EvidenceQuerier
from Df.Harness.Research.Extractor import Extractor
from Df.Harness.Research.HtmlData import HtmlData as HTMLData
from Df.Harness.Research.HttpCollector import HttpCollector
from Df.Harness.Research.JsonCollectionSummarizer import JsonCollectionSummarizer
from Df.Harness.Research.MarkdownExtractor import MarkdownExtractor
from Df.Harness.Research.Response import Response
from Df.Harness.Research.SafeRedirects import SafeRedirects
from Df.Harness.Research.SiteSummarizer import SiteSummarizer
from Df.Harness.Research.SitemapExtractor import SitemapExtractor
from Df.Harness.lib.research import BROWSER_MODES, HTTP_DEFAULT_ACCEPT, MAX_BYTES, METRIC_KEYS, PROFILES, SOURCE_MAX_AGE, VOID_ELEMENTS, dfh_bounded_metrics, dfh_classify_network_error, dfh_compact_extraction_for_disk, dfh_extract_github_blob_lines, dfh_extractor_version, dfh_fingerprint, dfh_inside, dfh_json_data, dfh_metric_counts, dfh_observation_capabilities, dfh_observed_use, dfh_request_context, dfh_request_key, dfh_select_dom_tab
# @used-by :mod:`agent_tools.research`
def _extract_sitemap(text):
	return SitemapExtractor(text).extract()
# @used-by :mod:`agent_tools.research`
def _fingerprint(value):
	return dfh_fingerprint(value)
# @used-by :mod:`agent_tools.research`
def _summarize_json_collections(value):
	return JsonCollectionSummarizer(value).summarize()
# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.project_metrics()`
# @used-by :mod:`agent_tools.research`
def bounded_metrics(value):
	return dfh_bounded_metrics(value)
# 2026-12-05 "Propagate explicit Chrome profile selectors across collectors, Upwork extract, and provenance": https://github.com/dmitry-ai/harness/issues/545
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_capture_dom()`
# @used-by :mod:`agent_tools.research`
def capture_dom(root, url, tab_id, *, session_id=None, chrome_profile=None, browser_context_id=None, refresh_reason=None, context=None, config=None, guard=None):
	return DomCapturer(root, url, tab_id, session_id=session_id, chrome_profile=chrome_profile, browser_context_id=browser_context_id, refresh_reason=refresh_reason, context=context, config=config, guard=guard).capture()
# @used-by :meth:`Df.Harness.Analysis.HtmlQuoteVerifier.HtmlQuoteVerifier.verify()`
# @used-by :meth:`Df.Harness.Analysis.ObservationBundleLoader.ObservationBundleLoader.__extract_html()`
# @used-by :mod:`agent_tools.research`
def classify_html_challenge(raw_html: str, *, parsed: dict | None=None, status: int | None=None) -> bool:
	return ChallengeClassifier(raw_html, parsed=parsed, status=status).is_challenge()
# @used-by :mod:`agent_tools.research`
def classify_network_error(exc):
	return dfh_classify_network_error(exc)
# 2027-01-01
# "Set external source freshness SOURCE_MAX_AGE to 7 days across collectors and evaluator":
# https://github.com/dmitry-ai/harness/issues/1663
# @used-by :mod:`agent_tools.research`
# @used-by tests/241–260/253.py::T253::t1
def collect(root, url, *, headers=None, scope='public', max_age=SOURCE_MAX_AGE, refresh_reason=None, timeout=15, fetcher=None, observation_kind='http', context=None, extra_meta=None):
	return Collector(root, url, headers=headers, scope=scope, max_age=max_age, refresh_reason=refresh_reason, timeout=timeout, fetcher=fetcher, observation_kind=observation_kind, context=context, extra_meta=extra_meta).collect()
# 2026-12-05 "Propagate explicit Chrome profile selectors across collectors, Upwork extract, and provenance": https://github.com/dmitry-ai/harness/issues/545
# 2027-01-01
# "Set external source freshness SOURCE_MAX_AGE to 7 days across collectors and evaluator":
# https://github.com/dmitry-ai/harness/issues/1663
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_collect_browser()`
# @used-by :mod:`agent_tools.research`
# @used-by tests/241–260/253.py::T253::t1
def collect_browser(root, url, *, profile='html', scope='public', session_id=None, chrome_profile=None, browser_context_id=None, refresh_reason=None, max_age=SOURCE_MAX_AGE, cdp_port=None, timeout=15, context=None, config=None, http_get=None, cdp_call=None, cdp_fetcher=None, headless_shell=None):
	return BrowserCollector(root, url, profile=profile, scope=scope, session_id=session_id, chrome_profile=chrome_profile, browser_context_id=browser_context_id, refresh_reason=refresh_reason, max_age=max_age, cdp_port=cdp_port, timeout=timeout, context=context, config=config, http_get=http_get, cdp_call=cdp_call, cdp_fetcher=cdp_fetcher, headless_shell=headless_shell).collect()
# 2027-01-01
# "Set external source freshness SOURCE_MAX_AGE to 7 days across collectors and evaluator":
# https://github.com/dmitry-ai/harness/issues/1663
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_collect_browser()`
# @used-by :mod:`agent_tools.research`
# @used-by tests/241–260/253.py::T253::t1
def collect_browser_batch(root, urls, *, profile='html', scope='public', session_id=None, chrome_profile=None, browser_context_id=None, refresh_reason=None, max_age=SOURCE_MAX_AGE, cdp_port=None, timeout=15, context=None, config=None, http_get=None, cdp_call=None, cdp_fetcher=None):
	return BatchCollector.collect_browser_batch(root, urls, profile=profile, scope=scope, session_id=session_id, chrome_profile=chrome_profile, browser_context_id=browser_context_id, refresh_reason=refresh_reason, max_age=max_age, cdp_port=cdp_port, timeout=timeout, context=context, config=config, http_get=http_get, cdp_call=cdp_call, cdp_fetcher=cdp_fetcher)
# 2026-12-05 "Propagate explicit Chrome profile selectors across collectors, Upwork extract, and provenance": https://github.com/dmitry-ai/harness/issues/545
# 2027-01-01
# "Set external source freshness SOURCE_MAX_AGE to 7 days across collectors and evaluator":
# https://github.com/dmitry-ai/harness/issues/1663
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_collect_http()`
# @used-by :mod:`agent_tools.research`
# @used-by tests/241–260/253.py::T253::t1
def collect_http(root, url, *, profile='html', scope='public', session_id=None, chrome_profile=None, browser_context_id=None, refresh_reason=None, max_age=SOURCE_MAX_AGE, headers=None, context=None, fetcher=None, browser='auto', cdp_port=None, cdp_fetcher=None, http_get=None, cdp_call=None, headless_shell=None):
	return HttpCollector(root, url, profile=profile, scope=scope, session_id=session_id, chrome_profile=chrome_profile, browser_context_id=browser_context_id, refresh_reason=refresh_reason, max_age=max_age, headers=headers, context=context, fetcher=fetcher, browser=browser, cdp_port=cdp_port, cdp_fetcher=cdp_fetcher, http_get=http_get, cdp_call=cdp_call, headless_shell=headless_shell).collect()
# 2027-01-01
# "Set external source freshness SOURCE_MAX_AGE to 7 days across collectors and evaluator":
# https://github.com/dmitry-ai/harness/issues/1663
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_collect_http()`
# @used-by :mod:`agent_tools.research`
# @used-by tests/241–260/253.py::T253::t1
def collect_http_batch(root, urls, *, profile='auto', scope='public', session_id=None, chrome_profile=None, browser_context_id=None, refresh_reason=None, max_age=SOURCE_MAX_AGE, headers=None, context=None, fetcher=None, browser='auto', cdp_port=None, cdp_fetcher=None, http_get=None, cdp_call=None):
	return BatchCollector.collect_http_batch(root, urls, profile=profile, scope=scope, session_id=session_id, chrome_profile=chrome_profile, browser_context_id=browser_context_id, refresh_reason=refresh_reason, max_age=max_age, headers=headers, context=context, fetcher=fetcher, browser=browser, cdp_port=cdp_port, cdp_fetcher=cdp_fetcher, http_get=http_get, cdp_call=cdp_call)
# @used-by :func:`Df.Harness.lib.cli_domain_ops.dfh_execute_collect()`
# @used-by :mod:`agent_tools.research`
def collect_plan(root, plan, *, fetcher=None, browser='auto', cdp_port=None, session_id=None, chrome_profile=None, browser_context_id=None, cdp_fetcher=None, http_get=None, cdp_call=None):
	return BatchCollector(root, plan, fetcher=fetcher, browser=browser, cdp_port=cdp_port, session_id=session_id, chrome_profile=chrome_profile, browser_context_id=browser_context_id, cdp_fetcher=cdp_fetcher, http_get=http_get, cdp_call=cdp_call).run()
# @used-by :mod:`agent_tools.research`
def compact_extraction_for_disk(data):
	return dfh_compact_extraction_for_disk(data)
# @used-by :func:`Df.Harness.lib.cli_domain_ops.dfh_execute_collect()`
# @used-by :mod:`agent_tools.research`
def compute_site_summary(root, results):
	return SiteSummarizer(root, results).summarize()
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_evidence_query()`
# @used-by :mod:`agent_tools.research`
def evidence_query(root, *, urls=None, include_anchors: bool=False, grep_pattern: str | None=None, context_lines: int=2, max_matches: int=20) -> dict:
	return EvidenceQuerier(root, urls=urls, include_anchors=include_anchors, grep_pattern=grep_pattern, context_lines=context_lines, max_matches=max_matches).query()
# @used-by :func:`agent_tools.evidence.saved_source()`
# @used-by :func:`agent_tools.evidence.verify_saved_quote()`
# @used-by :func:`agent_tools.evidence_loader.load_observation_content()`
# @used-by :func:`agent_tools.evidence_loader.probe_observation_status()`
# @used-by :meth:`Df.Harness.Analysis.ObservationHtmlResolver.ObservationHtmlResolver.resolve()`
# @used-by :meth:`Df.Harness.Analysis.SavedSourceLoader.SavedSourceLoader.__load_text_or_structured()`
# @used-by :mod:`agent_tools.evidence_loader`
# @used-by :mod:`agent_tools.research`
def extract_bytes(body, content_type, profile, charset='utf-8', *, status=None):
	return Extractor(body, content_type, profile, charset, status=status).extract()
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_extract_file()`
# @used-by :mod:`agent_tools.research`
def extract_file(root, file, profile='document'):
	return Extractor.extract_file(root, file, profile=profile)
# @used-by :meth:`Df.Harness.Analysis.ObservationBundleLoader.ObservationBundleLoader.__extract_html()`
# @used-by :mod:`agent_tools.research`
def extract_github_blob_lines(raw_text: str) -> list[str]:
	return dfh_extract_github_blob_lines(raw_text)
# @used-by :meth:`Df.Harness.Analysis.ObservationBundleLoader.ObservationBundleLoader.__extract_markdown()`
# @used-by :mod:`agent_tools.research`
def extract_markdown(text: str) -> dict:
	return MarkdownExtractor(text).extract()
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_extract()`
# @used-by :mod:`agent_tools.research`
def extract_observation(root, reference, profile='html'):
	return Extractor.extract_observation(root, reference, profile=profile)
# @used-by :meth:`Df.Harness.Analysis.ObservationBundleLoader.ObservationBundleLoader.__scan_ext_files()`
# @used-by :meth:`Df.Harness.Analysis.ObservationHtmlResolver.ObservationHtmlResolver.__load_saved()`
# @used-by :meth:`Df.Harness.Analysis.ObservationHtmlResolver.ObservationHtmlResolver.resolve()`
# @used-by :mod:`agent_tools.research`
def extractor_version():
	return dfh_extractor_version()
# @used-by :mod:`agent_tools.research`
def fetch(url, headers, timeout):
	return Collector.fetch(url, headers, timeout)
# @used-by :func:`Df.Harness.lib.ag_review_wait._match_ag_receipt()`
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_save_analysis()`
# @used-by :func:`Df.Harness.lib.cli_domain_ops._resolve_project_input()`
# @used-by :func:`Df.Harness.lib.cli_domain_ops.dfh_execute_collect()`
# @used-by :func:`Df.Harness.lib.codex_metadata._match_review_receipt()`
# @used-by :func:`agent_tools.evidence.source_reference()`
# @used-by :func:`agent_tools.review._approved_digests()`
# @used-by :func:`agent_tools.review.approval_current()`
# @used-by :func:`agent_tools.review.authenticate_report()`
# @used-by :func:`agent_tools.review.authorize()`
# @used-by :func:`agent_tools.review.disposition()`
# @used-by :func:`agent_tools.review.findings_closed()`
# @used-by :func:`agent_tools.review.has_unhandled_verdicts()`
# @used-by :func:`agent_tools.review.input_receipt()`
# @used-by :func:`agent_tools.review.prepare_verdict_record()`
# @used-by :func:`agent_tools.review.read_package()`
# @used-by :func:`agent_tools.review.read_package_envelope()`
# @used-by :func:`agent_tools.review.record()`
# @used-by :meth:`Df.Harness.Analysis.Claim.ManifestPrimaryVerifier.ManifestPrimaryVerifier.__check_intake()`
# @used-by :meth:`Df.Harness.Analysis.Claim.ManifestPrimaryVerifier.ManifestPrimaryVerifier.__load_state()`
# @used-by :meth:`Df.Harness.Analysis.Saver.Saver.save()`
# @used-by :meth:`Df.Harness.Arch.FactualClaimVerifier.FactualClaimVerifier.verify()`
# @used-by :meth:`Df.Harness.Arch.ModuleBlobStore.ModuleBlobStore.__collect_active_package_hashes()`
# @used-by :meth:`Df.Harness.Arch.ModuleBlobStore.ModuleBlobStore.store_repo_modules()`
# @used-by :meth:`Df.Harness.Arch.PivotDivergenceSpecification.PivotDivergenceSpecification.__find_context_pointer()`
# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__collect_modules()`
# @used-by :meth:`Df.Harness.Arch.StrategicPivotPackager.StrategicPivotPackager.__build_inter_round_diffs()`
# @used-by :meth:`Df.Harness.Arch.StrategicPivotPackager.StrategicPivotPackager.__read_safe_json()`
# @used-by :meth:`Df.Harness.Arch.StrategicPivotValidator.StrategicPivotValidator.__check_reuse_primitives()`
# @used-by :meth:`Df.Harness.Arch.WorktreePivotResetter.WorktreePivotResetter.__archive_and_reset()`
# @used-by :meth:`Df.Harness.Arch.WorktreePivotResetter.WorktreePivotResetter.__build_archive_patch()`
# @used-by :meth:`Df.Harness.Experiment.ArtifactIngestor.ArtifactIngestor.__build_item()`
# @used-by :meth:`Df.Harness.Experiment.ArtifactIngestor.ArtifactIngestor.collector_artifact()`
# @used-by :meth:`Df.Harness.Experiment.ArtifactVerifier.ArtifactVerifier.__verify_artifact()`
# @used-by :meth:`Df.Harness.Experiment.PlanLoader.PlanLoader.load_plan()`
# @used-by :meth:`Df.Harness.Experiment.PreregistrationAuditor.PreregistrationAuditor.__load_plan()`
# @used-by :meth:`Df.Harness.Experiment.ResultValidator.ResultValidator.__check_run()`
# @used-by :meth:`Df.Harness.Experiment.RunLoader.RunLoader.__load_raw()`
# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.__collect_project_executors()`
# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.__collect_project_reviews()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.ReviewProver.ReviewProver.__match_part_receipts()`
# @used-by :meth:`Df.Harness.Review.AddressedReviewResolver.AddressedReviewResolver.__resolve_one()`
# @used-by :meth:`Df.Harness.Review.ApprovalChecker.ApprovalChecker.__init__()`
# @used-by :meth:`Df.Harness.Review.ApprovedDigestCollector.ApprovedDigestCollector.__collect_groups()`
# @used-by :meth:`Df.Harness.Review.DispositionRecorder.DispositionRecorder.__init__()`
# @used-by :meth:`Df.Harness.Review.FindingsClosureChecker.FindingsClosureChecker.closed()`
# @used-by :meth:`Df.Harness.Review.InputReceiptBuilder.InputReceiptBuilder.__init__()`
# @used-by :meth:`Df.Harness.Review.NativeProofVerifier.NativeProofVerifier.verify()`
# @used-by :meth:`Df.Harness.Review.PackageEnvelopeReader.PackageEnvelopeReader.__init__()`
# @used-by :meth:`Df.Harness.Review.PackageReader.PackageReader.__init__()`
# @used-by :meth:`Df.Harness.Review.QuorumEvaluator.QuorumEvaluator.__hydrate_entry_scope()`
# @used-by :meth:`Df.Harness.Review.ReportAuthenticator.ReportAuthenticator.__init__()`
# @used-by :meth:`Df.Harness.Review.ReviewAuthorizer.ReviewAuthorizer.__init__()`
# @used-by :meth:`Df.Harness.Review.SignificantFindingScanner.SignificantFindingScanner.has_significant()`
# @used-by :meth:`Df.Harness.Review.VerdictPreparer.VerdictPreparer.__init__()`
# @used-by :meth:`Df.Harness.Workflow.HashCollector.HashCollector.collect()`
# @used-by :meth:`Df.Harness.Workflow.KbAuditor.KbAuditor.issues()`
# @used-by :meth:`Df.Harness.Workflow.ProgressPublisher.ProgressPublisher.__question_lines()`
# @used-by :meth:`Df.Harness.Workflow.QuestionAdder.QuestionAdder.__check_primary_inputs()`
# @used-by :meth:`Df.Harness.Workflow.QuestionAdder.QuestionAdder.__validate_outputs()`
# @used-by :meth:`Df.Harness.Workflow.QuestionFinisher.QuestionFinisher.__apply()`
# @used-by :meth:`Df.Harness.Workflow.QuestionRefresher.QuestionRefresher.__verify_non_semantic_input()`
# @used-by :meth:`Df.Harness.Workflow.ReceiptVerifier.ReceiptVerifier.__resolve_artifact()`
# @used-by :meth:`Df.Harness.Workflow.StatusSnapshotBuilder.StatusSnapshotBuilder.__proposals()`
# @used-by :meth:`Df.Harness.Workflow.WorkflowResumer.WorkflowResumer.__apply()`
# @used-by :mod:`agent_tools.research`
def inside(root, relative):
	return dfh_inside(root, relative)
# @used-by :func:`Df.Harness.lib.cleanup_mutation_ops._commit_pruned_folders()`
# @used-by :func:`Df.Harness.lib.cleanup_mutation_ops._restore_pending_folders()`
# @used-by :func:`Df.Harness.lib.cleanup_mutation_ops._save_pending_snapshot()`
# @used-by :func:`Df.Harness.lib.cleanup_mutation_ops.dfh_finish_pending()`
# @used-by :func:`Df.Harness.lib.cli_domain_ops.dfh_execute_collect()`
# @used-by :func:`Df.Harness.lib.trace_review.dfh_make_tool_trace_event()`
# @used-by :func:`Df.Harness.lib.trace_review.dfh_persist_review_proof()`
# @used-by :meth:`Df.Harness.Arch.ReviewIndexRepository.ReviewIndexRepository.locked_update()`
# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__subject_digest()`
# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.prepare_package()`
# @used-by :meth:`Df.Harness.Arch.StrategicPivotPackager.StrategicPivotPackager.__freeze_pivot_payload()`
# @used-by :meth:`Df.Harness.Arch.WorktreeAuditPolicy.WorktreeAuditPolicy.record_allowed_worktree_edit()`
# @used-by :meth:`Df.Harness.Arch.WorktreePivotResetter.WorktreePivotResetter.__clear_worktree_tracker()`
# @used-by :meth:`Df.Harness.Experiment.ArtifactIngestor.ArtifactIngestor.result_bytes()`
# @used-by :meth:`Df.Harness.Experiment.PlanPreparer.PlanPreparer.prepare_plan()`
# @used-by :meth:`Df.Harness.Experiment.RunRecorder.RunRecorder.__write_run()`
# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.__append_executor_receipt()`
# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.__save_executor_metadata()`
# @used-by :meth:`Df.Harness.Platform.Codex.ExecutorMetadataReader.ExecutorMetadataReader.run()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.ExecutorMetadataReader.ExecutorMetadataReader.__extract_history_and_sources()`
# @used-by :meth:`Df.Harness.Review.ClaimMerkleHasher.ClaimMerkleHasher.compute_hash()`
# @used-by :meth:`Df.Harness.Review.Classifier.Classifier.__resolve_claim()`
# @used-by :meth:`Df.Harness.Review.DispositionRecorder.DispositionRecorder.record()`
# @used-by :meth:`Df.Harness.Review.MerkleCacheUpdater.MerkleCacheUpdater.update()`
# @used-by :meth:`Df.Harness.Review.PackageEnvelopeReader.PackageEnvelopeReader.subject_digest()`
# @used-by :meth:`Df.Harness.Review.PackagePreparer.PackagePreparer.__persist_package()`
# @used-by :meth:`Df.Harness.Review.VerdictPreparer.VerdictPreparer.__write_artifacts()`
# @used-by :meth:`Df.Harness.Workflow.StateUpdater.StateUpdater.update()`
# @used-by :mod:`agent_tools.research`
def json_data(value):
	return dfh_json_data(value)
# @used-by :meth:`Df.Harness.Analysis.Claim.PrimaryCapabilities.PrimaryCapabilities.resolve()`
# @used-by :meth:`Df.Harness.Analysis.EvidenceAuditor.EvidenceAuditor.__check_counter_source()`
# @used-by :meth:`Df.Harness.Analysis.ObservationResolver.ObservationResolver.__lookup_index()`
# @used-by :meth:`Df.Harness.Analysis.ObservationResolver.ObservationResolver.resolve()`
# @used-by :meth:`Df.Harness.Experiment.ArtifactIngestor.ArtifactIngestor.collector_artifact()`
# @used-by :mod:`agent_tools.research`
def load_observation(root, reference):
	return Collector.load_observation(root, reference)
# @used-by :mod:`agent_tools.research`
def metric_counts(events):
	return dfh_metric_counts(events)
# @used-by :meth:`Df.Harness.Analysis.Claim.PrimaryCapabilities.PrimaryCapabilities.resolve()`
# @used-by :meth:`Df.Harness.Experiment.ArtifactIngestor.ArtifactIngestor.collector_artifact()`
# @used-by :mod:`agent_tools.research`
def observation_capabilities(meta):
	return dfh_observation_capabilities(meta)
# @used-by :mod:`agent_tools.research`
def observed_use(root, result):
	return dfh_observed_use(root, result)
# @used-by :meth:`Df.Harness.Experiment.ConditionAuditor.ConditionAuditor.issues()`
# @used-by :mod:`agent_tools.research`
def request_context(value=None):
	return dfh_request_context(value)
# @used-by :mod:`agent_tools.research`
def request_key(url, headers, scope, context=None):
	return dfh_request_key(url, headers, scope, context)
# @used-by :mod:`agent_tools.research`
def select_dom_tab(tabs, url, tab_id):
	return dfh_select_dom_tab(tabs, url, tab_id)
_extract_github_blob_lines = extract_github_blob_lines
setattr(extractor_version, '_df_default_research_facade', True)
setattr(fetch, '_df_default_research_facade', True)
__all__ = ['BROWSER_MODES', 'HTMLData', 'HTTP_DEFAULT_ACCEPT', 'MAX_BYTES', 'METRIC_KEYS', 'PROFILES', 'Response', 'SafeRedirects', 'VOID_ELEMENTS', '_extract_github_blob_lines', '_extract_sitemap', '_fingerprint', '_summarize_json_collections', 'bounded_metrics', 'capture_dom', 'classify_html_challenge', 'classify_network_error', 'collect', 'collect_browser', 'collect_browser_batch', 'collect_http', 'collect_http_batch', 'collect_plan', 'compact_extraction_for_disk', 'compute_site_summary', 'evidence_query', 'extract_bytes', 'extract_file', 'extract_github_blob_lines', 'extract_markdown', 'extract_observation', 'extractor_version', 'fetch', 'inside', 'json_data', 'load_observation', 'metric_counts', 'observation_capabilities', 'observed_use', 'request_context', 'request_key', 'select_dom_tab']