# 2026-11-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-11-26 "Move analysis workflow classes into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/380
from Df.Harness.Analysis.AssertionValidator import AssertionValidator
from Df.Harness.Analysis.ClaimHintResolver import ClaimHintResolver
from Df.Harness.Analysis.IssueHintAnnotator import IssueHintAnnotator
from Df.Harness.Analysis.SchemaHelp import SchemaHelp
from Df.Harness.Analysis.SchemaHelpFormatter import SchemaHelpFormatter
# @used-by :mod:`agent_tools.schema_help`
def annotate_experiment_issues(issues: list[str]) -> list[str]:
	return IssueHintAnnotator('experiment', issues).annotate()
# @used-by :mod:`agent_tools.schema_help`
def annotate_review_issues(issues: list[str]) -> list[str]:
	return IssueHintAnnotator('review', issues).annotate()
# @used-by :mod:`agent_tools.schema_help`
def claim_error_hint(code: str) -> str | None:
	return ClaimHintResolver(code).resolve()
# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_format_schema_help()`
# @used-by :meth:`test_schema_help_and_analysis_merge_m10.SchemaHelpAndAnalysisMergeM10Tests.test_schema_help_command_returns_contract_for_all_topics()`
# @used-by :meth:`test_schema_help_facade.SchemaHelpFacadeTests.test_02_all_eight_topics_contract_and_text_formatting()`
# @used-by :mod:`agent_tools.schema_help`
def format_schema_help_text(res: dict) -> str:
	return SchemaHelpFormatter(res).render_text()
# @used-by :mod:`agent_tools.schema_help`
def requirement_assertion_issues(label: str, requirement: dict, operators: tuple[str, ...]) -> list[str]:
	return AssertionValidator(label, requirement, operators).issues()
# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_schema_help()`
# @used-by :mod:`agent_tools.schema_help`
def schema_help_payload(topic: str) -> dict:
	return SchemaHelp(topic).payload()
__all__ = ['annotate_experiment_issues', 'annotate_review_issues', 'claim_error_hint', 'format_schema_help_text', 'requirement_assertion_issues', 'schema_help_payload']
