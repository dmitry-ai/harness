# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
# 2026-12-30
# "Add stateless SharedNativeWorktreeSyncer to worktree landing reconciliation":
# https://github.com/dmitry-ai/harness/issues/1393
from Df.Harness.Config.SharedNativeWorktreeSyncer import SharedNativeWorktreeSyncer
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Tdd.CommentDiff import CommentDiff
from Df.Harness.Xref.Engine import Engine
from Df.Harness.Xref.Python.Tags import Tags
from Df.Harness.lib.shell import dfh_extract_issue_urls
from Df.Harness.lib.worktree import dfh_git_exec
import re
# 2026-12-29
# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
# https://github.com/dmitry-ai/harness/issues/1272
class BatchReplayEngine:
	__AUTO_USED_BY_RE = re.compile(r'^\s*(?:#\s*@used-by\s+:(?:class|func|meth|mod):`[^`]+`|(?://|\*)\s*(?:-\s*)?@used-by\s+\{@link\s+[^}]+\}(?:\s+\(local\))?)\s*$')
	__DOCBLOCK_EDGE_RE = re.compile(r'^\s*(?:/\*\*|\*/)\s*$')
	__UNUSED_USED_BY_RE = re.compile(r'^\s*(?:#|//|\*)\s*(?:-\s*)?@used-by\s+unused\s*$')
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__classify_files()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__replay_worktrees()`
	# @used-by :meth:`Df.Harness.Git.CooperativeBatchCoordinator.CooperativeBatchCoordinator.__default_semantic_files()`
	# @used-by tests/121–140/139.py::T139::t1
	# @used-by tests/161–180/180.py::T180::t3
	def __init__(self, main_repo: Path, *, git_exec_fn=None) -> None:
		self.__main_repo = Path(main_repo).resolve()
		self.__git_exec = git_exec_fn if None is not git_exec_fn else dfh_git_exec
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`BatchReplayEngine.__replay_single_commit()`
	def __cherry_pick_three_way(self, staging: Path, sha: str, skip_paths: set[str], touched: set[str]) -> str | None:
		cp = self.__git_exec(staging, 'cherry-pick', '--no-commit', sha)
		unmerged = {u.replace('\\', '/') for u in RepoGate(staging).git('diff', '--name-only', '--diff-filter=U').decode('utf-8', errors='replace').splitlines() if u.strip()}
		if any((u not in skip_paths for u in unmerged)) or (0 != cp.returncode and (not unmerged)):
			self.__git_exec(staging, 'reset', '--hard', 'HEAD')
			self.__git_exec(staging, 'clean', '-fd')
			r: str | None = cp.stderr.strip() or cp.stdout.strip() or f'3-way cherry-pick conflict on {sha[:12]}'
		else:
			for rel in sorted((skip_paths & touched) | unmerged):
				# 2026-12-30
				# "Add stateless SharedNativeWorktreeSyncer to worktree landing reconciliation":
				# https://github.com/dmitry-ai/harness/issues/1393
				if 0 != self.__git_exec(staging, 'checkout', 'HEAD', '--', rel).returncode:
					self.__git_exec(staging, 'rm', '-f', '--ignore-unmatch', '--', rel)
			r = None
		return r
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`BatchReplayEngine.replay_worktrees()`
	def __replay_item_commits(self, staging: Path, item: dict) -> tuple[str | None, int]:
		err, n_commits, skip = (None, 0, item['xref_only'])
		for sha in item['commits']:
			err, committed = self.__replay_single_commit(staging, sha, skip)
			if None is not err:
				break
			n_commits += 1 if committed else 0
		if None is err and 0 == n_commits:
			err = f"Worktree {item['branch']} produced 0 replayed commits after skipping auto-generated xref-only diffs"
		return (err, n_commits)
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`BatchReplayEngine.__replay_item_commits()`
	def __replay_single_commit(self, staging: Path, sha: str, skip_paths: set[str]) -> tuple[str | None, bool]:
		entries = BatchReplayEngine.diff_entries(self.__main_repo, f'{sha}^..{sha}')
		msg = RepoGate(self.__main_repo).git('show', '-s', '--format=%B', sha).decode('utf-8', errors='replace').rstrip('\r\n')
		# 2026-12-30
		# "Add stateless SharedNativeWorktreeSyncer to worktree landing reconciliation":
		# https://github.com/dmitry-ai/harness/issues/1393
		has_kept = any((p not in skip_paths or ('M' != st[:1].upper() and (not SharedNativeWorktreeSyncer.is_managed_projection_rel(p, self.__main_repo))) for st, p, _ in entries))
		if not has_kept:
			r: tuple[str | None, bool] = (f'Cannot drop xref-only issue commit {sha[:12]}', False) if dfh_extract_issue_urls(msg) else (None, False)
		else:
			err = self.__cherry_pick_three_way(staging, sha, skip_paths, {p for _, p, _ in entries})
			if None is not err:
				r = (err, False)
			elif not RepoGate(staging).git('diff', '--cached', '--name-only').strip():
				r = (f'Cannot drop empty replayed issue commit {sha[:12]}', False) if dfh_extract_issue_urls(msg) else (None, False)
			else:
				cp = self.__git_exec(staging, 'commit', '--no-verify', '-m', msg or sha)
				r = (None, True) if 0 == cp.returncode else (cp.stderr.strip() or cp.stdout.strip() or f'git commit failed for {sha[:12]}', False)
		return r
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`BatchReplayEngine.replay_worktrees()`
	def __sync_combined_xref(self, staging: Path, target_branch: str) -> str | None:
		r: str | None = None
		Engine.sync_repo(staging, lang='all', apply=True)
		if RepoGate(staging).git('status', '--porcelain').strip():
			head_sha = RepoGate(staging).git('rev-parse', 'HEAD').decode('utf-8', errors='replace').strip()
			base_sha = RepoGate(staging).git('rev-parse', target_branch).decode('utf-8', errors='replace').strip()
			if head_sha == base_sha:
				r = f'Refusing to amend {target_branch} HEAD with combined xref sync'
			else:
				self.__git_exec(staging, 'add', '-A')
				am = self.__git_exec(staging, 'commit', '--amend', '--no-edit', '--no-verify')
				if 0 != am.returncode:
					r = am.stderr.strip() or am.stdout.strip() or 'Failed to amend combined xref sync'
		return r
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__classify_files()`
	# @used-by :meth:`Df.Harness.Git.CooperativeBatchCoordinator.CooperativeBatchCoordinator.__default_semantic_files()`
	# @used-by tests/121–140/139.py::T139::t1
	# @used-by tests/161–180/180.py::T180::t3
	def classify_files(self, mb: str, branch: str, *, diff_entries_fn=None) -> tuple[set[str], set[str]]:
		eff_fn = diff_entries_fn if None is not diff_entries_fn else BatchReplayEngine.diff_entries
		entries = eff_fn(self.__main_repo, f'{mb}..{branch}')
		specs = [s for st, p, _ in entries if 'M' == st[:1].upper() for s in (f'{mb}:{p}', f'{branch}:{p}')]
		blobs = GitBatchBlobReader.read_batch_text(self.__main_repo, specs) if specs else {}
		# 2026-12-30
		# "Add stateless SharedNativeWorktreeSyncer to worktree landing reconciliation":
		# https://github.com/dmitry-ai/harness/issues/1393
		proj_only = {p for _, p, _ in entries if SharedNativeWorktreeSyncer.is_managed_projection_rel(p, self.__main_repo)}
		xref_only = proj_only | {p for st, p, _ in entries if 'M' == st[:1].upper() and p not in proj_only and BatchReplayEngine.is_xref_comment_only(self.__main_repo, (mb, branch), p, blobs=blobs)}
		return ({p for _, path, old_p in entries for p in (path, old_p) if None is not p and path not in xref_only}, xref_only)
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__replay_worktrees()`
	# @used-by tests/121–140/139.py::T139::t1
	# @used-by tests/161–180/180.py::T180::t3
	def replay_worktrees(self, staging: Path, items: list[dict], base: str) -> tuple[str | None, list[int]]:
		err, counts = (None, [])
		for it in items:
			err, n_commits = self.__replay_item_commits(staging, it)
			if None is not err:
				break
			counts.append(n_commits)
		if None is err:
			err = self.__sync_combined_xref(staging, base)
		# 2026-12-30
		# "Add stateless SharedNativeWorktreeSyncer to worktree landing reconciliation":
		# https://github.com/dmitry-ai/harness/issues/1393
		if None is err:
			err = SharedNativeWorktreeSyncer.sync_if_relevant(staging, base, git_exec_fn=self.__git_exec)
		return (err, counts)
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__preflight_overlap()`
	# @used-by tests/121–140/139.py::T139::t1
	@staticmethod
	def detect_overlaps(items: list[dict]) -> list[str]:
		sem_c: dict[str, int] = {}
		for it in items:
			for p in it['semantic']:
				sem_c[p] = sem_c.get(p, 0) + 1
		return sorted((p for p, c in sem_c.items() if 2 <= c))
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`BatchReplayEngine.__replay_single_commit()`
	# @used-by :meth:`BatchReplayEngine.classify_files()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__diff_entries()`
	@staticmethod
	def diff_entries(repo: Path, spec: str) -> list[tuple[str, str, str | None]]:
		proc = RepoGate(repo).run_read(['diff', '--name-status', '-z', '-M', spec], check=False)
		toks = [t for t in (proc.stdout.decode('utf-8', errors='replace') if 0 == proc.returncode else '').split('\x00') if t]
		idx, out = (0, [])
		while idx + 1 < len(toks):
			st = toks[idx]
			step = 3 if st[:1].upper() in ('R', 'C') and idx + 2 < len(toks) else 2
			out.append((st, toks[idx + step - 1].replace('\\', '/'), toks[idx + 1].replace('\\', '/') if 3 == step else None))
			idx += step
		return out
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`BatchReplayEngine.classify_files()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__is_xref_comment_only()`
	@classmethod
	def is_xref_comment_only(cls, repo: Path, refs: tuple[str, str], path: str, *, blobs: dict[str, str | None] | None=None) -> bool:
		old_ref, new_ref = refs
		src = blobs if None is not blobs else GitBatchBlobReader.read_batch_text(repo, (f'{old_ref}:{path}', f'{new_ref}:{path}'))
		old_txt, new_txt = (src.get(f'{old_ref}:{path}'), src.get(f'{new_ref}:{path}'))
		if None is old_txt or None is new_txt or CommentDiff(path, old_txt, new_txt).classify() not in ('comment_only', 'unchanged', 'whitespace_only'):
			r = False
		else:
			old_l, new_l, is_auto = (old_txt.splitlines(), new_txt.splitlines(), lambda ln: bool(cls.__AUTO_USED_BY_RE.match(ln)) or Tags.is_auto_used_by_line(ln))
			old_core, new_core = ([ln for ln in old_l if not (is_auto(ln) or cls.__DOCBLOCK_EDGE_RE.match(ln) or cls.__UNUSED_USED_BY_RE.match(ln))], [ln for ln in new_l if not (is_auto(ln) or cls.__DOCBLOCK_EDGE_RE.match(ln))])
			r = old_core == new_core and [ln for ln in old_l if is_auto(ln) or cls.__UNUSED_USED_BY_RE.match(ln)] != [ln for ln in new_l if is_auto(ln)]
		return r
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__resolve_tip_shas()`
	# @used-by tests/121–140/139.py::T139::t1
	@staticmethod
	def resolve_tip_shas(staging: Path, target_branch: str, counts: list[int]) -> list[str]:
		shas = [s.strip() for s in RepoGate(staging).git('rev-list', '--reverse', f'{target_branch}..HEAD').decode('utf-8', errors='replace').splitlines() if s.strip()]
		tips, idx = ([], 0)
		for cnt in counts:
			if 0 < cnt and idx + cnt <= len(shas):
				tips.append(shas[idx + cnt - 1])
			idx += cnt
		return tips