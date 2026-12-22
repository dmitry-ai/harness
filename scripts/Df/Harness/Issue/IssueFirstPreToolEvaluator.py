# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Git.HostPathNormalizer import HostPathNormalizer
from Df.Harness.Git.IssueActionExtractor import IssueActionExtractor
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Hook.ActiveSegmentCache import ActiveSegmentCache
from Df.Harness.Hook.TranscriptSpanReader import TranscriptSpanReader
from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
from Df.Harness.Issue.IssueFirstBgScanner import IssueFirstBgScanner
from Df.Harness.Issue.IssueFirstEvaluator import IssueFirstEvaluator
from Df.Harness.Issue.IssueFirstInheritor import IssueFirstInheritor
from Df.Harness.Issue.PendingRepoResolver import PendingRepoResolver
from Df.Harness.Issue.RepoInitExtractor import RepoInitExtractor
from Df.Harness.lib.issue import dfh_is_df_issue_command_text, dfh_is_excluded_meta_rel
from agent_tools.tdd_gate import classify_code_path, shell_write_targets
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class IssueFirstPreToolEvaluator:
	# @used-by :func:`agent_tools.issue_first_gate.evaluate_pre_tool_use_issue_first()`
	# @used-by :meth:`test_df_harness_s11_wave2c_cov_issues_b.DfHarnessS11Wave2CCovIssuesBTests.test_issue_first_pretool_evaluator_bg_scanner_and_var_match()`
	# @used-by :meth:`test_df_harness_s11_wave2c_issues.DfHarnessS11Wave2CIssuesTests.test_issue_first_evaluator_inheritor_and_pretool()`
	# @used-by :meth:`test_issue_first_initial_scaffold.IssueFirstInitialScaffoldTests.test_03_unborn_head_pretool_and_dirty_scanner_allow_only_root_scaffold()`
	# @used-by :meth:`test_issue_first_pre_tool_toctou.IssueFirstPreToolToctouTests.test_01_gh_repo_create_before_git_init_blocks_code_and_allows_scaffold()`
	# @used-by :meth:`test_issue_first_pre_tool_toctou.IssueFirstPreToolToctouTests.test_02_git_init_without_origin_resolves_pending_gh_repo_create()`
	# @used-by :meth:`test_issue_first_pre_tool_toctou.IssueFirstPreToolToctouTests.test_03_git_init_and_remote_add_blocked_after_earlier_unauthorized_code_write()`
	# @used-by :meth:`test_issue_first_pre_tool_toctou.IssueFirstPreToolToctouTests.test_04_pretool_and_post_turn_evaluator_roundtrip_parity()`
	# @used-by :meth:`test_issue_first_pre_tool_toctou.IssueFirstPreToolToctouTests.test_06_scoped_source_and_non_github_remote_do_not_false_positive()`
	# @used-by :meth:`test_issue_first_pre_tool_toctou.IssueFirstPreToolToctouTests.test_07_compound_init_scaffold_multiple_creates_and_source_dot()`
	# @used-by :meth:`test_opencode_pretool_hooks.OpenCodePreToolHooksTests.test_04_issue_first_pre_tool_opencode_blocks_allows_and_inherits_parent()`
	# @used-by :meth:`test_opencode_pretool_hooks.OpenCodePreToolHooksTests.test_07_r2_custom_db_worktree_cycle_handoff_o1_and_readonly_fastpath()`
	# @used-by :meth:`test_pretool_trace_o1_journal.PretoolTraceO1JournalTests.test_01_non_write_and_scratch_calls_open_transcript_zero_times()`
	# @used-by :meth:`test_pretool_trace_o1_journal.PretoolTraceO1JournalTests.test_05_linked_worktree_under_agent_dir_still_enforces_issue_first()`
	def __init__(self, name: str, args: dict, payload: dict) -> None:
		self.__name = name
		self.__args = args
		self.__payload = payload
		cwd_raw = str(payload.get('cwd') or '').strip()
		self.__cwd = Path(cwd_raw).resolve() if cwd_raw else None
	# 2026-12-22 "Eliminate quadratic PreToolUse trace indexing via append-only journal and shared span reader": https://github.com/dmitry-ai/harness/issues/835
	# @used-by :meth:`IssueFirstPreToolEvaluator.evaluate()`
	def __can_skip_without_transcript(self, cmd_inits: Sequence[Mapping[str, Any]]) -> bool:
		if self.__name not in ('edit_file', 'run_command', 'write_file'):
			r = True
		elif 'run_command' == self.__name:
			r = (not cmd_inits) and (not shell_write_targets(str(self.__args.get('CommandLine') or ''), cwd=self.__cwd))
		else:
			r = self.__is_skippable_write_target()
		return r
	# 2026-12-22 "Eliminate quadratic PreToolUse trace indexing via append-only journal and shared span reader": https://github.com/dmitry-ai/harness/issues/835
	# @used-by :meth:`IssueFirstPreToolEvaluator.__can_skip_without_transcript()`
	def __is_skippable_write_target(self) -> bool:
		raw_p = str(self.__args.get('Path') or '').strip()
		if not raw_p:
			r = True
		else:
			cand = HostPathNormalizer(raw_p).normalize()
			full = cand.resolve() if cand.is_absolute() else ((self.__cwd / cand).resolve() if self.__cwd else cand.resolve())
			repo_root = self.__find_git_repo_root(full)
			if None is not repo_root:
				hint = self.__args.get('Content') if 'write_file' == self.__name and isinstance(self.__args.get('Content'), str) else None
				r = self.__is_non_governed_repo_write(full, repo_root, hint)
			else:
				r = any((part in ('\ua616', '\ua66e', '.git') for part in full.parts))
		return r
	# 2026-12-22 "Eliminate quadratic PreToolUse trace indexing via append-only journal and shared span reader": https://github.com/dmitry-ai/harness/issues/835
	# @used-by :meth:`IssueFirstPreToolEvaluator.__is_skippable_write_target()`
	@staticmethod
	def __is_non_governed_repo_write(full: Path, repo_root: Path, hint: str | None) -> bool:
		try:
			rel_posix = full.relative_to(repo_root).as_posix()
		except ValueError:
			rel_posix = None
		r = None is not rel_posix and dfh_is_excluded_meta_rel(rel_posix)
		if (not r) and None is not EvidenceWorkspace.origin_repo_slug(repo_root):
			r = 'non_code' == classify_code_path(full, content=hint) and (not RepoGate(repo_root).is_issue_tracked())
		return r
	# @used-by :meth:`IssueFirstPreToolEvaluator.__evaluate_with_transcript()`
	def __check_pending_target(self, target_path: Path, info: dict, events: list[dict], requests: list[dict], base_eval: dict, next_step: int, t_path: Path | None, cmd_inits: Sequence[Mapping[str, Any]]=(), *, inherit_payload: dict | None=None) -> str | None:
		slug_key = info['repo_slug'].lower()
		repo_st = base_eval['repos'].get(slug_key)
		r: str | None = None
		if not (repo_st and repo_st.get('active_parents')):
			pending_ev = {'kind': 'code_write', 'step': next_step, 'path': str(target_path), 'rel_path': info['rel_path'], 'repo_root': str(info['repo_root']), 'repo_slug': info['repo_slug'], 'classification': info['classification']}
			probe = IssueFirstEvaluator([*events, *cmd_inits, pending_ev], requests=requests, project_root=self.__cwd or info['repo_root']).evaluate()
			# 2026-12-12 "Exempt initial empty-repository scaffold writes in IssueFirstEvaluator": https://github.com/dmitry-ai/harness/issues/681
			eff_pay = self.__payload if None is inherit_payload else inherit_payload
			if not (probe['verified'] or IssueFirstInheritor(eff_pay, info, self.__cwd, t_path).has_inherited_open_parent()):
				rel, slug = (info['rel_path'], info['repo_slug'])
				r = probe['violations'][-1] if probe['violations'] else f'EXEC-5 ISSUE-FIRST-GATE: Cannot edit "{rel}" in {slug} before establishing an open parent GitHub issue via df_github_issue.py create --repo {slug} (or df_github_issue.py fetch --repo {slug} --issue <N>).'
		return r
	# @used-by :meth:`IssueFirstPreToolEvaluator.__evaluate_opencode()`
	# @used-by :meth:`IssueFirstPreToolEvaluator.evaluate()`
	def __collect_pending_targets(self, repo_inits: Sequence[Mapping[str, Any]]=()) -> list[tuple[Path, dict]]:
		r: list[tuple[Path, dict]] = []
		if self.__name in ('write_file', 'edit_file'):
			pair = self.__collect_write_target(repo_inits)
			if None is not pair:
				r.append(pair)
		elif 'run_command' == self.__name:
			for wt in shell_write_targets(str(self.__args.get('CommandLine') or ''), cwd=self.__cwd):
				info = self.resolve_target(wt, repo_inits=repo_inits)
				if None is not info:
					r.append((wt, info))
		return r
	# @used-by :meth:`IssueFirstPreToolEvaluator.__collect_pending_targets()`
	def __collect_write_target(self, repo_inits: Sequence[Mapping[str, Any]]=()) -> tuple[Path, dict] | None:
		raw_p = str(self.__args.get('Path') or '').strip()
		r: tuple[Path, dict] | None = None
		if raw_p:
			cand = HostPathNormalizer(raw_p).normalize()
			target_path = cand.resolve() if cand.is_absolute() else (self.__cwd / cand).resolve() if self.__cwd else cand.resolve()
			hint = self.__args.get('Content') if 'write_file' == self.__name and isinstance(self.__args.get('Content'), str) else None
			info = self.resolve_target(target_path, content=hint, repo_inits=repo_inits)
			if None is not info:
				r = (target_path, info)
		return r
	# 2026-12-12 "Unify pre-git-init target resolution across PreToolUse and IssueFirstEvaluator": https://github.com/dmitry-ai/harness/issues/682
	# @used-by :meth:`IssueFirstPreToolEvaluator.__evaluate_opencode()`
	# @used-by :meth:`IssueFirstPreToolEvaluator.evaluate()`
	def __evaluate_with_transcript(self, t_path: Path | None, events: list[dict], requests: list[dict], pending: list[tuple[Path, dict]], cmd_inits: list[dict], *, inherit_payload: dict | None=None) -> str | None:
		base_eval = IssueFirstEvaluator([*events, *cmd_inits], requests=requests, project_root=self.__cwd).evaluate()
		r: str | None = None
		if cmd_inits and (not base_eval['verified']):
			r = base_eval['violations'][-1]
		if None is r and pending:
			next_step = max((int(e.get('step', 0)) for e in events), default=0) + 1
			for target_path, info in pending:
				err = self.__check_pending_target(target_path, info, events, requests, base_eval, next_step, t_path, cmd_inits, inherit_payload=inherit_payload)
				if None is not err:
					r = err
					break
		return r
	# 2026-12-07 "Add ExecutionReceiptRepository and migrate Issue-First gate off command regexes": https://github.com/dmitry-ai/harness/issues/565
	# @used-by :meth:`IssueFirstPreToolEvaluator.extract_antigravity_events()`
	@staticmethod
	def __extract_cid_from_transcript(transcript_path: Path, payload: Mapping[str, Any] | None) -> str | None:
		raw = str((payload or {}).get('conversationId') or (payload or {}).get('conversation_id') or '').strip()
		r: str | None = raw or None
		if None is r:
			for part in reversed(transcript_path.parts[:-1]):
				if 36 == len(part) and 4 == part.count('-') and all((c in '0123456789abcdefABCDEF-' for c in part)):
					r = part
					break
		return r
	# @used-by :meth:`IssueFirstPreToolEvaluator.__is_skippable_write_target()`
	# @used-by :meth:`IssueFirstPreToolEvaluator.__resolve_repo_rel()`
	@staticmethod
	def __find_git_repo_root(path: Path) -> Path | None:
		start = path if path.is_dir() else path.parent
		r: Path | None = None
		for anc in (start, *start.parents):
			if (anc / '.git').exists():
				r = anc
				break
		return r
	# @used-by :meth:`IssueFirstPreToolEvaluator.__resolve_target_tuple()`
	@classmethod
	def __resolve_repo_rel(cls, path: str | Path) -> tuple[Path, Path, str] | None:
		cand = HostPathNormalizer(path).normalize()
		try:
			full = cand.resolve()
		except OSError:
			full = cand
		repo_root = cls.__find_git_repo_root(full)
		r: tuple[Path, Path, str] | None = None
		if None is not repo_root:
			try:
				rel_posix = full.relative_to(repo_root).as_posix()
			except ValueError:
				rel_posix = None
			if None is not rel_posix and (not dfh_is_excluded_meta_rel(rel_posix)):
				r = (full, repo_root, rel_posix)
		return r
	# 2026-12-22 "Eliminate quadratic PreToolUse trace indexing via append-only journal and shared span reader": https://github.com/dmitry-ai/harness/issues/835
	# @used-by :meth:`IssueFirstPreToolEvaluator.resolve_target()`
	@classmethod
	def __resolve_target_tuple(cls, path: str | Path, repo_inits: Sequence[Mapping[str, Any]]) -> tuple[Path, Path, str, str | None, bool]:
		resolved = cls.__resolve_repo_rel(path)
		resolver = PendingRepoResolver(repo_inits) if repo_inits else None
		if None is not resolved:
			full, repo_root, rel_posix = resolved
			slug = EvidenceWorkspace.origin_repo_slug(repo_root) or (resolver.resolve_slug_for_existing_repo(repo_root) if None is not resolver else None)
			r = (full, repo_root, rel_posix, slug, RepoGate(repo_root).is_issue_tracked())
		elif None is not resolver:
			hit = resolver.resolve_pending_target(path)
			r = hit if None is not hit else (Path(), Path(), '', None, False)
		else:
			r = (Path(), Path(), '', None, False)
		return r
	# 2026-12-07 "Add ExecutionReceiptRepository and migrate Issue-First gate off command regexes": https://github.com/dmitry-ai/harness/issues/565
	# @used-by :meth:`IssueFirstPreToolEvaluator.extract_antigravity_events()`
	@staticmethod
	def __segment_receipt_meta(segment: Sequence[Mapping[str, Any]]) -> tuple[dict[int, str], bool]:
		step_ts: dict[int, str] = {}
		has_cmd = False
		for pos, row in enumerate(segment):
			if not isinstance(row, Mapping):
				continue
			step_idx = row.get('step_index') if isinstance(row.get('step_index'), int) else pos
			ts_val = row.get('created_at') or row.get('timestamp')
			if isinstance(ts_val, str) and ts_val.strip():
				step_ts[step_idx] = ts_val.strip()
			if not has_cmd and any((isinstance(c, dict) and c.get('name') in ('run_command', 'invoke_subagent') for c in (row.get('tool_calls') or ()))):
				has_cmd = True
		return (step_ts, has_cmd)
	# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops._append_oc_issue_first_shell()`
	# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops._build_oc_write_event()`
	# @used-by :func:`agent_tools.issue_first_gate.build_code_write_issue_first_event()`
	# @used-by :meth:`IssueFirstPreToolEvaluator.extract_antigravity_events()`
	# @used-by :meth:`test_df_harness_s11_wave2c_cov_tail.DfHarnessS11Wave2CCovTailTests.test_issue_build_write_event_parent_linked_urls_and_dense_range()`
	# @used-by :meth:`test_df_harness_s11_wave2c_issues.DfHarnessS11Wave2CIssuesTests.test_bg_scanner_recorder_and_issue_lib_helpers()`
	@classmethod
	def build_code_write_event(cls, step: int, raw_path: str | Path, *, cwd: Path | None=None, content: str | None=None, sub_step: int | None=None, cmd_outputs=None, subagent_id: str | None=None, repo_inits: Sequence[Mapping[str, Any]]=()) -> dict | None:
		from agent_tools.tdd.events import is_denied_write_output
		r: dict | None = None
		if not is_denied_write_output(cmd_outputs):
			cand = HostPathNormalizer(raw_path).normalize()
			full = cand.resolve() if cand.is_absolute() else (Path(cwd).resolve() / cand).resolve() if None is not cwd else cand.resolve()
			info = cls.resolve_target(full, content=content, repo_inits=repo_inits)
			if None is not info:
				r = {'kind': 'code_write', 'step': int(step), 'path': str(full), 'rel_path': info['rel_path'], 'repo_root': str(info['repo_root']), 'repo_slug': info['repo_slug'], 'classification': info['classification']}
				if None is not sub_step:
					r['sub_step'] = int(sub_step)
				if subagent_id:
					r['subagent_id'] = str(subagent_id)
		return r
	# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops._append_oc_issue_first_shell()`
	# @used-by :func:`agent_tools.issue_first_gate.build_issue_action_events()`
	# @used-by :meth:`Df.Harness.Issue.BgTaskRecorder.BgTaskRecorder.__record_seg_issues()`
	# @used-by :meth:`IssueFirstPreToolEvaluator.extract_antigravity_events()`
	# @used-by :meth:`test_df_harness_s11_wave2c_issues.DfHarnessS11Wave2CIssuesTests.test_bg_scanner_recorder_and_issue_lib_helpers()`
	@staticmethod
	def build_issue_action_events(step: int, cmd: str, outputs: list[str] | tuple[str, ...] | str, *, sub_step: int | None=None, subagent_id: str | None=None) -> list[dict]:
		r: list[dict] = []
		if dfh_is_df_issue_command_text(cmd):
			out_list = [outputs] if isinstance(outputs, str) else [str(o) for o in (outputs or ()) if o]
			for act in IssueActionExtractor(out_list).extract():
				ev: dict = {'kind': 'issue_action', 'step': int(step), 'action': act['action'], 'repo': act['repo'], 'number': int(act['number']), 'url': act['url'], 'state': act.get('state')}
				if isinstance(act.get('parent_number'), int) and (not isinstance(act.get('parent_number'), bool)):
					ev['parent_number'] = act['parent_number']
				if None is not sub_step:
					ev['sub_step'] = int(sub_step)
				if subagent_id:
					ev['subagent_id'] = str(subagent_id)
				r.append(ev)
		return r
	# 2026-12-12 "Unify pre-git-init target resolution across PreToolUse and IssueFirstEvaluator": https://github.com/dmitry-ai/harness/issues/682
	# 2026-12-12 "Support OpenCode sessions in Harness lifecycle and PreToolUse hooks": https://github.com/dmitry-ai/harness/issues/692
	# @used-by :meth:`IssueFirstPreToolEvaluator.evaluate()`
	def __evaluate_opencode(self, cmd_inits: list[dict]) -> str | None:
		r: str | None = None
		skip = self.__name not in ('edit_file', 'run_command', 'write_file') or ('run_command' == self.__name and (not cmd_inits) and (not shell_write_targets(str(self.__args.get('CommandLine') or ''), cwd=self.__cwd)))
		if not skip:
			from Df.Harness.lib.hook_opencode_pretool_ops import dfh_oc_extract_issue_first_events
			events, requests, parent_cid = dfh_oc_extract_issue_first_events(self.__payload, cwd=self.__cwd)
			active_inits = [ev for ev in events if 'repo_init' == ev.get('kind')] + cmd_inits
			pending = self.__collect_pending_targets(active_inits)
			eff_pay = {**self.__payload, 'parentConversationId': parent_cid} if parent_cid else self.__payload
			r = self.__evaluate_with_transcript(None, events, requests, pending, cmd_inits, inherit_payload=eff_pay) if cmd_inits or pending else None
		return r
	# 2026-12-22 "Eliminate quadratic PreToolUse trace indexing via append-only journal and shared span reader": https://github.com/dmitry-ai/harness/issues/835
	# @used-by :func:`agent_tools.issue_first_gate.evaluate_pre_tool_use_issue_first()`
	# @used-by :meth:`test_df_harness_s11_wave2c_cov_issues_b.DfHarnessS11Wave2CCovIssuesBTests.test_issue_first_pretool_evaluator_bg_scanner_and_var_match()`
	# @used-by :meth:`test_df_harness_s11_wave2c_issues.DfHarnessS11Wave2CIssuesTests.test_issue_first_evaluator_inheritor_and_pretool()`
	# @used-by :meth:`test_issue_first_initial_scaffold.IssueFirstInitialScaffoldTests.test_03_unborn_head_pretool_and_dirty_scanner_allow_only_root_scaffold()`
	# @used-by :meth:`test_issue_first_pre_tool_toctou.IssueFirstPreToolToctouTests.test_01_gh_repo_create_before_git_init_blocks_code_and_allows_scaffold()`
	# @used-by :meth:`test_issue_first_pre_tool_toctou.IssueFirstPreToolToctouTests.test_02_git_init_without_origin_resolves_pending_gh_repo_create()`
	# @used-by :meth:`test_issue_first_pre_tool_toctou.IssueFirstPreToolToctouTests.test_03_git_init_and_remote_add_blocked_after_earlier_unauthorized_code_write()`
	# @used-by :meth:`test_issue_first_pre_tool_toctou.IssueFirstPreToolToctouTests.test_04_pretool_and_post_turn_evaluator_roundtrip_parity()`
	# @used-by :meth:`test_issue_first_pre_tool_toctou.IssueFirstPreToolToctouTests.test_06_scoped_source_and_non_github_remote_do_not_false_positive()`
	# @used-by :meth:`test_issue_first_pre_tool_toctou.IssueFirstPreToolToctouTests.test_07_compound_init_scaffold_multiple_creates_and_source_dot()`
	# @used-by :meth:`test_opencode_pretool_hooks.OpenCodePreToolHooksTests.test_04_issue_first_pre_tool_opencode_blocks_allows_and_inherits_parent()`
	# @used-by :meth:`test_opencode_pretool_hooks.OpenCodePreToolHooksTests.test_07_r2_custom_db_worktree_cycle_handoff_o1_and_readonly_fastpath()`
	# @used-by :meth:`test_pretool_trace_o1_journal.PretoolTraceO1JournalTests.test_01_non_write_and_scratch_calls_open_transcript_zero_times()`
	# @used-by :meth:`test_pretool_trace_o1_journal.PretoolTraceO1JournalTests.test_05_linked_worktree_under_agent_dir_still_enforces_issue_first()`
	def evaluate(self) -> str | None:
		from Df.Harness.lib.hook_opencode_ops import dfh_is_opencode_payload
		cmd_inits = RepoInitExtractor(1, str(self.__args.get('CommandLine') or ''), (), cwd=self.__cwd, require_success=False).extract() if 'run_command' == self.__name else []
		t_raw = str(self.__payload.get('transcriptPath') or '').strip()
		r: str | None = None
		if not self.__can_skip_without_transcript(cmd_inits):
			if not t_raw and dfh_is_opencode_payload(self.__payload):
				r = self.__evaluate_opencode(cmd_inits)
			elif not t_raw:
				pending = self.__collect_pending_targets(cmd_inits)
				r = IssueFirstInheritor.missing_transcript_error(pending, self.__payload, self.__cwd) if pending else None
			else:
				events, requests = self.extract_antigravity_events(Path(t_raw), cwd=self.__cwd, payload=self.__payload, pending_repo_inits=cmd_inits)
				pending = self.__collect_pending_targets([ev for ev in events if 'repo_init' == ev.get('kind')] + cmd_inits)
				r = self.__evaluate_with_transcript(Path(t_raw), events, requests, pending, cmd_inits) if cmd_inits or pending else None
		return r
	# 2026-12-07 "Add ExecutionReceiptRepository and migrate Issue-First gate off command regexes": https://github.com/dmitry-ai/harness/issues/565
	# 2026-12-22 "Eliminate quadratic PreToolUse trace indexing via append-only journal and shared span reader": https://github.com/dmitry-ai/harness/issues/835
	# @used-by :func:`agent_tools.issue_first_gate.extract_antigravity_issue_first_events()`
	# @used-by :meth:`IssueFirstPreToolEvaluator.evaluate()`
	# @used-by :meth:`test_execution_receipts_issue_first.TestExecutionReceiptsIssueFirst.test_issue_fetcher_and_service_emit_receipts_and_satisfy_issue_first()`
	# @used-by :meth:`test_issue_first_pre_tool_toctou.IssueFirstPreToolToctouTests.test_04_pretool_and_post_turn_evaluator_roundtrip_parity()`
	# @used-by :meth:`test_pretool_trace_o1_journal.PretoolTraceO1JournalTests.test_02_cold_code_call_uses_shared_span_reader_append_journal_and_segment_cache()`
	@classmethod
	def extract_antigravity_events(cls, transcript_path: Path, *, cwd: Path | None=None, payload: Mapping[str, Any] | None=None, turn_key: str | None=None, turns_dir: Path | None=None, pending_repo_inits: Sequence[Mapping[str, Any]]=()) -> tuple[list[dict], list[dict]]:
		from agent_tools.trace_event_cache import load_transcript_rows_cached
		with TranscriptSpanReader.session():
			rows = load_transcript_rows_cached(transcript_path, cwd=cwd)
			if not rows:
				r: tuple[list[dict], list[dict]] = ([], [])
			else:
				segment, requests, start_ts = ActiveSegmentCache.select_antigravity_segment(transcript_path, rows)
				events = IssueFirstBgScanner(segment, cwd, cls.build_code_write_event, cls.build_issue_action_events, pending_repo_inits=pending_repo_inits).extract()
				step_ts, has_cmd = cls.__segment_receipt_meta(segment)
				cid = cls.__extract_cid_from_transcript(transcript_path, payload)
				eff_tk = turn_key or (str((payload or {}).get('turn_key') or (payload or {}).get('turnKey') or '').strip() or None)
				if has_cmd and (cid or eff_tk):
					from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
					receipts = ReceiptEventAdapter.load_issue_receipts(target_path=cwd, turns_dir=turns_dir, conversation_id=cid, turn_key=eff_tk, start_ts=start_ts)
					if receipts:
						events = ReceiptEventAdapter.merge_issue_first_events(events, receipts, step_timestamps=step_ts, has_run_command=has_cmd)
				r = (events, requests)
		return r
	# 2026-12-12 "Unify pre-git-init target resolution across PreToolUse and IssueFirstEvaluator": https://github.com/dmitry-ai/harness/issues/682
	# 2026-12-22 "Eliminate quadratic PreToolUse trace indexing via append-only journal and shared span reader": https://github.com/dmitry-ai/harness/issues/835
	# @used-by :func:`agent_tools.issue_first_gate.resolve_issue_first_target()`
	# @used-by :meth:`Df.Harness.Gate.TurnTelemetryRecorder.TurnTelemetryRecorder.__classify_write_target()`
	# @used-by :meth:`IssueFirstPreToolEvaluator.__collect_pending_targets()`
	# @used-by :meth:`IssueFirstPreToolEvaluator.__collect_write_target()`
	# @used-by :meth:`IssueFirstPreToolEvaluator.build_code_write_event()`
	@classmethod
	def resolve_target(cls, path: str | Path, *, content: str | None=None, repo_inits: Sequence[Mapping[str, Any]]=()) -> dict | None:
		full, repo_root, rel_posix, slug, tracked = cls.__resolve_target_tuple(path, repo_inits)
		r: dict | None = None
		if slug:
			cls_name = classify_code_path(full, content=content)
			if 'non_code' != cls_name or tracked:
				r = {'repo_root': repo_root, 'repo_slug': slug, 'rel_path': rel_posix, 'classification': cls_name}
		return r
