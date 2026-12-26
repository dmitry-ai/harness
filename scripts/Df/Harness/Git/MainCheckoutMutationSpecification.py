# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Enforce dual-layer main-checkout Git mutation guard with lease-bound WorktreeMerger token":
# https://github.com/dmitry-ai/harness/issues/840
from __future__ import annotations
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
import os
class MainCheckoutMutationSpecification:
	__DEFAULT_TTL_SECONDS = 120.0
	__HEX_CHARS = frozenset('0123456789abcdefABCDEF')
	__TAG_FORBIDDEN_FLAGS = frozenset({'-d', '-f', '--delete', '--force'})
	# @used-by :meth:`MainCheckoutMutationSpecification.__is_safe_harness_internal_op()`
	@staticmethod
	def __are_unchecked_out_branches(main_repo: Path, branches: list[str]) -> bool:
		from Df.Harness.Git.RepoGate import RepoGate
		proc = RepoGate(main_repo).run_read(['worktree', 'list', '--porcelain'], check=False)
		r = False
		if 0 == proc.returncode:
			checked_out = {line[len('branch refs/heads/'):].strip() for line in proc.stdout.decode('utf-8', errors='replace').splitlines() if line.startswith('branch refs/heads/')}
			r = not any((b in checked_out for b in branches))
		return r
	# @used-by :meth:`MainCheckoutMutationSpecification.merger_lease_scope()`
	@classmethod
	def __clear_lease_auth(cls, auth_path: Path, token: str) -> None:
		from agent_tools.storage import locked
		with locked(auth_path.with_suffix('.lock')):
			cur = cls.__load_auth(auth_path)
			if isinstance(cur, dict) and token == str(cur.get('token') or ''):
				try:
					auth_path.unlink(missing_ok=True)
				except OSError:
					pass
	# @used-by :meth:`MainCheckoutMutationSpecification.__resolve_candidate_repos()`
	@classmethod
	def __collect_candidate_paths(cls, base_dir: Path, dir_opts: tuple[tuple[str, str], ...], env_map: dict[str, str] | None, push_target: str | None) -> list[Path]:
		cur = Path(base_dir).resolve()
		for raw in (r for k, r in dir_opts if '-C' == k):
			cur = cls.__resolve_rel(cur, raw)
		extras = [r for k, r in dir_opts if '-C' != k]
		extras.extend([(env_map or {}).get(k) or os.environ.get(k) or '' for k in ('GIT_DIR', 'GIT_WORK_TREE')])
		if push_target:
			extras.append(push_target)
		return [cur, *(cls.__resolve_rel(cur, raw_p) for raw_p in extras if raw_p.strip())]
	# @used-by :meth:`MainCheckoutMutationSpecification.__is_authorized_merger_cmd()`
	@classmethod
	def __is_allowed_merger_op(cls, sub: str, rest: list[str] | tuple[str, ...]) -> bool:
		if 'merge' == sub:
			r = '--ff-only' in rest and '--no-ff' not in rest
		elif 'tag' == sub:
			r = not any((t in cls.__TAG_FORBIDDEN_FLAGS for t in rest))
		elif 'branch' == sub:
			r = cls.__is_task_branch_delete(rest)
		else:
			r = False
		return r
	# @used-by :meth:`MainCheckoutMutationSpecification.check_argv()`
	@classmethod
	def __is_authorized_merger_cmd(cls, main_repo: Path, sub: str, rest: list[str] | tuple[str, ...], leases_dir: Path | None) -> bool:
		from Df.Harness.Command.GitWriteCommandInspector import GitWriteCommandInspector
		r = False
		env_tok = str(os.environ.get(GitWriteCommandInspector.LEASE_TOKEN_ENV) or '').strip()
		if env_tok and cls.__is_allowed_merger_op(sub, rest):
			auth = cls.__load_auth(cls.__lease_auth_path(main_repo, leases_dir))
			if cls.__is_live_auth(auth, env_tok):
				r = cls.__matches_target_sha(main_repo, sub, rest, str((auth or {}).get('target_sha') or '').strip())
		return r
	# @used-by :meth:`MainCheckoutMutationSpecification.__is_safe_harness_internal_op()`
	@classmethod
	def __is_immutable_daily_tag(cls, rest: list[str] | tuple[str, ...]) -> bool:
		r = False
		if 2 == len(rest) and (not rest[0].startswith('-')) and 40 == len(rest[1]) and all((ch in cls.__HEX_CHARS for ch in rest[1])):
			base, sep, suffix = rest[0].partition('--')
			parts = base.split('-')
			day_ok = 3 == len(parts) and 4 == len(parts[0]) and 2 == len(parts[1]) and 2 == len(parts[2]) and all((p.isdigit() for p in parts))
			r = day_ok and ((not sep) or (suffix.isdigit() and 0 < int(suffix)))
		return r
	# @used-by :meth:`MainCheckoutMutationSpecification.__is_authorized_merger_cmd()`
	@staticmethod
	def __is_live_auth(auth: dict | None, env_tok: str) -> bool:
		from Df.Harness.lib.process import dfh_pid_is_alive
		import hmac
		import time
		r = False
		if isinstance(auth, dict):
			stored = str(auth.get('token') or '').strip()
			pid = auth.get('pid')
			exp = float(auth.get('expires_at') or 0.0)
			if stored and hmac.compare_digest(env_tok, stored) and time.time() <= exp and isinstance(pid, int):
				r = dfh_pid_is_alive(pid)
		return r
	# 2026-12-26 "Wire SCOPE-1 policy overrides into Git hook drivers": https://github.com/dmitry-ai/harness/issues/985
	# @used-by :meth:`MainCheckoutMutationSpecification.verify_or_raise()`
	@classmethod
	def __is_policy_waived(cls, argv: list[str] | tuple[str, ...], cwd: Path | str | None, fallback_repo_root: Path | None, policy) -> bool:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Git.RepoGate import RepoGate
		pol = policy
		if None is pol:
			from agent_tools.git_gate import resolve_git_repo_from_argv
			base = cls.__resolve_base_dir(cwd, fallback_repo_root)
			pol = StageAdapter.resolve_live_policy(resolve_git_repo_from_argv(argv, cwd=base) or base)
		return RepoGate.hook_policy_allows(pol, 'main_checkout_git_mutation', extra_surfaces=('shell',))
	# @used-by :meth:`MainCheckoutMutationSpecification.check_argv()`
	@staticmethod
	def __is_protected_main_checkout(repo_root: Path, cwd: Path | None) -> bool:
		from Df.Harness.Gate.WorktreeIsolationGate import WorktreeIsolationGate
		from agent_tools.runtime_snapshot import is_harness_code_repo
		if (repo_root / '.git').is_file():
			r = False
		elif is_harness_code_repo(repo_root):
			r = True
		else:
			cwd_str = str(cwd) if None is not cwd else None
			r = None is not WorktreeIsolationGate().check('write_file', {'Path': str(repo_root / 'scripts/harness.py')}, {'cwd': cwd_str})
		return r
	# @used-by :meth:`MainCheckoutMutationSpecification.check_argv()`
	@classmethod
	def __is_safe_harness_internal_op(cls, main_repo: Path, sub: str, rest: list[str] | tuple[str, ...]) -> bool:
		if 'tag' == sub:
			r = cls.__is_immutable_daily_tag(rest)
		elif 'branch' == sub and cls.__is_task_branch_delete(rest):
			branches = [t for t in rest if t and (not t.startswith('-'))]
			r = cls.__are_unchecked_out_branches(main_repo, branches)
		else:
			r = False
		return r
	# @used-by :meth:`MainCheckoutMutationSpecification.__is_allowed_merger_op()`
	# @used-by :meth:`MainCheckoutMutationSpecification.__is_safe_harness_internal_op()`
	@staticmethod
	def __is_task_branch_delete(rest: list[str] | tuple[str, ...]) -> bool:
		flags = [t for t in rest if t.startswith('-')]
		pos = [t for t in rest if t and (not t.startswith('-'))]
		return bool(flags) and all((f in ('-d', '-D', '--delete') for f in flags)) and bool(pos) and all((b.startswith('task/') for b in pos))
	# @used-by :meth:`MainCheckoutMutationSpecification.__is_authorized_merger_cmd()`
	# @used-by :meth:`MainCheckoutMutationSpecification.merger_lease_scope()`
	@staticmethod
	def __lease_auth_path(main_repo: Path, leases_dir: Path | None) -> Path:
		from agent_tools.path_registry import project_paths
		import hashlib
		resolved = Path(main_repo).resolve()
		base = Path(leases_dir).resolve() if None is not leases_dir else (project_paths(resolved).data_dir / 'repo-leases')
		repo_hash = hashlib.sha256(resolved.as_posix().lower().encode('utf-8')).hexdigest()[:16]
		return base / f'{repo_hash}.merger-auth.json'
	# @used-by :meth:`MainCheckoutMutationSpecification.__path_to_repo_root()`
	@staticmethod
	def __linked_worktree_from_gitdir(anc: Path) -> Path | None:
		from Df.Harness.Git.HostPathNormalizer import HostPathNormalizer
		r: Path | None = None
		if anc.is_dir() and 'worktrees' == anc.parent.name and (anc / 'gitdir').is_file():
			try:
				raw = (anc / 'gitdir').read_text(encoding='utf-8', errors='replace').strip()
				if raw:
					gp = HostPathNormalizer(raw).normalize()
					resolved = gp.resolve() if gp.is_absolute() else (anc / gp).resolve()
					r = resolved.parent if '.git' == resolved.name else resolved
			except OSError:
				r = None
		return r
	# @used-by :meth:`MainCheckoutMutationSpecification.__clear_lease_auth()`
	# @used-by :meth:`MainCheckoutMutationSpecification.__is_authorized_merger_cmd()`
	@staticmethod
	def __load_auth(auth_path: Path) -> dict | None:
		import json
		r: dict | None = None
		if auth_path.is_file():
			try:
				raw = json.loads(auth_path.read_text(encoding='utf-8'))
				if isinstance(raw, dict):
					r = raw
			except (OSError, ValueError):
				r = None
		return r
	# @used-by :meth:`MainCheckoutMutationSpecification.__is_authorized_merger_cmd()`
	@staticmethod
	def __matches_target_sha(main_repo: Path, sub: str, rest: list[str] | tuple[str, ...], target_sha: str) -> bool:
		r = True
		if 'merge' == sub:
			refs = [t for t in rest if t and (not t.startswith('-'))]
			if (not target_sha) or 1 != len(refs):
				r = False
			else:
				try:
					from Df.Harness.Git.RepoGate import RepoGate
					got = RepoGate(main_repo).git('rev-parse', '--verify', refs[0]).decode('utf-8', errors='replace').strip()
					r = got == target_sha
				except RuntimeError:
					r = False
		return r
	# @used-by :meth:`MainCheckoutMutationSpecification.__resolve_candidate_repos()`
	@classmethod
	def __path_to_repo_root(cls, cand: Path) -> Path | None:
		from Df.Core.lib.git import df_git_root
		resolved = cand.resolve()
		r: Path | None = None
		for anc in (resolved, *resolved.parents):
			wt_root = cls.__linked_worktree_from_gitdir(anc)
			if None is not wt_root:
				r = wt_root
				break
			if '.git' == anc.name and anc.is_dir():
				r = anc.parent
				break
			if (anc / '.git').exists():
				r = anc
				break
		return r if None is not r else df_git_root(resolved)
	# @used-by :meth:`MainCheckoutMutationSpecification.__is_policy_waived()`
	# @used-by :meth:`MainCheckoutMutationSpecification.check_argv()`
	@staticmethod
	def __resolve_base_dir(cwd: Path | str | None, fallback_repo_root: Path | None) -> Path:
		from Df.Harness.Git.HostPathNormalizer import HostPathNormalizer
		if cwd:
			r = HostPathNormalizer(str(cwd)).normalize()
		elif None is not fallback_repo_root:
			r = Path(fallback_repo_root).resolve()
		else:
			r = Path.cwd().resolve()
		return r
	# @used-by :meth:`MainCheckoutMutationSpecification.check_argv()`
	@classmethod
	def __resolve_candidate_repos(cls, base_dir: Path, dir_opts: tuple[tuple[str, str], ...], env_map: dict[str, str] | None, push_target: str | None, fallback_repo_root: Path | None) -> list[Path]:
		cands = cls.__collect_candidate_paths(base_dir, dir_opts, env_map, push_target)
		repos: list[Path] = []
		for cand in cands:
			root = cls.__path_to_repo_root(cand)
			if None is not root and root not in repos:
				repos.append(root)
		if (not repos) and None is not fallback_repo_root:
			fb = cls.__path_to_repo_root(Path(fallback_repo_root))
			if None is not fb:
				repos.append(fb)
		return repos
	# @used-by :meth:`MainCheckoutMutationSpecification.__collect_candidate_paths()`
	@staticmethod
	def __resolve_rel(cur: Path, raw: str) -> Path:
		from Df.Harness.Git.HostPathNormalizer import HostPathNormalizer
		p = HostPathNormalizer(raw).normalize()
		return p.resolve() if p.is_absolute() else (cur / p).resolve()
	# @used-by :meth:`MainCheckoutMutationSpecification.merger_lease_scope()`
	@staticmethod
	def __write_lease_auth(auth_path: Path, token: str, target_sha: str, ttl: float) -> None:
		from agent_tools.storage import locked, replace_bytes
		import json
		import time
		payload = {'token': token, 'pid': os.getpid(), 'target_sha': str(target_sha or '').strip(), 'expires_at': time.time() + max(1.0, float(ttl))}
		auth_path.parent.mkdir(parents=True, exist_ok=True)
		with locked(auth_path.with_suffix('.lock')):
			replace_bytes(auth_path, (json.dumps(payload, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
	# @used-by :meth:`Df.Harness.Gate.MainCheckoutGitMutationGate.MainCheckoutGitMutationGate.__check_mutating_git()`
	# @used-by :meth:`MainCheckoutMutationSpecification.verify_or_raise()`
	@classmethod
	def check_argv(cls, cwd: Path | str | None, argv: list[str] | tuple[str, ...], *, is_agent: bool | None=None, leases_dir: Path | None=None, fallback_repo_root: Path | None=None, env_map: dict[str, str] | None=None, from_pretool: bool=False) -> str | None:
		from Df.Harness.Command.GitWriteCommandInspector import GitWriteCommandInspector
		from Df.Harness.Git.AgentContextDetector import AgentContextDetector
		r: str | None = None
		norm = GitWriteCommandInspector.normalize_git_argv(argv)
		agent = AgentContextDetector().detect() if None is is_agent else bool(is_agent)
		if agent and GitWriteCommandInspector.is_mutating_argv(norm):
			sub_idx, dir_opts = GitWriteCommandInspector.parse_git_argv(norm)
			if None is not sub_idx:
				sub, rest = (str(norm[sub_idx]).lower(), norm[sub_idx + 1:])
				push_target = GitWriteCommandInspector.extract_push_local_target(rest) if 'push' == sub else None
				base = cls.__resolve_base_dir(cwd, fallback_repo_root)
				for repo in cls.__resolve_candidate_repos(base, dir_opts, env_map, push_target, fallback_repo_root):
					if cls.__is_protected_main_checkout(repo, base) and (not cls.__is_authorized_merger_cmd(repo, sub, rest, leases_dir)) and (from_pretool or (not cls.__is_safe_harness_internal_op(repo, sub, rest))):
						r = f'EXEC-5: Direct mutating git {sub} inside protected main checkout ({repo.as_posix()}) is prohibited; work inside a linked worktree and land via harness.py worktree-land.'
						break
		return r
	# @used-by :meth:`Df.Harness.Git.WorktreeMerger.WorktreeMerger.__merge_with_lease_token()`
	@classmethod
	@contextmanager
	def merger_lease_scope(cls, main_repo: Path | str, target_sha: str, *, leases_dir: Path | None=None, ttl: float=__DEFAULT_TTL_SECONDS) -> Iterator[str]:
		from Df.Harness.Command.GitWriteCommandInspector import GitWriteCommandInspector
		from Df.Harness.Git.RepoGate import RepoGate
		import secrets
		resolved = Path(main_repo).resolve()
		repo = RepoGate(resolved).main_repo() if (resolved / '.git').exists() else resolved
		auth_path = cls.__lease_auth_path(repo, leases_dir)
		token = secrets.token_hex(24)
		prev = os.environ.get(GitWriteCommandInspector.LEASE_TOKEN_ENV)
		cls.__write_lease_auth(auth_path, token, target_sha, ttl)
		os.environ[GitWriteCommandInspector.LEASE_TOKEN_ENV] = token
		try:
			yield token
		finally:
			if None is prev:
				os.environ.pop(GitWriteCommandInspector.LEASE_TOKEN_ENV, None)
			else:
				os.environ[GitWriteCommandInspector.LEASE_TOKEN_ENV] = prev
			cls.__clear_lease_auth(auth_path, token)
	# @used-by :meth:`Df.Harness.Cli.GitShim.GitShim.__verify_mutating()`
	# @used-by :meth:`Df.Harness.Git.PushValidator.PushValidator.validate()`
	@classmethod
	def verify_or_raise(cls, argv: list[str] | tuple[str, ...], *, subcommand: str | None=None, cwd: Path | str | None=None, is_agent: bool | None=None, fallback_repo_root: Path | None=None, policy=None) -> None:
		from Df.Harness.Command.GitWriteCommandInspector import GitWriteCommandInspector
		if None is subcommand or subcommand in GitWriteCommandInspector.ROUTED_MUTATING_SUBCOMMANDS:
			err = cls.check_argv(cwd, argv, is_agent=is_agent, fallback_repo_root=fallback_repo_root)
			# 2026-12-26 "Wire SCOPE-1 policy overrides into Git hook drivers": https://github.com/dmitry-ai/harness/issues/985
			if None is not err and (not cls.__is_policy_waived(argv, cwd, fallback_repo_root, policy)):
				raise ValueError(err)