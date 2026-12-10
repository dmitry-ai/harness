# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Grounding.Doc5ContextDetector import Doc5ContextDetector
# 2026-12-07 "Wire heading_numbering gate across Harness completion pipelines with fixture migration": https://github.com/dmitry-ai/harness/issues/586
from Df.Harness.Grounding.HeadingNumberingSpecification import HeadingNumberingSpecification
from Df.Harness.Grounding.HeadingTreeParser import HeadingTreeParser
from Df.Harness.Grounding.MixedTurnProblemSchema import MixedTurnProblemSchema
from Df.Harness.Grounding.ProblemIssueSpecification import ProblemIssueSpecification
from Df.Harness.Grounding.ProblemTrackAuditor import ProblemTrackAuditor
from Df.Harness.Grounding.ScatterBannerAuditor import ScatterBannerAuditor
from Df.Harness.Grounding.StandaloneProblemSchema import StandaloneProblemSchema
from Df.Harness.lib.grounding_md import dfh_markdown_table_issues, dfh_mask_fenced_lines, dfh_parse_explicit_items, dfh_parse_section_items
import json
import re
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
_AGAINST_RE = re.compile(r'(?i)(?:\u0434\u043e\u0432\u043e\u0434\u044b\s+\u043f\u0440\u043e\u0442\u0438\u0432|\u0430\u0440\u0433\u0443\u043c\u0435\u043d\u0442\u044b\s+\u043f\u0440\u043e\u0442\u0438\u0432|(?:^|[\s(*_-])\u043f\u0440\u043e\u0442\u0438\u0432\s*[:\u2014\u2013-]|arguments?\s+against|counterevidence|cons\s*[:\u2014\u2013-])')
_CMD_RE = re.compile(r'(?i)(?:^|[\s(\[])(?:/df-analysis|\$df-analysis|\[df-analysis\]\(slashCommand;df-analysis\))(?=$|[\s.,;:!?)\]])')
_FOR_RE = re.compile(r'(?i)(?:\u0434\u043e\u0432\u043e\u0434\u044b\s+\u0437\u0430|\u0430\u0440\u0433\u0443\u043c\u0435\u043d\u0442\u044b\s+\u0437\u0430|(?:^|[\s(*_-])\u0437\u0430\s*[:\u2014\u2013-]|arguments?\s+for|evidence\s+for|pros\s*[:\u2014\u2013-])')
_JSON_FENCE_RE = re.compile(r'```json[ \t]*\r?\n([\s\S]*?)\r?\n```')
_LINK_RE = re.compile(r'\[[^\]]+\]\([^)]+\)|https?://\S+|file://\S+')
_PCT_RE = re.compile(r'\b\d+(?:[.,]\d+)?\s*%')
_PROB_HEAD_RE = re.compile(r'(?i)(?:\u043f\u0440\u043e\u0431\u043b\u0435\u043c|problem|defect|\u0441\u0431\u043e|\u043e\u0448\u0438\u0431\u043a|bug|failure|\u043c\u0435\u0442\u0430-?\u0434\u0430\u043d\u043d|metadata)')
_VERBATIM_RE = re.compile(r'```|^\s*>\s*\S|\u00ab[^\u00bb]{4,}\u00bb|"[^"\n]{4,}"|`[^`\n]{3,}`', re.M)
# 2026-11-28 "Implement hierarchical mixed-turn DOC-5 parser and problem-issue specification": https://github.com/dmitry-ai/harness/issues/428
class DfAnalysisValidator:
	# @used-by :func:`agent_tools.statements.validate_df_analysis()`
	# @used-by :meth:`Df.Harness.Grounding.CliCommandAuditor.CliCommandAuditor.response_turn_gate_issues()`
	# @used-by :meth:`Df.Harness.Grounding.ProblemReportEvaluator.ProblemReportEvaluator.evaluate()`
	# @used-by :meth:`DfAnalysisValidator.analysis_gate_issues()`
	# @used-by :meth:`test_blocked_report_policy_and_review3_guard.BlockedReportPolicyAndReview3GuardTests.test_06_f1_to_f5_leading_trailing_h1_standalone_cont_schema_doc5_and_same_conv_orphans()`
	# @used-by :meth:`test_cross_repo_null_issue_and_problem_metadata_cli.CrossRepoNullIssueAndProblemMetadataCliTests.test_02_df_analysis_and_problem_spec_reject_null_issue_with_github_source_project_path()`
	# @used-by :meth:`test_cross_repo_null_issue_and_problem_metadata_cli.CrossRepoNullIssueAndProblemMetadataCliTests.test_05_f1_to_f4_verified_clean_relative_path_platform_and_non_file_uri_hardening()`
	# @used-by :meth:`test_df_harness_s11_wave2c_grounding.DfHarnessS11Wave2CGroundingTests.test_df_analysis_problem_tracks_scatter_banner_and_statements()`
	# @used-by :meth:`test_heading_numbering.HeadingNumberingTests.test_04_doc5_schemas_and_non_hijack_general_numbered_answers()`
	# @used-by :meth:`test_heading_numbering_gates.HeadingNumberingGatesTests.test_01_df_analysis_validator_and_problem_report_separation()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_02_standalone_scatter_banner_split_blocks_under_active_and_prepared_lite()`
	# @used-by :meth:`test_readonly_triage_and_blocked_tier0_arch.ReadOnlyTriageAndBlockedTier0ArchTests.test_02_mixed_turn_triage_only_with_slots_5_or_6_emits_conflict_and_still_triggers()`
	# @used-by :meth:`test_readonly_triage_and_blocked_tier0_arch.ReadOnlyTriageAndBlockedTier0ArchTests.test_05_localized_m_and_h4_solution_headings_preserve_triage_boundary()`
	# @used-by :meth:`test_readonly_triage_and_blocked_tier0_arch.ReadOnlyTriageAndBlockedTier0ArchTests.test_06_triage_h3_domain_titles_and_h4_hypotheses_avoid_false_positive_conflicts()`
	# @used-by :meth:`test_readonly_triage_and_blocked_tier0_arch.ReadOnlyTriageAndBlockedTier0ArchTests.test_07_compound_h3_list_m_proposals_and_tilde_fence_roundtrip_parity()`
	# @used-by :meth:`test_readonly_triage_and_blocked_tier0_arch.ReadOnlyTriageAndBlockedTier0ArchTests.test_08_trailing_blank_lines_and_commonmark_tilde_four_backtick_fences()`
	# @used-by :meth:`test_triage_split_and_regression_genealogy.TriageSplitAndRegressionGenealogyTests.test_02a_mixed_turn_and_builders_enforce_fatigue_and_skip_arch_receipts()`
	# @used-by :meth:`test_upwork_intake_and_blocked_report_e2e.UpworkIntakeAndBlockedReportE2ETests.test_03_adversarial_monorepo_null_issue_readonly_cid_and_triage_conflicts()`
	def __init__(self, response: str, *, requests: list | tuple=(), mode: str='auto', turn_context: dict | None=None) -> None:
		self.__response = response
		self.__requests = requests
		self.__mode = mode
		self.__turn_context = turn_context
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# @used-by :meth:`DfAnalysisValidator.__check_issue_entries()`
	def __allow_design_draft(self) -> bool:
		tc = self.__turn_context if isinstance(self.__turn_context, dict) else {}
		if 'allow_design_draft' in tc:
			r = bool(tc['allow_design_draft'])
		else:
			from Df.Harness.Arch.ReadOnlyTurnSpecification import ReadOnlyTurnSpecification
			r = ReadOnlyTurnSpecification.is_zero_code_writes_turn(tc.get('root'), tc.get('turn'), tc.get('turn_state'))
		return r
	# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
	# @used-by :meth:`DfAnalysisValidator.__check_issue_entries()`
	# @used-by :meth:`DfAnalysisValidator.__dispatch_mode()`
	def __allow_triage_only(self) -> bool:
		tc = self.__turn_context if isinstance(self.__turn_context, dict) else {}
		if 'allow_triage_only' in tc:
			r = bool(tc['allow_triage_only'])
		else:
			from Df.Harness.Arch.TriageIssuePolicy import TriageIssuePolicy
			r = TriageIssuePolicy.is_fatigued_turn(tc.get('root'), tc.get('turn_state'), turn=tc.get('turn'))
		return r
	# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
	# 2026-12-05 "Allow continuation blocked reports and progress-aware ThrashCircuitState": https://github.com/dmitry-ai/harness/issues/548
	# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
	# @used-by :meth:`DfAnalysisValidator.__check_mixed_blocks()`
	# @used-by :meth:`DfAnalysisValidator.__check_problem_blocks()`
	def __check_issue_entries(self, issue_entries: list[dict], schema_mode: str) -> list[str]:
		tc = self.__turn_context if isinstance(self.__turn_context, dict) else {}
		has_turn = bool(tc.get('turn') or tc.get('turn_state'))
		return ProblemIssueSpecification(issue_entries, root=tc.get('root'), turn=tc.get('turn'), turn_state=tc.get('turn_state'), requests=self.__requests, schema_mode=schema_mode, native=tc.get('native'), check_completeness=has_turn, blocked_report=bool(tc.get('blocked_report', False)), allow_triage_only=self.__allow_triage_only(), allow_design_draft=self.__allow_design_draft()).validate()
	# @used-by :meth:`DfAnalysisValidator.__check_item_group()`
	@staticmethod
	def __check_item_fields(label: str, body: str, *, require_link: bool, kind: str) -> list[str]:
		errs: list[str] = []
		rule = 'DOC-2' if 'hypothesis' == kind else 'DOC-3'
		if require_link and (not _LINK_RE.search(body)):
			errs.append(f'{rule} / df-analysis: {kind} "{label}" must include a primary source link')
		if not _FOR_RE.search(body):
			errs.append(f'{rule} / df-analysis: {kind} "{label}" must state arguments for')
		if not _AGAINST_RE.search(body):
			errs.append(f'{rule} / df-analysis: {kind} "{label}" must state arguments against')
		if not _PCT_RE.search(body):
			errs.append(f'{rule} / df-analysis: {kind} "{label}" must state an analyst score in %')
		return errs
	# @used-by :meth:`DfAnalysisValidator.__check_problem_sections()`
	# @used-by :meth:`DfAnalysisValidator.__validate_general()`
	@classmethod
	def __check_item_group(cls, items: list[tuple[str, str]], *, require_link: bool, kind: str, context: str) -> list[str]:
		rule = 'DOC-2' if 'hypothesis' == kind else 'DOC-3'
		errs: list[str] = []
		if 2 > len(items):
			errs.append(f'{rule} / df-analysis: {context} must evaluate at least 2 competing {kind} items (found {len(items)})')
		for label, body in items:
			errs.extend(cls.__check_item_fields(label, body, require_link=require_link, kind=kind))
		return errs
	# @used-by :meth:`DfAnalysisValidator.__dispatch_mode()`
	def __check_mixed_blocks(self, blocks: list[dict]) -> list[str]:
		errs: list[str] = []
		issue_entries: list[dict] = []
		for idx, blk in enumerate(blocks, 1):
			prefix = f'[Problem #{idx}] '
			sec_errs, meta_obj = self.__check_problem_sections(blk['sections'], is_mixed=True)
			errs.extend((f'{prefix}{err}' for err in sec_errs))
			if isinstance(meta_obj, dict) and 'Issue' in meta_obj:
				# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
				# 2026-12-10 "Enforce cross-repository DOC-5 issue ownership and problem-metadata conversation binding": https://github.com/dmitry-ai/harness/issues/658
				issue_entries.append({'issue': meta_obj['Issue'], 'mode': meta_obj.get('Mode'), 'prefix': prefix, 'source_project': meta_obj.get('Source Project')})
		errs.extend(self.__check_issue_entries(issue_entries, 'mixed_problem'))
		return errs
	# @used-by :meth:`DfAnalysisValidator.__dispatch_mode()`
	def __check_problem_blocks(self, blocks: list[dict]) -> list[str]:
		errs: list[str] = []
		issue_entries: list[dict] = []
		multi = 1 < len(blocks)
		for idx, blk in enumerate(blocks, 1):
			prefix = f'[Analysis #{idx}] ' if multi else ''
			sec_errs, meta_obj = self.__check_problem_sections(blk['sections'], is_mixed=False)
			errs.extend((f'{prefix}{err}' for err in sec_errs))
			if isinstance(meta_obj, dict) and 'Issue' in meta_obj:
				# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
				# 2026-12-10 "Enforce cross-repository DOC-5 issue ownership and problem-metadata conversation binding": https://github.com/dmitry-ai/harness/issues/658
				issue_entries.append({'issue': meta_obj['Issue'], 'mode': meta_obj.get('Mode'), 'prefix': prefix, 'source_project': meta_obj.get('Source Project')})
		errs.extend(ProblemTrackAuditor(blocks).audit())
		errs.extend(self.__check_issue_entries(issue_entries, 'problem'))
		return errs
	# @used-by :meth:`DfAnalysisValidator.__check_problem_sections()`
	@classmethod
	def __check_problem_metadata(cls, body: str) -> tuple[list[str], dict | None]:
		m = _JSON_FENCE_RE.search(body or '')
		if None is m:
			r: tuple[list[str], dict | None] = (['DOC-5 / df-analysis: Metadata section must contain a fenced ```json metadata block'], None)
		else:
			try:
				obj = json.loads(m.group(1))
			except ValueError as exc:
				r = ([f'DOC-5 / df-analysis: JSON metadata block is invalid: {exc}'], None)
			else:
				r = (cls.__validate_metadata_obj(obj), obj if isinstance(obj, dict) else None)
		return r
	# @used-by :meth:`DfAnalysisValidator.__check_mixed_blocks()`
	# @used-by :meth:`DfAnalysisValidator.__check_problem_blocks()`
	@classmethod
	def __check_problem_sections(cls, sections: dict[int, tuple[str, str]], *, is_mixed: bool=False) -> tuple[list[str], dict | None]:
		errs = [] if is_mixed else [f'DOC-5 / df-analysis: Problem analysis is missing required section ## {num}' for num in range(5) if num not in sections]
		meta_obj: dict | None = None
		if 0 in sections:
			m_errs, meta_obj = cls.__check_problem_metadata(sections[0][1])
			errs.extend(m_errs)
		if 1 in sections and (15 > len(sections[1][1].strip()) or (not _VERBATIM_RE.search(sections[1][1].strip()))):
			errs.append('DOC-5 / df-analysis: Problem Description section must include verbatim diagnostic messages or quoted output')
		if 2 in sections:
			errs.extend(cls.__check_item_group(dfh_parse_section_items(sections[2][1]), require_link=True, kind='hypothesis', context='Root Cause Analysis'))
		if (not is_mixed) and 3 in sections and 10 > len(sections[3][1].strip()):
			errs.append('DOC-5 / df-analysis: Section ## 3 (Source Project Attribution) must identify the owning source project')
		if 4 in sections:
			errs.extend(cls.__check_item_group(dfh_parse_section_items(sections[4][1]), require_link=False, kind='solution method', context='Systemic Solutions'))
		return (errs, meta_obj)
	# @used-by :meth:`DfAnalysisValidator.validate()`
	def __dispatch_mode(self, eff_mode: str, body: str, roots: list, st_res: dict) -> tuple[list[str], list[dict], list[str]]:
		blocks, method_bodies = (st_res['blocks'], [])
		if 'mixed_problem' == eff_mode:
			# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
			mx_res = MixedTurnProblemSchema(roots, allow_triage_only=self.__allow_triage_only()).extract()
			blocks, method_bodies = (mx_res['blocks'], mx_res['method_bodies'])
			errs = [*mx_res['errors'], *self.__check_mixed_blocks(blocks)]
		elif 'problem' == eff_mode:
			method_bodies = st_res['method_bodies']
			errs = [*st_res['errors'], *self.__check_problem_blocks(blocks)]
		elif 'general' == eff_mode:
			errs = self.__validate_general(body, self.__requests_invoke_df_analysis(self.__requests) or 'general' == self.__mode)
		else:
			errs = []
		return (errs, blocks, method_bodies)
	# @used-by :meth:`DfAnalysisValidator.__dispatch_mode()`
	# @used-by :meth:`DfAnalysisValidator.validate()`
	@staticmethod
	def __requests_invoke_df_analysis(requests: list | tuple) -> bool:
		r = False
		for req in requests or ():
			raw = str(req.get('text') or req.get('content') or '') if isinstance(req, dict) else str(req or '')
			plain = '\n'.join((line for _, line, fenced in dfh_mask_fenced_lines(raw) if not fenced))
			if _CMD_RE.search(plain):
				r = True
				break
		return r
	# @used-by :meth:`DfAnalysisValidator.__dispatch_mode()`
	@classmethod
	def __validate_general(cls, text: str, explicit_cmd: bool) -> list[str]:
		hyps, mets = dfh_parse_explicit_items(text)
		errs: list[str] = []
		if explicit_cmd and (not hyps) and (not mets):
			errs.append('DOC-2 / DOC-3 / df-analysis: /df-analysis response must present evaluated hypotheses (H-*) and/or solution methods (M-*)')
		if hyps:
			errs.extend(cls.__check_item_group(hyps, require_link=True, kind='hypothesis', context='Hypothesis analysis'))
		if mets:
			errs.extend(cls.__check_item_group(mets, require_link=False, kind='solution method', context='Solution method analysis'))
		return errs
	# @used-by :meth:`DfAnalysisValidator.__check_problem_metadata()`
	@staticmethod
	def __validate_metadata_obj(obj: object) -> list[str]:
		errs: list[str] = []
		if not isinstance(obj, dict):
			errs.append('DOC-5 / df-analysis: JSON metadata must be a JSON object')
		else:
			if 'Issue' not in obj:
				errs.append('DOC-5 / df-analysis: Metadata is missing mandatory "Issue" key')
			for req_key in ('Time', 'Project'):
				if req_key not in obj:
					errs.append(f'DOC-5 / df-analysis: Metadata is missing required "{req_key}" key')
		return errs
	# @used-by :func:`agent_tools.statements.analysis_gate_issues()`
	# @used-by :meth:`test_df_harness_s11_wave2c_cov_grounding.DfHarnessS11Wave2CCovGroundingTests.test_df_analysis_validator_general_and_section_lists()`
	@classmethod
	def analysis_gate_issues(cls, response: str, *, requests: list | tuple=(), turn_context: dict | None=None) -> list[str]:
		return [*dfh_markdown_table_issues(response), *cls(response, requests=requests, mode='auto', turn_context=turn_context).validate()]
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# 2026-12-07 "Wire heading_numbering gate across Harness completion pipelines with fixture migration": https://github.com/dmitry-ai/harness/issues/586
	# @used-by :func:`agent_tools.statements.validate_df_analysis()`
	# @used-by :meth:`Df.Harness.Grounding.CliCommandAuditor.CliCommandAuditor.response_turn_gate_issues()`
	# @used-by :meth:`Df.Harness.Grounding.ProblemReportEvaluator.ProblemReportEvaluator.evaluate()`
	# @used-by :meth:`test_blocked_report_policy_and_review3_guard.BlockedReportPolicyAndReview3GuardTests.test_06_f1_to_f5_leading_trailing_h1_standalone_cont_schema_doc5_and_same_conv_orphans()`
	# @used-by :meth:`test_cross_repo_null_issue_and_problem_metadata_cli.CrossRepoNullIssueAndProblemMetadataCliTests.test_02_df_analysis_and_problem_spec_reject_null_issue_with_github_source_project_path()`
	# @used-by :meth:`test_cross_repo_null_issue_and_problem_metadata_cli.CrossRepoNullIssueAndProblemMetadataCliTests.test_05_f1_to_f4_verified_clean_relative_path_platform_and_non_file_uri_hardening()`
	# @used-by :meth:`test_df_harness_s11_wave2c_grounding.DfHarnessS11Wave2CGroundingTests.test_df_analysis_problem_tracks_scatter_banner_and_statements()`
	# @used-by :meth:`test_heading_numbering.HeadingNumberingTests.test_04_doc5_schemas_and_non_hijack_general_numbered_answers()`
	# @used-by :meth:`test_heading_numbering_gates.HeadingNumberingGatesTests.test_01_df_analysis_validator_and_problem_report_separation()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_02_standalone_scatter_banner_split_blocks_under_active_and_prepared_lite()`
	# @used-by :meth:`test_readonly_triage_and_blocked_tier0_arch.ReadOnlyTriageAndBlockedTier0ArchTests.test_02_mixed_turn_triage_only_with_slots_5_or_6_emits_conflict_and_still_triggers()`
	# @used-by :meth:`test_readonly_triage_and_blocked_tier0_arch.ReadOnlyTriageAndBlockedTier0ArchTests.test_05_localized_m_and_h4_solution_headings_preserve_triage_boundary()`
	# @used-by :meth:`test_readonly_triage_and_blocked_tier0_arch.ReadOnlyTriageAndBlockedTier0ArchTests.test_06_triage_h3_domain_titles_and_h4_hypotheses_avoid_false_positive_conflicts()`
	# @used-by :meth:`test_readonly_triage_and_blocked_tier0_arch.ReadOnlyTriageAndBlockedTier0ArchTests.test_07_compound_h3_list_m_proposals_and_tilde_fence_roundtrip_parity()`
	# @used-by :meth:`test_readonly_triage_and_blocked_tier0_arch.ReadOnlyTriageAndBlockedTier0ArchTests.test_08_trailing_blank_lines_and_commonmark_tilde_four_backtick_fences()`
	# @used-by :meth:`test_triage_split_and_regression_genealogy.TriageSplitAndRegressionGenealogyTests.test_02a_mixed_turn_and_builders_enforce_fatigue_and_skip_arch_receipts()`
	# @used-by :meth:`test_upwork_intake_and_blocked_report_e2e.UpworkIntakeAndBlockedReportE2ETests.test_03_adversarial_monorepo_null_issue_readonly_cid_and_triage_conflicts()`
	def validate(self, *, include_scatter_banner: bool=True, include_heading_numbering: bool=True) -> list[str]:
		from agent_tools.metadata import strip_leading_metadata_header
		body = strip_leading_metadata_header(self.__response or '')
		roots = HeadingTreeParser(body).parse()
		st_res = StandaloneProblemSchema(roots).extract()
		eff_mode = Doc5ContextDetector(body, st_res['blocks'], self.__requests, self.__mode, turn_context=self.__turn_context, prob_head_re=_PROB_HEAD_RE, req_cmd_fn=self.__requests_invoke_df_analysis, explicit_fn=dfh_parse_explicit_items, roots=roots).detect()
		r, blocks, method_bodies = self.__dispatch_mode(eff_mode, body, roots, st_res)
		if include_scatter_banner:
			r.extend(ScatterBannerAuditor(body, blocks=blocks, mode=eff_mode, method_bodies=method_bodies).audit())
		if include_heading_numbering:
			r.extend(HeadingNumberingSpecification(roots).validate())
		return r