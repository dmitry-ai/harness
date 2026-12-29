# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
from pathlib import Path
# 2026-12-29
# "Unify pre-flight and post-flight issue body grounding in IssueEvidenceGrounder":
# https://github.com/dmitry-ai/harness/issues/1279
from Df.Harness.Issue.IssueEvidenceGrounder import IssueEvidenceGrounder
from Df.Harness.Issue.Linter import Linter
from Df.Harness.lib.issue import dfh_resolve_title
from agent_tools.cli_common import dump_json
import argparse
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class IssueLintRunner:
	# @used-by :func:`agent_tools.issues.repo_commands.run_lint()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.cmd_lint()`
	# @used-by tests/141–160/143.py::T143::t1
	# @used-by tests/61–80/80.py::T80::t4
	# @used-by tests/81–100/82.py::T82::t1
	# @used-by tests/81–100/82.py::T82::t2
	def __init__(self, linter: Linter, args: argparse.Namespace) -> None:
		self.__linter = linter
		self.__args = args
	# 2026-12-27 "Retire legacy issue regex heuristics and wire atomic scope enforcement": https://github.com/dmitry-ai/harness/issues/1054
	# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
	# @used-by :meth:`IssueLintRunner.run()`
	def __read_body(self, consumable: list) -> str | None:
		r: str | None = None
		if self.__args.body_file:
			b_path, b_raw, r = self.__linter.read_utf8_no_bom_file(self.__args.body_file)
			consumable.append((b_path, b_raw))
		return r
	# @used-by :func:`agent_tools.issues.repo_commands.run_lint()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.cmd_lint()`
	# @used-by tests/141–160/143.py::T143::t1
	# @used-by tests/61–80/80.py::T80::t4
	# @used-by tests/81–100/82.py::T82::t1
	# @used-by tests/81–100/82.py::T82::t2
	def run(self) -> int:
		consumable: list = []
		target_locale = getattr(self.__args, 'target_locale', 'en-US') or 'en-US'
		repo = self.__linter.validate_repo(self.__args.repo) if getattr(self.__args, 'repo', None) else None
		parent_num = self.__linter.parse_parent_arg(getattr(self.__args, 'parent', None), repo)
		# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
		raw_pr = getattr(self.__args, 'project_root', None)
		ws_root = Path(raw_pr).resolve() if raw_pr else None
		# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
		# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
		from Df.Harness.Arch.ReadOnlyTurnSpecification import ReadOnlyTurnSpecification
		lint_policy = ReadOnlyTurnSpecification.workspace_issue_allowances(ws_root, conversation_id=getattr(self.__args, 'conversation', None)) if None is parent_num else {}
		title = dfh_resolve_title(self.__args, consumable)
		title_errors = self.__linter.lint(title, is_title=True, target_locale=target_locale) if None is not title else []
		# 2026-12-27 "Retire legacy issue regex heuristics and wire atomic scope enforcement": https://github.com/dmitry-ai/harness/issues/1054
		# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
		body_text = self.__read_body(consumable)
		body_errors = self.__linter.lint(body_text, is_title=False, target_locale=target_locale, parent_number=parent_num, repo=repo, workspace_root=ws_root, **lint_policy) if None is not body_text else []
		body_errors.extend(self.__linter.lint_issue_scope(title, body_text, {'allow_disk_write': False, 'consumable': consumable, 'conversation_id': getattr(self.__args, 'conversation', None), 'is_parent': None is parent_num, 'project_root': ws_root, 'repo_root': getattr(self.__args, 'repo_root', None), 'repo_slug': repo}))
		# 2026-12-29
		# "Unify pre-flight and post-flight issue body grounding in IssueEvidenceGrounder":
		# https://github.com/dmitry-ai/harness/issues/1279
		body_errors.extend(IssueEvidenceGrounder.lint_errors(body_text, repo, {'project_root': ws_root, 'repo_root': getattr(self.__args, 'repo_root', None), 'source_files': consumable}))
		valid = not title_errors and (not body_errors)
		dump_json({'valid': valid, 'title_errors': title_errors, 'body_errors': body_errors})
		return 0 if valid else 2
