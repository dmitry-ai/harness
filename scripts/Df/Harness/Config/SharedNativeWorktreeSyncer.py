# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.lib.native_ag_plan import dfh_shared_native_outputs
from Df.Harness.lib.native_links import RETIRED_GENERATED_ROLE_FILES
# 2026-12-31
# "Persist worktree replay projections atomically with preimage rollback":
# https://github.com/dmitry-ai/harness/issues/1459
from Df.Harness.lib.storage import dfh_replace_bytes
from Df.Harness.lib.worktree import dfh_git_exec
# 2026-12-30
# "Add stateless SharedNativeWorktreeSyncer to worktree landing reconciliation":
# https://github.com/dmitry-ai/harness/issues/1393
class SharedNativeWorktreeSyncer:
	__HAND_AUTHORED_AGENTS = frozenset({'agents/worker.md'})
	__RELEVANT_EXACT = frozenset({'paths.json', 'runtime.json', 'scripts/Df/Harness/Arch/NativeRole.py', 'scripts/Df/Harness/lib/config_codex.py'})
	__RELEVANT_PREFIXES = ('agents/', 'apps/', 'platforms/', 'rules/', 'skills/', 'scripts/Df/Harness/lib/native_')
	__STATIC_EXACT = frozenset({'platforms/antigravity/agents.json', 'platforms/antigravity/hooks.json', 'platforms/antigravity/rules.json', 'platforms/antigravity/skills.json', 'platforms/codex/AGENTS.md', *RETIRED_GENERATED_ROLE_FILES})
	# 2026-12-30
	# "Add stateless SharedNativeWorktreeSyncer to worktree landing reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1393
	# @used-by :meth:`SharedNativeWorktreeSyncer.sync_and_amend()`
	@staticmethod
	def __amend_changes(wt: Path, target_branch: str, git_exec: Any) -> str | None:
		r: str | None = None
		if RepoGate(wt).git('status', '--porcelain').strip():
			head_sha = RepoGate(wt).git('rev-parse', 'HEAD').decode('utf-8', errors='replace').strip()
			base_sha = RepoGate(wt).git('rev-parse', target_branch).decode('utf-8', errors='replace').strip()
			if head_sha == base_sha:
				r = f'Refusing to amend {target_branch} HEAD with shared native projection sync'
			else:
				git_exec(wt, 'add', '-A')
				am = git_exec(wt, 'commit', '--amend', '--no-edit', '--no-verify')
				if 0 != am.returncode:
					r = am.stderr.strip() or am.stdout.strip() or 'Failed to amend shared native projection sync'
		return r
	# 2026-12-31
	# "Persist worktree replay projections atomically with preimage rollback":
	# https://github.com/dmitry-ai/harness/issues/1459
	# @used-by :meth:`SharedNativeWorktreeSyncer.sync()`
	@classmethod
	def __apply_sync_writes(cls, wt: Path, expected: dict[str, bytes], changes: tuple[list[str], list[str]]) -> None:
		drifted, retired = changes
		preimages: list[tuple[Path, bool, bytes | None]] = []
		created_dirs: list[Path] = []
		try:
			for rel in drifted:
				dst = wt / rel
				existed = dst.is_file()
				preimages.append((dst, existed, dst.read_bytes() if existed else None))
				cls.__capture_missing_dirs(wt, dst.parent, created_dirs)
				dfh_replace_bytes(dst, expected[rel])
			for rel in retired:
				dst = wt / rel
				if dst.is_file():
					preimages.append((dst, True, dst.read_bytes()))
				dst.unlink(missing_ok=True)
		except BaseException as exc:
			cls.__rollback_sync(preimages, created_dirs, exc)
			raise
	# 2026-12-31
	# "Persist worktree replay projections atomically with preimage rollback":
	# https://github.com/dmitry-ai/harness/issues/1459
	# @used-by :meth:`SharedNativeWorktreeSyncer.__apply_sync_writes()`
	@staticmethod
	def __capture_missing_dirs(wt: Path, target_dir: Path, created_dirs: list[Path]) -> None:
		cur = target_dir
		while cur != wt and cur.is_relative_to(wt) and (not cur.exists()):
			if cur not in created_dirs:
				created_dirs.append(cur)
			cur = cur.parent
	# 2026-12-30
	# "Add stateless SharedNativeWorktreeSyncer to worktree landing reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1393
	# @used-by :meth:`SharedNativeWorktreeSyncer.sync_if_relevant()`
	@staticmethod
	def __changed_files(wt: Path, target_branch: str, git_exec_fn: Any) -> list[str]:
		if None is not git_exec_fn:
			cp = git_exec_fn(wt, 'diff', '--name-only', f'{target_branch}..HEAD')
			raw = cp.stdout.decode('utf-8', errors='replace') if isinstance(cp.stdout, bytes) else str(cp.stdout or '')
			ok = 0 == cp.returncode
		else:
			cp = RepoGate(wt).run_read(['diff', '--name-only', f'{target_branch}..HEAD'], check=False)
			raw, ok = (cp.stdout.decode('utf-8', errors='replace'), 0 == cp.returncode)
		return [ln.strip().replace('\\', '/') for ln in raw.splitlines() if ln.strip()] if ok else []
	# 2026-12-30
	# "Add stateless SharedNativeWorktreeSyncer to worktree landing reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1393
	# @used-by :meth:`SharedNativeWorktreeSyncer.check()`
	# @used-by :meth:`SharedNativeWorktreeSyncer.sync()`
	@staticmethod
	def __diff_against(wt: Path, expected: dict[str, bytes]) -> tuple[list[str], list[str]]:
		drifted = [rel for rel, payload in sorted(expected.items()) if (not (wt / rel).is_file()) or (wt / rel).read_bytes() != payload]
		retired = [rel for rel in sorted(RETIRED_GENERATED_ROLE_FILES) if rel not in expected and (wt / rel).is_file() and (not (wt / rel).is_symlink())]
		return (drifted, retired)
	# 2026-12-30
	# "Add stateless SharedNativeWorktreeSyncer to worktree landing reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1393
	# @used-by :meth:`SharedNativeWorktreeSyncer.is_managed_projection_rel()`
	@classmethod
	def __is_static_projection_rel(cls, norm: str) -> bool:
		is_ag_role = norm.startswith('agents/') and norm.endswith('.md') and norm not in cls.__HAND_AUTHORED_AGENTS and (not norm.endswith('-protocol.md')) and ('/' not in norm[7:])
		is_cx_role = norm.startswith('platforms/codex/agents/') and norm.endswith('.toml') and ('/' not in norm[23:])
		is_oc_role = norm.startswith('platforms/opencode/agents/') and norm.endswith('.md') and ('/' not in norm[26:])
		return norm in cls.__STATIC_EXACT or is_ag_role or is_cx_role or is_oc_role
	# 2026-12-30
	# "Add stateless SharedNativeWorktreeSyncer to worktree landing reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1393
	# @used-by :meth:`SharedNativeWorktreeSyncer.affects_shared_projections()`
	# @used-by :meth:`SharedNativeWorktreeSyncer.is_managed_projection_rel()`
	@staticmethod
	def __norm_rel(rel: str) -> str:
		return str(rel or '').strip().replace('\\', '/').lstrip('./')
	# 2026-12-31
	# "Persist worktree replay projections atomically with preimage rollback":
	# https://github.com/dmitry-ai/harness/issues/1459
	# @used-by :meth:`SharedNativeWorktreeSyncer.__apply_sync_writes()`
	@staticmethod
	def __rollback_sync(preimages: list[tuple[Path, bool, bytes | None]], created_dirs: list[Path], exc: BaseException) -> None:
		for dst, existed, old_bytes in reversed(preimages):
			try:
				if existed and None is not old_bytes:
					dfh_replace_bytes(dst, old_bytes)
				else:
					dst.unlink(missing_ok=True)
			except OSError as rb_exc:
				exc.add_note(f'SharedNativeWorktreeSyncer rollback failed for {dst.as_posix()}: {rb_exc}')
		for d in sorted(created_dirs, key=lambda p: len(p.parts), reverse=True):
			try:
				d.rmdir()
			except OSError:
				pass
	# 2026-12-30
	# "Add stateless SharedNativeWorktreeSyncer to worktree landing reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1393
	# @used-by :meth:`SharedNativeWorktreeSyncer.sync_if_relevant()`
	# @used-by tests/161–180/180.py::T180::t1
	@classmethod
	def affects_shared_projections(cls, paths: Sequence[str]) -> bool:
		return any((n in cls.__RELEVANT_EXACT or n.startswith(cls.__RELEVANT_PREFIXES) for raw in paths if (n := cls.__norm_rel(raw))))
	# 2026-12-30
	# "Add stateless SharedNativeWorktreeSyncer to worktree landing reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1393
	# @used-by tests/161–180/180.py::T180::t1
	@classmethod
	def check(cls, wt_path: Path, *, settings_fn: Any=None) -> dict[str, Any]:
		wt = Path(wt_path).resolve()
		if not cls.is_harness_code_repo(wt):
			r: dict[str, Any] = {'drifted': [], 'retired': [], 'valid': True}
		else:
			drifted, retired = cls.__diff_against(wt, cls.expected_outputs(wt, settings_fn=settings_fn))
			r = {'drifted': drifted, 'retired': retired, 'valid': (not drifted) and (not retired)}
		return r
	# 2026-12-30
	# "Add stateless SharedNativeWorktreeSyncer to worktree landing reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1393
	# @used-by :meth:`SharedNativeWorktreeSyncer.check()`
	# @used-by :meth:`SharedNativeWorktreeSyncer.managed_rels()`
	# @used-by :meth:`SharedNativeWorktreeSyncer.sync()`
	@classmethod
	def expected_outputs(cls, wt_path: Path, *, settings_fn: Any=None) -> dict[str, bytes]:
		wt = Path(wt_path).resolve()
		raw = dfh_shared_native_outputs(wt, settings_fn=settings_fn)
		return {Path(p).resolve().relative_to(wt).as_posix(): str(txt).encode('utf-8') for p, txt in raw.items() if Path(p).resolve().is_relative_to(wt)}
	# 2026-12-30
	# "Add stateless SharedNativeWorktreeSyncer to worktree landing reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1393
	# @used-by :meth:`Df.Harness.Git.WorktreeDiffBaseSpecification.WorktreeDiffBaseSpecification.__is_auto_reconcilable()`
	# @used-by :meth:`SharedNativeWorktreeSyncer.check()`
	# @used-by :meth:`SharedNativeWorktreeSyncer.is_managed_projection_rel()`
	# @used-by :meth:`SharedNativeWorktreeSyncer.managed_rels()`
	# @used-by :meth:`SharedNativeWorktreeSyncer.sync()`
	# @used-by :meth:`SharedNativeWorktreeSyncer.sync_and_amend()`
	# @used-by :meth:`SharedNativeWorktreeSyncer.sync_if_relevant()`
	# @used-by tests/161–180/180.py::T180::t1
	@staticmethod
	def is_harness_code_repo(repo: Path) -> bool:
		p = Path(repo).resolve()
		return (p / 'runtime.json').is_file() and (p / 'paths.json').is_file() and (p / 'rules').is_dir() and (p / 'scripts/harness.py').is_file()
	# 2026-12-30
	# "Add stateless SharedNativeWorktreeSyncer to worktree landing reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1393
	# @used-by :meth:`Df.Harness.Git.BatchReplayEngine.BatchReplayEngine.__replay_single_commit()`
	# @used-by :meth:`Df.Harness.Git.BatchReplayEngine.BatchReplayEngine.classify_files()`
	# @used-by :meth:`Df.Harness.Git.WorktreeDiffBaseSpecification.WorktreeDiffBaseSpecification.__is_auto_reconcilable()`
	# @used-by tests/161–180/180.py::T180::t1
	@classmethod
	def is_managed_projection_rel(cls, rel: str, repo: Path | None=None, *, settings_fn: Any=None) -> bool:
		norm = cls.__norm_rel(rel)
		if not norm:
			r = False
		elif None is not repo:
			r = cls.is_harness_code_repo(repo) and (cls.__is_static_projection_rel(norm) or norm in cls.managed_rels(repo, settings_fn=settings_fn))
		else:
			r = cls.__is_static_projection_rel(norm)
		return r
	# 2026-12-30
	# "Add stateless SharedNativeWorktreeSyncer to worktree landing reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1393
	# @used-by :meth:`SharedNativeWorktreeSyncer.is_managed_projection_rel()`
	@classmethod
	def managed_rels(cls, wt_path: Path, *, settings_fn: Any=None) -> frozenset[str]:
		wt = Path(wt_path).resolve()
		return frozenset((*cls.expected_outputs(wt, settings_fn=settings_fn), *RETIRED_GENERATED_ROLE_FILES)) if cls.is_harness_code_repo(wt) else frozenset()
	# 2026-12-30
	# "Add stateless SharedNativeWorktreeSyncer to worktree landing reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1393
	# @used-by :meth:`SharedNativeWorktreeSyncer.sync_and_amend()`
	# @used-by tests/161–180/180.py::T180::t1
	# @used-by tests/161–180/180.py::T180::t5
	# @used-by tests/161–180/180.py::T180::t6
	@classmethod
	def sync(cls, wt_path: Path, *, settings_fn: Any=None) -> dict[str, Any]:
		wt = Path(wt_path).resolve()
		if not cls.is_harness_code_repo(wt):
			r: dict[str, Any] = {'changed': False, 'removed': [], 'written': []}
		else:
			expected = cls.expected_outputs(wt, settings_fn=settings_fn)
			drifted, retired = cls.__diff_against(wt, expected)
			# 2026-12-31
			# "Persist worktree replay projections atomically with preimage rollback":
			# https://github.com/dmitry-ai/harness/issues/1459
			cls.__apply_sync_writes(wt, expected, (drifted, retired))
			r = {'changed': bool(drifted or retired), 'removed': list(retired), 'written': list(drifted)}
		return r
	# 2026-12-30
	# "Add stateless SharedNativeWorktreeSyncer to worktree landing reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1393
	# @used-by :meth:`SharedNativeWorktreeSyncer.sync_if_relevant()`
	# @used-by tests/161–180/180.py::T180::t2
	@classmethod
	def sync_and_amend(cls, wt_path: Path, target_branch: str, *, git_exec_fn: Any=None, settings_fn: Any=None) -> str | None:
		wt = Path(wt_path).resolve()
		r: str | None = None
		if cls.is_harness_code_repo(wt) and cls.sync(wt, settings_fn=settings_fn)['changed']:
			git_exec = git_exec_fn if None is not git_exec_fn else dfh_git_exec
			r = cls.__amend_changes(wt, target_branch, git_exec)
		return r
	# 2026-12-30
	# "Add stateless SharedNativeWorktreeSyncer to worktree landing reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1393
	# @used-by :meth:`Df.Harness.Git.BatchReplayEngine.BatchReplayEngine.replay_worktrees()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__verify_rebased()`
	@classmethod
	def sync_if_relevant(cls, wt_path: Path, target_branch: str, *, git_exec_fn: Any=None, settings_fn: Any=None) -> str | None:
		wt = Path(wt_path).resolve()
		r: str | None = None
		if cls.is_harness_code_repo(wt) and cls.affects_shared_projections(cls.__changed_files(wt, target_branch, git_exec_fn)):
			r = cls.sync_and_amend(wt, target_branch, git_exec_fn=git_exec_fn, settings_fn=settings_fn)
		return r