# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache
from pathlib import Path
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Command.ShellLexer import ShellLexer
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
from agent_tools.shell_audit import normalize_host_path
import re
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# 2026-12-07 "Implement PytestReceiptPlugin and migrate remaining command consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
# @used-by :mod:`agent_tools.tdd.worktree_scope`
class WorktreeScope:
	__RUNNER_SCRIPT_NAMES = frozenset({'df_github_issue.py', 'harness.py', 'safe_commit.py', 'upwork_project.py'})
	# 2026-12-24 "Memoize WorktreeScope extraction and scope caches in PreToolUse TDD path": https://github.com/dmitry-ai/harness/issues/877
	__SCOPED_SPLIT_CACHE: ContextVar[dict[str, tuple[Path, str | None]] | None] = ContextVar('df_worktree_scope_split_cache', default=None)
	__WT_KEY_SEP = '::wt:'
	# 2026-11-28 "Reset TDD cycle on variable worktree commits and support rebase conflict state": https://github.com/dmitry-ai/harness/issues/441
	# @used-by :meth:`WorktreeScope.scope_matches_commit()`
	@staticmethod
	def __commit_worktree_id(commit_scope: str | None, event: dict | None) -> str | None:
		r = WorktreeScope.extract_worktree_scope_id(commit_scope)
		if None is r and isinstance(event, dict):
			r = WorktreeScope.extract_worktree_scope_id(event.get('cwd'))
			if None is r:
				raw_cmd = str(event.get('cmd') or '')
				r = WorktreeScope.__first_git_flag_wt(WorktreeScope.expand_ps_var_paths(raw_cmd))
				if None is r:
					wts = WorktreeScope.__extract_cmd_worktree_ids(raw_cmd)
					r = next(iter(wts)) if 1 == len(wts) else None
		return r
	# 2026-11-27 "Extract worktree scope IDs from shell command paths in WorktreeScope": https://github.com/dmitry-ai/harness/issues/397
	# 2026-12-24 "Memoize WorktreeScope extraction and scope caches in PreToolUse TDD path": https://github.com/dmitry-ai/harness/issues/877
	# @used-by :meth:`WorktreeScope.__commit_worktree_id()`
	# @used-by :meth:`WorktreeScope.clear_command_cache()`
	# @used-by :meth:`WorktreeScope.extract_command_worktree_ids()`
	@staticmethod
	@lru_cache(maxsize=2048)
	def __extract_cmd_worktree_ids(cmd: str) -> frozenset[str]:
		if 'worktrees' not in cmd.lower():
			r: frozenset[str] = frozenset()
		else:
			r = frozenset((wt for token in ShellLexer(cmd).tokenize() if 'word' == token.kind and None is not (wt := WorktreeScope.__token_worktree_id(token.value))))
		return r
	# 2026-11-28 "Reset TDD cycle on variable worktree commits and support rebase conflict state": https://github.com/dmitry-ai/harness/issues/441
	# @used-by :meth:`WorktreeScope.resolve_command_scope_key()`
	@staticmethod
	def __first_git_flag_path(expanded_cmd: str) -> str | None:
		paths = WorktreeScope.__iter_git_flag_paths(expanded_cmd)
		return paths[0] if paths else None
	# 2026-11-28 "Reset TDD cycle on variable worktree commits and support rebase conflict state": https://github.com/dmitry-ai/harness/issues/441
	# @used-by :meth:`WorktreeScope.__commit_worktree_id()`
	@staticmethod
	def __first_git_flag_wt(expanded_cmd: str) -> str | None:
		r: str | None = None
		for raw in WorktreeScope.__iter_git_flag_paths(expanded_cmd):
			wt = WorktreeScope.extract_worktree_scope_id(raw)
			if None is not wt:
				r = wt
				break
		return r
	# @used-by :meth:`WorktreeScope.__first_git_flag_path()`
	# @used-by :meth:`WorktreeScope.__first_git_flag_wt()`
	@staticmethod
	def __iter_git_flag_paths(expanded_cmd: str) -> list[str]:
		words = [t.value for t in ShellLexer(expanded_cmd).tokenize() if 'word' == t.kind]
		out: list[str] = []
		for idx, tok in enumerate(words):
			if tok in ('-C', '--work-tree') and idx + 1 < len(words) and words[idx + 1]:
				out.append(words[idx + 1])
			elif tok.startswith(('-C=', '--work-tree=')):
				val = tok.split('=', 1)[1]
				if val:
					out.append(val)
		return out
	# @used-by :meth:`WorktreeScope.scope_matches_commit()`
	# @used-by :meth:`WorktreeScope.scope_matches_worktree()`
	@staticmethod
	def __norm_lower(path: Path) -> str:
		return path.resolve().as_posix().lower()
	# 2026-12-24 "Memoize WorktreeScope extraction and scope caches in PreToolUse TDD path": https://github.com/dmitry-ai/harness/issues/877
	# @used-by :meth:`WorktreeScope.__extract_cmd_worktree_ids()`
	@staticmethod
	def __token_worktree_id(tok: str) -> str | None:
		r: str | None = None
		if 'worktrees' in tok.lower():
			eff = tok.split('=', 1)[1] if '=' in tok and (not tok.startswith('-')) else tok
			cand = eff if 'worktrees' in eff.lower() else tok
			if not WorktreeScope.is_runner_script(cand):
				wt = WorktreeScope.extract_worktree_scope_id(cand)
				r = wt.lower() if None is not wt else None
		return r
	# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
	# @used-by :meth:`WorktreeScope.__wt_violation_patterns()`
	# @used-by :meth:`WorktreeScope.scope_matches_worktree()`
	@staticmethod
	def __worktree_project_prefix(wt_s: str) -> str:
		marker = '/\ua616/data/worktrees/'
		return wt_s.split(marker, 1)[0] if marker in wt_s else ''
	# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
	# @used-by :meth:`WorktreeScope.match_worktree_violations()`
	@staticmethod
	def __wt_violation_patterns(wt_s: str, repo_s: str, eff_id: str | None) -> list[re.Pattern[str]]:
		pats: list[re.Pattern[str]] = [re.compile(re.escape(wt_s) + r'(?:/|["\'\s,;:]|$)')] if wt_s else []
		if None is not eff_id:
			wt_low, wt_proj = (re.escape(eff_id.lower()), WorktreeScope.__worktree_project_prefix(wt_s))
			if repo_s:
				pats.append(re.compile(re.escape(repo_s) + r'(?:/[^"\'\s]*)?::wt:' + wt_low + r'(?:["\'\s,;:]|$)'))
			if wt_proj:
				pats.append(re.compile(re.escape(wt_proj) + r'::wt:' + wt_low + r'(?:["\'\s,;:]|$)'))
			if (not repo_s) and (not wt_proj):
				pats.append(re.compile(r'::wt:' + wt_low + r'(?:["\'\s,;:]|$)'))
			if not wt_s:
				pats.append(re.compile(r'/worktrees/' + wt_low + r'(?:/|["\'\s,;:]|$)'))
		return pats
	# @used-by :func:`agent_tools.tdd.worktree_scope.canonical_scope_path()`
	# @used-by :meth:`Df.Harness.Tdd.Evaluator.Evaluator.__is_exempt_cached()`
	# @used-by :meth:`Df.Harness.Tdd.Evaluator.Evaluator.__scope_is_ordinary_full()`
	# @used-by :meth:`Df.Harness.Tdd.Evaluator.Evaluator.command_matches_scope()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov2.DfHarnessS11Wave2bTddCov2Tests.test_outcome_service_substantive_and_worktree_scope()`
	@staticmethod
	def canonical_scope_path(scope_key: str) -> Path:
		base, wt_id = WorktreeScope.split_key(scope_key)
		return CodeClassifier.resolve_code_scope(base / '_wt_scope_probe') if (not base.exists()) and None is not wt_id else base
	# 2026-12-24 "Memoize WorktreeScope extraction and scope caches in PreToolUse TDD path": https://github.com/dmitry-ai/harness/issues/877
	# @used-by :meth:`test_pretool_incremental_projection.PreToolIncrementalProjectionTests.test_01_worktree_scope_prefilter_lru_cache_scoped_split_and_landed_state()`
	# @used-by :meth:`test_pretool_incremental_projection.PreToolIncrementalProjectionTests.test_04_scaling_6000_steps_30_worktrees_meets_o1_structural_and_ratio_budgets()`
	@classmethod
	def clear_command_cache(cls) -> None:
		cls.__extract_cmd_worktree_ids.cache_clear()
	# 2026-11-28 "Reset TDD cycle on variable worktree commits and support rebase conflict state": https://github.com/dmitry-ai/harness/issues/441
	# @used-by :meth:`Df.Harness.Tdd.EventsExtractor.EventsExtractor.is_git_rebase_command()`
	# @used-by :meth:`WorktreeScope.__commit_worktree_id()`
	# @used-by :meth:`WorktreeScope.resolve_command_scope_key()`
	@staticmethod
	def expand_ps_var_paths(cmd: str) -> str:
		return CommandParser.expand_local_vars(str(cmd or ''))
	# 2026-11-27 "Extract worktree scope IDs from shell command paths in WorktreeScope": https://github.com/dmitry-ai/harness/issues/397
	# @used-by :func:`agent_tools.tdd.worktree_scope.extract_command_worktree_ids()`
	# @used-by :meth:`Df.Harness.Receipt.AuxTddReceiptAdapter.AuxTddReceiptAdapter.__is_ok_cleanup_cmd()`
	# @used-by :meth:`WorktreeScope.worktree_command_matches()`
	# @used-by :meth:`test_pretool_incremental_projection.PreToolIncrementalProjectionTests.test_01_worktree_scope_prefilter_lru_cache_scoped_split_and_landed_state()`
	# @used-by :meth:`test_tdd_worktree_cmd_scope.TddWorktreeCmdScopeTests.test_deleted_worktree_set_location_red_run_remains_verified()`
	# @used-by :meth:`test_tdd_worktree_cmd_scope.TddWorktreeCmdScopeTests.test_runner_script_worktree_ignored_while_var_assignment_and_cd_extracted()`
	@staticmethod
	def extract_command_worktree_ids(event: dict) -> set[str]:
		found: set[str] = set()
		cwd_wt = WorktreeScope.extract_worktree_scope_id(event.get('cwd'))
		if None is not cwd_wt:
			found.add(cwd_wt.lower())
		for tp in (event.get('test_info') or {}).get('target_paths') or ():
			if WorktreeScope.is_runner_script(str(tp)):
				continue
			tp_wt = WorktreeScope.extract_worktree_scope_id(tp)
			if None is not tp_wt:
				found.add(tp_wt.lower())
		found.update(WorktreeScope.__extract_cmd_worktree_ids(str(event.get('cmd') or '')))
		return found
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`Df.Harness.Receipt.AuxTddReceiptAdapter.AuxTddReceiptAdapter.__cmd_worktree_roots()`
	# @used-by :meth:`Df.Harness.Receipt.ReceiptEventAdapter.ReceiptEventAdapter.__resolve_receipt_cwd()`
	# @used-by :meth:`Df.Harness.TestRunner.WatchdogRunner.WatchdogRunner.__resolve_scope_root()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_05_f1_f5_receipt_started_ts_propagation_and_flag_relative_wt_root()`
	@staticmethod
	def extract_worktree_root(path: str | Path | None, *, cwd: str | Path | None=None) -> Path | None:
		r: Path | None = None
		raw_s = str(path or '').strip()
		if '=' in raw_s:
			rhs = raw_s.split('=', 1)[1].strip()
			if '/' in rhs or '\\' in rhs:
				raw_s = rhs
		if raw_s:
			cand = Path(raw_s)
			if (not cand.is_absolute()) and None is not cwd and str(cwd).strip():
				cand = Path(str(cwd)) / cand
			parts = cand.parts
			for idx in range(len(parts) - 3):
				if ('\ua616', 'data', 'worktrees') == (parts[idx], parts[idx + 1].lower(), parts[idx + 2].lower()) and parts[idx + 3].strip():
					r = Path(*parts[:idx + 4]).resolve()
					break
		return r
	# @used-by :func:`agent_tools.tdd.worktree_scope.extract_worktree_scope_id()`
	# @used-by :meth:`Df.Harness.Receipt.AuxTddReceiptAdapter.AuxTddReceiptAdapter.__cmd_worktree_roots()`
	# @used-by :meth:`Df.Harness.Receipt.AuxTddReceiptAdapter.AuxTddReceiptAdapter.__project_cleanup_receipt()`
	# @used-by :meth:`Df.Harness.Receipt.ReceiptEventAdapter.ReceiptEventAdapter.__resolve_receipt_cwd()`
	# @used-by :meth:`Df.Harness.Tdd.Evaluator.Evaluator.__resolve_event_target_scopes()`
	# @used-by :meth:`Df.Harness.Tdd.Evaluator.Evaluator.__retire_worktree_scope()`
	# @used-by :meth:`Df.Harness.TestRunner.WatchdogRunner.WatchdogRunner.__resolve_scope_root()`
	# @used-by :meth:`WorktreeScope.__commit_worktree_id()`
	# @used-by :meth:`WorktreeScope.__first_git_flag_wt()`
	# @used-by :meth:`WorktreeScope.__token_worktree_id()`
	# @used-by :meth:`WorktreeScope.extract_command_worktree_ids()`
	# @used-by :meth:`WorktreeScope.match_worktree_violations()`
	# @used-by :meth:`WorktreeScope.resolve_command_scope_key()`
	# @used-by :meth:`WorktreeScope.resolve_key()`
	# @used-by :meth:`WorktreeScope.split_key()`
	@staticmethod
	def extract_worktree_scope_id(path: str | Path | None) -> str | None:
		r: str | None = None
		if path:
			parts = Path(str(path)).parts
			for idx in range(len(parts) - 3):
				if ('\ua616', 'data', 'worktrees') == (parts[idx], parts[idx + 1].lower(), parts[idx + 2].lower()) and parts[idx + 3].strip():
					r = parts[idx + 3].strip()
					break
		return r
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`Df.Harness.Receipt.ReceiptEventAdapter.ReceiptEventAdapter.__resolve_receipt_cwd()`
	# @used-by :meth:`Df.Harness.TestRunner.WatchdogRunner.WatchdogRunner.__resolve_scope_root()`
	# @used-by :meth:`WorktreeScope.__token_worktree_id()`
	# @used-by :meth:`WorktreeScope.extract_command_worktree_ids()`
	@staticmethod
	def is_runner_script(path: str | Path | None) -> bool:
		return bool(path) and Path(str(path)).name.lower() in WorktreeScope.__RUNNER_SCRIPT_NAMES
	# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
	# @used-by :meth:`Df.Harness.Tdd.Evaluator.Evaluator.__retire_worktree_scope()`
	# @used-by :meth:`Df.Harness.Tdd.WorktreeLandParityChecker.WorktreeLandParityChecker.__match_worktree_violations()`
	@staticmethod
	def match_worktree_violations(violations: Sequence[str], wt_path: str | Path | None, *, wt_id: str | None=None, main_repo: str | Path | None=None) -> list[str]:
		wt_s = normalize_host_path(wt_path).resolve().as_posix().lower() if wt_path and str(wt_path).strip() else ''
		repo_s = normalize_host_path(main_repo).resolve().as_posix().lower() if main_repo and str(main_repo).strip() else ''
		eff_id = wt_id or (WorktreeScope.extract_worktree_scope_id(wt_path) if wt_path else None)
		pats = WorktreeScope.__wt_violation_patterns(wt_s, repo_s, eff_id)
		return [msg for msg in violations if any((pat.search(msg.replace('\\', '/').lower()) for pat in pats))]
	# 2026-11-28 "Reset TDD cycle on variable worktree commits and support rebase conflict state": https://github.com/dmitry-ai/harness/issues/441
	# @used-by :meth:`Df.Harness.Tdd.Evaluator.Evaluator.__enter_rebase_conflict()`
	# @used-by :meth:`test_tdd_commit_reset_and_rebase.TddCommitResetAndRebaseTests.test_variable_wt_commit_resets_scope_and_blocks_untested_second_commit()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_remaining_consumer_helpers_and_trace_tracking()`
	@staticmethod
	def resolve_command_scope_key(raw_scope: str | Path | None, event: dict | None) -> str | None:
		expanded = WorktreeScope.expand_ps_var_paths(str((event or {}).get('cmd') or ''))
		raw_p = raw_scope or WorktreeScope.__first_git_flag_path(expanded) or (event or {}).get('cwd')
		r: str | None = None
		if raw_p:
			try:
				cwd_raw = (event or {}).get('cwd')
				cand = normalize_host_path(raw_p)
				full = cand.resolve() if cand.is_absolute() else ((Path(cwd_raw).resolve() / cand).resolve() if cwd_raw else cand.resolve())
				probe = full / '_wt_scope_probe' if (not full.exists()) and None is not WorktreeScope.extract_worktree_scope_id(full) else full
				r = WorktreeScope.resolve_key(full, CodeClassifier.resolve_code_scope(probe))
			except OSError:
				r = None
		return r
	# @used-by :func:`agent_tools.tdd.worktree_scope.resolve_tdd_scope_key()`
	# @used-by :meth:`Df.Harness.Git.WorktreeCleaner.WorktreeCleaner.cleanup()`
	# @used-by :meth:`Df.Harness.Tdd.Enforcement.Enforcement.__eval_pre_code_write()`
	# @used-by :meth:`Df.Harness.Tdd.Enforcement.Enforcement.__eval_shell_prod_writes()`
	# @used-by :meth:`Df.Harness.Tdd.Evaluator.Evaluator.__apply_file_write_event()`
	# @used-by :meth:`Df.Harness.Tdd.WriteClassificationReceipt.WriteClassificationReceipt.classify_write()`
	# @used-by :meth:`WorktreeScope.resolve_command_scope_key()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd.DfHarnessS11Wave2bTddTests.test_tdd_enforcement_evaluator_events_and_guards()`
	@staticmethod
	def resolve_key(path: str | Path, scope: str | Path) -> str:
		scope_s = str(scope or '')
		if (not scope_s) or WorktreeScope.__WT_KEY_SEP in scope_s:
			r = scope_s
		else:
			wt_id = WorktreeScope.extract_worktree_scope_id(path)
			scope_wt = WorktreeScope.extract_worktree_scope_id(scope_s)
			r = f'{scope_s}{WorktreeScope.__WT_KEY_SEP}{wt_id}' if None is not wt_id and (None is scope_wt or scope_wt.lower() != wt_id.lower()) else scope_s
		return r
	# @used-by :func:`agent_tools.tdd.worktree_scope.scope_matches_commit()`
	# @used-by :meth:`Df.Harness.Tdd.Evaluator.Evaluator.__apply_commit_reset()`
	# @used-by :meth:`Df.Harness.Tdd.Evaluator.Evaluator.__enter_rebase_conflict()`
	# @used-by :meth:`Df.Harness.Tdd.Evaluator.Evaluator.__exit_rebase_conflict()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tail_cov.DfHarnessS11Wave2bTailCovTests.test_tdd_enforcement_evaluator_events_and_worktree()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov2.DfHarnessS11Wave2bTddCov2Tests.test_outcome_service_substantive_and_worktree_scope()`
	# @used-by :meth:`test_tdd_commit_reset_and_rebase.TddCommitResetAndRebaseTests.test_variable_wt_commit_resets_scope_and_blocks_untested_second_commit()`
	@staticmethod
	def scope_matches_commit(scope_key: str, commit_scope: str | None, event: dict | None=None) -> bool:
		base, sk_wt = WorktreeScope.split_key(scope_key)
		c_wt = WorktreeScope.__commit_worktree_id(commit_scope, event)
		if None is not c_wt:
			r = None is not sk_wt and c_wt.lower() == sk_wt.lower()
		elif None is commit_scope:
			r = True
		elif WorktreeScope.__WT_KEY_SEP in scope_key:
			r = False
		else:
			r = WorktreeScope.__norm_lower(base) == WorktreeScope.__norm_lower(Path(commit_scope))
		return r
	# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
	# @used-by :meth:`Df.Harness.Tdd.Evaluator.Evaluator.__retire_worktree_scope()`
	@staticmethod
	def scope_matches_worktree(scope_key: str, wt_id: str, *, wt_path: str | Path | None=None, main_repo: str | Path | None=None) -> bool:
		base, sk_wt = WorktreeScope.split_key(scope_key)
		if None is sk_wt or sk_wt.lower() != wt_id.lower():
			r = False
		elif WorktreeScope.__WT_KEY_SEP in scope_key:
			repo_s = normalize_host_path(main_repo).resolve().as_posix().lower() if main_repo and str(main_repo).strip() else ''
			wt_s = normalize_host_path(wt_path).resolve().as_posix().lower() if wt_path and str(wt_path).strip() else ''
			wt_proj, base_s = (WorktreeScope.__worktree_project_prefix(wt_s), WorktreeScope.__norm_lower(base))
			r = ((not repo_s) and (not wt_proj)) or (bool(repo_s) and (base_s == repo_s or base_s.startswith(repo_s + '/'))) or (bool(wt_proj) and base_s == wt_proj)
		else:
			wt_s = normalize_host_path(wt_path).resolve().as_posix().lower() if wt_path and str(wt_path).strip() else ''
			base_s = WorktreeScope.__norm_lower(base)
			r = (not wt_s) or base_s == wt_s or base_s.startswith(wt_s + '/')
		return r
	# 2026-12-24 "Memoize WorktreeScope extraction and scope caches in PreToolUse TDD path": https://github.com/dmitry-ai/harness/issues/877
	# @used-by :meth:`Df.Harness.Tdd.Evaluator.Evaluator.evaluate_with_state()`
	# @used-by :meth:`test_pretool_incremental_projection.PreToolIncrementalProjectionTests.test_01_worktree_scope_prefilter_lru_cache_scoped_split_and_landed_state()`
	@classmethod
	@contextmanager
	def scoped_split_cache(cls) -> Iterator[None]:
		tok = cls.__SCOPED_SPLIT_CACHE.set({}) if None is cls.__SCOPED_SPLIT_CACHE.get() else None
		try:
			yield
		finally:
			if None is not tok:
				cls.__SCOPED_SPLIT_CACHE.reset(tok)
	# 2026-12-24 "Memoize WorktreeScope extraction and scope caches in PreToolUse TDD path": https://github.com/dmitry-ai/harness/issues/877
	# @used-by :func:`agent_tools.tdd.worktree_scope.split_tdd_scope_key()`
	# @used-by :meth:`Df.Harness.Receipt.AuxTddReceiptAdapter.AuxTddReceiptAdapter.__project_cleanup_receipt()`
	# @used-by :meth:`Df.Harness.Tdd.Evaluator.Evaluator.__record_full_green()`
	# @used-by :meth:`Df.Harness.Tdd.Evaluator.Evaluator.__retire_worktree_scope()`
	# @used-by :meth:`WorktreeScope.canonical_scope_path()`
	# @used-by :meth:`WorktreeScope.scope_matches_commit()`
	# @used-by :meth:`WorktreeScope.scope_matches_worktree()`
	# @used-by :meth:`WorktreeScope.worktree_command_matches()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov2.DfHarnessS11Wave2bTddCov2Tests.test_outcome_service_substantive_and_worktree_scope()`
	# @used-by :meth:`test_pretool_incremental_projection.PreToolIncrementalProjectionTests.test_01_worktree_scope_prefilter_lru_cache_scoped_split_and_landed_state()`
	@staticmethod
	def split_key(scope_key: str) -> tuple[Path, str | None]:
		cache = WorktreeScope.__SCOPED_SPLIT_CACHE.get()
		if None is not cache and scope_key in cache:
			r = cache[scope_key]
		else:
			if WorktreeScope.__WT_KEY_SEP in scope_key:
				raw_base, raw_wt = scope_key.rsplit(WorktreeScope.__WT_KEY_SEP, 1)
				r = (Path(raw_base).resolve(), raw_wt or None)
			else:
				p = Path(scope_key).resolve()
				r = (p, WorktreeScope.extract_worktree_scope_id(p))
			if None is not cache:
				cache[scope_key] = r
		return r
	# @used-by :func:`agent_tools.tdd.worktree_scope.worktree_command_matches()`
	# @used-by :meth:`Df.Harness.Tdd.Evaluator.Evaluator.command_matches_scope()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov2.DfHarnessS11Wave2bTddCov2Tests.test_outcome_service_substantive_and_worktree_scope()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_03_worktree_command_matches_is_symmetric_live_vs_deleted()`
	@staticmethod
	def worktree_command_matches(event: dict, scope_key: str, is_full_cmd: bool) -> bool | None:
		_, sk_wt = WorktreeScope.split_key(scope_key)
		cmd_wts = WorktreeScope.extract_command_worktree_ids(event)
		if None is sk_wt:
			r: bool | None = False if cmd_wts else None
		elif cmd_wts:
			r = None if sk_wt.lower() in cmd_wts else False
		else:
			# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
			r = False if not is_full_cmd else None
		return r
