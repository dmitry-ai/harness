# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
from Df.Core.lib.git import df_git_root
from Df.Core.lib.state import df_is_windows
# 2026-12-02 "Implement one-shot lite lease store and user-authorized CLI commands": https://github.com/dmitry-ai/harness/issues/524
from Df.Harness.lib.hook_runtime_ops import AUX_TURN_SUFFIXES
import json
import time
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class WorktreeIsolationGate:
	NAME = 'EXEC-5-WORKTREE-GATE'
	PRIORITY = 97
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	STALLED_FAILED_TURN_MAX_AGE_SECONDS = 900
	TOOLS = frozenset({'write_file', 'edit_file', 'run_command'})
	__ACTIVE_TURN_MAX_AGE_SECONDS = 86400
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	__CALLER_ID_KEYS = ('conversationId', 'conversation_id', 'sessionId', 'session_id')
	# 2026-12-01 "Exempt non-code intermediary artifacts in WorktreeIsolationGate": https://github.com/dmitry-ai/harness/issues/503
	__INTERMEDIARY_PREFIXES = tuple((tuple((s.casefold() for s in p)) for p in (('\u2c0f', '\u227b', '\u2659'), ('Artifacts', '\u227b', 'Intermediary'))))
	__META_PARTS = frozenset({'.git', '__pycache__', 'node_modules', '\ua616', '\ua66e', '\U0001f56e'})
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	__SERVER_OVERLAY_RELS = ('\ua616/paths.json', '.agents/paths.json', '_/\ua616/paths.json')
	__SERVER_SITE_PREFIXES = ('apache/conf/sites/', 'nginx/conf/sites/')
	__SERVER_SITE_VARS = ('${APACHE_SITES_DIR}', '${NGINX_SITES_DIR}')
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`WorktreeIsolationGate.__collect_turns_in_dir()`
	@staticmethod
	def __active_turn_entry(path: Path, cutoff: float, now: float) -> tuple[str, str, dict] | None:
		r: tuple[str, str, dict] | None = None
		try:
			data = json.loads(path.read_text(encoding='utf-8-sig'))
		except (OSError, ValueError):
			data = None
		if isinstance(data, dict) and 'open' == data.get('status'):
			ts = WorktreeIsolationGate.__turn_timestamp(data, path)
			if cutoff <= ts and (not WorktreeIsolationGate.__is_stalled_failed_turn(data, ts, now)):
				tk = str(data.get('key') or data.get('turn_key') or path.stem).strip() or path.stem
				tid = str(data.get('conversation_id') or tk).strip() or tk
				r = (tid, tk, data)
		return r
	# 2026-12-21 "Implement SHA-256 COMPACT-1 verification and live active_worktrees diagnostics": https://github.com/dmitry-ai/harness/issues/806
	# @used-by :meth:`WorktreeIsolationGate.__evaluate_main_checkout()`
	@staticmethod
	def __active_worktrees_hint(repo_root: Path, cwd: str | None) -> str:
		from Df.Harness.Git.ActiveWorktreeLocator import ActiveWorktreeLocator
		extra = (cwd,) if cwd and str(cwd).strip() else ()
		wts = ActiveWorktreeLocator.list_active_worktrees(repo_root, extra_roots=extra)
		paths = [f"{wt['path']} ({wt['branch']})" if wt.get('branch') else wt['path'] for wt in wts]
		return f" Active worktrees: {', '.join(paths)}." if paths else ''
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`WorktreeIsolationGate.__evaluate_main_checkout()`
	# @used-by :meth:`WorktreeIsolationGate.__is_non_overlapping_server_site()`
	@classmethod
	def __caller_id(cls, payload: dict | None) -> str:
		p = payload if isinstance(payload, dict) else {}
		return next((str(p.get(k) or '').strip().casefold() for k in cls.__CALLER_ID_KEYS if str(p.get(k) or '').strip()), '')
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`WorktreeIsolationGate.__collect_repo_turns()`
	@staticmethod
	def __candidate_turns_dirs(repo_root: Path, repo_owner: Path | None, cwd: str | None) -> list[tuple[Path, Path]]:
		roots = [repo_root]
		if None is not repo_owner and repo_owner != repo_root:
			roots.append(repo_owner)
		if cwd and str(cwd).strip():
			roots.append(Path(str(cwd)).resolve())
		found, seen = ([], set())
		for base in roots:
			for anc in (base, *base.parents)[:7]:
				for rel in ('\ua616/data/turns', '_/\ua616/data/turns'):
					cand = anc / rel
					key = str(cand).casefold()
					if key not in seen and cand.is_dir():
						seen.add(key)
						found.append((cand, anc))
		return found
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`WorktreeIsolationGate.__evaluate_main_checkout()`
	@classmethod
	def __collect_repo_turns(cls, repo_root: Path, cwd: str | None) -> tuple[dict[str, tuple[dict, tuple[str, ...]]], Path | None]:
		from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
		repo_owner = RepoOwnerResolver.resolve_repo_owner(repo_root, allow_registry_scan=False)
		now = time.time()
		cutoff = now - max(60, int(cls.__ACTIVE_TURN_MAX_AGE_SECONDS))
		active, matched_tdir = ({}, None)
		for tdir, tdir_owner in cls.__candidate_turns_dirs(repo_root, repo_owner, cwd):
			hits = cls.__collect_turns_in_dir(tdir, (repo_root, repo_owner, tdir_owner), cutoff, now)
			if hits:
				matched_tdir = matched_tdir if None is not matched_tdir else tdir
				cls.__merge_turn_hits(active, hits)
		return (active, matched_tdir)
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`WorktreeIsolationGate.__collect_repo_turns()`
	@classmethod
	def __collect_turns_in_dir(cls, turns_dir: Path, scope: tuple[Path, Path | None, Path], cutoff: float, now: float) -> dict[str, tuple[list[dict], tuple[str, ...]]]:
		from Df.Harness.Gate.RepoTouchLedger import RepoTouchLedger
		repo_root, repo_owner, tdir_owner = scope
		repo_key = cls.__norm_path(repo_root)
		out: dict[str, tuple[list[dict], tuple[str, ...]]] = {}
		try:
			entries = list(turns_dir.glob('*.json'))
		except OSError:
			entries = []
		for path in entries:
			if not path.name.endswith(AUX_TURN_SUFFIXES):
				ent = cls.__active_turn_entry(path, cutoff, now)
				if None is not ent:
					ledger = RepoTouchLedger.read_turn_repos(turns_dir, ent[1])
					if repo_key in ledger or cls.__turn_targets_repo(ent[2], repo_root, repo_owner, tdir_owner):
						cls.__merge_turn_hits(out, {ent[0].casefold(): ([ent[2]], ledger.get(repo_key, ()))})
		return out
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`WorktreeIsolationGate.check()`
	@classmethod
	def __evaluate_main_checkout(cls, name: str, repo_root: Path, target_rel: str, payload: dict | None) -> str | None:
		from agent_tools.runtime_snapshot import is_harness_code_repo
		cwd_val = (payload or {}).get('cwd')
		cwd = cwd_val if isinstance(cwd_val, str) else None
		r: str | None = None
		if is_harness_code_repo(repo_root):
			r = f'EXEC-5: Direct {name} inside Harness main checkout ({repo_root.as_posix()}) is prohibited; create an isolated linked worktree via harness.py worktree-begin "{repo_root.as_posix()}" --task <task-id> and land via worktree-land.'
		else:
			active, tdir = cls.__collect_repo_turns(repo_root, cwd)
			cur_cid = cls.__caller_id(payload)
			eff_turns = len(active) + (1 if cur_cid and cur_cid not in active else 0)
			if 2 <= eff_turns and None is not tdir and (not cls.__is_non_overlapping_server_site(repo_root, target_rel, active, payload)):
				r = f'EXEC-5: Direct {name} inside main checkout ({repo_root.as_posix()}) is blocked while {eff_turns} concurrent open turns are active in {tdir.as_posix()}; create an isolated linked worktree via harness.py worktree-begin "{repo_root.as_posix()}" --task <task-id>.'
		# 2026-12-21 "Implement SHA-256 COMPACT-1 verification and live active_worktrees diagnostics": https://github.com/dmitry-ai/harness/issues/806
		if None is not r:
			r = r + cls.__active_worktrees_hint(repo_root, cwd)
		return r
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`WorktreeIsolationGate.check()`
	@staticmethod
	def __governed_target(raw: str, cwd: str | None) -> tuple[Path, str] | None:
		r: tuple[Path, str] | None = None
		full = WorktreeIsolationGate.__resolve_target_path(raw, cwd)
		repo_root = df_git_root(full)
		if None is not repo_root:
			try:
				rel = full.relative_to(repo_root).as_posix()
			except ValueError:
				rel = ''
			# 2026-12-01 "Exempt non-code intermediary artifacts in WorktreeIsolationGate": https://github.com/dmitry-ai/harness/issues/503
			if rel and (not WorktreeIsolationGate.__is_meta_rel(rel)) and (not WorktreeIsolationGate.__is_intermediary_rel(rel, repo_root)):
				r = (repo_root, rel)
		return r
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`WorktreeIsolationGate.__is_server_site_target()`
	@classmethod
	def __is_configured_site_file(cls, repo_root: Path, target_rel: str) -> bool:
		r = False
		try:
			from Df.Harness.lib.path_resolve import dfh_load_registry
			reg = dfh_load_registry()
			full = cls.__norm_path(repo_root / target_rel)
			for var in cls.__SERVER_SITE_VARS:
				raw = reg.expand(var)
				if raw and '${' not in raw:
					base = cls.__norm_path(Path(raw))
					if full.startswith(f'{base}/') and len(full) > len(base) + 1:
						r = True
						break
		except (OSError, ValueError):
			r = False
		return r
	# 2026-12-01 "Exempt non-code intermediary artifacts in WorktreeIsolationGate": https://github.com/dmitry-ai/harness/issues/503
	# @used-by :meth:`WorktreeIsolationGate.__governed_target()`
	@staticmethod
	def __is_intermediary_rel(rel_posix: str, repo_root: Path) -> bool:
		from agent_tools.runtime_snapshot import is_harness_code_repo
		parts = [p.casefold() for p in rel_posix.replace('\\', '/').split('/') if p and '.' != p]
		return (not is_harness_code_repo(repo_root)) and 4 <= len(parts) and tuple(parts[:3]) in WorktreeIsolationGate.__INTERMEDIARY_PREFIXES
	# @used-by :meth:`WorktreeIsolationGate.__governed_target()`
	@staticmethod
	def __is_meta_rel(rel_posix: str) -> bool:
		parts = [p.casefold() for p in rel_posix.replace('\\', '/').split('/') if p and '.' != p]
		return (not parts) or any((part in WorktreeIsolationGate.__META_PARTS for part in parts))
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`WorktreeIsolationGate.__evaluate_main_checkout()`
	@classmethod
	def __is_non_overlapping_server_site(cls, repo_root: Path, target_rel: str, active: dict[str, tuple[list[dict], tuple[str, ...]]], payload: dict | None) -> bool:
		r = False
		if cls.__is_server_site_target(repo_root, target_rel):
			cur_cid = cls.__caller_id(payload)
			want_rel = cls.__norm_rel(target_rel)
			r = not any((want_rel in rels or any((cls.__lifecycle_touches_rel(d, repo_root, want_rel) for d in docs)) for tid, (docs, rels) in active.items() if (not cur_cid) or tid != cur_cid))
		return r
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`WorktreeIsolationGate.__is_server_site_target()`
	@classmethod
	def __is_server_profile_repo(cls, repo_root: Path) -> bool:
		r = False
		for rel in cls.__SERVER_OVERLAY_RELS:
			cand = repo_root / rel
			if cand.is_file():
				try:
					doc = json.loads(cand.read_text(encoding='utf-8-sig'))
				except (OSError, ValueError):
					doc = None
				if isinstance(doc, dict) and 'server' == str(doc.get('profile') or '').strip().lower():
					r = True
					break
		if not r:
			r = cls.__matches_global_server_root(repo_root)
		return r
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`WorktreeIsolationGate.__is_non_overlapping_server_site()`
	@classmethod
	def __is_server_site_target(cls, repo_root: Path, target_rel: str) -> bool:
		norm = cls.__norm_rel(target_rel)
		parts = [p for p in norm.split('/') if p]
		if '..' in parts:
			r = False
		elif cls.__is_configured_site_file(repo_root, target_rel):
			r = True
		else:
			r = any((norm.startswith(pfx) and len(norm) > len(pfx) for pfx in cls.__SERVER_SITE_PREFIXES)) and cls.__is_server_profile_repo(repo_root)
		return r
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`WorktreeIsolationGate.__active_turn_entry()`
	@staticmethod
	def __is_stalled_failed_turn(data: dict, ts: float, now: float) -> bool:
		rc = data.get('readiness_check')
		return isinstance(rc, dict) and (False is rc.get('verified')) and WorktreeIsolationGate.STALLED_FAILED_TURN_MAX_AGE_SECONDS < now - ts
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`WorktreeIsolationGate.__is_non_overlapping_server_site()`
	@classmethod
	def __lifecycle_touches_rel(cls, data: dict, repo_root: Path, want_rel: str) -> bool:
		lc = data.get('code_lifecycle_check') if isinstance(data.get('code_lifecycle_check'), dict) else {}
		tr = lc.get('touched_repos') if isinstance(lc.get('touched_repos'), dict) else {}
		return any((cls.__norm_rel(x) == want_rel for k, vs in tr.items() if cls.__same_path(k, repo_root) and isinstance(vs, (list, tuple)) for x in vs))
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`WorktreeIsolationGate.__is_server_profile_repo()`
	@classmethod
	def __matches_global_server_root(cls, repo_root: Path) -> bool:
		r = False
		try:
			from Df.Harness.lib.path_resolve import dfh_load_registry
			srv = dfh_load_registry().expand('${SERVER_ROOT}')
			r = bool(srv) and '${' not in srv and cls.__same_path(repo_root, Path(srv))
		except (OSError, ValueError):
			r = False
		return r
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`WorktreeIsolationGate.__collect_repo_turns()`
	# @used-by :meth:`WorktreeIsolationGate.__collect_turns_in_dir()`
	@staticmethod
	def __merge_turn_hits(dst: dict[str, tuple[list[dict], tuple[str, ...]]], hits: dict[str, tuple[list[dict], tuple[str, ...]]]) -> None:
		for raw_k, (docs, rels) in hits.items():
			key = raw_k.casefold()
			if key not in dst:
				dst[key] = (list(docs), tuple(sorted(set(rels))))
			else:
				prev_docs, prev_rels = dst[key]
				dst[key] = ([*prev_docs, *docs], tuple(sorted(set(prev_rels) | set(rels))))
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`WorktreeIsolationGate.__collect_turns_in_dir()`
	# @used-by :meth:`WorktreeIsolationGate.__is_configured_site_file()`
	# @used-by :meth:`WorktreeIsolationGate.__same_path()`
	# @used-by :meth:`WorktreeIsolationGate.__turn_targets_repo()`
	@staticmethod
	def __norm_path(raw: Path | str) -> str:
		try:
			txt = Path(raw).resolve().as_posix()
		except OSError:
			txt = str(raw).replace('\\', '/')
		return txt.rstrip('/').casefold() if df_is_windows() else txt.rstrip('/')
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`WorktreeIsolationGate.__is_non_overlapping_server_site()`
	# @used-by :meth:`WorktreeIsolationGate.__is_server_site_target()`
	# @used-by :meth:`WorktreeIsolationGate.__lifecycle_touches_rel()`
	@staticmethod
	def __norm_rel(raw: str) -> str:
		norm = str(raw or '').replace('\\', '/')
		while norm.startswith('./'):
			norm = norm.removeprefix('./')
		return norm.casefold()
	# @used-by :meth:`WorktreeIsolationGate.__governed_target()`
	@staticmethod
	def __resolve_target_path(raw: str, cwd: str | None) -> Path:
		text = raw.strip()
		if df_is_windows() and 3 <= len(text) and '/' == text[0] and text[1].isalpha() and '/' == text[2]:
			text = f'{text[1]}:{text[2:]}'
		cand = Path(text)
		if not cand.is_absolute() and cwd and str(cwd).strip():
			cand = Path(str(cwd)) / cand
		try:
			r = cand.resolve()
		except OSError:
			r = cand
		return r
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`WorktreeIsolationGate.__lifecycle_touches_rel()`
	# @used-by :meth:`WorktreeIsolationGate.__matches_global_server_root()`
	# @used-by :meth:`WorktreeIsolationGate.__turn_targets_repo()`
	@classmethod
	def __same_path(cls, left: Path | str, right: Path | str) -> bool:
		return cls.__norm_path(left) == cls.__norm_path(right)
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`WorktreeIsolationGate.__collect_turns_in_dir()`
	@classmethod
	def __turn_targets_repo(cls, data: dict, repo_root: Path, repo_owner: Path | None, tdir_owner: Path) -> bool:
		raw_pr = str(data.get('project_root') or '').strip()
		own_tdir = cls.__same_path(tdir_owner, repo_root) or (None is not repo_owner and cls.__same_path(tdir_owner, repo_owner))
		pr_path: Path | None = Path(raw_pr) if raw_pr else (tdir_owner if own_tdir else None)
		by_owner = None is not pr_path and (cls.__same_path(pr_path, repo_root) or (None is not repo_owner and cls.__same_path(pr_path, repo_owner)))
		if by_owner:
			r = True
		else:
			lc = data.get('code_lifecycle_check') if isinstance(data.get('code_lifecycle_check'), dict) else {}
			tr = lc.get('touched_repos') if isinstance(lc.get('touched_repos'), dict) else {}
			repo_key = cls.__norm_path(repo_root)
			r = any((cls.__norm_path(k) == repo_key for k in tr if str(k).strip()))
		return r
	# @used-by :meth:`WorktreeIsolationGate.__active_turn_entry()`
	@staticmethod
	def __turn_timestamp(data: dict, path: Path) -> float:
		r = 0.0
		for key in ('updated_at', 'created_at'):
			val = data.get(key)
			if isinstance(val, str) and val.strip():
				try:
					dt = datetime.fromisoformat(val.strip().replace('Z', '+00:00'))
					r = (dt if None is not dt.tzinfo else dt.replace(tzinfo=timezone.utc)).timestamp()
					break
				except ValueError:
					pass
		if 0.0 == r:
			try:
				r = path.stat().st_mtime
			except OSError:
				r = 0.0
		return r
	# @used-by :func:`agent_tools.gates.worktree_isolation.check()`
	# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.__is_protected_main_checkout()`
	# @used-by tests/41–60/42.py::T42::t7
	# @used-by tests/41–60/53.py::T53::t1
	# @used-by tests/41–60/53.py::T53::t10
	# @used-by tests/41–60/53.py::T53::t2
	# @used-by tests/41–60/53.py::T53::t3
	# @used-by tests/41–60/53.py::T53::t7
	# @used-by tests/41–60/53.py::T53::t9
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		r = None
		if 'run_command' == name:
			from agent_tools.worktree_guard import prohibited_worktree_shell_deletions
			viols = prohibited_worktree_shell_deletions(str(args.get('CommandLine') or ''))
			r = '; '.join(viols) if viols else None
		elif name in WorktreeIsolationGate.TOOLS:
			raw = args.get('Path') or args.get('path') or args.get('TargetFile') or ''
			if isinstance(raw, str) and raw.strip():
				cwd_val = (payload or {}).get('cwd')
				cwd = cwd_val if isinstance(cwd_val, str) else None
				# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
				hit = WorktreeIsolationGate.__governed_target(raw, cwd)
				if None is not hit:
					from agent_tools.worktree_flow import is_linked_worktree
					if not is_linked_worktree(hit[0]):
						r = WorktreeIsolationGate.__evaluate_main_checkout(name, hit[0], hit[1], payload)
		return r