# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Implement ThrashCircuitState and ArchThrashGate anti-thrashing circuit breaker": https://github.com/dmitry-ai/harness/issues/520
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Core.lib.git import df_git_root
# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
from Df.Harness.Gate.ArchThrashCommandParser import ArchThrashCommandParser
import json
import re
import tempfile
# @used-by :mod:`agent_tools.gates.arch_thrash`
class ArchThrashGate:
	NAME = 'ARCH-THRASH-GATE'
	PRIORITY = 135
	TOOLS = frozenset({'edit_file', 'invoke_subagent', 'run_command', 'write_file'})
	__SKIP_PARTS = frozenset({'.agents', '.git', '.venv', '__pycache__', 'build', 'dist', 'node_modules', 'out', 'target', 'venv', '\ua616', '\ua66e'})
	# @used-by :meth:`ArchThrashGate.__check_dispatch()`
	@staticmethod
	def __candidate_roots(prefix_roots: list[Path], cwd: Path | None) -> list[Path]:
		from Df.Harness.Arch.Enforcement import Enforcement
		raw = [pr for pr in prefix_roots if pr.is_dir()]
		raw.extend((ArchThrashGate.__index_root(p) for p in Enforcement.arch_index_paths(None, cwd)))
		seen: set[str] = set()
		out: list[Path] = []
		for cand in raw:
			res = cand.resolve()
			key = str(res).lower()
			if key not in seen:
				seen.add(key)
				out.append(res)
		non_wt = [rt for rt in out if not ArchThrashGate.__is_worktree_path(rt)]
		return non_wt or out
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`ArchThrashGate.check()`
	@staticmethod
	def __check_command(args: dict, payload: dict) -> str | None:
		cmd = str(args.get('CommandLine') or '').strip()
		r: str | None = None
		if 'arch-prepare' in cmd:
			from Df.Harness.Arch.ReviewStore import ReviewStore
			cwd, sid = (ArchThrashGate.__cwd(payload), ArchThrashGate.__session_id(payload))
			for parsed in ArchThrashCommandParser.parse_prepare_commands(cmd, cwd, sid):
				bound_tk = ArchThrashGate.__resolve_bound_lite_turn_key(payload, parsed['project'], parsed['parent_id'])
				r = ReviewStore.check_prepare_command_thrash(parsed['project'], parsed['parent_id'], issue_url=parsed['issue_url'], subject_kind=parsed['kind'], repo=parsed['repo'], files=parsed['files'] or None, response_file=parsed['response_file'], spec_file=parsed['spec_file'], bound_lite_turn_key=bound_tk)
				if None is not r:
					break
		return r
	# @used-by :meth:`ArchThrashGate.check()`
	@staticmethod
	def __check_dispatch(args: dict, payload: dict) -> str | None:
		r: str | None = None
		if 'arch-auditor' == str(args.get('TypeName') or '').strip():
			# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
			refs = ArchThrashCommandParser.extract_package_refs(str(args.get('Prompt') or ''))
			if refs:
				from Df.Harness.Arch.ReviewStore import ReviewStore
				sid, cwd = (ArchThrashGate.__session_id(payload), ArchThrashGate.__cwd(payload))
				pkg_refs = [ref for _, ref in refs]
				pref_roots = [pr for pr, _ in refs if None is not pr]
				for root in ArchThrashGate.__candidate_roots(pref_roots, cwd):
					res = ReviewStore.mark_packages_dispatched(root, pkg_refs, parent_id=sid)
					if not res['allowed']:
						r = str(res.get('reason') or 'ARCH-THRASH-GATE: Dispatch blocked.')
						break
					if res.get('matched_count'):
						break
		return r
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`ArchThrashGate.check()`
	@staticmethod
	def __check_write(name: str, args: dict, payload: dict) -> str | None:
		r: str | None = None
		resolved = ArchThrashGate.__resolve_write_target(args, payload)
		if None is not resolved:
			from Df.Harness.Arch.Enforcement import Enforcement
			repo, target, rel, cwd = resolved
			store_root, local_idx, cross_idx = ArchThrashGate.__write_index_context(repo, cwd)
			v2_idx = [p for rt in (store_root, repo, cwd) if None is not rt and None is not (p := ArchThrashGate.__index_file_for(rt))]
			all_idx = [*local_idx, *cross_idx, *v2_idx]
			if Enforcement.is_arch_governed(repo, store_root or cwd, payload, all_idx) or (None is not cwd and Enforcement.is_arch_governed(repo, cwd, payload, all_idx)):
				r = ArchThrashGate.__eval_governed_write(name, args, payload, target, rel, repo, store_root, local_idx, cross_idx)
		return r
	# @used-by :meth:`ArchThrashGate.__write_index_context()`
	@staticmethod
	def __cross_index_paths(repo: Path | None, cwd: Path | None, local_idx: list[Path]) -> list[Path]:
		from Df.Harness.Arch.Enforcement import Enforcement
		from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
		seen = {str(p).lower() for p in local_idx}
		cands: list[Path] = list(Enforcement.arch_index_paths(None, cwd)) if None is not repo and None is not cwd else []
		h_root = RepoReceiptSpecification.harness_arch_root()
		if None is not h_root and None is not repo and ((not ArchThrashGate.__is_in_tempdir(repo)) or ArchThrashGate.__is_in_tempdir(h_root)):
			cands.append(h_root.resolve() / '\ua616/data/arch-reviews/index.json')
		out: list[Path] = []
		for cand in cands:
			key = str(cand).lower()
			if key not in seen:
				seen.add(key)
				out.append(cand)
		return out
	# @used-by :meth:`ArchThrashGate.__check_command()`
	# @used-by :meth:`ArchThrashGate.__check_dispatch()`
	# @used-by :meth:`ArchThrashGate.__resolve_write_target()`
	@staticmethod
	def __cwd(payload: dict) -> Path | None:
		raw = str(payload.get('cwd') or '').strip()
		return Path(raw).resolve() if raw else None
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`ArchThrashGate.__check_write()`
	@staticmethod
	def __eval_governed_write(name: str, args: dict, payload: dict, target: Path, rel: str, repo: Path | None, store_root: Path | None, local_idx: list[Path], cross_idx: list[Path]) -> str | None:
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Arch.ThrashCircuitState import ThrashCircuitState
		from agent_tools.tdd.enforcement import _compute_edited_content
		old_text, new_text, _, _ = _compute_edited_content(name, args, target)
		r: str | None = None
		if None is not new_text and None is not store_root:
			slug = ThrashCircuitState.resolve_repo_slug(repo)
			read_idx = ArchThrashGate.__load_scoped_thrash_index(repo, local_idx, cross_idx, repo_slug=slug)
			sid = ArchThrashGate.__session_id(payload)
			bound_tk = ArchThrashGate.__resolve_bound_lite_turn_key(payload, store_root, sid)
			r = ReviewStore.check_write_thrash(store_root, sid, rel, old_text, new_text, read_index=read_idx, repo_root=repo, repo_slug=slug, bound_lite_turn_key=bound_tk)
		return r
	# @used-by :meth:`ArchThrashGate.__select_write_store_root()`
	@staticmethod
	def __has_workspace_dir(rt: Path) -> bool:
		return (rt / '\ua616').is_dir() or (rt / '_/\ua616').is_dir()
	# @used-by :meth:`ArchThrashGate.__check_write()`
	# @used-by :meth:`ArchThrashGate.__read_index_json()`
	# @used-by :meth:`ArchThrashGate.__select_write_store_root()`
	@staticmethod
	def __index_file_for(rt: Path) -> Path | None:
		p1, p2 = (rt / '\ua616/data/arch-reviews/index.json', rt / '_/\ua616/data/arch-reviews/index.json')
		return p1 if p1.is_file() else (p2 if p2.is_file() else None)
	# @used-by :meth:`ArchThrashGate.__candidate_roots()`
	# @used-by :meth:`ArchThrashGate.__load_scoped_thrash_index()`
	# @used-by :meth:`ArchThrashGate.__read_index_json()`
	# @used-by :meth:`ArchThrashGate.__write_index_context()`
	@staticmethod
	def __index_root(idx_p: Path) -> Path:
		anc = idx_p.parents[3]
		return idx_p.parents[4] if 4 < len(idx_p.parents) and '_' == anc.name else anc
	# @used-by :meth:`ArchThrashGate.__cross_index_paths()`
	@staticmethod
	def __is_in_tempdir(path: Path) -> bool:
		try:
			r = Path(path).resolve().is_relative_to(Path(tempfile.gettempdir()).resolve())
		except (OSError, ValueError):
			r = False
		return r
	# @used-by :meth:`ArchThrashGate.__candidate_roots()`
	# @used-by :meth:`ArchThrashGate.__load_scoped_thrash_index()`
	# @used-by :meth:`ArchThrashGate.__select_write_store_root()`
	# @used-by :meth:`ArchThrashGate.__write_index_context()`
	@staticmethod
	def __is_worktree_path(root: Path) -> bool:
		return 2 <= len(root.parents) and 'worktrees' == root.parent.name and 'data' == root.parents[1].name
	# @used-by :meth:`ArchThrashGate.__eval_governed_write()`
	@staticmethod
	def __load_scoped_thrash_index(repo: Path | None, local_idx: list[Path], cross_idx: list[Path], *, repo_slug: str | None=None) -> dict[str, Any]:
		from Df.Harness.Arch.ThrashCircuitState import ThrashCircuitState
		merged: dict[str, Any] = {'packages': {}, 'thrash_circuits': {}}
		pairs = [(p, False) for p in local_idx] + ([(p, True) for p in cross_idx] if None is not repo else [])
		for idx_p, is_cross in pairs:
			if not ArchThrashGate.__is_worktree_path(ArchThrashGate.__index_root(idx_p)):
				data = ArchThrashGate.__read_index_json(idx_p)
				if None is not data:
					ThrashCircuitState.merge_scoped_index(merged, data, repo, repo_slug=repo_slug, cross_repo=is_cross)
		return merged
	# @used-by :meth:`ArchThrashGate.__load_scoped_thrash_index()`
	@staticmethod
	def __read_index_json(idx_p: Path) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		cand = idx_p if idx_p.is_file() else ArchThrashGate.__index_file_for(ArchThrashGate.__index_root(idx_p))
		if None is not cand:
			try:
				data = json.loads(cand.read_text(encoding='utf-8'))
				if isinstance(data, dict):
					r = data
			except (OSError, ValueError):
				r = None
		return r
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`ArchThrashGate.__check_command()`
	# @used-by :meth:`ArchThrashGate.__eval_governed_write()`
	@staticmethod
	def __resolve_bound_lite_turn_key(payload: dict, target_project: Path | None, eff_parent_id: str | None) -> str | None:
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		from Df.Harness.lib.lite_lease import dfh_resolve_turn_lite_lease, dfh_same_turns_root
		binding = GateEnforcementPolicy.resolve_pre_tool_turn_binding(payload)
		if None is binding:
			r: str | None = None
		else:
			turns_dir, sid, turn_key = binding
			pid = str(eff_parent_id or '').strip()
			same_owner = bool(pid) and sid.strip().lower() == pid.lower()
			same_root = None is not target_project and dfh_same_turns_root(turns_dir, target_project, conversation_id=pid)
			lease = dfh_resolve_turn_lite_lease(turns_dir, sid, turn_key, allow_prepared=False, require_on_disk_turn=True) if same_owner and same_root else None
			r = turn_key if None is not lease else ''
		return r
	# @used-by :meth:`ArchThrashGate.__check_write()`
	@staticmethod
	def __resolve_write_target(args: dict, payload: dict) -> tuple[Path | None, Path, str, Path | None] | None:
		raw_p = str(args.get('Path') or '').strip()
		r: tuple[Path | None, Path, str, Path | None] | None = None
		if raw_p:
			from agent_tools.shell_audit import normalize_host_path
			from agent_tools.tdd.classifier import classify_code_path
			cwd = ArchThrashGate.__cwd(payload)
			cand = normalize_host_path(raw_p)
			target = cand.resolve() if cand.is_absolute() else ((cwd / cand).resolve() if None is not cwd else cand.resolve())
			repo = df_git_root(target)
			rel = target.relative_to(repo).as_posix() if None is not repo and target.is_relative_to(repo) else target.name
			skipped = any((part in ArchThrashGate.__SKIP_PARTS or part.lower() in ArchThrashGate.__SKIP_PARTS for part in Path(rel).parts))
			if (not skipped) and 'production' == classify_code_path(Path(rel)):
				r = (repo, target, rel, cwd)
		return r
	# @used-by :meth:`ArchThrashGate.__write_index_context()`
	@staticmethod
	def __select_write_store_root(non_wt: list[Path], cross_roots: list[Path], repo: Path | None, cwd: Path | None) -> Path | None:
		r = next((rt for rt in reversed(non_wt) if None is not ArchThrashGate.__index_file_for(rt)), None)
		if None is r and (not any((ArchThrashGate.__has_workspace_dir(rt) for rt in non_wt))):
			r = next((rt for rt in cross_roots if None is not ArchThrashGate.__index_file_for(rt)), None) or next((rt for rt in cross_roots if ArchThrashGate.__has_workspace_dir(rt)), None)
		if None is r:
			r = non_wt[-1] if non_wt else (cwd if None is not cwd and (not ArchThrashGate.__is_worktree_path(cwd)) else repo)
		return r
	# @used-by :meth:`ArchThrashGate.__check_command()`
	# @used-by :meth:`ArchThrashGate.__check_dispatch()`
	# @used-by :meth:`ArchThrashGate.__eval_governed_write()`
	@staticmethod
	def __session_id(payload: dict) -> str | None:
		cid = next((str(payload[k]) for k in ('conversationId', 'conversation_id', 'sessionId', 'session_id') if payload.get(k)), None)
		if None is cid and payload.get('transcriptPath'):
			m = re.search(r'(?:^|[\\/])brain[\\/]([0-9a-fA-F-]{36})[\\/]', str(payload['transcriptPath']))
			cid = m.group(1) if None is not m else None
		return cid
	# @used-by :meth:`ArchThrashGate.__check_write()`
	@staticmethod
	def __write_index_context(repo: Path | None, cwd: Path | None) -> tuple[Path | None, list[Path], list[Path]]:
		from Df.Harness.Arch.Enforcement import Enforcement
		local_idx = Enforcement.arch_index_paths(repo, None) if None is not repo else Enforcement.arch_index_paths(None, cwd)
		cross_idx = ArchThrashGate.__cross_index_paths(repo, cwd, local_idx)
		non_wt = [rt for p in local_idx if not ArchThrashGate.__is_worktree_path(rt := ArchThrashGate.__index_root(p))]
		cross_roots = [rt for p in cross_idx if not ArchThrashGate.__is_worktree_path(rt := ArchThrashGate.__index_root(p))]
		return (ArchThrashGate.__select_write_store_root(non_wt, cross_roots, repo, cwd), local_idx, cross_idx)
	# @used-by :func:`agent_tools.gates.arch_thrash.check()`
	# @used-by :meth:`test_arch_cross_issue_design_isolation.CrossIssueDesignIsolationTests.test_05_transcript_bound_and_multi_scope_write_gating()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_arch_thrash_gate_write_and_edit_escape_churn_codec_exemption_and_tripped_lock()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_r1_remediation_escape_extraction_worktree_store_and_idempotent_replay()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_r2_f3_stale_worktree_and_cross_repo_write_lock()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_r3_f1_reverse_cross_repo_and_stale_worktree_write_isolation()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_r3_f3_v2_nested_prefix_root_and_write_index_context()`
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		pay = payload or {}
		if 'invoke_subagent' == name:
			r = ArchThrashGate.__check_dispatch(args, pay)
		elif 'run_command' == name:
			r = ArchThrashGate.__check_command(args, pay)
		elif name in ('write_file', 'edit_file'):
			r = ArchThrashGate.__check_write(name, args, pay)
		else:
			r = None
		return r
