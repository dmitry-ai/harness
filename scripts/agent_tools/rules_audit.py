# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
from Df.Harness.Gate.RulesAuditChecker import RulesAuditChecker
from Df.Harness.Gate.RulesAuditor import RulesAuditor
# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_rules_audit()`
# @used-by :mod:`agent_tools.rules_audit`
# @used-by tests/41–60/47.py::T47::t6
def audit_rules(primary: str | Path, *, workspace: str | Path | None=None, max_file_bytes: int | None=None, max_always_on_bytes: int=RulesAuditChecker.MAX_ALWAYS_ON_BYTES, max_always_on_tokens: int=RulesAuditChecker.MAX_ALWAYS_ON_TOKENS, overrides: dict[Path, bytes] | None=None) -> dict:
	return RulesAuditor(primary, workspace=workspace, max_file_bytes=max_file_bytes, max_always_on_bytes=max_always_on_bytes, max_always_on_tokens=max_always_on_tokens, overrides=overrides).audit()
# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_rules_audit()`
# @used-by :mod:`agent_tools.rules_audit`
def build_semantic_audit_brief(primary: str | Path, *, workspace: str | Path | None=None) -> str:
	return RulesAuditor.build_semantic_brief(primary, workspace=workspace)
# @used-by :mod:`agent_tools.rules_audit`
def check_shared_rule_edit(name: str, args: dict) -> str | None:
	return RulesAuditor.check_shared_rule_edit(name, args)
# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_format_rules_audit()`
# @used-by :mod:`agent_tools.rules_audit`
def format_rules_audit_text(report: dict) -> str:
	return RulesAuditor.format_text(report)
# @used-by :mod:`agent_tools.rules_audit`
def verify_staged_rules_audit(repo_root: Path, staged_paths: list[str], *, use_index: bool=True) -> list[str]:
	return RulesAuditor.verify_staged(repo_root, staged_paths, use_index=use_index)
__all__ = ['audit_rules', 'build_semantic_audit_brief', 'check_shared_rule_edit', 'format_rules_audit_text', 'verify_staged_rules_audit']
