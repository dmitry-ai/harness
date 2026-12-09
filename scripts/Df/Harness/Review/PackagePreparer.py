# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-12-08 "Implement layer-neutral EvidenceExcerptHydrator and multi-anchor quote Memento": https://github.com/dmitry-ai/harness/issues/636
from urllib.parse import urldefrag
from Df.Core.lib.sha256 import df_sha256
# 2026-12-09 "Implement ReviewerPromptBuilder and verified probe_error evidence_memento hydration in PackagePreparer": https://github.com/dmitry-ai/harness/issues/643
from Df.Harness.Analysis.Claim.PrimaryCapabilities import PrimaryCapabilities
# 2026-12-08 "Implement layer-neutral EvidenceExcerptHydrator and multi-anchor quote Memento": https://github.com/dmitry-ai/harness/issues/636
from Df.Harness.Research.EvidenceExcerptHydrator import EvidenceExcerptHydrator
from Df.Harness.Review.BlindPredicateBuilder import BlindPredicateBuilder
from Df.Harness.Review.Classifier import Classifier
from Df.Harness.Review.MerkleDeltaCalculator import MerkleDeltaCalculator
from Df.Harness.Review.PackageEnvelopeReader import PackageEnvelopeReader
from Df.Harness.Review.QuorumEvaluator import QuorumEvaluator
from Df.Harness.Review.ReportValidator import REVIEW_SCHEMA, SCOPES
# 2026-12-09 "Implement ReviewerPromptBuilder and verified probe_error evidence_memento hydration in PackagePreparer": https://github.com/dmitry-ai/harness/issues/643
from Df.Harness.Review.ReviewerPromptBuilder import ReviewerPromptBuilder
from Df.Harness.Review.ReviewModeResolver import ReviewModeResolver
from Df.Qa.lib.validation.check_strict import df_is_sne
from agent_tools.research import json_data
from agent_tools.storage import write_immutable_bytes
import re
_DIFF_ERR = 'Immutable review artifact differs; preserve the original and create a new attempt'
_INIT4_RE = '(?im)(?:generated\\s+at\\s+the\\s+`?finalize`?\\s+stage|\\u0444\\u043e\\u0440\\u043c\\u0438\\u0440\\u0443\\u0435\\u0442\\u0441\\u044f\\s+\\u043d\\u0430\\s+\\u044d\\u0442\\u0430\\u043f\\u0435\\s+`?finalize`?)|^\\s*#{1,6}\\s*(?:\\d+(?:\\.\\d+)*\\.?\\s*)?(?:Project\\s+Artifacts|\\u0410\\u0440\\u0442\\u0435\\u0444\\u0430\\u043a\\u0442\\u044b\\s+\\u043f\\u0440\\u043e\\u0435\\u043a\\u0442\\u0430)\\b'
# 2026-11-26 "Move analysis workflow classes into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/380
class PackagePreparer:
	# 2026-12-08 "Implement layer-neutral EvidenceExcerptHydrator and multi-anchor quote Memento": https://github.com/dmitry-ai/harness/issues/636
	__CLAIM_SECTIONS = ('facts', 'claims', 'identity', 'concerns', 'misconceptions', 'causes', 'methods')
	# @used-by :func:`agent_tools.review.prepare()`
	# @used-by :meth:`test_df_harness_s11_wave2a_review.DfHarnessS11Wave2aReviewTests.test_z_review_lifecycle_and_validators_extra()`
	# @used-by :meth:`test_evidence_excerpt_hydrator.EvidenceExcerptHydratorTests.test_04_package_preparer_and_input_receipt_expose_evidence_memento()`
	# @used-by :meth:`test_evidence_excerpt_hydrator.EvidenceExcerptHydratorTests.test_05_response_only_external_url_hydrated_into_evidence_memento()`
	# @used-by :meth:`test_reviewer_prompt_builder.ReviewerPromptBuilderTests.test_03_package_preparer_emits_prompt_and_input_receipt_exposes_it()`
	# @used-by :meth:`test_reviewer_prompt_builder.ReviewerPromptBuilderTests.test_04_package_preparer_hydrates_verified_probe_error_and_blocks_forged_claims()`
	# @used-by :meth:`test_reviewer_prompt_builder.ReviewerPromptBuilderTests.test_05_apex_probe_error_preserves_live_www_sibling_and_ignores_primary_evidence()`
	# @used-by :meth:`test_upwork_workflow_roundtrip_and_cold_budget.UpworkWorkflowRoundtripAndColdBudgetTests.test_01_producer_consumer_roundtrip_review_contracts_and_validator()`
	# @used-by :meth:`test_upwork_workflow_roundtrip_and_cold_budget.UpworkWorkflowRoundtripAndColdBudgetTests.test_03_upwork_150_plus_calls_rework_round_and_probe_error_hydration_e2e()`
	def __init__(self, root, parent_id: str, spec: dict, response: str, *, analysis_fn=None, approved_fn=None) -> None:
		self.__root = Path(root).resolve()
		self.__parent_id = parent_id
		self.__spec = spec
		self.__response = response
		self.__analysis_fn = PackageEnvelopeReader.load_analysis if None is analysis_fn else analysis_fn
		self.__approved_fn = approved_fn
	# 2026-12-08 "Implement layer-neutral EvidenceExcerptHydrator and multi-anchor quote Memento": https://github.com/dmitry-ai/harness/issues/636
	# @used-by :meth:`PackagePreparer.prepare()`
	def __build_data(self, state: dict, requests: list, value: dict, classified: dict, candidate: Path, resp_sha: str, payload: bytes) -> dict:
		from Df.Harness.Workflow.HashCollector import HashCollector
		from agent_tools.source_grounding import discover_entity_tier0_sources
		ev_inputs = HashCollector(self.__root, HashCollector.evidence_paths(self.__root)).collect()
		extra = {'auto_tier0_evidence': discover_entity_tier0_sources(self.__root, self.__response), 'evidence_memento': self.__hydrate_evidence_memento(value), 'merkle_delta': MerkleDeltaCalculator(self.__root, classified['claims'], value, ev_inputs).compute(), 'blind_verification_predicates': BlindPredicateBuilder(classified['claims'], value).build()}
		data = {'schema_version': REVIEW_SCHEMA, 'project_root': str(self.__root), 'job_id': state['job_id'], 'parent_id': self.__parent_id, **classified, 'requests': requests, 'response': {'file': candidate.relative_to(self.__root).as_posix(), 'sha256': resp_sha, 'bytes': len(payload)}, 'kb_inputs': HashCollector(self.__root, HashCollector.kb_paths(self.__root)).collect(), 'evidence_inputs': ev_inputs, 'scope': list(SCOPES), 'knowledge_source': 'agent KB, primary evidence, current requests and exact response; no Context.md', **extra}
		data['subject_sha256'] = PackageEnvelopeReader.subject_digest(data)
		evaluator = QuorumEvaluator(self.__root, state)
		if (mode := ReviewModeResolver(self.__spec, data, evaluator).resolve()):
			data['review_mode'] = mode
		if 'routine' == data['risk'] and evaluator.significant_findings(data['subject_sha256']):
			raise ValueError('A significant/critical finding on this exact answer requires a significant package and two independent A.A')
		return data
	# 2026-12-08 "Implement layer-neutral EvidenceExcerptHydrator and multi-anchor quote Memento": https://github.com/dmitry-ai/harness/issues/636
	# @used-by :meth:`PackagePreparer.__hydrate_evidence_memento()`
	@staticmethod
	def __collect_analysis_evidence(value: dict) -> tuple[list[str], dict[str, list[str]]]:
		urls: list[str] = []
		quotes: dict[str, list[str]] = {}
		for ref in PackagePreparer.__iter_evidence_refs(value):
			src = str(ref.get('source') or '').strip()
			if src.lower().startswith(('http://', 'https://')):
				if src not in urls:
					urls.append(src)
				quote = ' '.join(str(ref.get('quote') or '').split())
				if quote:
					bucket = quotes.setdefault(urldefrag(src)[0], [])
					if quote not in bucket:
						bucket.append(quote)
		return (urls, quotes)
	# 2026-12-08 "Implement layer-neutral EvidenceExcerptHydrator and multi-anchor quote Memento": https://github.com/dmitry-ai/harness/issues/636
	# 2026-12-09 "Implement ReviewerPromptBuilder and verified probe_error evidence_memento hydration in PackagePreparer": https://github.com/dmitry-ai/harness/issues/643
	# @used-by :meth:`PackagePreparer.__build_data()`
	def __hydrate_evidence_memento(self, value: dict) -> list[dict]:
		urls, per_url_quotes = self.__collect_analysis_evidence(value)
		allowed_probes = PrimaryCapabilities.verified_probe_error_urls(self.__root, value)
		preserve = EvidenceExcerptHydrator.preserve_host_bases(allowed_probes)
		for resp_url in EvidenceExcerptHydrator.extract_external_doc_urls(self.__response, max_urls=EvidenceExcerptHydrator.MAX_URLS, preserve_host_bases=preserve):
			if resp_url not in urls:
				urls.append(resp_url)
		_, excerpts = EvidenceExcerptHydrator.hydrate(self.__root, urls, per_url_quotes=per_url_quotes, max_urls=EvidenceExcerptHydrator.MAX_URLS, max_total_bytes=EvidenceExcerptHydrator.MAX_TOTAL_BYTES, strict=False, allowed_error_probe_urls=allowed_probes or None)
		return excerpts
	# 2026-12-08 "Implement layer-neutral EvidenceExcerptHydrator and multi-anchor quote Memento": https://github.com/dmitry-ai/harness/issues/636
	# @used-by :meth:`PackagePreparer.__collect_analysis_evidence()`
	@staticmethod
	def __iter_evidence_refs(value: dict) -> list[dict]:
		out: list[dict] = []
		if isinstance(value, dict):
			for sec in PackagePreparer.__CLAIM_SECTIONS:
				items = value.get(sec)
				if isinstance(items, list):
					for item in items:
						if isinstance(item, dict):
							out.extend((ref for ref in list(item.get('evidence') or ()) + list(item.get('primary_evidence') or ()) if isinstance(ref, dict)))
		return out
	# 2026-12-09 "Implement ReviewerPromptBuilder and verified probe_error evidence_memento hydration in PackagePreparer": https://github.com/dmitry-ai/harness/issues/643
	# @used-by :meth:`PackagePreparer.prepare()`
	def __persist_package(self, pp, data: dict) -> dict:
		pkg_bytes = json_data(data)
		pkg_sha = df_sha256(pkg_bytes)
		path = pp.evidence_dir / 'Reviews' / (pkg_sha + '-inputs.json')
		write_immutable_bytes(path, pkg_bytes, diff_error=_DIFF_ERR)
		pkg_rel = path.relative_to(self.__root).as_posix()
		prompt_rel = self.__write_reviewer_prompt(pp, pkg_rel, pkg_sha, data)
		return {'package': pkg_rel, 'package_sha256': pkg_sha, 'reviewer_prompt': prompt_rel, **data}
	# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
	# @used-by :meth:`PackagePreparer.prepare()`
	def __validate_response(self, value: dict) -> None:
		from Df.Harness.Grounding.HeadingNumberingSpecification import HeadingNumberingSpecification
		from Df.Harness.Workflow.KbAuditor import KbAuditor
		from agent_tools.source_grounding import local_source_grounding_issues, sync_fact_ledger
		if isinstance(value, dict) and [] == value.get('red_flags') and HeadingNumberingSpecification.has_heading_title(self.__response, r'Red\s+Flags\b'):
			raise ValueError('Do not include a Red Flags heading in the response when Analysis.json red_flags is empty (INIT-5)')
		if re.search(_INIT4_RE, self.__response):
			raise ValueError('Candidate response must not contain internal service notes or uninitialized finalize placeholders (INIT-4)')
		doc4_issues = KbAuditor.doc4_sentence_issues(self.__response)
		if doc4_issues:
			raise ValueError('\n'.join(doc4_issues))
		sync_fact_ledger(self.__root)
		grounding_issues = local_source_grounding_issues(self.__root, self.__response)
		if grounding_issues:
			raise ValueError('\n'.join(grounding_issues))
	# @used-by :meth:`PackagePreparer.prepare()`
	def __write_candidate(self, pp) -> tuple[Path, str, bytes]:
		payload = self.__response.encode('utf-8')
		resp_sha = df_sha256(payload)
		candidate = pp.evidence_dir / 'Reviews/Candidates' / (resp_sha + '.txt')
		write_immutable_bytes(candidate, payload, diff_error=_DIFF_ERR)
		return (candidate, resp_sha, payload)
	# 2026-12-09 "Implement ReviewerPromptBuilder and verified probe_error evidence_memento hydration in PackagePreparer": https://github.com/dmitry-ai/harness/issues/643
	# @used-by :meth:`PackagePreparer.__persist_package()`
	def __write_reviewer_prompt(self, pp, pkg_rel: str, pkg_sha: str, data: dict) -> str:
		prompt_text = ReviewerPromptBuilder(pkg_rel, pkg_sha, review_mode=data.get('review_mode'), response_rel=data['response']['file'], project_root=str(self.__root), evidence_memento_count=len(data.get('evidence_memento') or ())).build()
		prompt_path = pp.evidence_dir / 'Reviews' / (pkg_sha + '-prompt.md')
		write_immutable_bytes(prompt_path, prompt_text.encode('utf-8'), diff_error=_DIFF_ERR)
		return prompt_path.relative_to(self.__root).as_posix()
	# 2026-12-09 "Implement ReviewerPromptBuilder and verified probe_error evidence_memento hydration in PackagePreparer": https://github.com/dmitry-ai/harness/issues/643
	# @used-by :func:`agent_tools.review.prepare()`
	# @used-by :meth:`test_df_harness_s11_wave2a_review.DfHarnessS11Wave2aReviewTests.test_z_review_lifecycle_and_validators_extra()`
	# @used-by :meth:`test_evidence_excerpt_hydrator.EvidenceExcerptHydratorTests.test_04_package_preparer_and_input_receipt_expose_evidence_memento()`
	# @used-by :meth:`test_evidence_excerpt_hydrator.EvidenceExcerptHydratorTests.test_05_response_only_external_url_hydrated_into_evidence_memento()`
	# @used-by :meth:`test_reviewer_prompt_builder.ReviewerPromptBuilderTests.test_03_package_preparer_emits_prompt_and_input_receipt_exposes_it()`
	# @used-by :meth:`test_reviewer_prompt_builder.ReviewerPromptBuilderTests.test_04_package_preparer_hydrates_verified_probe_error_and_blocks_forged_claims()`
	# @used-by :meth:`test_reviewer_prompt_builder.ReviewerPromptBuilderTests.test_05_apex_probe_error_preserves_live_www_sibling_and_ignores_primary_evidence()`
	# @used-by :meth:`test_upwork_workflow_roundtrip_and_cold_budget.UpworkWorkflowRoundtripAndColdBudgetTests.test_01_producer_consumer_roundtrip_review_contracts_and_validator()`
	# @used-by :meth:`test_upwork_workflow_roundtrip_and_cold_budget.UpworkWorkflowRoundtripAndColdBudgetTests.test_03_upwork_150_plus_calls_rework_round_and_probe_error_hydration_e2e()`
	def prepare(self) -> dict:
		from Df.Harness.Workflow.StateLoader import StateLoader
		from agent_tools.path_registry import project_paths
		if not df_is_sne(self.__parent_id) or not df_is_sne(self.__response):
			raise ValueError('Observed parent ID and the exact nonempty candidate response are required')
		state = StateLoader(self.__root).load()
		requests = [{'id': item['id'], 'text': item['text']} for item in state['requests']]
		if not requests:
			raise ValueError('Save/import the exact current requests before preparing review')
		value = self.__analysis_fn(self.__root)
		self.__validate_response(value)
		pp = project_paths(self.__root, exact_root=True)
		classified = Classifier(self.__root, state, value, approved_fn=self.__approved_fn).classify(self.__spec, self.__response)
		candidate, resp_sha, payload = self.__write_candidate(pp)
		data = self.__build_data(state, requests, value, classified, candidate, resp_sha, payload)
		return self.__persist_package(pp, data)
