# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-12-24 "Switch ResponseAuditor onto GateEngine and EvidenceIndexProvider": https://github.com/dmitry-ai/harness/issues/876
from Df.Harness.Aspect.Providers.EvidenceIndexProvider import EvidenceIndexProvider
from Df.Harness.Grounding.CliCommandAuditor import CliCommandAuditor
from Df.Harness.Research.LinkAuditor import LinkAuditor
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
# 2026-12-24 "Switch ResponseAuditor onto GateEngine and EvidenceIndexProvider": https://github.com/dmitry-ai/harness/issues/876
class ResponseAuditor:
	__SHARED_ATTRS = (
		'attributed_quotes',
		'authored_links',
		'authored_urls',
		'client_urls',
		'failed_apex_hosts',
		'invalid_observations',
		'local_repo_urls',
		'observed_anchors',
		'observed_error_probe_texts',
		'observed_error_probes',
		'observed_http_topics',
		'observed_http_urls',
		'observed_texts',
		'observed_titles',
		'observed_topic_titles',
		'observed_topics',
		'observed_urls',
		'user_facing_urls',
		'verified_probe_error_urls',
		'working_apex_hosts',
	)
	# 2026-11-28 "Wire ProblemReportEvaluator into answer-check, answer-prepare, Stop Gate, TurnAuditor, and CrashAuditor": https://github.com/dmitry-ai/harness/issues/430
	# 2026-12-24 "Switch ResponseAuditor onto GateEngine and EvidenceIndexProvider": https://github.com/dmitry-ai/harness/issues/876
	# @used-by :func:`agent_tools.response_grounding.response_source_and_kb_issues()`
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__audit_composite()`
	# @used-by :meth:`test_chat_reply_link_issues_m5.ChatReplyLinkIssuesM5Tests.test_completion_and_grounding_match_chat_reply_link_policy()`
	# @used-by :meth:`test_df_analysis.DfAnalysisGatesTests.test_documentation_link_requires_anchor_when_observation_has_anchors()`
	# @used-by :meth:`test_df_analysis.DfAnalysisGatesTests.test_markdown_table_blocked_across_doc4_hook_linter_and_grounding()`
	# @used-by :meth:`test_df_harness_s11_wave2c_cov_grounding.DfHarnessS11Wave2CCovGroundingTests.test_evidence_bundle_ingestor_and_response_auditor()`
	# @used-by :meth:`test_df_harness_s11_wave2c_cov_tail.DfHarnessS11Wave2CCovTailTests.test_grounding_ingestor_kb_membership_and_locale_fallback()`
	# @used-by :meth:`test_df_harness_s11_wave2c_grounding.DfHarnessS11Wave2CGroundingTests.test_response_auditor_ingestor_and_tier0_index()`
	# @used-by :meth:`test_external_spec_memento_and_kb_credit.ExternalSpecMementoAndKbCreditTests.test_03_response_auditor_auto_credits_verified_http_only_with_non_www_aliases()`
	# @used-by :meth:`test_markdown_ratchet.MarkdownRatchetTests.test_response_auditor_ratchets_against_pre_turn_commit_not_in_turn_commit()`
	# @used-by :meth:`test_markdown_ratchet.MarkdownRatchetTests.test_response_auditor_uses_draft_snapshot_on_non_git_workspace()`
	# @used-by :meth:`test_probe_error_claim_and_grounding.ProbeErrorClaimAndGroundingTests.test_04_bundle_loader_and_ingestor_isolate_error_probes_and_aliases()`
	# @used-by :meth:`test_probe_error_claim_and_grounding.ProbeErrorClaimAndGroundingTests.test_05_response_auditor_credits_verified_probe_error_and_blocks_spoofs()`
	# @used-by :meth:`test_probe_error_claim_and_grounding.ProbeErrorClaimAndGroundingTests.test_10_failed_apex_valid_isolation_error_probe_metadata_only_and_nondict_locator_fail_closed()`
	# @used-by :meth:`test_repo_link_gate.RepoLinkGateTests.test_grounding_accepts_verified_local_repo_tagged_url_and_blocks_fabrications()`
	# @used-by :meth:`test_response_auditor_gate_engine.ResponseAuditorGateEngineTests.test_02_response_auditor_routes_through_gate_engine_and_honors_aspect_waivers()`
	# @used-by :meth:`test_response_auditor_gate_engine.ResponseAuditorGateEngineTests.test_04_composite_deliverable_honors_independent_chat_reply_and_plan_artifact_waivers()`
	# @used-by :meth:`test_scatter_banner_gate.ScatterBannerGateTests.test_analysis_check_and_answer_check_enforce_file6_banner()`
	# @used-by :meth:`test_turn_completion_auditors.ResponseEvidenceAuditorTests.test_m2_m3_m5_response_grounding_markdown_stale_extraction_and_canonical_upwork_job_urls()`
	# @used-by :meth:`test_turn_completion_auditors.ResponseEvidenceAuditorTests.test_multi_segment_quote_and_thousand_grouped_numeric_tokens()`
	# @used-by :meth:`test_turn_completion_auditors.ResponseEvidenceAuditorTests.test_stage_isolation_extracts_refs_and_validates_observation_bundle()`
	# @used-by :meth:`test_user_url_policy.UserUrlPolicyTests.test_broken_apex_keeps_www_and_blocks_false_alias()`
	# @used-by :meth:`test_user_url_policy.UserUrlPolicyTests.test_response_auditor_aliases_www_subpages_and_blocks_authored_www()`
	# @used-by :meth:`test_user_url_policy.UserUrlPolicyTests.test_uncaptured_client_intake_www_url_has_no_deadlock()`
	def __init__(self, root: Path, response: str, requests: list[dict], *, touched_files=None, turn=None, native=None, turn_state=None, skip_df_analysis: bool=False) -> None:
		from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
		self.root, self.response, self.requests, self.touched_files, self.turn, self.native, self.turn_state, self.skip_df_analysis = (Path(root).resolve(), response, requests, touched_files, turn, native, turn_state, bool(skip_df_analysis))
		# 2026-12-23 "Switch completion and grounding consumers atomically to composite GateEngine": https://github.com/dmitry-ai/harness/issues/869
		self.__policy = PlanDeliverableSpecification.resolve_answer_policy(root=self.root, turn=turn, native=native, turn_state=turn_state)
		self.errors = list(LinkAuditor.chat_reply_link_issues(response, root=self.root, policy=self.__policy))
		self.__index = EvidenceIndexProvider(self.root, response, requests=requests, touched_files=touched_files, turn=turn, turn_state=turn_state)
		for attr in self.__SHARED_ATTRS:
			setattr(self, attr, getattr(self.__index, attr))
	# 2026-12-24 "Switch ResponseAuditor onto GateEngine and EvidenceIndexProvider": https://github.com/dmitry-ai/harness/issues/876
	# @used-by :meth:`ResponseAuditor.validate()`
	def __eval_segment(self, engine, seg: dict, *, use_self_index: bool, include_touched: bool) -> list[str]:
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		tf = self.touched_files if include_touched else None
		idx = self.__index if use_self_index else EvidenceIndexProvider(self.root, seg['text'], requests=self.requests, touched_files=tf, turn=self.turn, turn_state=self.turn_state)
		extra = {'evidence_index': idx, 'requests': self.requests, 'root': self.root, 'touched_files': tf, 'turn': self.turn, 'turn_state': self.turn_state}
		tgt, ctx = StageAdapter.for_answer_prepare(seg['text'], surface=seg['surface'], segment_id=seg['segment_id'], extra=extra, policy=self.__policy)
		res = engine.evaluate(Stage.ANSWER_PREPARE, tgt, ctx, policy=self.__policy)
		pfx = f"[artifact {seg['segment_id']}] " if 'plan_artifact' == seg['surface'] and seg['segment_id'] else ''
		return [f'{pfx}{v.message}' if pfx and (not v.message.startswith('[artifact ')) else v.message for v in res['violations']]
	# @used-by :meth:`test_df_harness_s11_wave2c_grounding.DfHarnessS11Wave2CGroundingTests.test_response_auditor_ingestor_and_tier0_index()`
	# @used-by :meth:`test_probe_error_claim_and_grounding.ProbeErrorClaimAndGroundingTests.test_04_bundle_loader_and_ingestor_isolate_error_probes_and_aliases()`
	# @used-by :meth:`test_response_auditor_gate_engine.ResponseAuditorGateEngineTests.test_02_response_auditor_routes_through_gate_engine_and_honors_aspect_waivers()`
	# @used-by :meth:`test_turn_completion_auditors.ResponseEvidenceAuditorTests.test_stage_isolation_extracts_refs_and_validates_observation_bundle()`
	def __getattr__(self, name: str):
		if '_extract_markdown_refs' == name:
			return self.extract_markdown_refs
		raise AttributeError(f'{type(self).__name__!r} object has no attribute {name!r}')
	# @used-by :meth:`ResponseAuditor.__getattr__()`
	def extract_markdown_refs(self) -> None:
		self.__index.extract_markdown_refs()
	# @used-by :func:`agent_tools.response_grounding._is_descriptive_title_label()`
	@staticmethod
	def is_descriptive_title_label(label: str, href: str) -> bool:
		return EvidenceIndexProvider.is_descriptive_title_label(label, href)
	# @used-by :func:`agent_tools.response_grounding._titles_compatible()`
	@staticmethod
	def titles_compatible(claimed: str, observed: str) -> bool:
		return EvidenceIndexProvider.titles_compatible(claimed, observed)
	# 2026-11-28 "Enforce non-www user URL policy with KB alias grounding": https://github.com/dmitry-ai/harness/issues/416
	# 2026-12-24 "Switch ResponseAuditor onto GateEngine and EvidenceIndexProvider": https://github.com/dmitry-ai/harness/issues/876
	# @used-by :func:`agent_tools.response_grounding.response_source_and_kb_issues()`
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__audit_composite()`
	# @used-by :meth:`test_df_analysis.DfAnalysisGatesTests.test_documentation_link_requires_anchor_when_observation_has_anchors()`
	# @used-by :meth:`test_df_analysis.DfAnalysisGatesTests.test_markdown_table_blocked_across_doc4_hook_linter_and_grounding()`
	# @used-by :meth:`test_df_harness_s11_wave2c_cov_grounding.DfHarnessS11Wave2CCovGroundingTests.test_evidence_bundle_ingestor_and_response_auditor()`
	# @used-by :meth:`test_df_harness_s11_wave2c_cov_tail.DfHarnessS11Wave2CCovTailTests.test_grounding_ingestor_kb_membership_and_locale_fallback()`
	# @used-by :meth:`test_df_harness_s11_wave2c_grounding.DfHarnessS11Wave2CGroundingTests.test_response_auditor_ingestor_and_tier0_index()`
	# @used-by :meth:`test_external_spec_memento_and_kb_credit.ExternalSpecMementoAndKbCreditTests.test_03_response_auditor_auto_credits_verified_http_only_with_non_www_aliases()`
	# @used-by :meth:`test_markdown_ratchet.MarkdownRatchetTests.test_response_auditor_ratchets_against_pre_turn_commit_not_in_turn_commit()`
	# @used-by :meth:`test_markdown_ratchet.MarkdownRatchetTests.test_response_auditor_uses_draft_snapshot_on_non_git_workspace()`
	# @used-by :meth:`test_probe_error_claim_and_grounding.ProbeErrorClaimAndGroundingTests.test_05_response_auditor_credits_verified_probe_error_and_blocks_spoofs()`
	# @used-by :meth:`test_probe_error_claim_and_grounding.ProbeErrorClaimAndGroundingTests.test_10_failed_apex_valid_isolation_error_probe_metadata_only_and_nondict_locator_fail_closed()`
	# @used-by :meth:`test_repo_link_gate.RepoLinkGateTests.test_grounding_accepts_verified_local_repo_tagged_url_and_blocks_fabrications()`
	# @used-by :meth:`test_response_auditor_gate_engine.ResponseAuditorGateEngineTests.test_02_response_auditor_routes_through_gate_engine_and_honors_aspect_waivers()`
	# @used-by :meth:`test_response_auditor_gate_engine.ResponseAuditorGateEngineTests.test_04_composite_deliverable_honors_independent_chat_reply_and_plan_artifact_waivers()`
	# @used-by :meth:`test_scatter_banner_gate.ScatterBannerGateTests.test_analysis_check_and_answer_check_enforce_file6_banner()`
	# @used-by :meth:`test_turn_completion_auditors.ResponseEvidenceAuditorTests.test_m2_m3_m5_response_grounding_markdown_stale_extraction_and_canonical_upwork_job_urls()`
	# @used-by :meth:`test_turn_completion_auditors.ResponseEvidenceAuditorTests.test_multi_segment_quote_and_thousand_grouped_numeric_tokens()`
	# @used-by :meth:`test_turn_completion_auditors.ResponseEvidenceAuditorTests.test_stage_isolation_extracts_refs_and_validates_observation_bundle()`
	# @used-by :meth:`test_user_url_policy.UserUrlPolicyTests.test_broken_apex_keeps_www_and_blocks_false_alias()`
	# @used-by :meth:`test_user_url_policy.UserUrlPolicyTests.test_response_auditor_aliases_www_subpages_and_blocks_authored_www()`
	# @used-by :meth:`test_user_url_policy.UserUrlPolicyTests.test_uncaptured_client_intake_www_url_has_no_deadlock()`
	def validate(self) -> list[str]:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
		engine = GateEngine(AspectCatalog.sub_registry(AspectCatalog.RESPONSE_AUDITOR_ASPECT_IDS))
		segs = PlanDeliverableSpecification.split_composite_segments(self.response)
		single = 1 == len(segs)
		for idx, seg in enumerate(segs):
			for msg in self.__eval_segment(engine, seg, use_self_index=single, include_touched=0 == idx):
				if msg not in self.errors:
					self.errors.append(msg)
		self.local_repo_urls = self.__index.local_repo_urls
		# 2026-11-28 "Wire ProblemReportEvaluator into answer-check, answer-prepare, Stop Gate, TurnAuditor, and CrashAuditor": https://github.com/dmitry-ai/harness/issues/430
		self.errors.extend(CliCommandAuditor.response_turn_gate_issues(self.root, self.response, requests=self.requests, turn=self.turn, native=self.native, turn_state=self.turn_state, skip_df_analysis=self.skip_df_analysis))
		return self.errors