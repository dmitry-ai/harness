# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
from Df.Harness.Command.ShellWriteTargetInspector import ShellWriteTargetInspector
from Df.Harness.Git.HostPathNormalizer import HostPathNormalizer
from Df.Harness.Git.IssueActionExtractor import IssueActionExtractor
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
from Df.Harness.Issue.IssueFirstEvaluator import IssueFirstEvaluator
from Df.Harness.Issue.IssueFirstInheritor import IssueFirstInheritor
from Df.Harness.Issue.PendingRepoResolver import PendingRepoResolver
from Df.Harness.Issue.RepoInitExtractor import RepoInitExtractor
from Df.Harness.lib.issue import dfh_is_df_issue_command_text, dfh_is_excluded_meta_rel
from agent_tools.tdd_gate import classify_code_path
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class IssueFirstPreToolEvaluator:
	# @used-by :func:`agent_tools.issue_first_gate.evaluate_pre_tool_use_issue_first()`
	# @used-by tests/61–80/62.py::T62::t13
	# @used-by tests/61–80/62.py::T62::t18
	# @used-by tests/61–80/62.py::T62::t7
	# @used-by tests/61–80/62.py::T62::t8
	# @used-by tests/61–80/62.py::T62::t9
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
			# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
			cmd = str(self.__args.get('CommandLine') or '')
			r = (not cmd_inits) and (not ShellWriteTargetInspector.concrete_write_targets(cmd, cwd=self.__cwd)) and (not ShellWriteTargetInspector.unresolved_dynamic_write_targets(cmd, cwd=self.__cwd)) and (not ShellWriteTargetInspector.magento_pull_snapshot_targets(cmd, cwd=self.__cwd))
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
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`IssueFirstPreToolEvaluator.__collect_pending_targets()`
	def __collect_extra_run_targets(self, cmd: str, repo_inits: Sequence[Mapping[str, Any]]) -> list[tuple[Path, dict]]:
		r: list[tuple[Path, dict]] = []
		for ev in repo_inits:
			if 'git_dir_copy' == ev.get('action') and ev.get('repo_slug') and ev.get('repo_root'):
				rr = Path(str(ev['repo_root'])).resolve()
				r.append((rr / '.git', {'repo_root': rr, 'repo_slug': str(ev['repo_slug']), 'rel_path': '.git', 'classification': 'production'}))
		for store_root in ShellWriteTargetInspector.magento_pull_snapshot_targets(cmd, cwd=self.__cwd):
			rr = self.__find_git_repo_root(store_root) or store_root
			slug = EvidenceWorkspace.origin_repo_slug(rr)
			if slug:
				r.append((store_root, {'repo_root': rr, 'repo_slug': slug, 'rel_path': 'magento-sync:pull-snapshot', 'classification': 'production'}))
		return r
	# @used-by :meth:`IssueFirstPreToolEvaluator.__evaluate_opencode()`
	# @used-by :meth:`IssueFirstPreToolEvaluator.__evaluate_with_payload()`
	def __collect_pending_targets(self, repo_inits: Sequence[Mapping[str, Any]]=(), *, cmd_inits: Sequence[Mapping[str, Any]]=()) -> list[tuple[Path, dict]]:
		r: list[tuple[Path, dict]] = []
		if self.__name in ('write_file', 'edit_file'):
			pair = self.__collect_write_target(repo_inits)
			if None is not pair:
				r.append(pair)
		elif 'run_command' == self.__name:
			# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
			cmd = str(self.__args.get('CommandLine') or '')
			for wt in ShellWriteTargetInspector.concrete_write_targets(cmd, cwd=self.__cwd):
				info = self.resolve_target(wt, repo_inits=repo_inits)
				if None is not info:
					r.append((wt, info))
			r.extend(self.__collect_extra_run_targets(cmd, cmd_inits))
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
	# @used-by :meth:`IssueFirstPreToolEvaluator.__evaluate_with_payload()`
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
	# @used-by :meth:`IssueFirstPreToolEvaluator.__collect_extra_run_targets()`
	# @used-by :meth:`IssueFirstPreToolEvaluator.__has_governed_project_repo()`
	# @used-by :meth:`IssueFirstPreToolEvaluator.__is_governed_dynamic_target()`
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
	# 2026-12-25 "Skip RepoGate.is_issue_tracked when origin slug is absent in IssueFirstPreToolEvaluator": https://github.com/dmitry-ai/harness/issues/927
	# @used-by :meth:`IssueFirstPreToolEvaluator.resolve_target()`
	@classmethod
	def __resolve_target_tuple(cls, path: str | Path, repo_inits: Sequence[Mapping[str, Any]]) -> tuple[Path, Path, str, str | None, bool]:
		resolved = cls.__resolve_repo_rel(path)
		resolver = PendingRepoResolver(repo_inits) if repo_inits else None
		if None is not resolved:
			full, repo_root, rel_posix = resolved
			slug = EvidenceWorkspace.origin_repo_slug(repo_root) or (resolver.resolve_slug_for_existing_repo(repo_root) if None is not resolver else None)
			r = (full, repo_root, rel_posix, slug, RepoGate(repo_root).is_issue_tracked() if slug else False)
		elif None is not resolver:
			hit = resolver.resolve_pending_target(path)
			r = hit if None is not hit else (Path(), Path(), '', None, False)
		else:
			r = (Path(), Path(), '', None, False)
		return r
	# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops._append_oc_issue_first_shell()`
	# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops._build_oc_write_event()`
	# @used-by :func:`agent_tools.issue_first_gate.build_code_write_issue_first_event()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstCheckpointStore.IssueFirstCheckpointStore.__run_fast_tail()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstCheckpointStore.IssueFirstCheckpointStore.__run_segment()`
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
	# @used-by :meth:`Df.Harness.Issue.IssueFirstCheckpointStore.IssueFirstCheckpointStore.__run_fast_tail()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstCheckpointStore.IssueFirstCheckpointStore.__run_segment()`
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
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`IssueFirstPreToolEvaluator.__is_governed_dynamic_target()`
	def __has_governed_project_repo(self, probe: Path) -> bool:
		proj = next((anc for anc in (probe, *probe.parents) if (anc / '\ua616').is_dir() or (anc / '_/\ua616').is_dir()), None)
		r = False
		if None is not proj:
			rel = probe.relative_to(proj).as_posix()
			if not (rel and '.' != rel and dfh_is_excluded_meta_rel(rel)):
				store = ShellWriteTargetInspector.resolve_project_store(proj)
				cands = [*([] if None is store else [store]), proj / 'store', proj / '\u2c0f/\u227b/\u2655/\u26ef']
				r = any((None is not (rr := self.__find_git_repo_root(c)) and bool(EvidenceWorkspace.origin_repo_slug(rr)) for c in cands if c.exists()))
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`IssueFirstPreToolEvaluator.__unresolved_dynamic_write_error()`
	def __is_governed_dynamic_target(self, raw_tok: str, cmd_inits: Sequence[Mapping[str, Any]]) -> bool:
		probe = ShellWriteTargetInspector.dynamic_probe_path(raw_tok, cwd=self.__cwd)
		r = False
		if None is not probe:
			repo_root = self.__find_git_repo_root(probe)
			if None is not repo_root:
				try:
					rel = probe.relative_to(repo_root).as_posix()
				except ValueError:
					rel = ''
				r = (not (rel and '.' != rel and dfh_is_excluded_meta_rel(rel))) and bool(EvidenceWorkspace.origin_repo_slug(repo_root))
			elif cmd_inits and None is not PendingRepoResolver(cmd_inits).resolve_pending_target(probe / '__dyn__'):
				r = True
			else:
				r = self.__has_governed_project_repo(probe)
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`IssueFirstPreToolEvaluator.evaluate()`
	def __unresolved_dynamic_write_error(self, cmd_inits: Sequence[Mapping[str, Any]]) -> str | None:
		r: str | None = None
		if 'run_command' == self.__name:
			cmd = str(self.__args.get('CommandLine') or '')
			dyn = ShellWriteTargetInspector.unresolved_dynamic_write_targets(cmd, cwd=self.__cwd)
			gov = dyn if ShellWriteTargetInspector.has_unresolved_magento_pull_snapshot(cmd) else [tok for tok in dyn if self.__is_governed_dynamic_target(tok, cmd_inits)]
			if gov:
				joined = ', '.join(gov[:3])
				r = f'EXEC-5 ISSUE-FIRST-GATE: Shell write command contains unresolved dynamic path token(s) ({joined}); pass literal paths or use write_file/edit_file before execution.'
		return r
	# 2026-12-12 "Unify pre-git-init target resolution across PreToolUse and IssueFirstEvaluator": https://github.com/dmitry-ai/harness/issues/682
	# 2026-12-12 "Support OpenCode sessions in Harness lifecycle and PreToolUse hooks": https://github.com/dmitry-ai/harness/issues/692
	# @used-by :meth:`IssueFirstPreToolEvaluator.__evaluate_with_payload()`
	def __evaluate_opencode(self, cmd_inits: list[dict]) -> str | None:
		# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
		from Df.Harness.lib.hook_opencode_pretool_ops import dfh_oc_extract_issue_first_events
		events, requests, parent_cid = dfh_oc_extract_issue_first_events(self.__payload, cwd=self.__cwd)
		active_inits = [ev for ev in events if 'repo_init' == ev.get('kind')] + cmd_inits
		pending = self.__collect_pending_targets(active_inits, cmd_inits=cmd_inits)
		eff_pay = {**self.__payload, 'parentConversationId': parent_cid} if parent_cid else self.__payload
		return self.__evaluate_with_transcript(None, events, requests, pending, cmd_inits, inherit_payload=eff_pay) if cmd_inits or pending else None
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`IssueFirstPreToolEvaluator.evaluate()`
	def __evaluate_with_payload(self, cmd_inits: list[dict]) -> str | None:
		from Df.Harness.lib.hook_opencode_ops import dfh_is_opencode_payload
		t_raw = str(self.__payload.get('transcriptPath') or '').strip()
		if not t_raw and dfh_is_opencode_payload(self.__payload):
			r = self.__evaluate_opencode(cmd_inits)
		elif not t_raw:
			pending = self.__collect_pending_targets(cmd_inits, cmd_inits=cmd_inits)
			r = IssueFirstInheritor.missing_transcript_error(pending, self.__payload, self.__cwd) if pending else None
		else:
			events, requests = self.extract_antigravity_events(Path(t_raw), cwd=self.__cwd, payload=self.__payload, pending_repo_inits=cmd_inits)
			pending = self.__collect_pending_targets([ev for ev in events if 'repo_init' == ev.get('kind')] + cmd_inits, cmd_inits=cmd_inits)
			r = self.__evaluate_with_transcript(Path(t_raw), events, requests, pending, cmd_inits) if cmd_inits or pending else None
		return r
	# 2026-12-22 "Eliminate quadratic PreToolUse trace indexing via append-only journal and shared span reader": https://github.com/dmitry-ai/harness/issues/835
	# @used-by :func:`agent_tools.issue_first_gate.evaluate_pre_tool_use_issue_first()`
	# @used-by tests/61–80/62.py::T62::t13
	# @used-by tests/61–80/62.py::T62::t18
	# @used-by tests/61–80/62.py::T62::t7
	# @used-by tests/61–80/62.py::T62::t8
	# @used-by tests/61–80/62.py::T62::t9
	def evaluate(self) -> str | None:
		cmd_inits = RepoInitExtractor(1, str(self.__args.get('CommandLine') or ''), (), cwd=self.__cwd, require_success=False).extract() if 'run_command' == self.__name else []
		r: str | None = None
		if not self.__can_skip_without_transcript(cmd_inits):
			# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
			r = self.__unresolved_dynamic_write_error(cmd_inits)
			if None is r:
				r = self.__evaluate_with_payload(cmd_inits)
		return r
	# 2026-12-07 "Add ExecutionReceiptRepository and migrate Issue-First gate off command regexes": https://github.com/dmitry-ai/harness/issues/565
	# 2026-12-22 "Eliminate quadratic PreToolUse trace indexing via append-only journal and shared span reader": https://github.com/dmitry-ai/harness/issues/835
	# @used-by :func:`agent_tools.issue_first_gate.extract_antigravity_issue_first_events()`
	# @used-by :meth:`IssueFirstPreToolEvaluator.__evaluate_with_payload()`
	@classmethod
	def extract_antigravity_events(cls, transcript_path: Path, *, cwd: Path | None=None, payload: Mapping[str, Any] | None=None, turn_key: str | None=None, turns_dir: Path | None=None, pending_repo_inits: Sequence[Mapping[str, Any]]=()) -> tuple[list[dict], list[dict]]:
		# 2026-12-24 "Memoize WorktreeScope extraction and scope caches in PreToolUse TDD path": https://github.com/dmitry-ai/harness/issues/877
		from Df.Harness.Issue.IssueFirstCheckpointStore import IssueFirstCheckpointStore
		return IssueFirstCheckpointStore.extract_incremental(transcript_path, cwd=cwd, payload=payload, turn_key=turn_key, turns_dir=turns_dir, pending_repo_inits=pending_repo_inits)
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
