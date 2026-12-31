# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Callable
# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
# 2026-12-31
# "Convert TddPreToolGate shell checks to deferred AdvisoryBus hints":
# https://github.com/dmitry-ai/harness/issues/1528
from Df.Harness.Codec.PathUriCodec import PathUriCodec
from Df.Harness.Git.HostPathNormalizer import HostPathNormalizer
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
from Df.Harness.Tdd.CommandInspector import CommandInspector
from Df.Harness.Tdd.Evaluator import Evaluator
from Df.Harness.Tdd.Exemption import Exemption
from Df.Harness.Tdd.MechanicalExemption import MechanicalExemption
from Df.Harness.Tdd.RatchetGuard import RatchetGuard
from Df.Harness.Tdd.ServiceExempt import ServiceExempt
from Df.Harness.Tdd.SubstantiveTestChecker import SubstantiveTestChecker
from Df.Harness.Tdd.WorktreeScope import WorktreeScope
from agent_tools.shell_audit import _GITHUB_ISSUE_URL_RE, normalize_host_path
import difflib
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# @used-by :mod:`agent_tools.tdd.enforcement`
class Enforcement:
	# @used-by :func:`agent_tools.tdd.enforcement.evaluate_pre_tool_use_tdd()`
	# @used-by :meth:`Df.Harness.Gate.TddPreToolGate.TddPreToolGate.check()`
	# @used-by tests/201–220/220.py::T220::t2
	def __init__(self, *, event_extractor: Callable | None=None, diff_non_exec_fn: Callable | None=None) -> None:
		self.__event_extractor, self.__diff_non_exec_fn = (event_extractor, diff_non_exec_fn)
	# @used-by :func:`agent_tools.tdd.enforcement.evaluate_pre_tool_use_tdd()`
	# @used-by :meth:`Df.Harness.Gate.TddPreToolGate.TddPreToolGate.check()`
	# @used-by tests/201–220/220.py::T220::t2
	def evaluate_pre_tool_use(self, name: str, args: dict, payload: dict) -> str | None:
		r = None
		if not ServiceExempt().is_exempt(name, args, payload):
			# 2026-12-31
			# "Convert TddPreToolGate shell checks to deferred AdvisoryBus hints":
			# https://github.com/dmitry-ai/harness/issues/1528
			cwd = Enforcement.__normalize_cwd(str(payload.get('cwd') or '').strip())
			if name in ('write_file', 'edit_file'):
				r = self.__eval_pre_write(name, args, cwd, payload)
			elif 'run_command' == name:
				exec_cwd = Enforcement.__resolve_exec_cwd(args, cwd)
				r = self.__eval_pre_run_command(str(args.get('CommandLine') or ''), cwd, payload, exec_cwd=exec_cwd)
		return r
	# @used-by :meth:`Enforcement.__eval_pre_write()`
	def __eval_pre_code_write(self, name: str, args: dict, target_path: Path, cls: str, cwd: Path | None, payload: dict) -> str | None:
		scope = CodeClassifier.resolve_code_scope(target_path)
		scope_key = WorktreeScope.resolve_key(target_path, scope)
		if 'production' != cls:
			sc_state = self.__load_pre_tool_tdd_state(payload, cwd)['scopes'].get(scope_key) if target_path.is_file() else None
			# 2026-12-25 "Reject wildcard RATCHET-OK targets and closed-turn receipts in RatchetGuard": https://github.com/dmitry-ai/harness/issues/926
			r = Enforcement.__eval_pre_test_write(name, args, target_path, scope, cwd, sc_state, self.__diff_non_exec_fn, payload=payload)
		else:
			old_disk, new_text, _, _ = Enforcement.compute_edited_content(name, args, target_path)
			if Exemption.is_diff_exempt(target_path, old_disk, new_text, repo_root=scope, project_root=cwd or scope, non_exec_fn=self.__diff_non_exec_fn):
				r = None
			else:
				sc_state = self.__load_pre_tool_tdd_state(payload, cwd)['scopes'].get(scope_key)
				r = Enforcement.__eval_pre_prod_write(target_path, sc_state)
		return r
	# @used-by :meth:`Enforcement.evaluate_pre_tool_use()`
	def __eval_pre_run_command(self, cmd: str, cwd: Path | None, payload: dict, *, exec_cwd: Path | None=None) -> str | None:
		# 2026-12-31
		# "Convert TddPreToolGate shell checks to deferred AdvisoryBus hints":
		# https://github.com/dmitry-ai/harness/issues/1528
		target_cwd = exec_cwd or cwd
		prod_targets = CommandInspector.shell_code_write_targets(cmd, cwd=target_cwd)
		del_targets = CommandInspector.shell_test_delete_targets(cmd, cwd=target_cwd)
		if (not prod_targets) and (not del_targets):
			r = None
		else:
			prod_err = Enforcement.__eval_shell_prod_writes(prod_targets, cwd, self.__load_pre_tool_tdd_state(payload, cwd)) if prod_targets else None
			# 2026-12-25 "Reject wildcard RATCHET-OK targets and closed-turn receipts in RatchetGuard": https://github.com/dmitry-ai/harness/issues/926
			r = prod_err or (Enforcement.__eval_shell_test_deletes(del_targets, cwd, payload=payload) if del_targets else None)
		return r
	# @used-by :meth:`Enforcement.evaluate_pre_tool_use()`
	def __eval_pre_write(self, name: str, args: dict, cwd: Path | None, payload: dict) -> str | None:
		r = None
		raw_p = str(args.get('Path') or '').strip()
		if raw_p:
			cand = normalize_host_path(raw_p)
			target_path = cand.resolve() if cand.is_absolute() else ((cwd / cand).resolve() if cwd else cand.resolve())
			content_hint = args.get('Content') if 'write_file' == name and isinstance(args.get('Content'), str) else None
			cls = CodeClassifier(target_path, content=content_hint).classify()
			if 'non_code' != cls:
				r = self.__eval_pre_code_write(name, args, target_path, cls, cwd, payload)
		return r
	# 2026-12-07 "Add PytestReceiptPlugin, TDD/worktree receipts, and migrate remaining consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
	# 2026-12-12 "Support OpenCode sessions in Harness lifecycle and PreToolUse hooks": https://github.com/dmitry-ai/harness/issues/692
	# 2026-12-24 "Memoize WorktreeScope extraction and scope caches in PreToolUse TDD path": https://github.com/dmitry-ai/harness/issues/877
	# @used-by :meth:`Enforcement.__eval_pre_code_write()`
	# @used-by :meth:`Enforcement.__eval_pre_run_command()`
	def __load_pre_tool_tdd_state(self, payload: dict, cwd: Path | None) -> dict:
		t_raw = str(payload.get('transcriptPath') or '').strip()
		if t_raw and None is self.__event_extractor:
			from Df.Harness.Tdd.TddCheckpointProjection import TddCheckpointProjection
			r = TddCheckpointProjection.evaluate_pre_tool(Path(t_raw), cwd=cwd, payload=payload)
		else:
			if not t_raw:
				from Df.Harness.lib.hook_opencode_pretool_ops import dfh_oc_extract_tdd_events
				events = dfh_oc_extract_tdd_events(payload, cwd)
			else:
				from agent_tools.tdd.events import extract_antigravity_tdd_events
				events = self.__event_extractor(Path(t_raw), cwd=cwd, payload=payload) if self.__event_extractor is extract_antigravity_tdd_events else self.__event_extractor(Path(t_raw), cwd=cwd)
			r = Evaluator(events, require_final_full_green=False, project_root=cwd).evaluate()
		return r
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :meth:`Enforcement.__resolve_new_text()`
	@staticmethod
	def __apply_multi_edits(old_disk: str, edits: object) -> str | None:
		spans = Enforcement.__collect_edit_spans(old_disk, edits)
		r: str | None = None
		if None is not spans:
			spans.sort(key=lambda item: (item[0], item[1]))
			if all((spans[i - 1][1] <= spans[i][0] for i in range(1, len(spans)))):
				parts: list[str] = []
				pos = 0
				for start, end, repl in spans:
					parts.append(old_disk[pos:start])
					parts.append(repl)
					pos = end
				parts.append(old_disk[pos:])
				r = ''.join(parts)
		return r
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :meth:`Enforcement.__apply_multi_edits()`
	@staticmethod
	def __collect_edit_spans(old_disk: str, edits: object) -> list[tuple[int, int, str]] | None:
		spans: list[tuple[int, int, str]] | None = [] if isinstance(edits, (list, tuple)) and edits else None
		if None is not spans:
			for item in edits:
				tgt, repl = (item.get('Target'), item.get('Replacement')) if isinstance(item, dict) else (None, None)
				if not (isinstance(tgt, str) and tgt and isinstance(repl, str)):
					spans = None
					break
				pos, found = (0, False)
				while -1 != (idx := old_disk.find(tgt, pos)):
					spans.append((idx, idx + len(tgt), repl))
					pos, found = (idx + len(tgt), True)
				if not found:
					spans = None
					break
		return spans
	# @used-by :meth:`Enforcement.__verify_staged_test_file()`
	# @used-by :meth:`Enforcement.compute_edited_content()`
	@staticmethod
	def __diff_added_lines(old_text: str | None, new_text: str) -> tuple[list[str], set[int]]:
		old_lines = (old_text or '').splitlines()
		new_lines = new_text.splitlines()
		added_lines: list[str] = []
		added_nums: set[int] = set()
		for tag, _, _, j1, j2 in difflib.SequenceMatcher(None, old_lines, new_lines).get_opcodes():
			if tag in ('insert', 'replace'):
				for idx in range(j1, j2):
					added_lines.append(new_lines[idx])
					added_nums.add(idx + 1)
		return (added_lines, added_nums)
	# 2026-11-28 "Reset TDD cycle on variable worktree commits and support rebase conflict state": https://github.com/dmitry-ai/harness/issues/441
	# @used-by :meth:`Enforcement.__eval_pre_code_write()`
	@staticmethod
	def __eval_pre_prod_write(target_path: Path, sc_state: dict | None) -> str | None:
		if None is not sc_state and sc_state.get('state') in ('RED_VERIFIED', 'GREEN_IMPLEMENTING', 'REBASE_CONFLICT'):
			r = None
		elif None is not sc_state and 'TEST_WRITTEN' == sc_state.get('state'):
			r = f'EXEC-2 TDD-RED-GATE: Cannot write/edit production code "{target_path.name}" yet — test file(s) were edited, but no failing (RED) test run has been observed after the test edit. Run the test first and observe it fail before writing production code.'
		else:
			r = f'EXEC-2 TDD-RED-GATE: Cannot write/edit production code "{target_path.name}" before writing a failing test. Strict TDD applies to all code: write a behavioral test first, run it to observe failure (RED), and only then implement production code.'
		return r
	# 2026-12-25 "Reject wildcard RATCHET-OK targets and closed-turn receipts in RatchetGuard": https://github.com/dmitry-ai/harness/issues/926
	# @used-by :meth:`Enforcement.__eval_pre_code_write()`
	@staticmethod
	def __eval_pre_test_write(name: str, args: dict, target_path: Path, scope: Path, cwd: Path | None, sc_state: dict | None, diff_non_exec_fn: Callable | None=None, *, payload: dict | None=None) -> str | None:
		old_disk, new_text, added_lines, added_nums = Enforcement.compute_edited_content(name, args, target_path)
		if None is new_text or Exemption.is_diff_exempt(target_path, old_disk, new_text, repo_root=scope, project_root=cwd or scope, non_exec_fn=diff_non_exec_fn):
			r = None
		else:
			ok_sub, sub_err = SubstantiveTestChecker(target_path, new_text).check_content()
			if not ok_sub:
				r = f'EXEC-2 TDD-SUBSTANTIVE-TEST-GATE: {sub_err}'
			else:
				behav_errs = SubstantiveTestChecker.source_text_assertion_issues(target_path, added_lines, full_content=new_text, added_line_numbers=added_nums)
				if behav_errs:
					r = 'EXEC-2 TDD-BEHAVIORAL-GATE: ' + '; '.join(behav_errs[:3])
				else:
					rel_posix = Enforcement.__rel_posix_for_scope(target_path, scope)
					r = Enforcement.__eval_test_ratchet_and_fitting(rel_posix, scope, cwd, old_disk, new_text, sc_state, payload=payload)
		return r
	# @used-by :meth:`Enforcement.__eval_pre_run_command()`
	@staticmethod
	def __eval_shell_prod_writes(prod_targets: list[Path], cwd: Path | None, tdd_state: dict) -> str | None:
		r = None
		for target_p in prod_targets:
			scope = CodeClassifier.resolve_code_scope(target_p)
			sc_state = tdd_state['scopes'].get(WorktreeScope.resolve_key(target_p, scope))
			# 2026-11-28 "Reset TDD cycle on variable worktree commits and support rebase conflict state": https://github.com/dmitry-ai/harness/issues/441
			if (None is sc_state or sc_state.get('state') not in ('RED_VERIFIED', 'GREEN_IMPLEMENTING', 'REBASE_CONFLICT')) and (not MechanicalExemption.find_matching_recipes(scope, project_root=cwd or scope)):
				r = f'EXEC-2 TDD-RED-GATE: Shell command writes production code file "{target_p.name}" before a failing (RED) test was written and observed. Write a failing test first.'
				break
		return r
	# 2026-12-25 "Reject wildcard RATCHET-OK targets and closed-turn receipts in RatchetGuard": https://github.com/dmitry-ai/harness/issues/926
	# @used-by :meth:`Enforcement.__eval_pre_run_command()`
	@staticmethod
	def __eval_shell_test_deletes(del_targets: list[Path], cwd: Path | None, *, payload: dict | None=None) -> str | None:
		r = None
		for del_test in del_targets:
			scope = CodeClassifier.resolve_code_scope(del_test)
			rel_posix = Enforcement.__rel_posix_for_scope(del_test, scope)
			if None is not Enforcement.git_head_text(scope, rel_posix):
				approval = RatchetGuard.find_approval(rel_posix, repo_root=scope, project_root=cwd or scope, payload=payload)
				if None is approval:
					r = f'EXEC-2 TDD-RATCHET-GATE: Deleting tracked test file "{rel_posix}" via shell command is prohibited without audited RATCHET-OK approval.'
					break
		return r
	# 2026-12-25 "Reject wildcard RATCHET-OK targets and closed-turn receipts in RatchetGuard": https://github.com/dmitry-ai/harness/issues/926
	# @used-by :meth:`Enforcement.__eval_pre_test_write()`
	@staticmethod
	def __eval_test_ratchet_and_fitting(rel_posix: str, scope: Path, cwd: Path | None, old_disk: str | None, new_text: str, sc_state: dict | None, *, payload: dict | None=None) -> str | None:
		r = None
		issue_urls = Enforcement.active_turn_issue_urls(new_text, old_disk)
		approval = RatchetGuard.find_approval(rel_posix, repo_root=scope, project_root=cwd or scope, issue_urls=issue_urls, payload=payload)
		head_text = Enforcement.git_head_text(scope, rel_posix)
		if None is not head_text:
			r_errs = RatchetGuard(rel_posix, head_text, new_text, approval=approval).check()
			if r_errs:
				r = 'EXEC-2 TDD-RATCHET-GATE: ' + '; '.join(r_errs[:3])
		if None is r and None is not old_disk and None is not sc_state and 'GREEN_IMPLEMENTING' == sc_state.get('state'):
			fit_errs = RatchetGuard(rel_posix, old_disk, new_text, approval=approval).check()
			if fit_errs:
				r = 'EXEC-2 TDD-ANTI-FITTING-GATE: Production code was already edited in this cycle; do not weaken or rewrite test assertions to fit the code! ' + '; '.join(fit_errs[:2])
		return r
	# 2026-12-31
	# "Convert TddPreToolGate shell checks to deferred AdvisoryBus hints":
	# https://github.com/dmitry-ai/harness/issues/1528
	# @used-by :meth:`Enforcement.__resolve_exec_cwd()`
	# @used-by :meth:`Enforcement.evaluate_pre_tool_use()`
	@staticmethod
	def __normalize_cwd(raw: str, fallback: Path | None=None) -> Path | None:
		r = fallback
		val = str(raw or '').strip().strip('"\'')
		if val:
			uri_p = PathUriCodec.local_uri_to_path(val) if val.lower().startswith('file:') else None
			cand = uri_p if None is not uri_p else HostPathNormalizer(val).normalize()
			r = cand.resolve() if cand.is_absolute() else ((fallback / cand).resolve() if None is not fallback else cand.resolve())
		return r
	# @used-by :meth:`Enforcement.__eval_pre_test_write()`
	# @used-by :meth:`Enforcement.__eval_shell_test_deletes()`
	@staticmethod
	def __rel_posix_for_scope(target_path: Path, scope: Path) -> str:
		try:
			r = target_path.relative_to(scope).as_posix()
		except ValueError:
			r = target_path.name
		return r
	# 2026-12-31
	# "Convert TddPreToolGate shell checks to deferred AdvisoryBus hints":
	# https://github.com/dmitry-ai/harness/issues/1528
	# @used-by :meth:`Enforcement.evaluate_pre_tool_use()`
	@staticmethod
	def __resolve_exec_cwd(args: dict, fallback: Path | None) -> Path | None:
		raw = next((str(args[k]).strip() for k in ('Cwd', 'DirectoryPath', 'cwd', 'workdir') if isinstance(args.get(k), str) and args[k].strip()), '')
		return Enforcement.__normalize_cwd(raw, fallback) if raw else fallback
	# @used-by :meth:`Enforcement.compute_edited_content()`
	@staticmethod
	def __resolve_new_text(name: str, args: dict, old_disk: str | None) -> str | None:
		r = None
		if 'write_file' == name:
			cand = args.get('Content')
			r = cand if isinstance(cand, str) else None
		elif 'edit_file' == name and None is not old_disk:
			# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
			edits = args.get('Edits')
			if edits or (None is not edits and None is args.get('Target')):
				r = Enforcement.__apply_multi_edits(old_disk, edits)
			else:
				target_str, repl_str = (args.get('Target'), args.get('Replacement'))
				if isinstance(target_str, str) and target_str and isinstance(repl_str, str) and target_str in old_disk:
					r = old_disk.replace(target_str, repl_str)
		return r
	# @used-by :meth:`Enforcement.verify_staged_diff()`
	@staticmethod
	def __staged_entry_texts(repo: Path, rel: str, use_index: bool, issue_urls: list[str]) -> tuple[Path, str | None, str | None, str]:
		fpath = repo / rel
		head_text = Enforcement.git_head_text(repo, rel)
		disk_text = Enforcement.git_index_text(repo, rel) if use_index else (fpath.read_text(encoding='utf-8', errors='replace') if fpath.is_file() else None)
		if None is disk_text:
			cls = CodeClassifier(fpath, content=head_text).classify()
		else:
			cls = CodeClassifier(fpath, content=disk_text).classify()
			for u in _GITHUB_ISSUE_URL_RE.findall(disk_text):
				if u not in issue_urls:
					issue_urls.append(u)
		return (fpath, head_text, disk_text, cls)
	# @used-by :meth:`Enforcement.verify_staged_diff()`
	@staticmethod
	def __verify_staged_test_file(repo: Path, rel: str, fpath: Path, head_text: str | None, disk_text: str | None, project_root: Path | None, issue_urls: list[str], diff_non_exec_fn: Callable | None=None) -> list[str]:
		r: list[str] = []
		exempt = None is not head_text and None is not disk_text and Exemption.is_diff_exempt(fpath, head_text, disk_text, repo_root=repo, project_root=project_root or repo, non_exec_fn=diff_non_exec_fn)
		if (not exempt) and None is not disk_text:
			ok_sub, sub_err = SubstantiveTestChecker(fpath, disk_text).check_content()
			if not ok_sub:
				r.append(f'EXEC-2 TDD-SUBSTANTIVE-TEST-GATE: {sub_err}')
			added_lines, added_nums = Enforcement.__diff_added_lines(head_text, disk_text)
			for b_err in SubstantiveTestChecker.source_text_assertion_issues(fpath, added_lines, full_content=disk_text, added_line_numbers=added_nums):
				r.append(f'EXEC-2 TDD-BEHAVIORAL-GATE: {b_err}')
		if (not exempt) and None is not head_text:
			approval = RatchetGuard.find_approval(rel, repo_root=repo, project_root=project_root or repo, issue_urls=issue_urls)
			for r_err in RatchetGuard(rel, head_text, disk_text, approval=approval).check():
				r.append(f'EXEC-2 {r_err}')
		return r
	# @used-by :func:`agent_tools.tdd.enforcement._active_turn_issue_urls()`
	# @used-by :meth:`Enforcement.__eval_test_ratchet_and_fitting()`
	@staticmethod
	def active_turn_issue_urls(new_text: str | None, old_text: str | None) -> list[str]:
		r: list[str] = []
		for blob in (new_text or '', old_text or ''):
			for u in _GITHUB_ISSUE_URL_RE.findall(blob):
				if u not in r:
					r.append(u)
		return r
	# @used-by :func:`agent_tools.tdd.enforcement._compute_edited_content()`
	# @used-by :meth:`Df.Harness.Aspect.Observers.PreToolReceiptObserver.PreToolReceiptObserver.__record_worktree_edit()`
	# @used-by :meth:`Df.Harness.Gate.CodeSizePreToolGate.CodeSizePreToolGate.check()`
	# @used-by :meth:`Df.Harness.Gate.CodeStylePreToolGate.CodeStylePreToolGate.check()`
	# @used-by :meth:`Df.Harness.Gate.IssueCommentPreToolGate.IssueCommentPreToolGate.__eval_resolved()`
	# @used-by :meth:`Df.Harness.Gate.PreToolPostAllowRecorder.PreToolPostAllowRecorder.__record_worktree_edit()`
	# @used-by :meth:`Df.Harness.Gate.SubprocessHygienePreToolGate.SubprocessHygienePreToolGate.__check_write()`
	# @used-by :meth:`Df.Harness.Gate.XrefPreToolGate.XrefPreToolGate.check()`
	# @used-by :meth:`Enforcement.__eval_pre_code_write()`
	# @used-by :meth:`Enforcement.__eval_pre_test_write()`
	# @used-by tests/21–40/21.py::T21::t12
	@staticmethod
	def compute_edited_content(name: str, args: dict, target_path: Path) -> tuple[str | None, str | None, list[str], set[int]]:
		old_disk = target_path.read_text(encoding='utf-8', errors='replace') if target_path.is_file() else None
		new_text = Enforcement.__resolve_new_text(name, args, old_disk)
		if None is new_text:
			r = (old_disk, None, [], set())
		else:
			added_lines, added_nums = Enforcement.__diff_added_lines(old_disk, new_text)
			r = (old_disk, new_text, added_lines, added_nums)
		return r
	# @used-by :func:`agent_tools.tdd.enforcement._git_head_text()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.ComposerVersionDigitsCheck.ComposerVersionDigitsCheck.__read_baseline()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.ForeignVendorPatchCheck.ForeignVendorPatchCheck.__is_comment_only_whitelisted()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.ForeignVendorPatchCheck.ForeignVendorPatchCheck.__read_gitignore_baseline()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.VendorPatchHygieneCheck.VendorPatchHygieneCheck.__read_head_text()`
	# @used-by :meth:`Df.Harness.Arch.ImpactManifestBuilder.ImpactManifestBuilder.__breaking_changes()`
	# @used-by :meth:`Df.Harness.Arch.PreflightSourceGuards.PreflightSourceGuards.resolve_base()`
	# @used-by :meth:`Df.Harness.Gate.CodeSizePreToolGate.CodeSizePreToolGate.check()`
	# @used-by :meth:`Df.Harness.Gate.CodeSizeStagedGate.CodeSizeStagedGate.verify()`
	# @used-by :meth:`Df.Harness.Gate.CodeStylePreToolGate.CodeStylePreToolGate.__check_python()`
	# @used-by :meth:`Df.Harness.Gate.CodeStyleStagedGate.CodeStyleStagedGate.verify()`
	# @used-by :meth:`Df.Harness.Gate.CommandRegexBanPreToolGate.CommandRegexBanPreToolGate.__evaluate_inline_py()`
	# @used-by :meth:`Df.Harness.Gate.CommandRegexBanPreToolGate.CommandRegexBanPreToolGate.__evaluate_jsonl()`
	# @used-by :meth:`Df.Harness.Gate.CommandRegexBanPreToolGate.CommandRegexBanPreToolGate.__evaluate_nl()`
	# @used-by :meth:`Df.Harness.Gate.IssueCommentPreToolGate.IssueCommentPreToolGate.__resolve_baseline()`
	# @used-by :meth:`Df.Harness.Gate.IssueCommentStagedGate.IssueCommentStagedGate.verify()`
	# @used-by :meth:`Df.Harness.Gate.NonPyCodeStyleSpecification.NonPyCodeStyleSpecification.__git_head_resolver()`
	# @used-by :meth:`Df.Harness.Gate.PythonIntegrity.PythonIntegrity.verify_touched()`
	# @used-by :meth:`Df.Harness.Gate.RuleSemanticRatchet.RuleSemanticRatchet.__read_target_head()`
	# @used-by :meth:`Df.Harness.Gate.RuleSemanticRatchet.RuleSemanticRatchet.evaluate_staged()`
	# @used-by :meth:`Df.Harness.Gate.RulesAuditor.RulesAuditor.__resolve_ratchet_baseline()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__eval_text_file()`
	# @used-by :meth:`Df.Harness.Gate.SubprocessHygienePreToolGate.SubprocessHygienePreToolGate.__check_write()`
	# @used-by :meth:`Df.Harness.Gate.SubprocessHygieneStagedGate.SubprocessHygieneStagedGate.verify()`
	# @used-by :meth:`Df.Harness.Gate.XrefPreToolGate.XrefPreToolGate.check()`
	# @used-by :meth:`Df.Harness.Gate.XrefStagedGate.XrefStagedGate.verify()`
	# @used-by :meth:`Enforcement.__eval_shell_test_deletes()`
	# @used-by :meth:`Enforcement.__eval_test_ratchet_and_fitting()`
	# @used-by :meth:`Enforcement.__staged_entry_texts()`
	# @used-by tests/1–20/6.py::T6::t2
	@staticmethod
	def git_head_text(repo_root: Path, rel_posix: str) -> str | None:
		# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
		return GitBatchBlobReader.read_cached_head(repo_root, rel_posix)
	# @used-by :func:`agent_tools.tdd.enforcement._git_index_text()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.VendorPatchHygieneCheck.VendorPatchHygieneCheck.__read_gitignore_text()`
	# @used-by :meth:`Df.Harness.Gate.CodeSizeStagedGate.CodeSizeStagedGate.verify()`
	# @used-by :meth:`Df.Harness.Gate.CodeStyleStagedGate.CodeStyleStagedGate.__read_staged_text()`
	# @used-by :meth:`Df.Harness.Gate.CommandRegexBanSpecification.CommandRegexBanSpecification.__read_target_text()`
	# @used-by :meth:`Df.Harness.Gate.GatePolicyInvariantSpecification.GatePolicyInvariantSpecification.verify_staged()`
	# @used-by :meth:`Df.Harness.Gate.HookManifestOverlapSpecification.HookManifestOverlapSpecification.__read_repo_text()`
	# @used-by :meth:`Df.Harness.Gate.HookStartupBudgetSpecification.HookStartupBudgetSpecification.__read_target_text()`
	# @used-by :meth:`Df.Harness.Gate.IssueCommentStagedGate.IssueCommentStagedGate.verify()`
	# @used-by :meth:`Df.Harness.Gate.RuleSemanticRatchet.RuleSemanticRatchet.__read_target_current()`
	# @used-by :meth:`Df.Harness.Gate.RulesAuditor.RulesAuditor.__read_staged_overrides()`
	# @used-by :meth:`Df.Harness.Gate.RulesAuditor.RulesAuditor.verify_staged_semantic_ratchet()`
	# @used-by :meth:`Df.Harness.Gate.SingleCodecAstVisitor.SingleCodecAstVisitor.__read_target_text()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__read_staged_text()`
	# @used-by :meth:`Df.Harness.Gate.SubprocessHygieneStagedGate.SubprocessHygieneStagedGate.verify()`
	# @used-by :meth:`Df.Harness.Gate.TurnBeginCommandSpecification.TurnBeginCommandSpecification.__read_target_text()`
	# @used-by :meth:`Df.Harness.Gate.XrefStagedGate.XrefStagedGate.__staged_overrides()`
	# @used-by :meth:`Enforcement.__staged_entry_texts()`
	# @used-by tests/1–20/6.py::T6::t2
	@staticmethod
	def git_index_text(repo_root: Path, rel_posix: str) -> str | None:
		# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
		return GitBatchBlobReader.read_cached_index(repo_root, rel_posix)
	# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
	# @used-by :meth:`Df.Harness.Gate.PythonIntegrity.PythonIntegrity.verify_touched()`
	# @used-by :meth:`Df.Harness.Gate.RuleSemanticRatchet.RuleSemanticRatchet.__prewarm_targets()`
	# @used-by :meth:`Df.Harness.Gate.RuleSemanticRatchet.RuleSemanticRatchet.evaluate_staged()`
	# @used-by :meth:`Df.Harness.Gate.RulesAuditor.RulesAuditor.verify_staged_semantic_ratchet()`
	# @used-by :meth:`Enforcement.verify_staged_diff()`
	# @used-by tests/1–20/6.py::T6::t2
	@staticmethod
	def prewarm_staged(repo_root: Path, staged_paths: list[str], *, use_index: bool=True) -> None:
		GitBatchBlobReader.prewarm_staged(repo_root, staged_paths, use_index=use_index)
	# @used-by :func:`agent_tools.tdd.enforcement.verify_staged_tdd_diff()`
	@staticmethod
	def verify_staged_diff(repo_root: Path, staged_paths: list[str], *, message: str | None=None, project_root: Path | None=None, use_index: bool=False, diff_non_exec_fn: Callable | None=None) -> list[str]:
		repo, r, staged_prod, staged_tests = (Path(repo_root).resolve(), [], [], [])
		# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
		Enforcement.prewarm_staged(repo, staged_paths or [], use_index=use_index)
		issue_urls = list(_GITHUB_ISSUE_URL_RE.findall(message)) if message else []
		for rel in staged_paths or ():
			fpath, head_text, disk_text, cls = Enforcement.__staged_entry_texts(repo, rel, use_index, issue_urls)
			if 'production' == cls and None is not disk_text:
				if not Exemption.is_diff_exempt(fpath, head_text, disk_text, repo_root=repo, message=message, project_root=project_root, non_exec_fn=diff_non_exec_fn):
					staged_prod.append(rel)
			elif 'test' == cls:
				if None is not disk_text:
					staged_tests.append(rel)
				r.extend(Enforcement.__verify_staged_test_file(repo, rel, fpath, head_text, disk_text, project_root, issue_urls, diff_non_exec_fn))
		if staged_prod and (not staged_tests):
			joined = ', '.join(staged_prod[:5])
			r.append(f'EXEC-2 TDD-COMMIT-GATE: Staged commit modifies production code ({joined}) without staging any test file. Strict TDD requires writing failing behavioral tests alongside all code changes.')
		return r
	# 2026-12-14 "Enforce TDD land parity and verified worktree_land receipts in WorktreeLander": https://github.com/dmitry-ai/harness/issues/741
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__inspect_commits()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__preflight()`
	@staticmethod
	def verify_worktree_land_parity(main_repo: Path, wt_path: Path, *, project_root: Path | None=None, target_branch: str='main', env: dict[str, str] | None=None) -> dict:
		from Df.Harness.Tdd.WorktreeLandParityChecker import WorktreeLandParityChecker
		return WorktreeLandParityChecker(main_repo, wt_path, project_root=project_root, target_branch=target_branch, env=env).verify()
