# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from Df.Harness.Git.RepoGate import RepoGate
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class DirtyMainChecker:
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	__CONFLICT_MARKERS = ('MERGE_HEAD', 'REBASE_HEAD', 'CHERRY_PICK_HEAD', 'REVERT_HEAD', 'rebase-merge', 'rebase-apply')
	__UNMERGED_CODES = frozenset({'AA', 'DD'})
	# 2026-12-21 "Implement CommentDiff-aware BatchWorktreeLander for parallel DAG worktrees": https://github.com/dmitry-ai/harness/issues/799
	# @used-by :func:`agent_tools.polyglot_land.dirty_blocking_main_files()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__merge_under_lease()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__land_under_lease()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__phase2_commit()`
	# @used-by tests/41–60/53.py::T53::t4
	# @used-by tests/41–60/53.py::T53::t5
	# @used-by tests/41–60/53.py::T53::t8
	def __init__(self, main_repo: Path, branch: str | Sequence[str]) -> None:
		self.__main_repo = main_repo
		self.__branches = (branch,) if isinstance(branch, str) else tuple(branch)
	# 2026-12-16 "Exempt non-overlapping V2 meta-runtime paths in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/761
	# 2026-12-21 "Implement CommentDiff-aware BatchWorktreeLander for parallel DAG worktrees": https://github.com/dmitry-ai/harness/issues/799
	# @used-by :meth:`DirtyMainChecker.find_blocking()`
	def __branch_touched(self) -> set[str] | None:
		# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
		r: set[str] | None = set() if self.__branches else None
		if None is not r:
			gate = RepoGate(self.__main_repo)
			for br in self.__branches:
				proc = gate.run_read(['diff', '--name-only', '--no-renames', '-z', f'HEAD..{br}'], check=False)
				if 0 != proc.returncode:
					r = None
					break
				raw = proc.stdout.decode('utf-8', errors='replace')
				r.update((ln.replace('\\', '/').removeprefix('./').casefold() for ln in raw.split('\x00') if ln))
		return r
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`DirtyMainChecker.find_blocking()`
	def __git_conflict_markers(self) -> list[str]:
		gdir = self.__resolve_git_dir()
		return [f'.git/{name}' for name in self.__CONFLICT_MARKERS if (gdir / name).exists()] if None is not gdir else []
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`DirtyMainChecker.find_blocking()`
	@classmethod
	def __is_unmerged(cls, xy: str) -> bool:
		return 'U' in xy or xy in cls.__UNMERGED_CODES
	# 2026-12-16 "Exempt non-overlapping V2 meta-runtime paths in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/761
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`DirtyMainChecker.find_blocking()`
	@staticmethod
	def __porcelain_entries(raw: str) -> list[tuple[str, str]]:
		entries = [e for e in (raw or '').split('\x00') if e]
		out: list[tuple[str, str]] = []
		idx = 0
		while idx < len(entries):
			entry = entries[idx]
			xy, cur = (entry[:2], entry[3:].replace('\\', '/').removeprefix('./'))
			if cur:
				out.append((xy, cur))
			if any((c in ('R', 'C') for c in xy)) and idx + 1 < len(entries):
				orig = entries[idx + 1].replace('\\', '/').removeprefix('./')
				if orig:
					out.append((xy, orig))
				idx += 2
			else:
				idx += 1
		return out
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`DirtyMainChecker.__git_conflict_markers()`
	def __resolve_git_dir(self) -> Path | None:
		cand = self.__main_repo / '.git'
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
				target = Path(raw) if Path(raw).is_absolute() else (self.__main_repo / raw)
				if target.is_dir():
					r = target.resolve()
		return r
	# 2026-12-16 "Exempt non-overlapping V2 meta-runtime paths in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/761
	# @used-by :func:`agent_tools.polyglot_land.dirty_blocking_main_files()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__merge_under_lease()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__land_under_lease()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__phase2_commit()`
	# @used-by tests/41–60/53.py::T53::t4
	# @used-by tests/41–60/53.py::T53::t5
	# @used-by tests/41–60/53.py::T53::t8
	def find_blocking(self) -> list[str]:
		# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
		markers = self.__git_conflict_markers()
		raw = RepoGate(self.__main_repo).git('status', '--porcelain', '-z', '--untracked-files=all').decode('utf-8', errors='replace')
		entries = self.__porcelain_entries(raw)
		if not entries:
			r = markers
		else:
			touched = self.__branch_touched()
			blocked = [rel for _, rel in entries] if None is touched else [rel for xy, rel in entries if self.__is_unmerged(xy) or rel.casefold() in touched]
			r = list(dict.fromkeys((*markers, *blocked)))
		return r