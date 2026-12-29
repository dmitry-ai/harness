# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from agent_tools.path_registry import project_paths
import os
_SKIP_PREFIXES = ('.git/', '\ua616/', '\ua66e/', '_/', '\U0001f56e/', '\u2c0f/\u227a/', 'Artifacts/\u227a/')
# 2026-12-29
# "Resolve deleted worktree files via ExecutionReceiptRepository before code_repos fallback":
# https://github.com/dmitry-ai/harness/issues/1209
_WORKTREE_RECEIPT_KINDS = ('worktree_cleanup', 'worktree_land', 'worktree_merge')
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class WorktreePathResolver:
	# @used-by :func:`agent_tools.worktree_flow.resolve_touched_repo_file()`
	# @used-by :meth:`Df.Harness.Git.TransientWaitRunner.TransientWaitRunner.__map_path_to_repo()`
	# @used-by :meth:`Df.Harness.Grounding.ProblemIssueSpecification.ProblemIssueSpecification.__is_non_meta_touched_path()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__collect_touched_repos()`
	# @used-by tests/121–140/122.py::T122::t1
	# @used-by tests/121–140/122.py::T122::t2
	# @used-by tests/121–140/122.py::T122::t3
	# @used-by tests/121–140/122.py::T122::t4
	def __init__(self, path: Path, is_tracked_fn) -> None:
		self.__path = path
		self.__is_tracked = is_tracked_fn
	# 2026-12-29
	# "Resolve deleted worktree files via ExecutionReceiptRepository before code_repos fallback":
	# https://github.com/dmitry-ai/harness/issues/1209
	# @used-by :meth:`WorktreePathResolver.__resolve_deleted()`
	def __fallback_code_repo(self, code_repos, rel: str) -> Path | None:
		r: Path | None = None
		for cr in code_repos:
			if self.__is_tracked(cr) and (cr / rel).exists():
				r = cr.resolve()
				break
		return r
	# 2026-12-29
	# "Resolve deleted worktree files via ExecutionReceiptRepository before code_repos fallback":
	# https://github.com/dmitry-ai/harness/issues/1209
	# @used-by :meth:`WorktreePathResolver.__resolve_deleted()`
	# @used-by :meth:`WorktreePathResolver.resolve()`
	@staticmethod
	def __is_resolvable_rel(rel: str) -> bool:
		return bool(rel and '.' != rel and (not rel.startswith(_SKIP_PREFIXES)))
	# 2026-12-29
	# "Skip unmerged worktree_cleanup receipts in WorktreePathResolver":
	# https://github.com/dmitry-ai/harness/issues/1213
	# @used-by :meth:`WorktreePathResolver.__receipt_main_repo()`
	@staticmethod
	def __is_unmerged_cleanup(rec: dict) -> bool:
		return 'worktree_cleanup' == rec.get('kind') and False is rec.get('merged') and True is rec.get('ok')
	# 2026-12-29
	# "Resolve deleted worktree files via ExecutionReceiptRepository before code_repos fallback":
	# https://github.com/dmitry-ai/harness/issues/1209
	# @used-by :meth:`WorktreePathResolver.__receipt_main_repo()`
	@staticmethod
	def __match_receipt_repo(rec: dict, wt_key: str) -> Path | None:
		raw_wt = str(rec.get('worktree_path') or rec.get('worktree') or '').strip()
		raw_main = str(rec.get('main_repo') or '').strip()
		return Path(raw_main).resolve() if raw_wt and raw_main and wt_key == WorktreePathResolver.__norm_key(raw_wt) else None
	# 2026-12-29
	# "Resolve deleted worktree files via ExecutionReceiptRepository before code_repos fallback":
	# https://github.com/dmitry-ai/harness/issues/1209
	# @used-by :meth:`WorktreePathResolver.__match_receipt_repo()`
	# @used-by :meth:`WorktreePathResolver.__receipt_main_repo()`
	@staticmethod
	def __norm_key(path: str | Path) -> str:
		return os.path.normcase(os.path.normpath(os.path.abspath(str(path))))
	# 2026-12-29
	# "Resolve deleted worktree files via ExecutionReceiptRepository before code_repos fallback":
	# https://github.com/dmitry-ai/harness/issues/1209
	# @used-by :meth:`WorktreePathResolver.__resolve_deleted()`
	def __receipt_main_repo(self, turns_dir: Path | None, wt_dir: Path) -> tuple[Path | None, bool]:
		r: tuple[Path | None, bool] = (None, False)
		if None is not turns_dir and turns_dir.is_dir():
			from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
			wt_key = self.__norm_key(wt_dir)
			for rec in reversed(ExecutionReceiptRepository.query(turns_dir=turns_dir, kinds=_WORKTREE_RECEIPT_KINDS)):
				cand = self.__match_receipt_repo(rec, wt_key)
				if None is not cand:
					# 2026-12-29
					# "Skip unmerged worktree_cleanup receipts in WorktreePathResolver":
					# https://github.com/dmitry-ai/harness/issues/1213
					if self.__is_unmerged_cleanup(rec):
						r = (None, True)
						break
					if self.__is_tracked(cand):
						r = (cand, False)
						break
		return r
	# @used-by :meth:`WorktreePathResolver.resolve()`
	def __resolve_deleted(self) -> tuple[Path, str] | None:
		r: tuple[Path, str] | None = None
		parts = self.__path.parts
		for idx in range(len(parts) - 3):
			if ('\ua616', 'data', 'worktrees') == parts[idx:idx + 3] and idx + 4 < len(parts):
				# 2026-12-29
				# "Resolve deleted worktree files via ExecutionReceiptRepository before code_repos fallback":
				# https://github.com/dmitry-ai/harness/issues/1209
				wt_dir, rel = (Path(*parts[:idx + 4]).resolve(), Path(*parts[idx + 4:]).as_posix())
				if self.__is_resolvable_rel(rel) and (not (wt_dir / '.git').exists()):
					pp = project_paths(Path(*parts[:idx]).resolve())
					# 2026-12-29
					# "Skip unmerged worktree_cleanup receipts in WorktreePathResolver":
					# https://github.com/dmitry-ai/harness/issues/1213
					repo, retired = self.__receipt_main_repo(getattr(pp, 'turns_dir', None), wt_dir)
					repo = None if retired else (repo or self.__fallback_code_repo(pp.code_repos, rel))
					r = (repo, rel) if None is not repo else None
				break
		return r
	# @used-by :func:`agent_tools.worktree_flow.resolve_touched_repo_file()`
	# @used-by :meth:`Df.Harness.Git.TransientWaitRunner.TransientWaitRunner.__map_path_to_repo()`
	# @used-by :meth:`Df.Harness.Grounding.ProblemIssueSpecification.ProblemIssueSpecification.__is_non_meta_touched_path()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__collect_touched_repos()`
	# @used-by tests/121–140/122.py::T122::t1
	# @used-by tests/121–140/122.py::T122::t2
	# @used-by tests/121–140/122.py::T122::t3
	# @used-by tests/121–140/122.py::T122::t4
	def resolve(self) -> tuple[Path, str] | None:
		r: tuple[Path, str] | None = None
		for anc in (self.__path, *self.__path.parents):
			if self.__is_tracked(anc):
				try:
					rel = self.__path.relative_to(anc).as_posix()
				except ValueError:
					break
				if self.__is_resolvable_rel(rel):
					r = (anc, rel)
				break
		return r if None is not r else self.__resolve_deleted()
