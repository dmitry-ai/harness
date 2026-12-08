# 2026-11-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
from pathlib import Path
from typing import Any
from Df.Core.lib.text.n.normalize import df_normalize
from Df.Harness.Issue.Linter import Linter, REPO_RE
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
IssueMarkdownLinter = Linter
Linter.bind_normalize_fn(lambda text: df_normalize(text))
# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
# @used-by :meth:`test_arch_spec_and_triggers.ArchSpecAndTriggersTests.test_issue_linter_enforces_architecture_pattern_specs_on_structural_parent_issues()`
# @used-by :meth:`test_noncode_audit_false_positives.NonCodeAuditFalsePositivesTests.test_issue_linter_service_turn_auditor_and_cli_thread_workspace_root()`
# @used-by :mod:`agent_tools.issues.linter`
def _check_arch_policy(text: str, out: list[dict[str, Any]], *, workspace_root: Path | None=None, allow_triage_only: bool=False, allow_design_draft: bool=False) -> None:
	Linter.check_arch_policy(text, out, workspace_root=workspace_root, allow_triage_only=allow_triage_only, allow_design_draft=allow_design_draft)
__all__ = ('IssueMarkdownLinter', 'REPO_RE', '_check_arch_policy')
