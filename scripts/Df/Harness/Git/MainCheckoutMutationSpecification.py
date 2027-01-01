# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Enforce dual-layer main-checkout Git mutation guard with lease-bound WorktreeMerger token":
# https://github.com/dmitry-ai/harness/issues/840
from __future__ import annotations
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
import os
import re
class MainCheckoutMutationSpecification:
	# 2026-12-28
	# "Resolve landed worktree git denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1149
	__APPEND_ASSIGN_RE = re.compile(r'(?:^|[;\n\r&|({\s])\$?[A-Za-z_][A-Za-z0-9_]*\s*\+=')
	__BLOCK_ASSIGN_RE = re.compile(r'(?i)(?:^|[;\n\r&|({\s])(?:(?:\$(?:env:)?)?[A-Za-z_][A-Za-z0-9_]*\s*=|(?:set-variable|sv|set-item|si|new-item|ni|export|set)\b)')
	__CD_ALL_CMDS = frozenset({'cd', 'chdir', 'pop-location', 'popd', 'push-location', 'pushd', 'set-location', 'sl'})
	__CD_CHECK_CMDS = frozenset({'cd', 'chdir', 'push-location', 'pushd', 'set-location', 'sl'})
	__DEFAULT_TTL_SECONDS = 120.0
	__ENV_MUT_RE = re.compile(r'(?i)(?:\$env:|env:|setenvironmentvariable\b|export\b|unset\b|set\b)[^;\n\r]*\b(?:git_dir|git_work_tree)\b|\b(?:git_dir|git_work_tree)\s*=')
	__HEX_CHARS = frozenset('0123456789abcdefABCDEF')
	__TAG_FORBIDDEN_FLAGS = frozenset({'-d', '-f', '--delete', '--force'})
	__UNSAFE_PATH_RE = re.compile(r'[$`]|^~|%[^%\s/\\]+%|^[A-Za-z]:(?![/\\])')
	__VAR_MUT_CMDS = frozenset({'%', 'clear-variable', 'clv', 'declare', 'eval', 'export', 'for', 'foreach', 'foreach-object', 'local', 'new-item', 'new-variable', 'ni', 'nv', 'read', 'readonly', 'remove-item', 'remove-variable', 'ri', 'rv', 'select', 'set', 'set-item', 'set-variable', 'si', 'source', 'sv', 'typeset', 'unset', 'until', 'while'})
	__WRAP_CMDS = frozenset({'&', '.', 'builtin', 'command', 'env', 'exec', 'nohup', 'sudo', 'time'})
	__WRAP_VAL_OPTS = frozenset({'-c', '-g', '-h', '-p', '-r', '-s', '-t', '-u', '--chdir', '--unset', '--user'})
	# @used-by :meth:`MainCheckoutMutationSpecification.__is_safe_harness_internal_op()`
	@staticmethod
	def __are_unchecked_out_branches(main_repo: Path, branches: list[str]) -> bool:
		from Df.Harness.Git.RepoGate import RepoGate
		proc = RepoGate(main_repo).run_read(['worktree', 'list', '--porcelain'], check=False)
		checked = {ln[18:].strip() for ln in proc.stdout.decode('utf-8', errors='replace').splitlines() if ln.startswith('branch refs/heads/')} if 0 == proc.returncode else None
		return None is not checked and (not any((b in checked for b in branches)))
	# 2026-12-28
	# "Resolve landed worktree git denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1149
	# @used-by :meth:`MainCheckoutMutationSpecification.__is_ambiguous_block()`
	@classmethod
	def __block_touches_cd(cls, body: str) -> bool:
		from Df.Harness.Command.ShellLexer import ShellLexer
		return any((((w := cls.__unwrap_cmd_words([t.value for t in seg if 'word' == t.kind])) and w[0].lower() in cls.__CD_ALL_CMDS) or any((t.kind in ('scriptblock', 'subshell') and cls.__block_touches_cd(t.value) for t in seg)) for seg in ShellLexer(body).split_token_segments()))
	# 2026-12-28
	# "Resolve landed worktree git denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1149
	# @used-by :meth:`MainCheckoutMutationSpecification.__extract_inv_target_paths()`
	@classmethod
	def __canonical_target_root(cls, cand: Path) -> Path:
		res = cand.resolve()
		pts = [p.casefold() for p in res.parts]
		wi = next((i for i in range(len(pts) - 3) if ('ꘖ', 'data', 'worktrees') == (pts[i], pts[i + 1], pts[i + 2])), None)
		repo = None if None is not wi else cls.__path_to_repo_root(res)
		return Path(*res.parts[:wi + 4]) if None is not wi else (repo if None is not repo else (res.parent if '.git' == res.name else res))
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
	# @used-by :meth:`MainCheckoutMutationSpecification.__extract_inv_target_paths()`
	# @used-by :meth:`MainCheckoutMutationSpecification.__resolve_candidate_repos()`
	@classmethod
	def __collect_candidate_paths(cls, base_dir: Path | None, dir_opts: tuple[tuple[str, str], ...], env_map: dict[str, str] | None, push_target: str | None) -> list[Path]:
		# 2026-12-28
		# "Resolve landed worktree git denials in UnresolvedActionLedger":
		# https://github.com/dmitry-ai/harness/issues/1149
		cur, extras = (Path(base_dir).resolve() if None is not base_dir else None, [])
		for k, raw in dir_opts:
			if '-C' != k:
				extras.append(raw)
			elif None is (cur := cls.__resolve_rel(cur, raw)):
				break
		if None is not cur:
			extras.extend([*(str((env_map or {}).get(k) or '') for k in ('GIT_DIR', 'GIT_WORK_TREE')), str(push_target or '')])
		return [] if None is cur else [cur, *(p for rp in extras if rp.strip() and None is not (p := cls.__resolve_rel(cur, rp)))]
	# 2026-12-28
	# "Resolve landed worktree git denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1149
	# @used-by :meth:`MainCheckoutMutationSpecification.extract_mutating_target_paths()`
	@classmethod
	def __extract_inv_target_paths(cls, base_dir: Path | None, argv: list[str], env_map: dict[str, str], cwd_ov: str | None) -> list[Path]:
		from Df.Harness.Command.GitWriteCommandInspector import GitWriteCommandInspector
		norm = GitWriteCommandInspector.normalize_git_argv(argv)
		sub_idx, dir_opts = GitWriteCommandInspector.parse_git_argv(norm)
		r: list[Path] = []
		if None is not sub_idx:
			push_t = GitWriteCommandInspector.extract_push_local_target(norm[sub_idx + 1:]) if 'push' == str(norm[sub_idx]).lower() else None
			raws = [v for _, v in dir_opts] + [env_map.get('GIT_DIR') or '', env_map.get('GIT_WORK_TREE') or '', push_t or '', cwd_ov or '']
			if not any((cls.__UNSAFE_PATH_RE.search(v.strip()) for v in raws if v and v.strip())):
				r = [cls.__canonical_target_root(p) for p in cls.__collect_candidate_paths(cls.__resolve_rel(base_dir, cwd_ov) if cwd_ov else base_dir, dir_opts, env_map, push_t)]
		return r
	# 2026-12-28
	# "Resolve landed worktree git denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1149
	# @used-by :meth:`MainCheckoutMutationSpecification.__is_ambiguous_block()`
	# @used-by :meth:`MainCheckoutMutationSpecification.extract_mutating_target_paths()`
	@classmethod
	def __has_ambiguous_shell_state(cls, cmd: str, has_exp: bool) -> bool:
		from Df.Harness.Command.ShellLexer import ShellLexer
		segs = ShellLexer(cmd).split_token_segments()
		return any((cls.__is_ambiguous_seg(seg, has_exp) or any((cls.__is_ambiguous_block(tok, idx + 1 < len(segs), has_exp) for tok in seg)) for idx, seg in enumerate(segs)))
	# @used-by :meth:`MainCheckoutMutationSpecification.__is_authorized_merger_cmd()`
	@classmethod
	def __is_allowed_merger_op(cls, sub: str, rest: list[str] | tuple[str, ...]) -> bool:
		return ('--ff-only' in rest and '--no-ff' not in rest) if 'merge' == sub else (not any((t in cls.__TAG_FORBIDDEN_FLAGS for t in rest)) if 'tag' == sub else (cls.__is_task_branch_delete(rest) if 'branch' == sub else False))
	# 2026-12-28
	# "Resolve landed worktree git denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1149
	# @used-by :meth:`MainCheckoutMutationSpecification.__has_ambiguous_shell_state()`
	@classmethod
	def __is_ambiguous_block(cls, tok: object, has_next: bool, has_vars: bool) -> bool:
		kind, val = (getattr(tok, 'kind', ''), str(getattr(tok, 'value', '')))
		return kind in ('scriptblock', 'subshell') and ((has_next and (cls.__block_touches_cd(val) or None is not cls.__ENV_MUT_RE.search(val))) or (has_vars and None is not cls.__BLOCK_ASSIGN_RE.search(val)) or cls.__has_ambiguous_shell_state(val, has_vars))
	# 2026-12-28
	# "Resolve landed worktree git denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1149
	# @used-by :meth:`MainCheckoutMutationSpecification.__is_ambiguous_seg()`
	@classmethod
	def __is_ambiguous_cd_words(cls, words: Sequence[str]) -> bool:
		a = words[1:] if words and words[0].lower() in cls.__CD_CHECK_CMDS else None
		bad = None is not a and any((t.startswith('-') and t.lower() not in ('-literalpath', '-path') and (not t.lower().startswith(('-literalpath:', '-path:'))) for t in a))
		tgts = [t.split(':', 1)[1] if t.lower().startswith(('-literalpath:', '-path:')) else t for t in (a or ()) if t and '/d' != t.lower() and (t.lower().startswith(('-literalpath:', '-path:')) or (not t.startswith('-')))]
		return bad or (None is not a and ((not tgts) or any((None is not cls.__UNSAFE_PATH_RE.search(t.strip()) for t in tgts))))
	# 2026-12-28
	# "Resolve landed worktree git denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1149
	# @used-by :meth:`MainCheckoutMutationSpecification.__has_ambiguous_shell_state()`
	@classmethod
	def __is_ambiguous_seg(cls, seg: Sequence[object], has_exp: bool) -> bool:
		raw = [str(getattr(t, 'value', '')) for t in seg if 'word' == getattr(t, 'kind', '')]
		words = cls.__unwrap_cmd_words(raw)
		head = words[0].replace('\\', '/').rsplit('/', 1)[-1].lower() if words else ''
		git_sub = head in ('git', 'git.cmd', 'git.exe') and any((getattr(t, 'kind', '') in ('scriptblock', 'subshell') for t in seg))
		wrapped_cd = head in cls.__CD_ALL_CMDS and len(words) != len(raw)
		return git_sub or wrapped_cd or (has_exp and head in cls.__VAR_MUT_CMDS) or cls.__is_unparsed_env_seg(seg) or cls.__is_ambiguous_cd_words(words)
	# @used-by :meth:`MainCheckoutMutationSpecification.check_argv()`
	@classmethod
	def __is_authorized_merger_cmd(cls, main_repo: Path, sub: str, rest: list[str] | tuple[str, ...], leases_dir: Path | None) -> bool:
		from Df.Harness.Command.GitWriteCommandInspector import GitWriteCommandInspector
		env_tok = str(os.environ.get(GitWriteCommandInspector.LEASE_TOKEN_ENV) or '').strip()
		auth = cls.__load_auth(cls.__lease_auth_path(main_repo, leases_dir)) if env_tok and cls.__is_allowed_merger_op(sub, rest) else None
		return cls.__is_live_auth(auth, env_tok) and cls.__matches_target_sha(main_repo, sub, rest, str((auth or {}).get('target_sha') or '').strip())
	# @used-by :meth:`MainCheckoutMutationSpecification.__is_safe_harness_internal_op()`
	@classmethod
	def __is_immutable_daily_tag(cls, rest: list[str] | tuple[str, ...]) -> bool:
		base, sep, suffix = rest[0].partition('--') if 2 == len(rest) else ('', '', '')
		parts = base.split('-')
		head_ok = 2 == len(rest) and (not rest[0].startswith('-')) and 40 == len(rest[1]) and all((ch in cls.__HEX_CHARS for ch in rest[1]))
		return head_ok and (4, 2, 2) == tuple((len(p) for p in parts)) and all((p.isdigit() for p in parts)) and ((not sep) or (suffix.isdigit() and 0 < int(suffix)))
	# @used-by :meth:`MainCheckoutMutationSpecification.__is_authorized_merger_cmd()`
	@staticmethod
	def __is_live_auth(auth: dict | None, env_tok: str) -> bool:
		from Df.Harness.lib.process import dfh_pid_is_alive
		import hmac
		import time
		stored, pid, exp = (str(auth.get('token') or '').strip(), auth.get('pid'), float(auth.get('expires_at') or 0.0)) if isinstance(auth, dict) else ('', None, 0.0)
		return bool(stored) and hmac.compare_digest(env_tok, stored) and time.time() <= exp and isinstance(pid, int) and dfh_pid_is_alive(pid)
	# 2026-12-26 "Wire SCOPE-1 policy overrides into Git hook drivers": https://github.com/dmitry-ai/harness/issues/985
	# @used-by :meth:`MainCheckoutMutationSpecification.verify_or_raise()`
	@classmethod
	def __is_policy_waived(cls, argv: list[str] | tuple[str, ...], cwd: Path | str | None, fallback_repo_root: Path | None, policy) -> bool:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Git.RepoGate import RepoGate
		from agent_tools.git_gate import resolve_git_repo_from_argv
		base = cls.__resolve_base_dir(cwd, fallback_repo_root) if None is policy else None
		pol = StageAdapter.resolve_live_policy(resolve_git_repo_from_argv(argv, cwd=base) or base) if None is policy else policy
		return RepoGate.hook_policy_allows(pol, 'main_checkout_git_mutation', extra_surfaces=('shell',))
	# @used-by :meth:`MainCheckoutMutationSpecification.check_argv()`
	@staticmethod
	def __is_protected_main_checkout(repo_root: Path, cwd: Path | None) -> bool:
		from Df.Harness.Gate.WorktreeIsolationGate import WorktreeIsolationGate
		from agent_tools.runtime_snapshot import is_harness_code_repo
		return False if (repo_root / '.git').is_file() else (True if is_harness_code_repo(repo_root) else None is not WorktreeIsolationGate().check('write_file', {'Path': str(repo_root / 'scripts/harness.py')}, {'cwd': str(cwd) if None is not cwd else None}))
	# @used-by :meth:`MainCheckoutMutationSpecification.check_argv()`
	@classmethod
	def __is_safe_harness_internal_op(cls, main_repo: Path, sub: str, rest: list[str] | tuple[str, ...]) -> bool:
		return cls.__is_immutable_daily_tag(rest) if 'tag' == sub else (cls.__are_unchecked_out_branches(main_repo, [t for t in rest if t and (not t.startswith('-'))]) if 'branch' == sub and cls.__is_task_branch_delete(rest) else False)
	# 2026-12-31
	# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
	# https://github.com/dmitry-ai/harness/issues/1490
	# @used-by :meth:`MainCheckoutMutationSpecification.check_argv()`
	@staticmethod
	def __is_safe_restore(repo: Path, norm: Sequence[str], loc: tuple[int, Path], env_map: dict[str, str] | None) -> bool:
		from Df.Harness.Git.MainCheckoutCleanRestoreSpecification import MainCheckoutCleanRestoreSpecification
		return MainCheckoutCleanRestoreSpecification.is_safe_dir_restore(repo, norm, loc, env_map)
	# @used-by :meth:`MainCheckoutMutationSpecification.__is_allowed_merger_op()`
	# @used-by :meth:`MainCheckoutMutationSpecification.__is_safe_harness_internal_op()`
	@staticmethod
	def __is_task_branch_delete(rest: list[str] | tuple[str, ...]) -> bool:
		flags = [t for t in rest if t.startswith('-')]
		pos = [t for t in rest if t and (not t.startswith('-'))]
		return bool(flags) and all((f in ('-d', '-D', '--delete') for f in flags)) and bool(pos) and all((b.startswith('task/') for b in pos))
	# 2026-12-28
	# "Resolve landed worktree git denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1149
	# @used-by :meth:`MainCheckoutMutationSpecification.__is_ambiguous_seg()`
	@classmethod
	def __is_unparsed_env_seg(cls, seg: Sequence[object]) -> bool:
		seg_txt = ' '.join((str(getattr(t, 'raw', getattr(t, 'value', ''))) for t in seg))
		if None is cls.__ENV_MUT_RE.search(seg_txt):
			r = False
		elif any((getattr(t, 'kind', '') in ('scriptblock', 'subshell') for t in seg)):
			r = True
		else:
			from Df.Harness.Command.GitWriteCommandInspector import GitWriteCommandInspector
			parsed = {k for _, em, _ in GitWriteCommandInspector.extract_git_invocations(f'{seg_txt}; git status') for k, v in em.items() if str(v or '').strip()}
			r = not ({k for k in ('GIT_DIR', 'GIT_WORK_TREE') if k.lower() in seg_txt.lower()} <= parsed)
		return r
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
				gp = HostPathNormalizer(raw).normalize() if raw else None
				res = (gp.resolve() if gp.is_absolute() else (anc / gp).resolve()) if None is not gp else None
				r = (res.parent if '.git' == res.name else res) if None is not res else None
			except OSError:
				r = None
		return r
	# @used-by :meth:`MainCheckoutMutationSpecification.__clear_lease_auth()`
	# @used-by :meth:`MainCheckoutMutationSpecification.__is_authorized_merger_cmd()`
	@staticmethod
	def __load_auth(auth_path: Path) -> dict | None:
		import json
		try:
			raw = json.loads(auth_path.read_text(encoding='utf-8')) if auth_path.is_file() else None
		except (OSError, ValueError):
			raw = None
		return raw if isinstance(raw, dict) else None
	# @used-by :meth:`MainCheckoutMutationSpecification.__is_authorized_merger_cmd()`
	@staticmethod
	def __matches_target_sha(main_repo: Path, sub: str, rest: list[str] | tuple[str, ...], target_sha: str) -> bool:
		refs = [t for t in rest if t and (not t.startswith('-'))]
		r = 'merge' != sub
		if 'merge' == sub and target_sha and 1 == len(refs):
			try:
				from Df.Harness.Git.RepoGate import RepoGate
				r = target_sha == RepoGate(main_repo).git('rev-parse', '--verify', refs[0]).decode('utf-8', errors='replace').strip()
			except RuntimeError:
				r = False
		return r
	# @used-by :meth:`MainCheckoutMutationSpecification.__canonical_target_root()`
	# @used-by :meth:`MainCheckoutMutationSpecification.__resolve_candidate_repos()`
	@classmethod
	def __path_to_repo_root(cls, cand: Path) -> Path | None:
		from Df.Core.lib.git import df_git_root
		resolved, r = (cand.resolve(), None)
		for anc in (resolved, *resolved.parents):
			if None is not (r := cls.__linked_worktree_from_gitdir(anc) or (anc.parent if '.git' == anc.name and anc.is_dir() else (anc if (anc / '.git').exists() else None))):
				break
		return r if None is not r else df_git_root(resolved)
	# @used-by :meth:`MainCheckoutMutationSpecification.__is_policy_waived()`
	# @used-by :meth:`MainCheckoutMutationSpecification.check_argv()`
	@staticmethod
	def __resolve_base_dir(cwd: Path | str | None, fallback_repo_root: Path | None) -> Path:
		from Df.Harness.Git.HostPathNormalizer import HostPathNormalizer
		return HostPathNormalizer(str(cwd)).normalize() if cwd else (Path(fallback_repo_root).resolve() if None is not fallback_repo_root else Path.cwd().resolve())
	# @used-by :meth:`MainCheckoutMutationSpecification.check_argv()`
	@classmethod
	def __resolve_candidate_repos(cls, base_dir: Path, dir_opts: tuple[tuple[str, str], ...], env_map: dict[str, str] | None, push_target: str | None, fallback_repo_root: Path | None) -> list[Path]:
		# 2026-12-28
		# "Resolve landed worktree git denials in UnresolvedActionLedger":
		# https://github.com/dmitry-ai/harness/issues/1149
		eff_env = {k: (env_map or {}).get(k) or os.environ.get(k) or '' for k in ('GIT_DIR', 'GIT_WORK_TREE')}
		repos = list(dict.fromkeys((root for cand in cls.__collect_candidate_paths(base_dir, dir_opts, eff_env, push_target) if None is not (root := cls.__path_to_repo_root(cand)))))
		if (not repos) and None is not fallback_repo_root and None is not (fb := cls.__path_to_repo_root(Path(fallback_repo_root))):
			repos.append(fb)
		return repos
	# @used-by :meth:`MainCheckoutMutationSpecification.__collect_candidate_paths()`
	# @used-by :meth:`MainCheckoutMutationSpecification.__extract_inv_target_paths()`
	# @used-by :meth:`MainCheckoutMutationSpecification.extract_mutating_target_paths()`
	@classmethod
	def __resolve_rel(cls, cur: Path | None, raw: str) -> Path | None:
		from Df.Harness.Git.HostPathNormalizer import HostPathNormalizer
		# 2026-12-28
		# "Resolve landed worktree git denials in UnresolvedActionLedger":
		# https://github.com/dmitry-ai/harness/issues/1149
		p = HostPathNormalizer(cls.normalize_host_path_str(str(raw or '').strip())).normalize()
		return p.resolve() if p.is_absolute() else ((cur / p).resolve() if None is not cur and (not p.drive) else None)
	# 2026-12-28
	# "Resolve landed worktree git denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1149
	# @used-by :meth:`MainCheckoutMutationSpecification.__block_touches_cd()`
	# @used-by :meth:`MainCheckoutMutationSpecification.__is_ambiguous_seg()`
	@classmethod
	def __unwrap_cmd_words(cls, words: Sequence[str]) -> list[str]:
		i = 0
		while i < len(words):
			low = words[i].lower()
			if low in cls.__WRAP_CMDS or ('=' in words[i] and (not words[i].startswith('-'))):
				i += 1
			elif 0 < i and words[i].startswith('-'):
				i += 2 if low in cls.__WRAP_VAL_OPTS else 1
			else:
				break
		return list(words[i:])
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
	# @used-by tests/201–220/208.py::T208::t3
	# @used-by tests/201–220/208.py::T208::t7
	@classmethod
	def check_argv(cls, cwd: Path | str | None, argv: list[str] | tuple[str, ...], *, is_agent: bool | None=None, leases_dir: Path | None=None, fallback_repo_root: Path | None=None, env_map: dict[str, str] | None=None, from_pretool: bool=False) -> str | None:
		from Df.Harness.Command.GitWriteCommandInspector import GitWriteCommandInspector
		from Df.Harness.Git.AgentContextDetector import AgentContextDetector
		r: str | None = None
		norm, agent = (GitWriteCommandInspector.normalize_git_argv(argv), AgentContextDetector().detect() if None is is_agent else bool(is_agent))
		if agent and GitWriteCommandInspector.is_mutating_argv(norm):
			sub_idx, dir_opts = GitWriteCommandInspector.parse_git_argv(norm)
			if None is not sub_idx:
				sub, rest = (str(norm[sub_idx]).lower(), norm[sub_idx + 1:])
				push_target = GitWriteCommandInspector.extract_push_local_target(rest) if 'push' == sub else None
				base = cls.__resolve_base_dir(cwd, fallback_repo_root)
				for repo in cls.__resolve_candidate_repos(base, dir_opts, env_map, push_target, fallback_repo_root):
					# 2026-12-31
					# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
					# https://github.com/dmitry-ai/harness/issues/1490
					if cls.__is_protected_main_checkout(repo, base) and (not cls.__is_authorized_merger_cmd(repo, sub, rest, leases_dir)) and (sub not in ('restore', 'checkout') or (not cls.__is_safe_restore(repo, norm, (sub_idx, base), env_map))) and (from_pretool or (not cls.__is_safe_harness_internal_op(repo, sub, rest))):
						r = f'EXEC-5: Direct mutating git {sub} inside protected main checkout ({repo.as_posix()}) is prohibited; work inside a linked worktree and land via harness.py worktree-land.'
						break
		return r
	# 2026-12-28
	# "Resolve landed worktree git denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1149
	# @used-by :meth:`Df.Harness.Gate.LandedRepoResolutionSpecification.LandedRepoResolutionSpecification.__legacy_v0_landed()`
	# @used-by :meth:`Df.Harness.Gate.LandedRepoResolutionSpecification.LandedRepoResolutionSpecification.enrich_denied_entry()`
	# @used-by tests/101–120/106.py::T106::t16
	@classmethod
	def extract_mutating_target_paths(cls, cmd: str, base_cwd: Path | str | None=None) -> list[Path]:
		from Df.Harness.Command.CommandParser import CommandParser
		from Df.Harness.Command.GitWriteCommandInspector import GitWriteCommandInspector
		raw_cmd, out = (str(cmd or '').strip(), [])
		if raw_cmd and (not GitWriteCommandInspector.has_lease_token_injection(raw_cmd)):
			exp = CommandParser.expand_local_vars(raw_cmd)
			has_exp = exp != raw_cmd
			if (not (has_exp and None is not cls.__APPEND_ASSIGN_RE.search(raw_cmd))) and (not cls.__has_ambiguous_shell_state(exp, has_exp)):
				base_dir = cls.__resolve_rel(None, str(base_cwd or '').strip())
				for argv, env_map, cwd_ov in GitWriteCommandInspector.extract_git_invocations(exp, inherited_cwd=base_dir.as_posix() if None is not base_dir else None):
					if GitWriteCommandInspector.is_mutating_argv(argv):
						if not (cands := cls.__extract_inv_target_paths(base_dir, argv, env_map, cwd_ov)):
							out.clear()
							break
						out.extend(cands)
		return list(dict.fromkeys(out))
	# @used-by :meth:`Df.Harness.Git.WorktreeMerger.WorktreeMerger.__merge_with_lease_token()`
	@classmethod
	@contextmanager
	def merger_lease_scope(cls, main_repo: Path | str, target_sha: str, *, leases_dir: Path | None=None, ttl: float=__DEFAULT_TTL_SECONDS) -> Iterator[str]:
		from Df.Harness.Command.GitWriteCommandInspector import GitWriteCommandInspector
		from Df.Harness.Git.RepoGate import RepoGate
		import secrets
		resolved = Path(main_repo).resolve()
		auth_path, token, prev = (cls.__lease_auth_path(RepoGate(resolved).main_repo() if (resolved / '.git').exists() else resolved, leases_dir), secrets.token_hex(24), os.environ.get(GitWriteCommandInspector.LEASE_TOKEN_ENV))
		cls.__write_lease_auth(auth_path, token, target_sha, ttl)
		os.environ[GitWriteCommandInspector.LEASE_TOKEN_ENV] = token
		try:
			yield token
		finally:
			os.environ.pop(GitWriteCommandInspector.LEASE_TOKEN_ENV, None) if None is prev else os.environ.__setitem__(GitWriteCommandInspector.LEASE_TOKEN_ENV, prev)
			cls.__clear_lease_auth(auth_path, token)
	# 2026-12-28
	# "Resolve landed worktree git denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1149
	# @used-by :meth:`Df.Harness.Gate.UnresolvedActionLedger.UnresolvedActionLedger.__fix_msys_path()`
	# @used-by :meth:`MainCheckoutMutationSpecification.__resolve_rel()`
	@staticmethod
	def normalize_host_path_str(raw: str) -> str:
		from Df.Harness.Codec.PathUriCodec import PathUriCodec
		s = str(raw or '')
		parts = s[1:].split('/', 1) if 'nt' == os.name and s.startswith('/') else []
		head, rest = (parts[0], parts[1]) if 2 == len(parts) else ('', '')
		return PathUriCodec.normalize_host_path(f'/{head.lower()}/{rest}').as_posix() if head.lower() in ('cygdrive', 'mnt') else (f'{head.upper()}:/{rest}' if 1 == len(head) and head.isalpha() else s)
	# @used-by :meth:`Df.Harness.Cli.GitShim.GitShim.__probe_emergency_mutating()`
	# @used-by :meth:`Df.Harness.Cli.GitShim.GitShim.__verify_mutating()`
	# @used-by :meth:`Df.Harness.Git.PushValidator.PushValidator.__enforce_standard()`
	# @used-by :meth:`Df.Harness.Git.PushValidator.PushValidator.__probe_emergency_bypass()`
	@classmethod
	def verify_or_raise(cls, argv: list[str] | tuple[str, ...], *, subcommand: str | None=None, cwd: Path | str | None=None, is_agent: bool | None=None, fallback_repo_root: Path | None=None, policy=None) -> None:
		from Df.Harness.Command.GitWriteCommandInspector import GitWriteCommandInspector
		if None is subcommand or subcommand in GitWriteCommandInspector.ROUTED_MUTATING_SUBCOMMANDS:
			err = cls.check_argv(cwd, argv, is_agent=is_agent, fallback_repo_root=fallback_repo_root)
			# 2026-12-26 "Wire SCOPE-1 policy overrides into Git hook drivers": https://github.com/dmitry-ai/harness/issues/985
			if None is not err and (not cls.__is_policy_waived(argv, cwd, fallback_repo_root, policy)):
				raise ValueError(err)