# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Collection, Sequence
from pathlib import Path
import os
# 2026-12-08 "Remove runtime.py PATH shim side-effect and isolate CanaryProbe temp-repo git from shim": https://github.com/dmitry-ai/harness/issues/627
class SystemGitResolver:
	__PATH_CACHE: dict[str, str | None] = {}
	# @used-by :meth:`SystemGitResolver.__scan_path()`
	@staticmethod
	def __find_in_dir(entry_dir: Path, excluded: Collection[Path]) -> str | None:
		r: str | None = None
		names = ('git.exe', 'git.com', 'git') if 'nt' == os.name else ('git', 'git.exe')
		for name in names:
			try:
				resolved = (entry_dir / name).resolve()
			except OSError:
				continue
			if resolved.is_file() and (not SystemGitResolver.is_shim_dir(resolved.parent, excluded)) and ('nt' == os.name or os.access(resolved, os.X_OK)):
				r = str(resolved)
				break
		return r
	# @used-by :meth:`SystemGitResolver.resolve()`
	@staticmethod
	def __resolve_candidates(candidates: Sequence[str], excluded: Collection[Path]) -> str | None:
		r: str | None = None
		for raw in candidates:
			cand = Path(raw)
			try:
				resolved = cand.resolve()
			except OSError:
				continue
			if resolved.is_file() and (not SystemGitResolver.is_shim_dir(resolved.parent, excluded)):
				r = str(resolved)
				break
		return r
	# @used-by :meth:`SystemGitResolver.resolve()`
	@staticmethod
	def __resolve_explicit(excluded: Collection[Path], norm_fn: Callable[[str], Path]) -> str | None:
		explicit = os.environ.get('UPWORK_REAL_GIT', '').strip().strip('"').strip()
		r: str | None = None
		if explicit:
			cand = norm_fn(explicit)
			if cand.is_file():
				resolved = cand.resolve()
				if SystemGitResolver.is_shim_dir(resolved.parent, excluded) or 'git_shim.py' == resolved.name.lower():
					raise ValueError(f'UPWORK_REAL_GIT points to excluded git shim path: {resolved}')
				r = str(resolved)
		return r
	# @used-by :meth:`SystemGitResolver.resolve()`
	@staticmethod
	def __scan_path(path_env: str, excluded: Collection[Path], norm_fn: Callable[[str], Path]) -> str | None:
		r: str | None = None
		for entry in path_env.split(os.pathsep):
			cleaned = entry.strip().strip('"').strip()
			if cleaned:
				try:
					entry_dir = norm_fn(cleaned).resolve()
				except OSError:
					continue
				if not SystemGitResolver.is_shim_dir(entry_dir, excluded):
					r = SystemGitResolver.__find_in_dir(entry_dir, excluded)
					if None is not r:
						break
		return r
	# @used-by :meth:`SystemGitResolver.__find_in_dir()`
	# @used-by :meth:`SystemGitResolver.__resolve_candidates()`
	# @used-by :meth:`SystemGitResolver.__resolve_explicit()`
	# @used-by :meth:`SystemGitResolver.__scan_path()`
	@staticmethod
	def is_shim_dir(entry_dir: Path, extra_excluded: Collection[Path]=()) -> bool:
		return entry_dir in extra_excluded or ('shim' == entry_dir.name.lower() and (entry_dir.parent / 'git_shim.py').is_file())
	# @used-by :func:`Df.Harness.lib.snapshot_canary_ops.dfh_run_large_transcript_latency_canary()`
	# @used-by :meth:`Df.Apps.Magento.Common.AuthorExemplarCatalog.AuthorExemplarCatalog.list_tag_tree()`
	# @used-by :meth:`Df.Core.Git.GitBatchBlobReader.GitBatchBlobReader.__exec_batch_bytes()`
	# @used-by :meth:`Df.Core.Git.GitLineAttribution.GitLineAttribution.__git()`
	# @used-by :meth:`Df.Core.Git.ImmutableGitReadCache.ImmutableGitReadCache.__exec_git()`
	# @used-by :meth:`Df.Harness.Arch.ReviewContextEnricher.ReviewContextEnricher.__git_lines()`
	# @used-by :meth:`Df.Harness.Cli.AtomicityAuditCli.AtomicityAuditCli.__ls_tracked()`
	# @used-by :meth:`Df.Harness.Cli.GitShim.GitShim.__resolve_system_git()`
	# @used-by :meth:`Df.Harness.Config.LkgConfigHealer.LkgConfigHealer.__git_ls_tracked()`
	# @used-by :meth:`Df.Harness.Config.LkgConfigHealer.LkgConfigHealer._git_head_bytes()`
	# @used-by :meth:`Df.Harness.Git.GlobalIgnoreSyncer.GlobalIgnoreSyncer.untrack_ignored_ephemeral()`
	# @used-by :meth:`Df.Harness.Git.ReleaseTagPublisher.ReleaseTagPublisher.__exec_git()`
	# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.run_read()`
	# @used-by :meth:`Df.Harness.Git.StagedGateReceiptCache.StagedGateReceiptCache.read_index_sig()`
	# @used-by :meth:`Df.Harness.Git.WorktreeAtomicityVerifier.WorktreeAtomicityVerifier.__changed_files()`
	# @used-by :meth:`Df.Harness.Git.WorktreeFsyncer.WorktreeFsyncer.__git_global_config()`
	# @used-by :meth:`Df.Harness.Git.WorktreeFsyncer.WorktreeFsyncer._git_diff_names()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPostToolReceipt.IssueFirstPostToolReceipt.__run_git_status()`
	# @used-by :meth:`Df.Harness.Runtime.CanaryProbe.CanaryProbe.__run_pre_tool_probe()`
	@classmethod
	def resolve(cls, *, extra_excluded: Collection[Path]=(), candidates: Sequence[str]=(), allow_explicit: bool=False, fallback: str | None='git', normalizer: Callable[[str], Path] | None=None) -> str | None:
		path_env = os.environ.get('PATH', '')
		cacheable = (not extra_excluded) and (not candidates) and (not allow_explicit) and (None is normalizer)
		if cacheable and path_env in cls.__PATH_CACHE:
			r = cls.__PATH_CACHE[path_env]
		else:
			norm_fn = Path if None is normalizer else normalizer
			r = cls.__resolve_explicit(extra_excluded, norm_fn) if allow_explicit else None
			if None is r:
				r = cls.__scan_path(path_env, extra_excluded, norm_fn)
			if None is r and candidates:
				r = cls.__resolve_candidates(candidates, extra_excluded)
			if cacheable:
				cls.__PATH_CACHE[path_env] = r
		return fallback if None is r else r
