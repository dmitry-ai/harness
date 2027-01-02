# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Receipt.AtomicJsonlAppender import AtomicJsonlAppender
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
# 2026-12-28
# "Resolve clean non-tested worktree landings in UnresolvedActionLedger":
# https://github.com/dmitry-ai/harness/issues/1135
class LandedRepoResolutionSpecification:
	# 2026-12-29
	# "Fix rotated worktree landing deadlock in LandedRepoResolutionSpecification":
	# https://github.com/dmitry-ai/harness/issues/1210
	WORKTREE_LANDINGS_FILENAME = 'worktree-landings.jsonl'
	# 2026-12-30
	# "Resolve SCOPE-2 gh issue denials via verified df_github_issue receipts in LandedRepoResolutionSpecification":
	# https://github.com/dmitry-ai/harness/issues/1377
	__EXTERNAL_WRITE_GATE = 'SCOPE-2-EXTERNAL-WRITE-GATE'
	# 2026-12-28
	# "Resolve landed worktree git denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1149
	__GIT_MUTATION_GATE = 'EXEC-5-MAIN-CHECKOUT-GIT-GATE'
	__HEX_CHARS = frozenset('0123456789abcdefABCDEF')
	__ISSUE_WRITE_ACTIONS = frozenset({'close', 'comment', 'create', 'edit'})
	__LAND_KINDS = (ExecutionReceiptRepository.WORKTREE_LAND_KIND, ExecutionReceiptRepository.WORKTREE_MERGE_KIND)
	__QUERY_KINDS = ('issue_action', 'worktree_cleanup', ExecutionReceiptRepository.WORKTREE_LAND_KIND, ExecutionReceiptRepository.WORKTREE_MERGE_KIND)
	# 2026-12-30
	# "Use cleanup timestamp after verified fast-forward merge in LandedRepoResolutionSpecification":
	# https://github.com/dmitry-ai/harness/issues/1344
	__REMOVAL_GATE = 'EXEC-5-GIT-GATE'
	__REMOVAL_MAX_LAG_SECONDS = 3600.0
	# 2026-12-28
	# "Resolve landed worktree git denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1149
	__SKIP_COLLIDE_GATES = ('FILE-3-JOURNAL-GATE', 'REVIEWER-ISOLATION-GATE', 'STALL-CIRCUIT-GATE')
	__SLIM_KEYS = ('actor_conversation_id', 'branch', 'conversation_id', 'kind', 'main_repo', 'ok', 'ts', 'turn_key', 'worktree_path')
	# 2026-12-29
	# "Fix rotated worktree landing deadlock in LandedRepoResolutionSpecification":
	# https://github.com/dmitry-ai/harness/issues/1210
	# 2027-01-02
	# "Route Gate and TurnStatePerimeterCheck runtime lookups to V3 contours (Slice B2)":
	# https://github.com/dmitry-ai/harness/issues/1711
	__WT_SEGS = ('/ꘖ/♺/worktrees/', '/ꘖ/data/worktrees/')
	# 2026-12-29
	# "Fix rotated worktree landing deadlock in LandedRepoResolutionSpecification":
	# https://github.com/dmitry-ai/harness/issues/1210
	# @used-by :meth:`Df.Harness.Gate.UnresolvedActionLedger.UnresolvedActionLedger.read_unresolved()`
	# @used-by :meth:`LandedRepoResolutionSpecification.for_turns()`
	def __init__(self, landed: Mapping[str, float], norm_path_fn: Callable[[Path | str], str], *, issue_action_ts: float | None=None, removal_cleanups: Mapping[str, float] | None=None) -> None:
		self.__casefold = norm_path_fn('A') == norm_path_fn('a')
		# 2026-12-30
		# "Resolve SCOPE-2 gh issue denials via verified df_github_issue receipts in LandedRepoResolutionSpecification":
		# https://github.com/dmitry-ai/harness/issues/1377
		self.__issue_action_ts = issue_action_ts
		self.__landed = landed
		self.__norm = norm_path_fn
		self.__reflog_cache: dict[str, dict[str, float]] = {}
		# 2026-12-30
		# "Use cleanup timestamp after verified fast-forward merge in LandedRepoResolutionSpecification":
		# https://github.com/dmitry-ai/harness/issues/1344
		self.__removal_cleanups = removal_cleanups or {}
	# 2026-12-29
	# "Fix rotated worktree landing deadlock in LandedRepoResolutionSpecification":
	# https://github.com/dmitry-ai/harness/issues/1210
	# @used-by :meth:`LandedRepoResolutionSpecification.__is_repo_resolved()`
	# @used-by :meth:`LandedRepoResolutionSpecification.__matches_landed_path()`
	def __has_rotated_reflog_land(self, raw_rr: str, d_ts: float) -> bool:
		ws_root, wt_name = self.__workspace_removed_worktree(raw_rr)
		r = False
		if ws_root and wt_name:
			branch = f'task/{wt_name}'.casefold() if self.__casefold else f'task/{wt_name}'
			for cand in self.__workspace_repos(ws_root):
				m_ts = self.__load_ff_merges(cand).get(branch)
				if None is not m_ts and m_ts >= d_ts:
					r = True
					break
		return r
	# 2026-12-29
	# "Fix rotated worktree landing deadlock in LandedRepoResolutionSpecification":
	# https://github.com/dmitry-ai/harness/issues/1210
	# @used-by :meth:`LandedRepoResolutionSpecification.__is_repo_resolved()`
	def __has_workspace_wt_land(self, rr: str, d_ts: float) -> bool:
		# 2027-01-02
		# "Route Gate and TurnStatePerimeterCheck runtime lookups to V3 contours (Slice B2)":
		# https://github.com/dmitry-ai/harness/issues/1711
		prefixes = tuple((f'{rr}{s}' for s in self.__WT_SEGS)) + (f'{rr}/_/ꘖ/data/worktrees/',)
		return any((k.startswith(prefixes) and ts >= d_ts for k, ts in self.__landed.items()))
	# 2026-12-30
	# "Resolve SCOPE-2 gh issue denials via verified df_github_issue receipts in LandedRepoResolutionSpecification":
	# https://github.com/dmitry-ai/harness/issues/1377
	# @used-by :meth:`LandedRepoResolutionSpecification.is_entry_resolved()`
	def __is_gh_issue_resolved(self, entry: Mapping[str, Any], d_ts: float) -> bool:
		return None is not self.__issue_action_ts and self.__issue_action_ts >= d_ts and self.__EXTERNAL_WRITE_GATE == str(entry.get('gate_name') or '') and str(entry.get('target_key') or '').startswith('cmd:exe:gh:') and 'df_github_issue.py' in str(entry.get('reason') or '')
	# 2026-12-30
	# "Use cleanup timestamp after verified fast-forward merge in LandedRepoResolutionSpecification":
	# https://github.com/dmitry-ai/harness/issues/1344
	# @used-by :meth:`LandedRepoResolutionSpecification.__is_repo_resolved()`
	def __is_removal_resolved(self, entry: Mapping[str, Any], rr: str, d_ts: float) -> bool:
		txt = str(entry.get('reason') or entry.get('target_display') or '').lower()
		return self.__REMOVAL_GATE == str(entry.get('gate_name') or '') and 'git worktree remove' in txt and rr in self.__removal_cleanups and self.__removal_cleanups[rr] >= d_ts
	# 2026-12-30
	# "Use cleanup timestamp after verified fast-forward merge in LandedRepoResolutionSpecification":
	# https://github.com/dmitry-ai/harness/issues/1344
	# @used-by :meth:`LandedRepoResolutionSpecification.is_entry_resolved()`
	def __is_repo_resolved(self, entry: Mapping[str, Any], raw_rr: str, d_ts: float) -> bool:
		rr = self.__norm(raw_rr) if raw_rr else ''
		return bool(rr) and ((rr in self.__landed and self.__landed[rr] >= d_ts) or ('cmd:harness:worktree-cleanup' == entry.get('target_key') and self.__has_workspace_wt_land(rr, d_ts)) or self.__has_rotated_reflog_land(raw_rr, d_ts) or self.__is_removal_resolved(entry, rr, d_ts))
	# 2026-12-28
	# "Resolve landed worktree git denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1149
	# @used-by :meth:`LandedRepoResolutionSpecification.is_entry_resolved()`
	def __legacy_v0_landed(self, entry: Mapping[str, Any], d_ts: float, max_display_len: int) -> bool:
		td, r = (str(entry.get('target_display') or ''), False)
		if 0 < len(td) < max_display_len:
			from Df.Harness.Git.MainCheckoutMutationSpecification import MainCheckoutMutationSpecification
			paths = MainCheckoutMutationSpecification.extract_mutating_target_paths(td, self.__legacy_v0_base_cwd(td, entry))
			r = self.__targets_landed(paths, d_ts)
		return r
	# 2026-12-29
	# "Fix rotated worktree landing deadlock in LandedRepoResolutionSpecification":
	# https://github.com/dmitry-ai/harness/issues/1210
	# @used-by :meth:`LandedRepoResolutionSpecification.__has_rotated_reflog_land()`
	def __load_ff_merges(self, main_repo: str) -> dict[str, float]:
		rk = self.__norm(main_repo)
		if rk not in self.__reflog_cache:
			merged: dict[str, float] = {}
			for ln in self.__read_head_log(main_repo):
				if None is not (hit := self.__parse_any_ff_merge(ln)):
					bk = hit[0].casefold() if self.__casefold else hit[0]
					merged[bk] = max(merged.get(bk, -1.0), hit[1])
			self.__reflog_cache[rk] = merged
		return self.__reflog_cache[rk]
	# 2026-12-28
	# "Resolve landed worktree git denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1149
	# @used-by :meth:`LandedRepoResolutionSpecification.__targets_landed()`
	def __matches_landed_path(self, raw_t: str, norm_p: str, d_ts: float) -> bool:
		exact = norm_p in self.__landed and self.__landed[norm_p] >= d_ts
		sub = any((ts >= d_ts and self.__is_worktree_path(lp) and norm_p.startswith(f'{lp}/') for lp, ts in self.__landed.items()))
		return exact or sub or self.__has_rotated_reflog_land(raw_t, d_ts)
	# 2026-12-28
	# "Resolve landed worktree git denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1149
	# @used-by :meth:`LandedRepoResolutionSpecification.__legacy_v0_landed()`
	# @used-by :meth:`LandedRepoResolutionSpecification.is_entry_resolved()`
	def __targets_landed(self, raw_targets: Any, d_ts: float) -> bool:
		r = False
		if isinstance(raw_targets, (list, tuple)) and raw_targets:
			pairs = [(str(t).strip(), self.__norm(t)) if isinstance(t, (str, Path)) and str(t).strip() else ('', '') for t in raw_targets]
			r = all((bool(p) and self.__matches_landed_path(raw_t, p, d_ts) for raw_t, p in pairs))
		return r
	# 2026-12-29
	# "Fix rotated worktree landing deadlock in LandedRepoResolutionSpecification":
	# https://github.com/dmitry-ai/harness/issues/1210
	# @used-by :meth:`LandedRepoResolutionSpecification.__has_rotated_reflog_land()`
	def __workspace_repos(self, ws_root: str) -> tuple[str, ...]:
		ws_norm, seen, repos = (self.__norm(ws_root), set(), [])
		prefix = f'{ws_norm}/'
		# 2027-01-02
		# "Route Gate and TurnStatePerimeterCheck runtime lookups to V3 contours (Slice B2)":
		# https://github.com/dmitry-ai/harness/issues/1711
		extra = [c for c in self.__landed if (not any((s in c for s in self.__WT_SEGS))) and (c == ws_norm or c.startswith(prefix))]
		for c in (*self.__workspace_git_dirs(Path(ws_root)), *extra):
			if (nk := self.__norm(c)) not in seen and (Path(c) / '.git').exists():
				seen.add(nk)
				repos.append(c)
		return tuple(repos)
	# 2026-12-29
	# "Fix rotated worktree landing deadlock in LandedRepoResolutionSpecification":
	# https://github.com/dmitry-ai/harness/issues/1210
	# @used-by :meth:`Df.Harness.Gate.UnresolvedActionLedger.UnresolvedActionLedger.read_unresolved()`
	# @used-by tests/61–80/66.py::T66::t15
	def is_entry_resolved(self, entry: Mapping[str, Any], d_ts: float | None, max_display_len: int=160) -> bool:
		# 2026-12-28
		# "Resolve landed worktree git denials in UnresolvedActionLedger":
		# https://github.com/dmitry-ai/harness/issues/1149
		if None is d_ts:
			r = False
		elif 'target_repos' in entry:
			r = self.__targets_landed(entry.get('target_repos'), d_ts)
		elif self.__GIT_MUTATION_GATE == str(entry.get('gate_name') or ''):
			r = self.__legacy_v0_landed(entry, d_ts, max_display_len)
		else:
			# 2026-12-30
			# "Use cleanup timestamp after verified fast-forward merge in LandedRepoResolutionSpecification":
			# https://github.com/dmitry-ai/harness/issues/1344
			# 2026-12-30
			# "Resolve SCOPE-2 gh issue denials via verified df_github_issue receipts in LandedRepoResolutionSpecification":
			# https://github.com/dmitry-ai/harness/issues/1377
			r = self.__is_gh_issue_resolved(entry, d_ts) or self.__is_repo_resolved(entry, str(entry.get('repo_root') or '').strip(), d_ts)
		return r
	# 2026-12-28
	# "Resolve superseded worktree_cleanup denials in LandedRepoResolutionSpecification after same-repo landing":
	# https://github.com/dmitry-ai/harness/issues/1176
	# @used-by :meth:`LandedRepoResolutionSpecification.__resolve_channels()`
	@classmethod
	def __apply_superseded_cleanups(cls, times: dict[str, float], cleanups: Sequence[tuple[str, str, float]]) -> None:
		# 2026-12-31
		# "Resolve nested-repo landings for superseded cleanups in LandedRepoResolutionSpecification":
		# https://github.com/dmitry-ai/harness/issues/1518
		repos = {k: ts for k, ts in times.items() if not cls.__is_worktree_path(k)}
		for m_key, w_key, c_ts in cleanups:
			m_pref = f'{m_key}/'
			land_ts = max((ts for k, ts in repos.items() if k == m_key or k.startswith(m_pref)), default=None) if m_key else None
			if None is not land_ts and land_ts >= c_ts:
				times[w_key] = max(times.get(w_key, -1.0), c_ts)
	# 2026-12-28
	# "Resolve superseded worktree_cleanup denials in LandedRepoResolutionSpecification after same-repo landing":
	# https://github.com/dmitry-ai/harness/issues/1176
	# @used-by :meth:`LandedRepoResolutionSpecification.__resolve_channels()`
	@staticmethod
	def __collect_cleanup(rec: Mapping[str, Any], cleanups: list[tuple[str, str, float]], norm_path_fn: Callable[[Path | str], str]) -> None:
		if True is rec.get('ok') and 'worktree_cleanup' == rec.get('kind'):
			m_raw, w_raw, c_ts = (str(rec.get('main_repo') or '').strip(), str(rec.get('worktree_path') or '').strip(), ExecutionReceiptRepository.parse_iso_ts(rec.get('ts')))
			if m_raw and w_raw and None is not c_ts:
				cleanups.append((norm_path_fn(m_raw), norm_path_fn(w_raw), c_ts))
	# 2026-12-30
	# "Use cleanup timestamp after verified fast-forward merge in LandedRepoResolutionSpecification":
	# https://github.com/dmitry-ai/harness/issues/1344
	# @used-by :meth:`LandedRepoResolutionSpecification.__resolve_channels()`
	@classmethod
	def __collect_removal_cleanup(cls, rec: Mapping[str, Any], ff_ts: float | None, removals: dict[str, float], norm_path_fn: Callable[[Path | str], str]) -> None:
		if None is not ff_ts and True is rec.get('ok') and 'worktree_cleanup' == rec.get('kind'):
			m_raw, c_ts = (str(rec.get('main_repo') or '').strip(), ExecutionReceiptRepository.parse_iso_ts(rec.get('ts')))
			if m_raw and None is not c_ts and cls.__REMOVAL_MAX_LAG_SECONDS >= c_ts - ff_ts:
				nk = norm_path_fn(m_raw)
				removals[nk] = max(removals.get(nk, -1.0), c_ts)
	# 2026-12-28
	# "Resolve clean non-tested worktree landings in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1135
	# @used-by :meth:`LandedRepoResolutionSpecification.__read_head_log()`
	@staticmethod
	def __git_dir(repo: Path) -> Path | None:
		dot = repo / '.git'
		r: Path | None = None
		if dot.is_dir():
			r = dot
		elif dot.is_file():
			try:
				raw = dot.read_text(encoding='utf-8', errors='replace').strip()
			except OSError:
				raw = ''
			if raw.lower().startswith('gitdir:'):
				cand = Path(raw.split(':', 1)[1].strip())
				r = cand if cand.is_absolute() else (repo / cand).resolve()
		return r
	# 2026-12-28
	# "Resolve clean non-tested worktree landings in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1135
	# @used-by :meth:`LandedRepoResolutionSpecification.__parse_any_ff_merge()`
	@classmethod
	def __is_hex_sha(cls, tok: str) -> bool:
		return len(tok) in (40, 64) and all((ch in cls.__HEX_CHARS for ch in tok))
	# 2026-12-28
	# "Resolve clean non-tested worktree landings in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1135
	# @used-by :meth:`LandedRepoResolutionSpecification.__parse_any_ff_merge()`
	@staticmethod
	def __is_valid_tz(tok: str) -> bool:
		return 5 == len(tok) and tok[0] in ('+', '-') and tok[1:].isdigit()
	# 2026-12-28
	# "Resolve landed worktree git denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1149
	# @used-by :meth:`LandedRepoResolutionSpecification.__apply_superseded_cleanups()`
	# @used-by :meth:`LandedRepoResolutionSpecification.__matches_landed_path()`
	@staticmethod
	def __is_worktree_path(path_str: str) -> bool:
		parts = [p.casefold() for p in path_str.split('/') if p]
		return 4 <= len(parts) and ('ꘖ', 'data', 'worktrees') == (parts[-4], parts[-3], parts[-2])
	# 2026-12-30
	# "Resolve SCOPE-2 gh issue denials via verified df_github_issue receipts in LandedRepoResolutionSpecification":
	# https://github.com/dmitry-ai/harness/issues/1377
	# @used-by :meth:`LandedRepoResolutionSpecification.__resolve_channels()`
	@classmethod
	def __issue_write_ts(cls, rec: Mapping[str, Any]) -> float | None:
		return ExecutionReceiptRepository.parse_iso_ts(rec.get('ts')) if 'issue_action' == rec.get('kind') and 0 == rec.get('exit_code') and str(rec.get('action') or '').strip().lower() in cls.__ISSUE_WRITE_ACTIONS else None
	# 2026-12-28
	# "Resolve landed worktree git denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1149
	# @used-by :meth:`LandedRepoResolutionSpecification.__legacy_v0_landed()`
	@staticmethod
	def __legacy_v0_base_cwd(td: str, entry: Mapping[str, Any]) -> str | None:
		from Df.Harness.Command.GitWriteCommandInspector import GitWriteCommandInspector
		from Df.Harness.Command.ShellLexer import ShellLexer
		rr, r = (str(entry.get('repo_root') or '').strip(), None)
		if rr:
			segs = ShellLexer(td).split_token_segments()
			if 1 == len(segs) and (not any((t.kind in ('scriptblock', 'subshell') for t in segs[0]))):
				invs = GitWriteCommandInspector.extract_git_invocations(td)
				if 1 == len(invs) and (not invs[0][1]) and None is invs[0][2] and (not any(('-C' == k for k, _ in GitWriteCommandInspector.parse_git_argv(GitWriteCommandInspector.normalize_git_argv(invs[0][0]))[1]))):
					r = rr
		return r
	# 2026-12-29
	# "Fix rotated worktree landing deadlock in LandedRepoResolutionSpecification":
	# https://github.com/dmitry-ai/harness/issues/1210
	# @used-by :meth:`LandedRepoResolutionSpecification.read_worktree_landings()`
	@staticmethod
	def __matches_cid(rec: Mapping[str, Any], cid_low: str | None) -> bool:
		return None is cid_low or cid_low in (str(rec.get('conversation_id') or '').strip().lower(), str(rec.get('actor_conversation_id') or '').strip().lower())
	# 2026-12-28
	# "Resolve landed worktree git denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1149
	# @used-by :meth:`LandedRepoResolutionSpecification.enrich_denied_entry()`
	@classmethod
	def __merge_prev_targets(cls, prev: Mapping[str, Any], cur: list[str]) -> list[str]:
		has_prev = isinstance(prev, Mapping) and bool(prev) and (not prev.get('resolved')) and str(prev.get('gate_name') or '') not in cls.__SKIP_COLLIDE_GATES
		if not has_prev:
			r = cur
		elif (not cur) or cls.__GIT_MUTATION_GATE != str(prev.get('gate_name') or '') or (not isinstance(prev.get('target_repos'), list)) or (not prev['target_repos']):
			r = []
		else:
			r = list(dict.fromkeys((*prev['target_repos'], *cur)))
		return r
	# 2026-12-29
	# "Fix rotated worktree landing deadlock in LandedRepoResolutionSpecification":
	# https://github.com/dmitry-ai/harness/issues/1210
	# @used-by :meth:`LandedRepoResolutionSpecification.__load_ff_merges()`
	# @used-by :meth:`LandedRepoResolutionSpecification.__parse_ff_merge_ts()`
	@classmethod
	def __parse_any_ff_merge(cls, line: str) -> tuple[str, float] | None:
		r: tuple[str, float] | None = None
		if '\t' in line:
			meta, msg = line.split('\t', 1)
			m_txt = msg.strip()
			if m_txt.startswith('merge ') and m_txt.endswith(': Fast-forward'):
				toks = meta.split()
				if 5 <= len(toks) and cls.__is_hex_sha(toks[0]) and cls.__is_hex_sha(toks[1]) and toks[0] != toks[1] and toks[-2].isdigit() and cls.__is_valid_tz(toks[-1]):
					r = (m_txt[6:-14], float(int(toks[-2])))
		return r
	# 2026-12-28
	# "Resolve clean non-tested worktree landings in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1135
	# @used-by :meth:`LandedRepoResolutionSpecification.__reflog_ff_merge_ts()`
	@classmethod
	def __parse_ff_merge_ts(cls, line: str, branch: str) -> float | None:
		hit = cls.__parse_any_ff_merge(line)
		return hit[1] if None is not hit and branch == hit[0] else None
	# 2026-12-29
	# "Fix rotated worktree landing deadlock in LandedRepoResolutionSpecification":
	# https://github.com/dmitry-ai/harness/issues/1210
	# @used-by :meth:`LandedRepoResolutionSpecification.__load_ff_merges()`
	# @used-by :meth:`LandedRepoResolutionSpecification.__reflog_ff_merge_ts()`
	# @used-by tests/101–120/106.py::T106::t12
	@classmethod
	def __read_head_log(cls, main_repo: str) -> list[str]:
		gd = cls.__git_dir(Path(main_repo))
		head_log = gd / 'logs/HEAD' if None is not gd else None
		r: list[str] = []
		if None is not head_log and head_log.is_file():
			try:
				r = head_log.read_text(encoding='utf-8', errors='replace').splitlines()
			except OSError:
				r = []
		return r
	# 2026-12-28
	# "Resolve clean non-tested worktree landings in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1135
	# @used-by :meth:`LandedRepoResolutionSpecification.__resolve_channels()`
	@classmethod
	def __record_ts(cls, rec: Mapping[str, Any]) -> float | None:
		if True is not rec.get('ok'):
			r: float | None = None
		elif rec.get('kind') in cls.__LAND_KINDS:
			r = ExecutionReceiptRepository.parse_iso_ts(rec.get('ts'))
		else:
			r = cls.__reflog_ff_merge_ts(str(rec.get('main_repo') or '').strip(), str(rec.get('branch') or '').strip(), ExecutionReceiptRepository.parse_iso_ts(rec.get('ts')))
		return r
	# 2026-12-28
	# "Resolve clean non-tested worktree landings in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1135
	# @used-by :meth:`LandedRepoResolutionSpecification.__record_ts()`
	@classmethod
	def __reflog_ff_merge_ts(cls, main_repo: str, branch: str, cleanup_ts: float | None) -> float | None:
		r: float | None = None
		if main_repo and branch:
			hits = [ts for ln in cls.__read_head_log(main_repo) if None is not (ts := cls.__parse_ff_merge_ts(ln, branch)) and (None is cleanup_ts or ts <= cleanup_ts + 2.0)]
			r = max(hits) if hits else None
		return r
	# 2026-12-30
	# "Use cleanup timestamp after verified fast-forward merge in LandedRepoResolutionSpecification":
	# https://github.com/dmitry-ai/harness/issues/1344
	# @used-by :meth:`LandedRepoResolutionSpecification.for_turns()`
	# @used-by :meth:`LandedRepoResolutionSpecification.resolve_landed_times()`
	@classmethod
	def __resolve_channels(cls, turns_dirs: Sequence[Path], cid: str, norm_path_fn: Callable[[Path | str], str]) -> tuple[dict[str, float], dict[str, float], float | None]:
		# 2026-12-30
		# "Resolve SCOPE-2 gh issue denials via verified df_github_issue receipts in LandedRepoResolutionSpecification":
		# https://github.com/dmitry-ai/harness/issues/1377
		times, removals, cleanups, issue_ts = ({}, {}, [], None)
		for td in turns_dirs:
			records = (*ExecutionReceiptRepository.query(turns_dir=td, kinds=cls.__QUERY_KINDS, conversation_id=cid or None), *cls.read_worktree_landings(td, conversation_id=cid or None))
			for rec in records:
				cls.__collect_cleanup(rec, cleanups, norm_path_fn)
				if None is not (iw_ts := cls.__issue_write_ts(rec)):
					issue_ts = iw_ts if None is issue_ts else max(issue_ts, iw_ts)
				ts = cls.__record_ts(rec)
				cls.__collect_removal_cleanup(rec, ts, removals, norm_path_fn)
				if None is not ts:
					for raw in (str(rec.get(k) or '').strip() for k in ('main_repo', 'worktree_path') if str(rec.get(k) or '').strip()):
						nk = norm_path_fn(raw)
						times[nk] = max(times.get(nk, -1.0), ts)
		cls.__apply_superseded_cleanups(times, cleanups)
		return (times, removals, issue_ts)
	# 2026-12-29
	# "Fix rotated worktree landing deadlock in LandedRepoResolutionSpecification":
	# https://github.com/dmitry-ai/harness/issues/1210
	# @used-by :meth:`LandedRepoResolutionSpecification.__workspace_repos()`
	@staticmethod
	def __workspace_git_dirs(ws_p: Path) -> list[str]:
		out = [str(ws_p)] if (ws_p / '.git').exists() else []
		v2_dir = ws_p / 'Ⰿ/≻/♕'
		if v2_dir.is_dir():
			out.extend((str(ch) for ch in sorted(v2_dir.iterdir()) if ch.is_dir() and (ch / '.git').exists()))
		return out
	# 2026-12-29
	# "Fix rotated worktree landing deadlock in LandedRepoResolutionSpecification":
	# https://github.com/dmitry-ai/harness/issues/1210
	# @used-by :meth:`LandedRepoResolutionSpecification.__has_rotated_reflog_land()`
	@classmethod
	def __workspace_removed_worktree(cls, raw_rr: str) -> tuple[str, str]:
		# 2027-01-02
		# "Route Gate and TurnStatePerimeterCheck runtime lookups to V3 contours (Slice B2)":
		# https://github.com/dmitry-ai/harness/issues/1711
		norm = raw_rr.replace('\\', '/').rstrip('/')
		cf = norm.casefold()
		hit = next(((idx, seg) for seg in cls.__WT_SEGS if 0 < (idx := cf.find(seg))), None)
		ws, tail = (norm[:hit[0]], norm[hit[0] + len(hit[1]):]) if None is not hit else ('', '')
		ws = ws[:-2] if ws.endswith('/_') else ws
		return (ws, tail) if ws and tail and '/' not in tail and (not Path(raw_rr).exists()) else ('', '')
	# 2026-12-28
	# "Resolve landed worktree git denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1149
	# @used-by :meth:`Df.Harness.Gate.UnresolvedActionLedger.UnresolvedActionLedger.__denied_entry()`
	# @used-by tests/101–120/106.py::T106::t17
	@classmethod
	def enrich_denied_entry(cls, entry: Mapping[str, Any], prev: Mapping[str, Any], outcome: Mapping[str, Any], norm_path_fn: Callable[[Path | str], str]) -> dict[str, Any]:
		r = dict(entry)
		if cls.__GIT_MUTATION_GATE == str(r.get('gate_name') or ''):
			from Df.Harness.Git.MainCheckoutMutationSpecification import MainCheckoutMutationSpecification
			paths = MainCheckoutMutationSpecification.extract_mutating_target_paths(str(outcome.get('command') or ''), outcome.get('cwd'))
			r['target_repos'] = cls.__merge_prev_targets(prev, list(dict.fromkeys((norm_path_fn(p) for p in paths))))
		elif isinstance(prev, Mapping) and bool(prev) and (not prev.get('resolved')) and ('target_repos' in prev or cls.__GIT_MUTATION_GATE == str(prev.get('gate_name') or '')):
			r['target_repos'] = []
		return r
	# 2026-12-30
	# "Use cleanup timestamp after verified fast-forward merge in LandedRepoResolutionSpecification":
	# https://github.com/dmitry-ai/harness/issues/1344
	# @used-by :meth:`Df.Harness.Gate.UnresolvedActionLedger.UnresolvedActionLedger.read_unresolved()`
	# @used-by tests/61–80/66.py::T66::t15
	@classmethod
	def for_turns(cls, turns_dirs: Sequence[Path], cid: str, norm_path_fn: Callable[[Path | str], str]) -> LandedRepoResolutionSpecification:
		# 2026-12-30
		# "Resolve SCOPE-2 gh issue denials via verified df_github_issue receipts in LandedRepoResolutionSpecification":
		# https://github.com/dmitry-ai/harness/issues/1377
		times, removals, issue_ts = cls.__resolve_channels(turns_dirs, cid, norm_path_fn)
		return cls(times, norm_path_fn, issue_action_ts=issue_ts, removal_cleanups=removals)
	# 2026-12-29
	# "Fix rotated worktree landing deadlock in LandedRepoResolutionSpecification":
	# https://github.com/dmitry-ai/harness/issues/1210
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__record_one_receipt()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__record_land_receipt()`
	# @used-by tests/101–120/106.py::T106::t12
	@classmethod
	def mirror_landing(cls, turns_dir: Path | None, rec: Mapping[str, Any] | None) -> None:
		if None is not turns_dir and isinstance(rec, Mapping) and True is rec.get('ok') and rec.get('kind') in cls.__LAND_KINDS:
			slim = {k: rec[k] for k in cls.__SLIM_KEYS if k in rec and None is not rec[k]}
			AtomicJsonlAppender(Path(turns_dir) / cls.WORKTREE_LANDINGS_FILENAME).append_line(slim)
	# 2026-12-29
	# "Fix rotated worktree landing deadlock in LandedRepoResolutionSpecification":
	# https://github.com/dmitry-ai/harness/issues/1210
	# @used-by :meth:`LandedRepoResolutionSpecification.__resolve_channels()`
	# @used-by tests/121–140/139.py::T139::t5
	@classmethod
	def read_worktree_landings(cls, turns_dir: str | Path, *, conversation_id: str | None=None) -> list[dict[str, Any]]:
		cid_low = str(conversation_id).strip().lower() if conversation_id else None
		return [rec for rec in AtomicJsonlAppender(Path(turns_dir) / cls.WORKTREE_LANDINGS_FILENAME).read_records() if cls.__matches_cid(rec, cid_low)]
	# 2026-12-28
	# "Resolve clean non-tested worktree landings in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1135
	# @used-by tests/101–120/106.py::T106::t19
	# @used-by tests/241–260/256.py::T256::t9
	@classmethod
	def resolve_landed_times(cls, turns_dirs: Sequence[Path], cid: str, norm_path_fn: Callable[[Path | str], str]) -> dict[str, float]:
		# 2026-12-30
		# "Use cleanup timestamp after verified fast-forward merge in LandedRepoResolutionSpecification":
		# https://github.com/dmitry-ai/harness/issues/1344
		return cls.__resolve_channels(turns_dirs, cid, norm_path_fn)[0]