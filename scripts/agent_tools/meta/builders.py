# 2026-11-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from datetime import datetime
from pathlib import Path
from typing import Any
from Df.Harness.Meta.Builders import Builders
# 2026-11-24
# "Decompose metadata.py into modular metadata collection package":
# https://github.com/dmitry-ai/harness/issues/170
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# @used-by :meth:`Df.Harness.Issue.TurnScopeResolver.TurnScopeResolver.__walk_antigravity_parent()`
def _collect_ag_issue_ctx(environ: dict[str, str], active_cid: str) -> dict[str, Any]:
	return Builders.collect_ag_issue_ctx(environ, active_cid)
# @used-by :meth:`Df.Harness.Issue.SessionDetector.SessionDetector.detect()`
def _detect_env_platform(environ: dict[str, str]) -> tuple[str | None, str | None, int | None]:
	return Builders.detect_env_platform(environ)
# @used-by :meth:`Df.Harness.Cleanup.AuditLogger.AuditLogger.run()`
# @used-by :meth:`Df.Harness.Issue.IssueMetadataPrepender.IssueMetadataPrepender.prepend()`
# @used-by :meth:`test_metadata.MetadataFormattingAndCollectionTests.test_build_github_issue_metadata_live_env_child_subagent_and_standalone()`
# @used-by :meth:`test_metadata_decomposition.MetadataDecompositionTests.test_builders_honor_facade_monkeypatch_seam_and_match_metadata_parity()`
# @used-by :mod:`agent_tools.meta`
# @used-by :mod:`agent_tools.metadata`
def build_github_issue_metadata(*, issue_url: str, project_root: str | Path | None=None, env: dict[str, str] | None=None, now: datetime | str | None=None, tz=None) -> dict[str, Any]:
	return Builders(project_root, env=env, now=now, tz=tz).build_github_issue(issue_url=issue_url)
# @used-by :func:`Df.Harness.lib.completion_record._maybe_prepend_journal_metadata()`
# @used-by :func:`Df.Harness.lib.hook_stop_ops._build_emergency_response()`
# @used-by :meth:`test_journal_clarifications_and_disclosure.JournalClarificationsAndDisclosureTests.test_build_journal_metadata_includes_clarifications_and_preserves_user_input_hash()`
# @used-by :meth:`test_metadata.MetadataFormattingAndCollectionTests.test_build_journal_metadata_for_antigravity_and_codex()`
# @used-by :meth:`test_metadata_decomposition.MetadataDecompositionTests.test_builders_honor_facade_monkeypatch_seam_and_match_metadata_parity()`
# @used-by :mod:`agent_tools.meta`
# @used-by :mod:`agent_tools.metadata`
def build_journal_metadata(root: str | Path, native: dict[str, Any], turn: dict[str, Any], *, journal_dir: str | Path, steps: list[int], turn_key: str, turn_state_path: str | Path | None=None, group_file: str | Path | None=None, conversation_steps: list[int] | None=None, request_at: datetime | str | None=None, response_at: datetime | str | None=None, tz=None) -> dict[str, Any]:
	return Builders.build_journal(root, native, turn, journal_dir=journal_dir, steps=steps, turn_key=turn_key, turn_state_path=turn_state_path, group_file=group_file, conversation_steps=conversation_steps, request_at=request_at, response_at=response_at, tz=tz)
# 2026-11-24
# "Add structured problem metadata builder and CLI command":
# https://github.com/dmitry-ai/harness/issues/180
# 2026-11-28 "Reject invalid or foreign GitHub issues in problem-metadata builder and CLI": https://github.com/dmitry-ai/harness/issues/429
# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
# 2026-12-10 "Enforce cross-repository DOC-5 issue ownership and problem-metadata conversation binding": https://github.com/dmitry-ai/harness/issues/658
# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_problem_metadata()`
# @used-by :meth:`test_cross_repo_null_issue_and_problem_metadata_cli.CrossRepoNullIssueAndProblemMetadataCliTests.test_03_builders_reject_no_issue_on_github_project_or_source_project()`
# @used-by :meth:`test_cross_repo_null_issue_and_problem_metadata_cli.CrossRepoNullIssueAndProblemMetadataCliTests.test_04_problem_metadata_cli_conversation_flag_and_launcher_title_filter()`
# @used-by :meth:`test_cross_repo_null_issue_and_problem_metadata_cli.CrossRepoNullIssueAndProblemMetadataCliTests.test_05_f1_to_f4_verified_clean_relative_path_platform_and_non_file_uri_hardening()`
# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_04_repeatable_problem_metadata_cli_and_blocked_report_roundtrip()`
# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_07_r2_mode_consistency_numeric_tier2_multirepo_and_null_guard()`
# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_08_code_r1_f1_to_f4_bold_cyrillic_url_norm_unverified_pair_and_acyclic_lib()`
# @used-by :meth:`test_problem_metadata.ProblemMetadataTests.test_build_problem_metadata_allow_no_issue_keeps_mandatory_issue_key()`
# @used-by :meth:`test_problem_metadata.ProblemMetadataTests.test_build_problem_metadata_and_cli_reject_unverified_closed_child_and_foreign_issues()`
# @used-by :meth:`test_problem_metadata.ProblemMetadataTests.test_build_problem_metadata_rejects_missing_or_invalid_issue_url()`
# @used-by :meth:`test_problem_metadata.ProblemMetadataTests.test_build_problem_metadata_with_issue_url_and_distinct_source_project()`
# @used-by :meth:`test_upwork_intake_and_blocked_report_e2e.UpworkIntakeAndBlockedReportE2ETests.test_03_adversarial_monorepo_null_issue_readonly_cid_and_triage_conflicts()`
# @used-by :mod:`agent_tools.meta`
# @used-by :mod:`agent_tools.metadata`
def build_problem_metadata(*, issue_url: str | list[str] | tuple[str, ...] | None=None, project_root: str | Path | None=None, source_project_root: str | Path | None=None, allow_no_issue: bool=False, env: dict[str, str] | None=None, now: datetime | str | None=None, tz=None, issue_spec: Any=None, mode: str | None=None, conversation_id: str | None=None, verified_clean: bool=False) -> dict[str, Any]:
	return Builders.build_problem(issue_url=issue_url, project_root=project_root, source_project_root=source_project_root, allow_no_issue=allow_no_issue, env=env, now=now, tz=tz, issue_spec=issue_spec, mode=mode, conversation_id=conversation_id, verified_clean=verified_clean)
