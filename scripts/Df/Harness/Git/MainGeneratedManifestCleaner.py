# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Git.MainCheckoutCleanRestoreSpecification import MainCheckoutCleanRestoreSpecification
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Git.WorktreeFsyncer import WorktreeFsyncer
from Df.Harness.lib.native_links import dfh_is_harness_code_repo
from Df.Harness.lib.path_template import dfh_is_linked
from Df.Harness.lib.worktree import dfh_git_exec
# 2026-12-31
# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
# https://github.com/dmitry-ai/harness/issues/1490
class MainGeneratedManifestCleaner:
	__CONFLICT_MARKERS = ('MERGE_HEAD', 'REBASE_HEAD', 'CHERRY_PICK_HEAD', 'REVERT_HEAD', 'rebase-merge', 'rebase-apply')
	__UNMERGED_CODES = frozenset({'AA', 'DD'})
	# 2026-12-31
	# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
	# https://github.com/dmitry-ai/harness/issues/1490
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__merge_under_lease()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__land_under_lease()`
	# @used-by tests/201–220/208.py::T208::t4
	# @used-by tests/201–220/208.py::T208::t5
	# @used-by tests/201–220/208.py::T208::t7
	def __init__(self, main_repo: Path, *, git_exec_fn: Any=None) -> None:
		self.__main_repo = Path(main_repo).resolve()
		self.__git_exec = git_exec_fn if None is not git_exec_fn else dfh_git_exec
	# 2026-12-31
	# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
	# https://github.com/dmitry-ai/harness/issues/1490
	# @used-by :meth:`MainGeneratedManifestCleaner.clean_dirty_generated()`
	def __has_conflict_markers(self) -> bool:
		gdir = self.__resolve_git_dir(self.__main_repo)
		return None is not gdir and any(((gdir / name).exists() for name in self.__CONFLICT_MARKERS))
	# 2026-12-31
	# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
	# https://github.com/dmitry-ai/harness/issues/1490
	# @used-by :meth:`MainGeneratedManifestCleaner.__is_mechanical_drift()`
	def __head_blob(self, rel: str) -> bytes | None:
		proc = RepoGate(self.__main_repo).run_read(['show', f'HEAD:{rel}'], check=False)
		return proc.stdout if 0 == proc.returncode else None
	# 2026-12-31
	# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
	# https://github.com/dmitry-ai/harness/issues/1490
	# @used-by :meth:`MainGeneratedManifestCleaner.__restorable_candidates()`
	def __is_mechanical_drift(self, rel: str, expected: dict[str, bytes]) -> bool:
		dst = self.__main_repo / rel
		if (not dst.is_file()) or dfh_is_linked(dst, stop_at=self.__main_repo):
			r = False
		else:
			disk = dst.read_bytes()
			if rel in expected and self.__norm_lf(disk) == self.__norm_lf(expected[rel]):
				r = True
			else:
				head = self.__head_blob(rel)
				r = None is not head and self.__norm_lf(disk) == self.__norm_lf(head)
		return r
	# 2026-12-31
	# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
	# https://github.com/dmitry-ai/harness/issues/1490
	# @used-by :meth:`MainGeneratedManifestCleaner.__restorable_candidates()`
	def __load_expected_outputs(self) -> dict[str, bytes]:
		r: dict[str, bytes] = {}
		if dfh_is_harness_code_repo(self.__main_repo):
			try:
				from Df.Harness.Config.SharedNativeWorktreeSyncer import SharedNativeWorktreeSyncer
				r = SharedNativeWorktreeSyncer.expected_outputs(self.__main_repo)
			except (OSError, ValueError):
				r = {}
		return r
	# 2026-12-31
	# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
	# https://github.com/dmitry-ai/harness/issues/1490
	# @used-by :meth:`MainGeneratedManifestCleaner.clean_dirty_generated()`
	def __restorable_candidates(self) -> list[str]:
		proc = RepoGate(self.__main_repo).run_read(['status', '--porcelain', '-z', '--untracked-files=no'], check=False)
		entries = self.__parse_porcelain_z(proc.stdout) if 0 == proc.returncode else []
		if (not entries) or any(('U' in xy or xy in self.__UNMERGED_CODES for xy, _ in entries)):
			r: list[str] = []
		else:
			cands = [rel for xy, rel in entries if ' M' == xy and (self.__main_repo / rel).is_file() and (not dfh_is_linked(self.__main_repo / rel, stop_at=self.__main_repo)) and MainCheckoutCleanRestoreSpecification.is_generated_manifest_rel(self.__main_repo, rel)]
			expected = self.__load_expected_outputs() if cands else {}
			r = [rel for rel in cands if self.__is_mechanical_drift(rel, expected)]
		return r
	# 2026-12-31
	# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
	# https://github.com/dmitry-ai/harness/issues/1490
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__merge_under_lease()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__land_under_lease()`
	# @used-by tests/201–220/208.py::T208::t4
	# @used-by tests/201–220/208.py::T208::t5
	# @used-by tests/201–220/208.py::T208::t7
	def clean_dirty_generated(self) -> list[str]:
		r: list[str] = []
		if not self.__has_conflict_markers():
			restorable = self.__restorable_candidates()
			if restorable:
				cp = self.__git_exec(self.__main_repo, 'checkout', 'HEAD', '--', *restorable)
				if 0 == cp.returncode:
					for rel in restorable:
						WorktreeFsyncer.fsync_file(self.__main_repo / rel)
					r = restorable
		return r
	# 2026-12-31
	# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
	# https://github.com/dmitry-ai/harness/issues/1490
	# @used-by :meth:`MainGeneratedManifestCleaner.__is_mechanical_drift()`
	@staticmethod
	def __norm_lf(raw: bytes) -> bytes:
		return raw.replace(b'\r\n', b'\n')
	# 2026-12-31
	# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
	# https://github.com/dmitry-ai/harness/issues/1490
	# @used-by :meth:`MainGeneratedManifestCleaner.__restorable_candidates()`
	@staticmethod
	def __parse_porcelain_z(raw: bytes) -> list[tuple[str, str]]:
		tokens = [tok.decode('utf-8', errors='replace') for tok in (raw or b'').split(b'\x00') if tok]
		out: list[tuple[str, str]] = []
		idx = 0
		while idx < len(tokens):
			entry = tokens[idx]
			xy, rel = (entry[:2], entry[3:].replace('\\', '/').removeprefix('./'))
			if rel:
				out.append((xy, rel))
			idx += 2 if any((ch in ('R', 'C') for ch in xy)) else 1
		return out
	# 2026-12-31
	# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
	# https://github.com/dmitry-ai/harness/issues/1490
	# @used-by :meth:`MainGeneratedManifestCleaner.__has_conflict_markers()`
	@staticmethod
	def __resolve_git_dir(repo: Path) -> Path | None:
		cand = repo / '.git'
		r: Path | None = None
		if cand.is_dir():
			r = cand
		elif cand.is_file():
			try:
				first = cand.read_text(encoding='utf-8', errors='replace').splitlines()[0].strip()
			except (IndexError, OSError):
				first = ''
			if first.lower().startswith('gitdir:'):
				raw = first.split(':', 1)[1].strip()
				target = Path(raw) if Path(raw).is_absolute() else (repo / raw)
				if target.is_dir():
					r = target.resolve()
		return r
