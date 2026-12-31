# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
# 2026-12-14 "Enforce artifact-hash anti-ping-pong and guarded sibling supersession lifecycle": https://github.com/dmitry-ai/harness/issues/733
from Df.Harness.Arch.NotPlannedArchiver import NotPlannedArchiver
from Df.Harness.Git.IssueCloseVerifier import IssueCloseVerifier
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Issue.AcceptanceGate import AcceptanceGate
# 2026-12-28
# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
# https://github.com/dmitry-ai/harness/issues/1168
from Df.Harness.Issue.ChildCreatePolicySpecification import ChildCreatePolicySpecification
from Df.Harness.Issue.CloseCommentValidator import CloseCommentValidator
from Df.Harness.Issue.CommentGrounder import CommentGrounder
# 2026-12-30
# "Add bidirectional --related cross-repo issue linking and closure verification":
# https://github.com/dmitry-ai/harness/issues/1403
from Df.Harness.Issue.CrossRepoIssueLinkageSpecification import CrossRepoIssueLinkageSpecification
from Df.Harness.Issue.CrossRepoLinkSynchronizer import CrossRepoLinkSynchronizer
from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
# 2026-12-29
# "Unify pre-flight and post-flight issue body grounding in IssueEvidenceGrounder":
# https://github.com/dmitry-ai/harness/issues/1279
from Df.Harness.Issue.IssueEvidenceGrounder import IssueEvidenceGrounder
from Df.Harness.Issue.IssueFetcher import IssueFetcher
from Df.Harness.Issue.IssueLintRunner import IssueLintRunner
from Df.Harness.Issue.IssueMetadataPrepender import IssueMetadataPrepender
from Df.Harness.Issue.Linter import Linter
from Df.Harness.Issue.PendingPeerFinder import PendingPeerFinder
from Df.Harness.Issue.RepoAuditor import RepoAuditor
from Df.Harness.Issue.RepoTransferRunner import RepoTransferRunner
# 2026-12-07 "Add ExecutionReceiptRepository and migrate Issue-First gate off command regexes": https://github.com/dmitry-ai/harness/issues/565
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
from Df.Harness.lib.issue import dfh_build_create_payload, dfh_build_edit_payload, dfh_extract_issue_fields, dfh_gh_api_call, dfh_labels_match, dfh_parse_csv_args, dfh_resolve_title
from agent_tools.cli_common import consume_unchanged_files, dump_json
import argparse
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class Service:
	__dump_fn = None
	__verify_fn = None
	# @used-by :func:`agent_tools.github_issue._service()`
	# @used-by :meth:`Df.Harness.Git.GitHubReleaseService.GitHubReleaseService.__close_bound_issue()`
	# @used-by tests/101–120/114.py::T114::t1
	# @used-by tests/101–120/114.py::T114::t2
	# @used-by tests/101–120/114.py::T114::t3
	# @used-by tests/101–120/114.py::T114::t4
	# @used-by tests/101–120/114.py::T114::t6
	# @used-by tests/101–120/114.py::T114::t9
	# @used-by tests/141–160/143.py::T143::t1
	# @used-by tests/141–160/143.py::T143::t2
	# @used-by tests/181–200/193.py::T193::_make_service
	# @used-by tests/61–80/80.py::T80::t3
	# @used-by tests/81–100/82.py::T82::t1
	# @used-by tests/81–100/82.py::T82::t2
	# @used-by tests/81–100/82.py::T82::t6
	# @used-by tests/81–100/82.py::T82::t7
	# @used-by tests/81–100/82.py::T82::t8
	def __init__(self, *, api_fn=None, linter: Linter | None=None, workspace: EvidenceWorkspace | None=None, conversation_id: str | None=None) -> None:
		self.__api, self.linter, self.workspace = (api_fn if None is not api_fn else dfh_gh_api_call, linter if None is not linter else Linter(), workspace if None is not workspace else EvidenceWorkspace())
		# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
		self.__conversation_id, self.__repo_root = (conversation_id, None)
	# @used-by :meth:`Service.__execute_create()`
	def __after_create(self, repo: str, eff_parent: int | None, state: dict[str, Any], fetched: dict[str, Any]) -> dict[str, Any] | None:
		extra: dict[str, Any] = {'metadata_prepended': True} if state['prepended'] else {}
		if None is not eff_parent:
			extra['sub_issue_linked'] = self.try_link_sub_issue(repo, eff_parent, fetched.get('id'))
		# 2026-12-30
		# "Add bidirectional --related cross-repo issue linking and closure verification":
		# https://github.com/dmitry-ai/harness/issues/1403
		extra.update(CrossRepoLinkSynchronizer.after_mutation(self, fetched, state))
		return extra or None
	# @used-by :meth:`Service.__verify_mutation_readback()`
	def __build_mutation_success_payload(self, action: str, repo: str, id_key: str, ident: Any, kind: str, fetched: dict[str, Any], remote_body: str, removed: list[str], parent_number: int | None, extra_out: Any) -> dict[str, Any]:
		out: dict[str, Any] = {'ok': True, 'action': action, 'repo': repo, id_key: ident, 'html_url': fetched.get('html_url'), 'verified': True, 'body_chars': len(remote_body), 'consumed_files': removed}
		if 'issue' == kind:
			out.update(dfh_extract_issue_fields(fetched))
			eff_parent = parent_number if None is not parent_number else self.linter.extract_parent_number(remote_body, repo)
			if None is not eff_parent and eff_parent != ident:
				out.update(parent_number=int(eff_parent), parent_url=f'https://github.com/{repo}/issues/{int(eff_parent)}')
		if isinstance(extra_out, dict):
			out.update(extra_out)
		return out
	# @used-by :meth:`Service.__verify_close_prereqs()`
	def __check_close_commit_readiness(self, args: argparse.Namespace, repo: str, number: int, consumable: list[tuple[Path, bytes]], project_root: str | Path | None) -> tuple[Path | None, str | None, str]:
		verify_fn = type(self).__verify_fn
		return AcceptanceGate(None, repo, number, project_root=project_root).check_readiness(self.workspace, args, consumable, verify_fn=verify_fn, is_tracked_fn=lambda p: RepoGate(p).is_issue_tracked())
	# @used-by :meth:`Service.__edit_parent_only()`
	# @used-by :meth:`Service.__execute_edit()`
	# @used-by :meth:`Service.__finalize_close()`
	# @used-by :meth:`Service.__post_close_comment()`
	# @used-by :meth:`Service.__verify_close_prereqs()`
	# @used-by :meth:`Service.__verify_mutation_readback()`
	# @used-by :meth:`Service.cmd_create()`
	# @used-by :meth:`Service.cmd_edit()`
	# @used-by :meth:`Service.run_verified_mutation()`
	def __dump(self, data: dict[str, Any]) -> None:
		fn = type(self).__dump_fn
		fn(data) if None is not fn else dump_json(data)
	# @used-by :meth:`Service.cmd_edit()`
	def __edit_parent_only(self, repo: str, number: int, parent_num: int, target_locale: str, consumable: list[tuple[Path, bytes]], project_root: str | Path | None) -> int:
		fetched = self.__api(f'repos/{repo}/issues/{number}', method='GET')
		remote_title, remote_body = (fetched.get('title') or '', fetched.get('body') or '')
		t_errs = self.linter.lint(remote_title, is_title=True, target_locale=target_locale)
		# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
		b_errs = self.linter.lint(remote_body, is_title=False, target_locale=target_locale, parent_number=parent_num, repo=repo, self_number=number, workspace_root=Path(project_root).resolve() if project_root else None)
		# 2026-12-29
		# "Unify pre-flight and post-flight issue body grounding in IssueEvidenceGrounder":
		# https://github.com/dmitry-ai/harness/issues/1279
		b_errs.extend(self.__preflight_issue_grounding('issue', remote_body, repo, {'consumable': consumable, 'project_root': project_root}))
		if t_errs or b_errs:
			self.__dump({'ok': False, 'action': 'edit', 'stage': 'pre_flight_lint', 'repo': repo, 'number': number, 'title_errors': t_errs, 'body_errors': b_errs})
			r = 2
		else:
			# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
			# 2026-12-28
			# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
			# https://github.com/dmitry-ai/harness/issues/1168
			self.__verify_parent({'child_body': remote_body, 'parent_number': parent_num, 'project_root': project_root, 'repo': repo, 'require_design_ready': True, 'self_number': number, 'source_files': consumable})
			linked = self.try_link_sub_issue(repo, parent_num, fetched.get('id'))
			self.workspace.persist_issue_evidence(consumable, repo, fetched, kind='issue', action='edit', project_root=project_root, parent_number=parent_num, conversation_id=self.__conversation_id)
			# 2026-12-07 "Add ExecutionReceiptRepository and migrate Issue-First gate off command regexes": https://github.com/dmitry-ai/harness/issues/565
			ExecutionReceiptRepository.record_issue_action('edit', repo, fetched, project_root=project_root, parent_number=parent_num, conversation_id=self.__conversation_id)
			self.__dump({'ok': True, 'action': 'edit', 'repo': repo, 'number': number, 'html_url': fetched.get('html_url'), 'verified': True, 'parent_number': int(parent_num), 'parent_url': f'https://github.com/{repo}/issues/{int(parent_num)}', 'sub_issue_linked': linked, 'body_chars': len(remote_body), 'consumed_files': []})
			r = 0
		return r
	# @used-by :meth:`Service.cmd_create()`
	def __execute_create(self, args: argparse.Namespace, repo: str, title: str, body: str, eff_parent: int | None, consumable: list[tuple[Path, bytes]], target_locale: str, project_root: str | Path | None) -> int:
		# 2026-12-30
		# "Add bidirectional --related cross-repo issue linking and closure verification":
		# https://github.com/dmitry-ai/harness/issues/1403
		body, rels = CrossRepoIssueLinkageSpecification.prepare_body(getattr(args, 'related', None), body)
		payload, no_meta = (dfh_build_create_payload(args, title, body or ''), bool(getattr(args, 'no_metadata', False)))
		state: dict[str, Any] = {'body': body, 'consumable': consumable, 'conversation_id': self.__conversation_id, 'prepended': False, 'project_root': project_root, 'related': rels}
		return self.run_verified_mutation(action='create', repo=repo, consumable=consumable, target_locale=target_locale, container_text=None, expected_title=title, expected_body=body, expected_body_fn=lambda _i: state['body'], write_fn=lambda: self.__write_created_issue(repo, payload, body or '', eff_parent, no_meta, consumable, project_root, state), read_fn=lambda num: self.__api(f'repos/{repo}/issues/{num}', method='GET'), kind='issue', id_key='number', consume_input=args.consume_input, project_root=project_root, parent_number=eff_parent, post_write_fn=lambda _i, fetched: self.__after_create(repo, eff_parent, state, fetched))
	# 2026-12-16 "Add --label support to df_github_issue.py edit": https://github.com/dmitry-ai/harness/issues/762
	# 2026-12-27
	# "Preserve leading JSON metadata header during df_github_issue edit":
	# https://github.com/dmitry-ai/harness/issues/1068
	# @used-by :meth:`Service.cmd_edit()`
	def __execute_edit(self, ctx: dict[str, Any]) -> int:
		# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
		# 2026-12-28
		# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
		# https://github.com/dmitry-ai/harness/issues/1168
		# 2026-12-30
		# "Add bidirectional --related cross-repo issue linking and closure verification":
		# https://github.com/dmitry-ai/harness/issues/1403
		ctx = CrossRepoLinkSynchronizer.prepare_edit_related(self, ctx)
		b_errs, remote_body = self.__lint_remote_body_for_parent(ctx['repo'], ctx['number'], ctx['parent_num'], ctx['target_locale'], project_root=ctx['project_root']) if None is not ctx['parent_num'] and None is ctx['body'] else ([], None)
		if b_errs:
			self.__dump({'ok': False, 'action': 'edit', 'stage': 'pre_flight_lint', 'repo': ctx['repo'], 'number': ctx['number'], 'body_errors': b_errs})
			r = 2
		else:
			container_text, state = (self.workspace.load_saved_issue_container_text(ctx['consumable'], ctx['repo'], ctx['number'], project_root=ctx['project_root']), {'body': ctx['body']})
			ctx = {**ctx, 'payload': dfh_build_edit_payload(ctx['title'], ctx['body'], ctx['args'].state, ctx['labels']), 'remote_body': remote_body}
			# 2026-12-30
			# "Add bidirectional --related cross-repo issue linking and closure verification":
			# https://github.com/dmitry-ai/harness/issues/1403
			after = lambda _i, fetched: {**({'sub_issue_linked': self.try_link_sub_issue(ctx['repo'], ctx['active_parent'], fetched.get('id'))} if None is not ctx['active_parent'] else {}), **CrossRepoLinkSynchronizer.after_mutation(self, fetched, {**ctx, 'edit_payload_keys': tuple(ctx['payload'].keys()), 'primary_snap': state.get('primary_snap'), 'snaps': state.get('snaps')})}
			r = self.run_verified_mutation(action='edit', repo=ctx['repo'], consumable=ctx['consumable'], target_locale=ctx['target_locale'], container_text=container_text, expected_title=ctx['title'], expected_body=ctx['body'], expected_body_fn=lambda _i: state['body'], write_fn=lambda: self.__write_edited_issue(ctx, state), read_fn=lambda num: self.__api(f"repos/{ctx['repo']}/issues/{num}", method='GET'), kind='issue', id_key='number', consume_input=ctx['args'].consume_input, project_root=ctx['project_root'], parent_number=ctx['eff_parent'], self_number=ctx['number'], post_write_fn=after, expected_labels=ctx['labels'] if ctx['labels'] else None)
		return r
	# @used-by :meth:`Service.cmd_close()`
	def __finalize_close(self, args: argparse.Namespace, repo: str, number: int, comment_id: int | None, code_repo: Path | None, consumable: list[tuple[Path, bytes]], project_root: str | Path | None) -> int:
		self.__api(f'repos/{repo}/issues/{number}', method='PATCH', payload={'state': 'closed', 'state_reason': args.reason})
		fetched = self.__api(f'repos/{repo}/issues/{number}', method='GET')
		if 'closed' != fetched.get('state'):
			self.__dump({'ok': False, 'action': 'close', 'stage': 'post_flight_state_check', 'repo': repo, 'number': number, 'state': fetched.get('state')})
			r = 2
		else:
			self.workspace.persist_issue_evidence(consumable, repo, fetched, kind='issue', action='close', project_root=project_root, conversation_id=getattr(args, 'conversation', None) or self.__conversation_id)
			# 2026-12-07 "Add ExecutionReceiptRepository and migrate Issue-First gate off command regexes": https://github.com/dmitry-ai/harness/issues/565
			ExecutionReceiptRepository.record_issue_action('close', repo, fetched, project_root=project_root, conversation_id=getattr(args, 'conversation', None) or self.__conversation_id)
			removed = consume_unchanged_files(consumable) if args.consume_input else []
			close_repo = code_repo if None is not code_repo else self.workspace.find_local_code_repo(repo, project_root=project_root, source_files=consumable, repo_root=getattr(args, 'repo_root', None))
			pending = PendingPeerFinder(self.workspace, close_repo, repo=repo, project_root=project_root, source_files=consumable).find()
			out: dict[str, Any] = {'ok': True, 'action': 'close', 'repo': repo, 'number': number, 'state': fetched.get('state'), 'state_reason': fetched.get('state_reason'), 'comment_id': comment_id, 'html_url': fetched.get('html_url'), 'verified': True, 'consumed_files': removed, **({'similar_projects_pending': pending} if pending else {})}
			# 2026-12-14 "Enforce artifact-hash anti-ping-pong and guarded sibling supersession lifecycle": https://github.com/dmitry-ai/harness/issues/733
			NotPlannedArchiver.apply_close_outcome(out, args, repo, number, fetched, close_repo, project_root)
			self.__dump(out)
			r = 0
		return r
	# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
	# @used-by :meth:`Service.__execute_edit()`
	def __lint_remote_body_for_parent(self, repo: str, number: int, parent_num: int, target_locale: str, *, project_root: str | Path | None=None) -> tuple[list[dict[str, Any]], str]:
		# 2026-12-28
		# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
		# https://github.com/dmitry-ai/harness/issues/1168
		remote_body = self.__api(f'repos/{repo}/issues/{number}', method='GET').get('body') or ''
		return (self.linter.lint(remote_body, is_title=False, target_locale=target_locale, parent_number=parent_num, repo=repo, self_number=number, workspace_root=Path(project_root).resolve() if project_root else None), remote_body)
	# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
	# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
	# @used-by :meth:`Service.__verify_mutation_readback()`
	def __mutation_readback_check(self, rb: dict[str, Any]) -> tuple[bool, list, list]:
		pt_errs = self.linter.lint(rb['remote_title'], is_title=True, target_locale=rb['target_locale'], container_text=rb['container_text'], check_structure_policy=rb['eff_struct']) if None is not rb['expected_title'] else []
		pb_errs = self.linter.lint(rb['remote_body'], is_title=False, target_locale=rb['target_locale'], container_text=rb['container_text'], check_structure_policy=rb['eff_struct'], parent_number=rb['parent_number'], repo=rb['repo'], self_number=rb['eff_self'], workspace_root=rb['workspace_root'], **(rb['lint_policy'] or {})) if None is not rb['eff_expected_body'] else []
		# 2026-12-27 "Retire legacy issue regex heuristics and wire atomic scope enforcement": https://github.com/dmitry-ai/harness/issues/1054
		pb_errs.extend(self.linter.lint_issue_scope(rb['remote_title'], rb['remote_body'], {'allow_disk_write': False, 'consumable': rb['consumable'], 'container_text': rb['container_text'], 'conversation_id': self.__conversation_id, 'enabled': rb['eff_struct'], 'is_parent': None is rb['parent_number'], 'mutated': (rb['expected_title'], rb['eff_expected_body']), 'project_root': rb['workspace_root'], 'repo_root': self.__repo_root, 'repo_slug': rb['repo']}))
		exact = rb['labels_ok'] and (None is rb['expected_title'] or self.linter.normalize_newlines(rb['remote_title']) == self.linter.normalize_newlines(rb['expected_title'])) and (None is rb['eff_expected_body'] or self.linter.normalize_newlines(rb['remote_body']) == self.linter.normalize_newlines(rb['eff_expected_body']))
		return (exact, pt_errs, pb_errs)
	# @used-by :meth:`Service.cmd_edit()`
	def __parse_edit_inputs(self, args: argparse.Namespace, repo: str, number: int, parent_num: int | None, consumable: list[tuple[Path, bytes]]) -> tuple[str | None, str | None, list[str]]:
		if None is not parent_num and int(parent_num) == int(number):
			raise ValueError(f'Issue #{number} cannot reference itself as --parent')
		title, body, labels = (dfh_resolve_title(args, consumable), None, dfh_parse_csv_args(getattr(args, 'label', None)))
		if args.body_file:
			b_path, b_raw, body = self.linter.read_utf8_no_bom_file(args.body_file)
			consumable.append((b_path, b_raw))
		if None is title and None is body and (None is args.state) and (None is parent_num) and (not labels) and (not getattr(args, 'related', None)):
			raise ValueError('At least one of --title/--title-file, --body-file, --state, --label, --related, or --parent must be provided')
		return (title, body, labels)
	# @used-by :meth:`Service.cmd_close()`
	def __post_close_comment(self, repo: str, number: int, comment_body: str, target_locale: str, container_text: str | None, consumable: list[tuple[Path, bytes]], project_root: str | Path | None) -> tuple[bool, int | None]:
		created = self.__api(f'repos/{repo}/issues/{number}/comments', method='POST', payload={'body': comment_body})
		comment_id = created['id']
		fetched = self.__api(f'repos/{repo}/issues/comments/{comment_id}', method='GET')
		remote_c = fetched.get('body') or ''
		ok = self.linter.normalize_newlines(remote_c) == self.linter.normalize_newlines(comment_body) and (not self.linter.lint(remote_c, is_title=False, target_locale=target_locale, container_text=container_text, check_structure_policy=False))
		if ok:
			self.workspace.persist_issue_evidence(consumable, repo, fetched, kind='comment', action='comment', project_root=project_root, conversation_id=self.__conversation_id)
			# 2026-12-07 "Add ExecutionReceiptRepository and migrate Issue-First gate off command regexes": https://github.com/dmitry-ai/harness/issues/565
			ExecutionReceiptRepository.record_issue_action('comment', repo, fetched, project_root=project_root, conversation_id=self.__conversation_id, kind='comment')
		else:
			self.__dump({'ok': False, 'action': 'close', 'stage': 'post_flight_comment_readback', 'repo': repo, 'number': number, 'comment_id': comment_id})
		return (ok, comment_id)
	# 2026-12-29
	# "Unify pre-flight and post-flight issue body grounding in IssueEvidenceGrounder":
	# https://github.com/dmitry-ai/harness/issues/1279
	# @used-by :meth:`Service.__edit_parent_only()`
	# @used-by :meth:`Service.run_verified_mutation()`
	def __preflight_issue_grounding(self, kind: str, body: str | None, repo: str, ctx: dict[str, Any]) -> list[dict[str, str]]:
		return IssueEvidenceGrounder.lint_errors(body, repo, {'project_root': ctx.get('project_root'), 'repo_root': self.__repo_root, 'source_files': ctx.get('consumable'), 'workspace': self.workspace}) if 'issue' == kind and None is not body else []
	# @used-by :meth:`Service.cmd_close()`
	def __verify_close_prereqs(self, args: argparse.Namespace, repo: str, number: int, consumable: list[tuple[Path, bytes]], target_locale: str, container_text: str | None, project_root: str | Path | None) -> tuple[str | None, Path | None, int | None]:
		comment_body, err_rc = CloseCommentValidator(self, args, repo, number, consumable, target_locale, container_text, project_root).validate()
		# 2026-12-14 "Enforce artifact-hash anti-ping-pong and guarded sibling supersession lifecycle": https://github.com/dmitry-ai/harness/issues/733
		code_repo, commit_err, err_stage = (None, None, 'pre_flight_commit_check') if None is not err_rc else (self.__check_close_commit_readiness(args, repo, number, consumable, project_root) if 'completed' == getattr(args, 'reason', 'completed') else NotPlannedArchiver.check_close_preflight(self.workspace, args, repo, number, consumable, project_root))
		if None is err_rc and commit_err:
			self.__dump({'ok': False, 'action': 'close', 'stage': err_stage, 'repo': repo, 'number': number, 'error': commit_err})
			err_rc = 2
		return (comment_body, code_repo, err_rc)
	# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# @used-by :meth:`Service.run_verified_mutation()`
	def __verify_mutation_readback(self, action: str, repo: str, consumable: list[tuple[Path, bytes]], target_locale: str, container_text: str | None, expected_title: str | None, eff_expected_body: str | None, kind: str, id_key: str, ident: Any, fetched: dict[str, Any], consume_input: bool, project_root: str | Path | None, parent_number: int | None, self_number: int | None, eff_struct: bool, post_write_fn, *, lint_policy: dict[str, bool] | None=None, expected_labels: list[str] | None=None) -> int:
		remote_title, remote_body = (fetched.get('title') or '', fetched.get('body') or '')
		eff_self = self_number if None is not self_number else ident if 'issue' == kind and isinstance(ident, int) else None
		# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
		# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
		exact, pt_errs, pb_errs = self.__mutation_readback_check({'consumable': consumable, 'container_text': container_text, 'eff_expected_body': eff_expected_body, 'eff_self': eff_self, 'eff_struct': eff_struct, 'expected_title': expected_title, 'labels_ok': dfh_labels_match(expected_labels, fetched), 'lint_policy': lint_policy, 'parent_number': parent_number, 'remote_body': remote_body, 'remote_title': remote_title, 'repo': repo, 'target_locale': target_locale, 'workspace_root': Path(project_root).resolve() if project_root else None})
		if exact and (not pt_errs) and (not pb_errs):
			extra = post_write_fn(ident, fetched) if None is not post_write_fn else None
			self.workspace.persist_issue_evidence(consumable, repo, fetched, kind=kind, action=action, project_root=project_root, parent_number=parent_number, conversation_id=self.__conversation_id)
			# 2026-12-07 "Add ExecutionReceiptRepository and migrate Issue-First gate off command regexes": https://github.com/dmitry-ai/harness/issues/565
			ExecutionReceiptRepository.record_issue_action(action, repo, fetched, project_root=project_root, parent_number=parent_number, conversation_id=self.__conversation_id, kind=kind)
			removed = consume_unchanged_files(consumable) if consume_input else []
			self.__dump(self.__build_mutation_success_payload(action, repo, id_key, ident, kind, fetched, remote_body, removed, parent_number, extra))
			r = 0
		else:
			post_out: dict[str, Any] = {'ok': False, 'action': action, 'stage': 'post_flight_readback', 'repo': repo, id_key: ident, 'html_url': fetched.get('html_url'), 'exact_match': exact, 'body_errors': pb_errs, **({'title_errors': pt_errs} if 'comment' != kind else {})}
			self.__dump(post_out)
			r = 2
		return r
	# 2026-12-28
	# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
	# https://github.com/dmitry-ai/harness/issues/1168
	# @used-by :meth:`Service.__edit_parent_only()`
	# @used-by :meth:`Service.__write_created_issue()`
	# @used-by :meth:`Service.__write_edited_issue()`
	# @used-by :meth:`Service.verify_and_persist_parent_issue()`
	def __verify_parent(self, req: dict[str, Any]) -> dict[str, Any]:
		return ChildCreatePolicySpecification.verify_and_persist_parent({**req, 'api_fn': self.__api, 'conversation_id': self.__conversation_id, 'repo_root': self.__repo_root, 'workspace': self.workspace})
	# @used-by :meth:`Service.cmd_comment()`
	def __write_comment(self, args: argparse.Namespace, repo: str, body: str) -> int:
		if None is not args.comment_id:
			res = self.__api(f'repos/{repo}/issues/comments/{args.comment_id}', method='PATCH', payload={'body': body})
		elif None is args.issue:
			raise ValueError('Either --issue <number> or --comment-id <id> is required')
		else:
			res = self.__api(f'repos/{repo}/issues/{args.issue}/comments', method='POST', payload={'body': body})
		return res['id']
	# @used-by :meth:`Service.__execute_create()`
	def __write_created_issue(self, repo: str, payload: dict[str, Any], body: str, eff_parent: int | None, no_meta: bool, consumable: list[tuple[Path, bytes]], project_root: str | Path | None, state: dict[str, Any]) -> int:
		if None is not eff_parent:
			# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
			# 2026-12-28
			# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
			# https://github.com/dmitry-ai/harness/issues/1168
			self.__verify_parent({'child_body': body, 'parent_number': eff_parent, 'project_root': project_root, 'repo': repo, 'require_design_ready': True, 'require_open': True, 'source_files': consumable})
		if state.get('related'):
			state['snaps'] = CrossRepoLinkSynchronizer.preflight_targets(self, state['related'])
		created = self.__api(f'repos/{repo}/issues', method='POST', payload=payload)
		num = created['number']
		if not no_meta:
			IssueMetadataPrepender(self.workspace, self.__api).prepend(repo, num, created, body, project_root, consumable, state)
		return num
	# 2026-12-27
	# "Preserve leading JSON metadata header during df_github_issue edit":
	# https://github.com/dmitry-ai/harness/issues/1068
	# @used-by :meth:`Service.__execute_edit()`
	def __write_edited_issue(self, ctx: dict[str, Any], state: dict[str, Any]) -> int:
		if None is not ctx['active_parent']:
			# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
			# 2026-12-28
			# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
			# https://github.com/dmitry-ai/harness/issues/1168
			self.__verify_parent({'child_body': ctx['body'] if None is not ctx['body'] else ctx.get('remote_body'), 'parent_number': ctx['active_parent'], 'project_root': ctx['project_root'], 'repo': ctx['repo'], 'require_design_ready': True, 'self_number': ctx['number'], 'source_files': ctx['consumable']})
		if ctx.get('related'):
			src_url = f"https://github.com/{ctx['repo']}/issues/{ctx['number']}"
			state['primary_snap'] = ctx['primary_snap'] if None is not ctx.get('primary_snap') else CrossRepoLinkSynchronizer.preflight_targets(self, [src_url])[0]
			state['snaps'] = CrossRepoLinkSynchronizer.preflight_targets(self, ctx['related'])
		no_meta = bool(getattr(ctx['args'], 'no_metadata', False)) or bool(ctx.get('related_remote_body'))
		payload, state['body'] = IssueMetadataPrepender(self.workspace, self.__api).prepare_edit_payload(IssueMetadataPrepender.EditMetadataRequest(body=ctx['body'], consumable=tuple(ctx['consumable']), no_metadata=no_meta, number=ctx['number'], project_root=ctx['project_root'], repo=ctx['repo']), ctx['payload']) if None is not ctx['body'] else (ctx['payload'], None)
		self.__api(f"repos/{ctx['repo']}/issues/{ctx['number']}", method='PATCH', payload=payload)
		return ctx['number']
	# @used-by :meth:`Df.Harness.Issue.IssueFetcher.IssueFetcher.fetch()`
	def call_api(self, endpoint: str, *, method: str='GET', payload: dict[str, Any] | None=None, paginate: bool=False) -> Any:
		return self.__api(endpoint, method=method, payload=payload, paginate=paginate)
	# @used-by :func:`agent_tools.github_issue.cmd_audit_repo()`
	def cmd_audit_repo(self, args: argparse.Namespace) -> int:
		return RepoAuditor(self.__api, self.linter, args).audit()
	# @used-by :func:`agent_tools.github_issue.cmd_close()`
	# @used-by :meth:`Df.Harness.Git.GitHubReleaseService.GitHubReleaseService.__close_bound_issue()`
	def cmd_close(self, args: argparse.Namespace) -> int:
		repo, number, consumable = (self.linter.validate_repo(args.repo), args.issue, [])
		target_locale, project_root = (getattr(args, 'target_locale', 'en-US') or 'en-US', getattr(args, 'project_root', None))
		rel_raw = getattr(args, 'related', None)
		rel_urls = CrossRepoIssueLinkageSpecification.parse_related_args(rel_raw, self_url=f'https://github.com/{repo}/issues/{number}') if rel_raw else []
		snaps = CrossRepoLinkSynchronizer.preflight_targets(self, [f'https://github.com/{repo}/issues/{number}', *rel_urls]) if rel_urls else []
		container_text = self.workspace.load_saved_issue_container_text(consumable, repo, number, project_root=project_root)
		with IssueCloseVerifier.scoped_linkage(getattr(args, 'conversation', None) or self.__conversation_id, rel_urls):
			comment_body, code_repo, err_rc = self.__verify_close_prereqs(args, repo, number, consumable, target_locale, container_text, project_root)
		if None is not err_rc:
			r = err_rc
		else:
			if rel_urls:
				CrossRepoLinkSynchronizer.apply_related_only(self, (repo, number), {'project_root': project_root, 'related': rel_urls, 'snaps': snaps})
			comment_ok, comment_id = self.__post_close_comment(repo, number, comment_body, target_locale, container_text, consumable, project_root) if None is not comment_body else (True, None)
			r = 2 if not comment_ok else self.__finalize_close(args, repo, number, comment_id, code_repo, consumable, project_root)
		return r
	# @used-by :func:`agent_tools.github_issue.cmd_comment()`
	def cmd_comment(self, args: argparse.Namespace) -> int:
		repo = self.linter.validate_repo(args.repo)
		b_path, b_raw, body = self.linter.read_utf8_no_bom_file(args.body_file)
		consumable = [(b_path, b_raw)]
		target_locale, project_root = (getattr(args, 'target_locale', 'en-US') or 'en-US', getattr(args, 'project_root', None))
		container_text = self.workspace.load_saved_issue_container_text(consumable, repo, getattr(args, 'issue', None), project_root=project_root)
		err_rc = CommentGrounder(self.workspace, repo, consumable, project_root=project_root, repo_root=getattr(args, 'repo_root', None)).check_preflight(args, body)
		if None is not err_rc:
			r = err_rc
		else:
			r = self.run_verified_mutation(action='comment', repo=repo, consumable=consumable, target_locale=target_locale, container_text=container_text, expected_title=None, expected_body=body, write_fn=lambda: self.__write_comment(args, repo, body), read_fn=lambda cid: self.__api(f'repos/{repo}/issues/comments/{cid}', method='GET'), kind='comment', id_key='comment_id', consume_input=args.consume_input, project_root=project_root)
		return r
	# @used-by :func:`agent_tools.github_issue.cmd_create()`
	# @used-by tests/101–120/114.py::T114::t1
	# @used-by tests/101–120/114.py::T114::t2
	# @used-by tests/101–120/114.py::T114::t4
	# @used-by tests/101–120/114.py::T114::t9
	# @used-by tests/181–200/193.py::T193::_warm_create
	# @used-by tests/181–200/193.py::T193::t2
	def cmd_create(self, args: argparse.Namespace) -> int:
		repo, consumable = (self.linter.validate_repo(args.repo), [])
		# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
		target_locale, project_root, self.__repo_root = (getattr(args, 'target_locale', 'en-US') or 'en-US', getattr(args, 'project_root', None), getattr(args, 'repo_root', None))
		parent_num = self.linter.parse_parent_arg(getattr(args, 'parent', None), repo)
		title = dfh_resolve_title(args, consumable)
		if not title:
			raise ValueError('Issue title is required (--title or --title-file)')
		b_path, b_raw, body = self.linter.read_utf8_no_bom_file(args.body_file)
		consumable.append((b_path, b_raw))
		eff_parent = parent_num if None is not parent_num else self.linter.extract_parent_number(body, repo)
		# 2026-12-14 "Enforce fail-fast parent requirement in Service and Git gates": https://github.com/dmitry-ai/harness/issues/750
		from Df.Harness.Issue.ParentRequirementSpecification import ParentRequirementSpecification
		err_pay = ParentRequirementSpecification.check_create_preflight(self.workspace, args, repo, title, body, eff_parent, consumable, project_root)
		if None is not err_pay:
			self.__dump(err_pay)
			r = 2
		else:
			r = self.__execute_create(args, repo, title, body, eff_parent, consumable, target_locale, project_root)
		return r
	# @used-by :func:`agent_tools.github_issue.cmd_edit()`
	# @used-by tests/101–120/114.py::T114::t3
	# @used-by tests/141–160/143.py::T143::t2
	# @used-by tests/181–200/193.py::T193::t3
	# @used-by tests/181–200/193.py::T193::t7
	# @used-by tests/81–100/82.py::T82::t6
	# @used-by tests/81–100/82.py::T82::t7
	# @used-by tests/81–100/82.py::T82::t8
	def cmd_edit(self, args: argparse.Namespace) -> int:
		repo, number, consumable = (self.linter.validate_repo(args.repo), args.issue, [])
		# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
		target_locale, project_root, self.__repo_root = (getattr(args, 'target_locale', 'en-US') or 'en-US', getattr(args, 'project_root', None), getattr(args, 'repo_root', None))
		parent_num = self.linter.parse_parent_arg(getattr(args, 'parent', None), repo)
		title, body, labels = self.__parse_edit_inputs(args, repo, number, parent_num, consumable)
		# 2026-12-30
		# "Add bidirectional --related cross-repo issue linking and closure verification":
		# https://github.com/dmitry-ai/harness/issues/1403
		body, rels = CrossRepoIssueLinkageSpecification.prepare_body(getattr(args, 'related', None), body, self_url=f'https://github.com/{repo}/issues/{number}')
		body_parent = self.linter.extract_parent_number(body, repo) if None is not body else None
		if None is not body_parent and int(body_parent) == int(number):
			raise ValueError(f'Issue #{number} cannot reference itself as --parent')
		active_parent = parent_num if None is not parent_num else body_parent
		eff_parent = active_parent if None is not active_parent else self.workspace.saved_issue_parent_number(consumable, repo, number, project_root=project_root)
		if None is title and None is body and (None is args.state) and (None is parent_num) and (not labels) and rels:
			self.__dump(CrossRepoLinkSynchronizer.apply_related_only(self, (repo, number), {'project_root': project_root, 'related': rels}))
			r = 0
		elif None is title and None is body and (None is args.state) and (None is not parent_num) and (not labels) and (not rels):
			r = self.__edit_parent_only(repo, number, parent_num, target_locale, consumable, project_root)
		else:
			# 2026-12-27
			# "Preserve leading JSON metadata header during df_github_issue edit":
			# https://github.com/dmitry-ai/harness/issues/1068
			r = self.__execute_edit({'active_parent': active_parent, 'args': args, 'body': body, 'consumable': consumable, 'eff_parent': eff_parent, 'labels': labels, 'number': number, 'parent_num': parent_num, 'project_root': project_root, 'related': rels, 'repo': repo, 'target_locale': target_locale, 'title': title})
		return r
	# @used-by :func:`agent_tools.github_issue.cmd_fetch()`
	def cmd_fetch(self, args: argparse.Namespace) -> int:
		return IssueFetcher(self, args).fetch()
	# @used-by :func:`agent_tools.github_issue.cmd_lint()`
	def cmd_lint(self, args: argparse.Namespace) -> int:
		return IssueLintRunner(self.linter, args).run()
	# @used-by :func:`agent_tools.github_issue.cmd_transfer_repo()`
	def cmd_transfer_repo(self, args: argparse.Namespace) -> int:
		return RepoTransferRunner(self.__api, self.linter, self.workspace, args).transfer()
	# @used-by :meth:`Service.__execute_create()`
	# @used-by :meth:`Service.__execute_edit()`
	# @used-by :meth:`Service.cmd_comment()`
	# @used-by tests/141–160/143.py::T143::t1
	# @used-by tests/61–80/80.py::T80::t3
	# @used-by tests/81–100/82.py::T82::t1
	# @used-by tests/81–100/82.py::T82::t2
	def run_verified_mutation(self, *, action: str, repo: str, consumable: list[tuple[Path, bytes]], target_locale: str, container_text: str | None, expected_title: str | None, expected_body: str | None, write_fn, read_fn, kind: str, id_key: str, consume_input: bool, project_root: str | Path | None, parent_number: int | None=None, self_number: int | None=None, check_structure_policy: bool=True, post_write_fn=None, expected_body_fn=None, expected_labels: list[str] | None=None) -> int:
		eff_struct = check_structure_policy and ('comment' != kind)
		# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
		# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
		from Df.Harness.Arch.ReadOnlyTurnSpecification import ReadOnlyTurnSpecification
		lint_policy = ReadOnlyTurnSpecification.workspace_issue_allowances(project_root, conversation_id=self.__conversation_id) if eff_struct and (None is parent_number) else {}
		t_errs = self.linter.lint(expected_title, is_title=True, target_locale=target_locale, container_text=container_text, check_structure_policy=eff_struct) if None is not expected_title else []
		# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
		b_errs = self.linter.lint(expected_body, is_title=False, target_locale=target_locale, container_text=container_text, check_structure_policy=eff_struct, parent_number=parent_number, repo=repo, self_number=self_number, workspace_root=Path(project_root).resolve() if project_root else None, **lint_policy) if None is not expected_body else []
		# 2026-12-27 "Retire legacy issue regex heuristics and wire atomic scope enforcement": https://github.com/dmitry-ai/harness/issues/1054
		# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
		b_errs.extend(self.linter.lint_issue_scope(expected_title, expected_body, {'allow_disk_write': True, 'consumable': consumable, 'container_text': container_text, 'conversation_id': self.__conversation_id, 'enabled': eff_struct, 'is_parent': None is parent_number, 'project_root': project_root, 'repo_root': self.__repo_root, 'repo_slug': repo}))
		# 2026-12-29
		# "Unify pre-flight and post-flight issue body grounding in IssueEvidenceGrounder":
		# https://github.com/dmitry-ai/harness/issues/1279
		b_errs.extend(self.__preflight_issue_grounding(kind, expected_body, repo, {'consumable': consumable, 'project_root': project_root}))
		if t_errs or b_errs:
			self.__dump({'ok': False, 'action': action, 'stage': 'pre_flight_lint', 'repo': repo, 'body_errors': b_errs, **({'title_errors': t_errs} if 'comment' != kind else {})})
			r = 2
		else:
			ident = write_fn()
			r = self.__verify_mutation_readback(action, repo, consumable, target_locale, container_text, expected_title, expected_body_fn(ident) if None is not expected_body_fn else expected_body, kind, id_key, ident, read_fn(ident), consume_input, project_root, parent_number, self_number, eff_struct, post_write_fn, lint_policy=lint_policy, expected_labels=expected_labels)
		return r
	# @used-by :meth:`Service.__after_create()`
	# @used-by :meth:`Service.__edit_parent_only()`
	# @used-by :meth:`Service.__execute_edit()`
	def try_link_sub_issue(self, repo: str, parent_number: int, child_id: Any) -> bool:
		r = False
		if isinstance(child_id, int) and (not isinstance(child_id, bool)) and 0 < child_id:
			try:
				self.__api(f'repos/{repo}/issues/{int(parent_number)}/sub_issues', method='POST', payload={'sub_issue_id': int(child_id)})
				r = True
			except RuntimeError:
				r = False
		return r
	# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
	# @used-by tests/101–120/114.py::T114::t6
	def verify_and_persist_parent_issue(self, source_files: list[tuple[Path, bytes]], repo: str, parent_number: int, *, self_number: int | None=None, project_root: str | Path | None=None, require_open: bool=False, require_design_ready: bool=False) -> dict[str, Any]:
		# 2026-12-28
		# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
		# https://github.com/dmitry-ai/harness/issues/1168
		return self.__verify_parent({'parent_number': parent_number, 'project_root': project_root, 'repo': repo, 'require_design_ready': require_design_ready, 'require_open': require_open, 'self_number': self_number, 'source_files': source_files})
	# @used-by :mod:`agent_tools.issues.service`
	# @used-by tests/141–160/143.py::T143::t1
	# @used-by tests/141–160/143.py::T143::t2
	# @used-by tests/181–200/193.py::T193::_make_service
	@classmethod
	def bind_runtime_hooks(cls, *, verify_fn=None, dump_fn=None) -> None:
		cls.__verify_fn = verify_fn
		cls.__dump_fn = dump_fn
