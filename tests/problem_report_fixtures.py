# 2026-11-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from git_fixture_cache import clone_template_git_repo
import json
# 2026-11-28 "Implement hierarchical mixed-turn DOC-5 parser and problem-issue specification": https://github.com/dmitry-ai/harness/issues/428
# @used-by :mod:`test_problem_report_governance`
class ProblemReportFixtureBuilder:
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_01_standalone_oneline_clean_journal_and_hygiene_tracks_accepted_without_ttl()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_02_cli_failures_reject_oneline_clean_and_require_three_point_analysis()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_03_red_first_tdd_exempt_while_invocation_error_and_file3_enforce()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_04_mixed_turn_companion_blocks_and_extra_h1_guard()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_05_answer_check_e2e_enforces_command_hygiene_without_ttl()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_06_r1_consumer_roundtrip_evaluator_blocked_report_resolver_replay_and_fenced_json_hygiene()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_07_r2_no_false_positive_on_read_file_or_exit0_stdout_and_stateless_jsonl_isolation()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_08_r3_red_tdd_and_diag_cli_mentioning_timeout_exempt_and_malformed_json_or_write_to_file_safe()`
	# @used-by :meth:`test_cross_gate_readonly_and_lite_regressions.CrossGateReadOnlyAndLiteRegressionsTests.test_03_cross_turn_problem_issue_provenance_antireuse_and_omitted_disclosure()`
	# @used-by :meth:`test_cross_gate_readonly_and_lite_regressions.CrossGateReadOnlyAndLiteRegressionsTests.test_05_doc5_requirement_checker_excludes_arch_check_only()`
	# @used-by :meth:`test_cross_turn_issue_provenance.CrossTurnIssueProvenanceTests.test_admits_unreported_same_conversation_issue_from_earlier_turn()`
	# @used-by :meth:`test_cross_turn_issue_provenance.CrossTurnIssueProvenanceTests.test_preserves_check_completeness_omitted_created_problem_issue_with_earlier_turn_issue()`
	# @used-by :meth:`test_cross_turn_issue_provenance.CrossTurnIssueProvenanceTests.test_rejects_foreign_conversation_missing_metadata_and_same_turn_fetch()`
	# @used-by :meth:`test_cross_turn_issue_provenance.CrossTurnIssueProvenanceTests.test_rejects_same_conversation_issue_already_reported_in_prior_delivered_turn()`
	# @used-by :meth:`test_doc5_arch_check_exclusion.Doc5ArchCheckExclusionTests.test_arch_check_excluded_while_answer_check_and_prepare_stay_tracked()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_02_issue_hypothesis_divergence_292_track3_and_header_stripping()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_03_liveness_verified_clean_triage_only_and_cross_language_union()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_04_repeatable_problem_metadata_cli_and_blocked_report_roundtrip()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_05_problem_issue_spec_validates_additional_issues_and_omission_disclosure()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_06_pure_cyrillic_and_essence_anchor_divergence()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_07_r2_mode_consistency_numeric_tier2_multirepo_and_null_guard()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_08_code_r1_f1_to_f4_bold_cyrillic_url_norm_unverified_pair_and_acyclic_lib()`
	# @used-by :meth:`test_problem_metadata.ProblemMetadataTests.test_build_problem_metadata_and_cli_reject_unverified_closed_child_and_foreign_issues()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_cli_description_exclusion_blocker_detection_and_lazy_answer_gate()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_mixed_schema_edge_cases_and_tempdir_isolation()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_mixed_turn_hierarchical_schema_accepts_valid_and_rejects_flat_or_missing_sections()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_problem_issue_specification_rejects_duplicate_closed_child_unverified_null_and_foreign_issues()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_problem_report_evaluator_answer_gates_preparer_and_stop_gate_pipeline()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_standalone_four_track_accepts_nested_and_rejects_flat_h1_and_allows_user_requested_open_issue()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_turn_auditor_enforces_mixed_turn_problem_filing_without_false_positive_on_plain_code_turn()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_doc5_requirement_checker_answer_check_prepare_failures_and_corpus_invariants()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_mixed_code_turn_causal_ordering_and_timestamp_fallback()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_readonly_scratch_paths_foreign_cid_and_precedence_isolation()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_step_295_readonly_and_code_editing_mixed_turns_enforce_omitted_created_problem_issue()`
	def __init__(self, base: Path, *, repo: str='dmitry-ai/harness', cid: str='11111111-2222-4333-8444-555555555555', turn_key: str='tk-active-01') -> None:
		self.__base = Path(base).resolve()
		self.__repo = repo
		self.__cid = cid
		self.__turn_key = turn_key
		self.__proj = self.__base / 'proj'
		self.__ev_dir = self.__proj / '\ua616/KB/Evidence/GitHub' / repo.replace('/', '__')
		self.__turns_dir = self.__proj / '\ua616/data/turns'
		self.__issues: dict[int, dict] = {}
		self.__issue_actions: list[dict] = []
		self.__with_git = False
	# @used-by :meth:`ProblemReportFixtureBuilder.add_issue()`
	def __format_issue_body(self, num: int, body_text: str, *, owner_cid: str | None, owner_turn_key: str | None, parent_number: int | None, with_meta: bool) -> str:
		prefix = ''
		if with_meta:
			meta = {'Time': '2026-11-28 02:00:00 UTC+3', 'Issue': f'https://github.com/{self.__repo}/issues/{num}', 'Project': {'Name': 'Harness', 'Path': self.__proj.as_posix()}, 'Trace': {'Conversation ID': owner_cid or self.__cid, 'Turn': {'Key': owner_turn_key or self.__turn_key}}}
			prefix = '```json\n' + json.dumps(meta, ensure_ascii=False, indent='\t') + '\n```\n\n'
		parent_line = f'Parent: [Issue #{parent_number}](https://github.com/{self.__repo}/issues/{parent_number})  \n\n' if None is not parent_number else ''
		return f'{prefix}{parent_line}{body_text}\n'
	# @used-by :meth:`ProblemReportFixtureBuilder.build_workspace()`
	def __seed_git_repo(self) -> None:
		code_dir = self.__proj / '\u2c0f/\u227b/\u2655/\u26ef'
		clone_template_git_repo(code_dir, remote_url=f'https://github.com/{self.__repo}.git')
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_01_standalone_oneline_clean_journal_and_hygiene_tracks_accepted_without_ttl()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_02_cli_failures_reject_oneline_clean_and_require_three_point_analysis()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_03_red_first_tdd_exempt_while_invocation_error_and_file3_enforce()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_04_mixed_turn_companion_blocks_and_extra_h1_guard()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_05_answer_check_e2e_enforces_command_hygiene_without_ttl()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_06_r1_consumer_roundtrip_evaluator_blocked_report_resolver_replay_and_fenced_json_hygiene()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_07_r2_no_false_positive_on_read_file_or_exit0_stdout_and_stateless_jsonl_isolation()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_08_r3_red_tdd_and_diag_cli_mentioning_timeout_exempt_and_malformed_json_or_write_to_file_safe()`
	# @used-by :meth:`test_cross_gate_readonly_and_lite_regressions.CrossGateReadOnlyAndLiteRegressionsTests.test_03_cross_turn_problem_issue_provenance_antireuse_and_omitted_disclosure()`
	# @used-by :meth:`test_cross_gate_readonly_and_lite_regressions.CrossGateReadOnlyAndLiteRegressionsTests.test_05_doc5_requirement_checker_excludes_arch_check_only()`
	# @used-by :meth:`test_cross_turn_issue_provenance.CrossTurnIssueProvenanceTests.test_admits_unreported_same_conversation_issue_from_earlier_turn()`
	# @used-by :meth:`test_cross_turn_issue_provenance.CrossTurnIssueProvenanceTests.test_preserves_check_completeness_omitted_created_problem_issue_with_earlier_turn_issue()`
	# @used-by :meth:`test_cross_turn_issue_provenance.CrossTurnIssueProvenanceTests.test_rejects_foreign_conversation_missing_metadata_and_same_turn_fetch()`
	# @used-by :meth:`test_cross_turn_issue_provenance.CrossTurnIssueProvenanceTests.test_rejects_same_conversation_issue_already_reported_in_prior_delivered_turn()`
	# @used-by :meth:`test_doc5_arch_check_exclusion.Doc5ArchCheckExclusionTests.test_arch_check_excluded_while_answer_check_and_prepare_stay_tracked()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_02_issue_hypothesis_divergence_292_track3_and_header_stripping()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_03_liveness_verified_clean_triage_only_and_cross_language_union()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_04_repeatable_problem_metadata_cli_and_blocked_report_roundtrip()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_05_problem_issue_spec_validates_additional_issues_and_omission_disclosure()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_06_pure_cyrillic_and_essence_anchor_divergence()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_07_r2_mode_consistency_numeric_tier2_multirepo_and_null_guard()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_08_code_r1_f1_to_f4_bold_cyrillic_url_norm_unverified_pair_and_acyclic_lib()`
	# @used-by :meth:`test_problem_metadata.ProblemMetadataTests.test_build_problem_metadata_and_cli_reject_unverified_closed_child_and_foreign_issues()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_cli_description_exclusion_blocker_detection_and_lazy_answer_gate()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_mixed_schema_edge_cases_and_tempdir_isolation()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_mixed_turn_hierarchical_schema_accepts_valid_and_rejects_flat_or_missing_sections()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_problem_issue_specification_rejects_duplicate_closed_child_unverified_null_and_foreign_issues()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_problem_report_evaluator_answer_gates_preparer_and_stop_gate_pipeline()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_standalone_four_track_accepts_nested_and_rejects_flat_h1_and_allows_user_requested_open_issue()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_turn_auditor_enforces_mixed_turn_problem_filing_without_false_positive_on_plain_code_turn()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_mixed_code_turn_causal_ordering_and_timestamp_fallback()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_readonly_scratch_paths_foreign_cid_and_precedence_isolation()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_step_295_readonly_and_code_editing_mixed_turns_enforce_omitted_created_problem_issue()`
	def add_issue(self, num: int, *, state: str='open', parent_number: int | None=None, owner_cid: str | None=None, owner_turn_key: str | None=None, title: str | None=None, body: str='Observed defect details.', action: str | None='create', step: int=4, with_meta: bool=True) -> ProblemReportFixtureBuilder:
		url = f'https://github.com/{self.__repo}/issues/{num}'
		rec = {'url': url, 'html_url': url, 'repo': self.__repo, 'kind': 'issue', 'number': num, 'issue_number': num, 'id': 900000 + num, 'title': title or f'Defect {num}', 'state': state, 'state_reason': 'completed' if 'closed' == state else None, 'body': self.__format_issue_body(num, body, owner_cid=owner_cid, owner_turn_key=owner_turn_key, parent_number=parent_number, with_meta=with_meta)}
		if None is not parent_number:
			rec.update(parent_number=parent_number, parent_url=f'https://github.com/{self.__repo}/issues/{parent_number}')
		self.__issues[num] = rec
		if None is not action:
			self.__issue_actions.append({'action': action, 'repo': self.__repo, 'number': num, 'url': url, 'state': state, 'parent_number': parent_number, 'step': step})
		return self
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_01_standalone_oneline_clean_journal_and_hygiene_tracks_accepted_without_ttl()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_02_cli_failures_reject_oneline_clean_and_require_three_point_analysis()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_03_red_first_tdd_exempt_while_invocation_error_and_file3_enforce()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_04_mixed_turn_companion_blocks_and_extra_h1_guard()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_05_answer_check_e2e_enforces_command_hygiene_without_ttl()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_06_r1_consumer_roundtrip_evaluator_blocked_report_resolver_replay_and_fenced_json_hygiene()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_07_r2_no_false_positive_on_read_file_or_exit0_stdout_and_stateless_jsonl_isolation()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_08_r3_red_tdd_and_diag_cli_mentioning_timeout_exempt_and_malformed_json_or_write_to_file_safe()`
	# @used-by :meth:`test_cross_gate_readonly_and_lite_regressions.CrossGateReadOnlyAndLiteRegressionsTests.test_03_cross_turn_problem_issue_provenance_antireuse_and_omitted_disclosure()`
	# @used-by :meth:`test_cross_gate_readonly_and_lite_regressions.CrossGateReadOnlyAndLiteRegressionsTests.test_05_doc5_requirement_checker_excludes_arch_check_only()`
	# @used-by :meth:`test_cross_turn_issue_provenance.CrossTurnIssueProvenanceTests.test_admits_unreported_same_conversation_issue_from_earlier_turn()`
	# @used-by :meth:`test_cross_turn_issue_provenance.CrossTurnIssueProvenanceTests.test_preserves_check_completeness_omitted_created_problem_issue_with_earlier_turn_issue()`
	# @used-by :meth:`test_cross_turn_issue_provenance.CrossTurnIssueProvenanceTests.test_rejects_foreign_conversation_missing_metadata_and_same_turn_fetch()`
	# @used-by :meth:`test_cross_turn_issue_provenance.CrossTurnIssueProvenanceTests.test_rejects_same_conversation_issue_already_reported_in_prior_delivered_turn()`
	# @used-by :meth:`test_doc5_arch_check_exclusion.Doc5ArchCheckExclusionTests.test_arch_check_excluded_while_answer_check_and_prepare_stay_tracked()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_02_issue_hypothesis_divergence_292_track3_and_header_stripping()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_03_liveness_verified_clean_triage_only_and_cross_language_union()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_04_repeatable_problem_metadata_cli_and_blocked_report_roundtrip()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_05_problem_issue_spec_validates_additional_issues_and_omission_disclosure()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_06_pure_cyrillic_and_essence_anchor_divergence()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_07_r2_mode_consistency_numeric_tier2_multirepo_and_null_guard()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_08_code_r1_f1_to_f4_bold_cyrillic_url_norm_unverified_pair_and_acyclic_lib()`
	# @used-by :meth:`test_problem_metadata.ProblemMetadataTests.test_build_problem_metadata_and_cli_reject_unverified_closed_child_and_foreign_issues()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_cli_description_exclusion_blocker_detection_and_lazy_answer_gate()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_mixed_schema_edge_cases_and_tempdir_isolation()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_mixed_turn_hierarchical_schema_accepts_valid_and_rejects_flat_or_missing_sections()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_problem_issue_specification_rejects_duplicate_closed_child_unverified_null_and_foreign_issues()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_problem_report_evaluator_answer_gates_preparer_and_stop_gate_pipeline()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_standalone_four_track_accepts_nested_and_rejects_flat_h1_and_allows_user_requested_open_issue()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_turn_auditor_enforces_mixed_turn_problem_filing_without_false_positive_on_plain_code_turn()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_doc5_requirement_checker_answer_check_prepare_failures_and_corpus_invariants()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_mixed_code_turn_causal_ordering_and_timestamp_fallback()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_readonly_scratch_paths_foreign_cid_and_precedence_isolation()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_step_295_readonly_and_code_editing_mixed_turns_enforce_omitted_created_problem_issue()`
	def build_workspace(self, *, requests: list[dict] | None=None, touched_files: list[str] | None=None, hook_crashes: list[dict] | None=None) -> dict:
		self.__ev_dir.mkdir(parents=True, exist_ok=True)
		self.__turns_dir.mkdir(parents=True, exist_ok=True)
		(self.__proj / '\ua66e').mkdir(parents=True, exist_ok=True)
		(self.__proj / '\ua616/paths.json').write_text('{"version": 1}\n', encoding='utf-8')
		if self.__with_git:
			self.__seed_git_repo()
		for num, rec in self.__issues.items():
			(self.__ev_dir / f'issue-{num}.json').write_text(json.dumps(rec, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
		reqs = requests if None is not requests else [{'id': f'{self.__cid}-0', 'text': 'Реализуй задачу и проверь результат.'}]
		gh_map = {act['url']: {'repo': act['repo'], 'number': act['number'], 'url': act['url'], 'state': act['state'], 'last_action': act['action'], 'actions': [act['action']], 'recorded_conversation_id': self.__cid, **({'parent_number': act['parent_number']} if None is not act.get('parent_number') else {})} for act in self.__issue_actions}
		turn_state = {'key': self.__turn_key, 'conversation_id': self.__cid, 'platform': 'antigravity', 'status': 'open', 'requests': reqs, 'github_issues': gh_map}
		state_file = self.__turns_dir / f'{self.__turn_key}.json'
		state_file.write_text(json.dumps(turn_state, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
		assert state_file.is_file(), f'Turn state missing: {state_file}'
		turn = {'turn_id': f'ag-{self.__cid}-0', 'start_step': 0, 'requests': reqs, 'owned': True, 'completed': False, 'aborted': False, 'touched_files': list(touched_files or ()), 'issue_actions': list(self.__issue_actions), 'exec5_violations': [], 'http_fetch_violations': [], 'issue_first_events': [], 'tdd_events': [], 'compaction': {}, 'delegation': {'primary_inspection_step_count': 1}, **({'hook_crashes': list(hook_crashes)} if None is not hook_crashes else {})}
		return {'root': self.__proj, 'repo': self.__repo, 'cid': self.__cid, 'turn_key': self.__turn_key, 'turn': turn, 'turn_state': turn_state, 'requests': reqs}
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_04_mixed_turn_companion_blocks_and_extra_h1_guard()`
	# @used-by :meth:`test_cross_gate_readonly_and_lite_regressions.CrossGateReadOnlyAndLiteRegressionsTests.test_03_cross_turn_problem_issue_provenance_antireuse_and_omitted_disclosure()`
	# @used-by :meth:`test_cross_turn_issue_provenance.CrossTurnIssueProvenanceTests.test_admits_unreported_same_conversation_issue_from_earlier_turn()`
	# @used-by :meth:`test_cross_turn_issue_provenance.CrossTurnIssueProvenanceTests.test_preserves_check_completeness_omitted_created_problem_issue_with_earlier_turn_issue()`
	# @used-by :meth:`test_cross_turn_issue_provenance.CrossTurnIssueProvenanceTests.test_rejects_foreign_conversation_missing_metadata_and_same_turn_fetch()`
	# @used-by :meth:`test_cross_turn_issue_provenance.CrossTurnIssueProvenanceTests.test_rejects_same_conversation_issue_already_reported_in_prior_delivered_turn()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_03_liveness_verified_clean_triage_only_and_cross_language_union()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_cli_description_exclusion_blocker_detection_and_lazy_answer_gate()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_mixed_schema_edge_cases_and_tempdir_isolation()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_mixed_turn_hierarchical_schema_accepts_valid_and_rejects_flat_or_missing_sections()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_problem_issue_specification_rejects_duplicate_closed_child_unverified_null_and_foreign_issues()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_problem_report_evaluator_answer_gates_preparer_and_stop_gate_pipeline()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_standalone_four_track_accepts_nested_and_rejects_flat_h1_and_allows_user_requested_open_issue()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_turn_auditor_enforces_mixed_turn_problem_filing_without_false_positive_on_plain_code_turn()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_mixed_code_turn_causal_ordering_and_timestamp_fallback()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_readonly_scratch_paths_foreign_cid_and_precedence_isolation()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_step_295_readonly_and_code_editing_mixed_turns_enforce_omitted_created_problem_issue()`
	def mixed_problem_markdown(self, problem_specs: list[dict], *, src_link: str='https://example.com/log#line1', part1_title: str='# \U0001d678. Что сделано', part2_title: str='# \U0001d678\U0001d678. Новые проблемы', extra_h1: str='') -> str:
		lines = [part1_title, '', '## 1. Реализация основной задачи', '', 'Основная задача выполнена и подтверждена тестами.  ', '']
		if extra_h1:
			lines.extend([extra_h1, '', 'Лишний заголовок верхнего уровня.  ', ''])
		lines.extend([part2_title, ''])
		for idx, spec in enumerate(problem_specs, 1):
			iss_raw = spec.get('issue')
			iss = 'null' if None is iss_raw else f'"{iss_raw}"'
			title = spec.get('title') or f'Проблема {idx}'
			desc = spec.get('desc') or 'Сбой воспроизведён дословно: «exit status 1, timeout reached».'
			m1_extra = spec.get('m1_extra') or ''
			lines.extend([
				f'## {idx}. {title}', '',
				f'### {idx}.1. Метаданные', '',
				'```json', '{', '\t"Time": "2026-11-28 02:10:00 UTC+3",', f'\t"Issue": {iss},', f'\t"Project": {{"Name": "Harness", "Path": "{self.__proj.as_posix()}"}}', '}', '```', '',
				f'### {idx}.2. Описание', '', f'{desc}  ', '',
				f'### {idx}.3. Причины', '',
				# 2026-12-07 "Wire heading_numbering gate across Harness completion pipelines with fixture migration": https://github.com/dmitry-ai/harness/issues/586
				# 2026-12-14 "Implement typed epistemic and Pareto candidate admissibility core": https://github.com/dmitry-ai/harness/issues/720
				f'#### {idx}.3.1. H-{idx}-1. Основная причина', '- Статус: верифицирована  ', f'- Суть: Дефект подтверждён в [источнике](<{src_link}>).  ', '- Доводы за: Воспроизведено дословно по логам: «exit status 1, timeout reached».  ', '- Доводы против: Вторичные факторы среды минимальны.  ', '- Подтверждение: Изолированный контрольный запуск воспроизвёл «exit status 1, timeout reached».  ', '- Оценка правдоподобности: 92% по прямому воспроизведению.  ', '',
				'Архитектурный источник проблемы: базовый проект Harness (`dmitry-ai/harness`).  ', '',
				f'### {idx}.4. Виновник', '', 'Дефект внесён в базовом модуле Harness (`dmitry-ai/harness`); действующие тесты и шлюз `answer-check` пропустили его, обхода Журнала `ꙮ` не зафиксировано.  ', '',
				f'### {idx}.5. Способы устранения', '',
				f'#### {idx}.5.1. M-{idx}-1. Системное исправление', f'{m1_extra}- Статус: выбран  ', '- Режим: single_canonical_fix  ', f'- Целевая причина: H-{idx}-1  ', '- Почему без развилки: Детерминированная проверка полностью закрывает первопричину без компромиссов.  ', '- Суть: Внедрить детерминированную проверку в базовом модуле.  ', '- Доводы за: Устраняет класс ошибок навсегда.  ', '- Доводы против: Требует регрессионных тестов.  ', '- Оценка: 95% по системной надёжности.  ', '',
				f'### {idx}.6. Рекомендуемый план устранения', '', f'Реализовать `M-{idx}-1` отдельной задачей по открытому родительскому issue и подтвердить тестами.  ', '',
			])
		return '\n'.join(lines)
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_cli_description_exclusion_blocker_detection_and_lazy_answer_gate()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_mixed_schema_edge_cases_and_tempdir_isolation()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_standalone_four_track_accepts_nested_and_rejects_flat_h1_and_allows_user_requested_open_issue()`
	def standalone_four_track_markdown(self, issue_urls: tuple[str | None, str | None, str | None, str | None], *, src_link: str='https://example.com/log#line1', flat_h1: bool=False) -> str:
		sec_prefix = '#' if flat_h1 else '##'
		item_prefix = '##' if flat_h1 else '###'
		# 2026-12-07 "Wire heading_numbering gate across Harness completion pipelines with fixture migration": https://github.com/dmitry-ai/harness/issues/586
		specs = (
			('\U0001d678. Разбор проблемы §1: Основной сбой хука', '1', issue_urls[0], 'Хук завершился с дословной ошибкой: «JSON hook failed: exit status 1».'),
			('\U0001d678\U0001d678. Разбор проблемы §2: Виновник и происхождение', '2', issue_urls[1], 'Агент A6 применил правку и проигнорировал «exit status 1».'),
			('\U0001d678\U0001d678\U0001d678. Разбор проблемы §3: Пропуск тестами и проверками', '3', issue_urls[2], 'Прогон выдал «Ran 1180 tests ... OK», но тесты не проверили инвариант.'),
			('\U0001d678\U0001d685. Разбор проблемы §4: Целостность Журнала ꙮ и отчётности', '4', issue_urls[3], 'Проведён аудит Журнала `ꙮ` (`FILE-3`): «exit status 1» не вызвал обход Журнала.'),
		)
		parts: list[str] = []
		for head, tag, iurl, desc in specs:
			iss = 'null' if None is iurl else f'"{iurl}"'
			parts.append(
				f'# {head}\n\n{sec_prefix} 0. Метаданные проблемы ({tag})\n\n```json\n{{\n\t"Time": "2026-11-28 02:10:00 UTC+3",\n\t"Issue": {iss},\n\t"Project": {{"Name": "Harness", "Path": "{self.__proj.as_posix()}"}}\n}}\n```\n\n'
				f'{sec_prefix} 1. Описание проблемы ({tag})\n\n{desc}  \n\n'
				f'{sec_prefix} 2. Анализ первопричин ({tag})\n\n'
				f'{item_prefix} 2.1. H-{tag}-1. Основная причина\n- Статус: верифицирована  \n- Суть: Подтверждено в [источнике](<{src_link}>).  \n- Доводы за: Воспроизведено дословно: «exit status 1».  \n- Доводы против: Вторичные факторы малы.  \n- Подтверждение: Контрольный локальный прогон детерминированно воспроизвёл «exit status 1».  \n- Оценка правдоподобности: 92% по прямому воспроизведению.  \n\n'
				f'{sec_prefix} 3. Атрибуция исходного проекта ({tag})\n\nАрхитектурный владелец — базовый проект Harness (`dmitry-ai/harness`).  \n\n'
				f'{sec_prefix} 4. Постоянные системные решения ({tag})\n\n'
				f'{item_prefix} 4.1. M-{tag}-1. Системное исправление\n- Статус: выбран  \n- Режим: single_canonical_fix  \n- Целевая причина: H-{tag}-1  \n- Почему без развилки: Детерминированная проверка устраняет первопричину без альтернативной развилки.  \n- Суть: Добавить детерминированную проверку в базовый модуль.  \n- Доводы за: Устраняет первопричину.  \n- Доводы против: Требует новых тестов.  \n- Оценка: 95% по системной надёжности.  \n'
			)
		return '\n---\n\n'.join(parts)
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_01_standalone_oneline_clean_journal_and_hygiene_tracks_accepted_without_ttl()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_02_cli_failures_reject_oneline_clean_and_require_three_point_analysis()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_03_red_first_tdd_exempt_while_invocation_error_and_file3_enforce()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_04_mixed_turn_companion_blocks_and_extra_h1_guard()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_05_answer_check_e2e_enforces_command_hygiene_without_ttl()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_06_r1_consumer_roundtrip_evaluator_blocked_report_resolver_replay_and_fenced_json_hygiene()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_07_r2_no_false_positive_on_read_file_or_exit0_stdout_and_stateless_jsonl_isolation()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_08_r3_red_tdd_and_diag_cli_mentioning_timeout_exempt_and_malformed_json_or_write_to_file_safe()`
	# @used-by :meth:`test_cross_gate_readonly_and_lite_regressions.CrossGateReadOnlyAndLiteRegressionsTests.test_03_cross_turn_problem_issue_provenance_antireuse_and_omitted_disclosure()`
	# @used-by :meth:`test_cross_gate_readonly_and_lite_regressions.CrossGateReadOnlyAndLiteRegressionsTests.test_05_doc5_requirement_checker_excludes_arch_check_only()`
	# @used-by :meth:`test_cross_turn_issue_provenance.CrossTurnIssueProvenanceTests.test_admits_unreported_same_conversation_issue_from_earlier_turn()`
	# @used-by :meth:`test_cross_turn_issue_provenance.CrossTurnIssueProvenanceTests.test_preserves_check_completeness_omitted_created_problem_issue_with_earlier_turn_issue()`
	# @used-by :meth:`test_cross_turn_issue_provenance.CrossTurnIssueProvenanceTests.test_rejects_foreign_conversation_missing_metadata_and_same_turn_fetch()`
	# @used-by :meth:`test_cross_turn_issue_provenance.CrossTurnIssueProvenanceTests.test_rejects_same_conversation_issue_already_reported_in_prior_delivered_turn()`
	# @used-by :meth:`test_doc5_arch_check_exclusion.Doc5ArchCheckExclusionTests.test_arch_check_excluded_while_answer_check_and_prepare_stay_tracked()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_02_issue_hypothesis_divergence_292_track3_and_header_stripping()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_03_liveness_verified_clean_triage_only_and_cross_language_union()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_04_repeatable_problem_metadata_cli_and_blocked_report_roundtrip()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_05_problem_issue_spec_validates_additional_issues_and_omission_disclosure()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_06_pure_cyrillic_and_essence_anchor_divergence()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_07_r2_mode_consistency_numeric_tier2_multirepo_and_null_guard()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_08_code_r1_f1_to_f4_bold_cyrillic_url_norm_unverified_pair_and_acyclic_lib()`
	# @used-by :meth:`test_problem_metadata.ProblemMetadataTests.test_build_problem_metadata_and_cli_reject_unverified_closed_child_and_foreign_issues()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_cli_description_exclusion_blocker_detection_and_lazy_answer_gate()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_mixed_schema_edge_cases_and_tempdir_isolation()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_mixed_turn_hierarchical_schema_accepts_valid_and_rejects_flat_or_missing_sections()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_problem_issue_specification_rejects_duplicate_closed_child_unverified_null_and_foreign_issues()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_problem_report_evaluator_answer_gates_preparer_and_stop_gate_pipeline()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_standalone_four_track_accepts_nested_and_rejects_flat_h1_and_allows_user_requested_open_issue()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_turn_auditor_enforces_mixed_turn_problem_filing_without_false_positive_on_plain_code_turn()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_doc5_requirement_checker_answer_check_prepare_failures_and_corpus_invariants()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_mixed_code_turn_causal_ordering_and_timestamp_fallback()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_readonly_scratch_paths_foreign_cid_and_precedence_isolation()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_step_295_readonly_and_code_editing_mixed_turns_enforce_omitted_created_problem_issue()`
	def with_git_repo(self) -> ProblemReportFixtureBuilder:
		self.__with_git = True
		return self
