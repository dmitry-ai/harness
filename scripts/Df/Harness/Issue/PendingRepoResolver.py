# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-12 "Unify pre-git-init target resolution across PreToolUse and IssueFirstEvaluator": https://github.com/dmitry-ai/harness/issues/682
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Git.HostPathNormalizer import HostPathNormalizer
from Df.Harness.lib.issue import dfh_is_excluded_meta_rel
from Df.Harness.lib.worktree import dfh_git_config_file
class PendingRepoResolver:
	__V2_CODE_TAILS = (('\u2c0f', '\u227b', '\u2655', '\u26ef'), ('Artifacts', '\u227b', 'Deliverables', '\u26ef'))
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__is_governed_dynamic_target()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__resolve_target_tuple()`
	def __init__(self, repo_inits: Sequence[Mapping[str, Any]]=()) -> None:
		self.__inits = [ev for ev in (repo_inits or ()) if isinstance(ev, Mapping) and 'repo_init' == ev.get('kind')]
	# @used-by :meth:`PendingRepoResolver.__match_gh_create_for_dir()`
	def __gh_creates(self) -> list[tuple[str, str, Path | None]]:
		r: list[tuple[str, str, Path | None]] = []
		for ev in self.__inits:
			if 'gh_repo_create' == ev.get('action'):
				slug = str(ev.get('repo_slug') or '').strip()
				if '/' in slug:
					raw_rt = str(ev.get('repo_root') or '').strip()
					rt = self.__norm_path(raw_rt) if raw_rt else None
					r.append((slug, slug.split('/', 1)[1].lower(), rt))
		return r
	# @used-by :meth:`PendingRepoResolver.__resolve_explicit_pending()`
	# @used-by :meth:`PendingRepoResolver.resolve_slug_for_existing_repo()`
	def __init_entries(self) -> list[tuple[Path, str, str]]:
		r: list[tuple[Path, str, str]] = []
		for ev in self.__inits:
			raw_rt = str(ev.get('repo_root') or '').strip()
			if raw_rt:
				r.append((self.__norm_path(raw_rt), str(ev.get('action') or ''), str(ev.get('repo_slug') or '').strip()))
		return r
	# @used-by :meth:`PendingRepoResolver.resolve_pending_target()`
	# @used-by :meth:`PendingRepoResolver.resolve_slug_for_existing_repo()`
	def __match_gh_create_for_dir(self, repo_dir: Path) -> str | None:
		creates = self.__gh_creates()
		r = next((slug for slug, _, rt in creates if None is not rt and rt == repo_dir), None)
		if None is r:
			unscoped = [(slug, name_low) for slug, name_low, rt in creates if None is rt]
			dir_low = repo_dir.name.lower()
			r = next((slug for slug, name_low in unscoped if name_low == dir_low), None)
			if None is r and self.__is_v2_code_dir(repo_dir):
				r = self.__match_unscoped_v2(unscoped, repo_dir)
		return r
	# @used-by :meth:`PendingRepoResolver.resolve_pending_target()`
	def __resolve_explicit_pending(self, full: Path) -> tuple[Path, str] | None:
		matches: list[tuple[int, Path, str]] = []
		for rt, _, slug in self.__init_entries():
			if full.is_relative_to(rt) and full != rt:
				eff_slug = slug or self.resolve_slug_for_existing_repo(rt) or ''
				if eff_slug:
					matches.append((len(rt.parts), rt, eff_slug))
		if not matches:
			r: tuple[Path, str] | None = None
		else:
			matches.sort(key=lambda item: -item[0])
			r = (matches[0][1], matches[0][2])
		return r
	# @used-by :meth:`PendingRepoResolver.resolve_pending_target()`
	def is_pending_tracked_root(self, repo_root: Path) -> bool:
		return self.__is_v2_code_dir(repo_root) or self.__is_declared_code_repo(repo_root)
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__is_governed_dynamic_target()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__resolve_target_tuple()`
	def resolve_pending_target(self, path: str | Path) -> tuple[Path, Path, str, str, bool] | None:
		full = self.__norm_path(path)
		r: tuple[Path, Path, str, str, bool] | None = None
		if self.__inits:
			hit = self.__resolve_explicit_pending(full)
			if None is not hit:
				repo_root, slug = hit
				rel = full.relative_to(repo_root).as_posix()
				if not dfh_is_excluded_meta_rel(rel):
					r = (full, repo_root, rel, slug, self.is_pending_tracked_root(repo_root))
			else:
				for anc in full.parents:
					rel = full.relative_to(anc).as_posix()
					if dfh_is_excluded_meta_rel(rel):
						break
					slug = self.__match_gh_create_for_dir(anc)
					if slug and (self.__is_v2_code_dir(anc) or (not slug.lower().endswith('--meta'))):
						r = (full, anc, rel, slug, self.is_pending_tracked_root(anc))
						break
		return r
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__resolve_target_tuple()`
	# @used-by :meth:`PendingRepoResolver.__resolve_explicit_pending()`
	def resolve_slug_for_existing_repo(self, repo_root: Path) -> str | None:
		norm = self.__norm_path(repo_root)
		entries = [e for e in self.__init_entries() if e[0] == norm and e[2]]
		r = next((s for _, act, s in reversed(entries) if 'git_remote_add' == act), None)
		if None is r and entries:
			r = entries[-1][2]
		if None is r and (not self.__has_configured_remote(norm)):
			r = self.__match_gh_create_for_dir(norm)
		return r
	# @used-by :meth:`PendingRepoResolver.resolve_slug_for_existing_repo()`
	@staticmethod
	def __has_configured_remote(repo_root: Path) -> bool:
		cfg_file = dfh_git_config_file(repo_root)
		r = False
		if cfg_file.is_file():
			try:
				r = '[remote "' in cfg_file.read_text(encoding='utf-8', errors='replace').lower()
			except OSError:
				r = False
		return r
	# @used-by :meth:`PendingRepoResolver.is_pending_tracked_root()`
	@staticmethod
	def __is_declared_code_repo(repo_root: Path) -> bool:
		from agent_tools.path_registry import project_paths
		r = False
		try:
			pp = project_paths(repo_root)
			r = any((repo_root == cr for cr in pp.code_repos))
		except (OSError, ValueError):
			r = False
		return r
	# @used-by :meth:`PendingRepoResolver.__match_gh_create_for_dir()`
	# @used-by :meth:`PendingRepoResolver.is_pending_tracked_root()`
	# @used-by :meth:`PendingRepoResolver.resolve_pending_target()`
	@classmethod
	def __is_v2_code_dir(cls, path: Path) -> bool:
		is_v2_tail = 4 <= len(path.parts) and path.parts[-4:] in cls.__V2_CODE_TAILS
		is_legacy_code = 'code' == path.name and ((path.parent / '_').is_dir() or (path.parent / '.agents').is_dir())
		return is_v2_tail or is_legacy_code
	# @used-by :meth:`PendingRepoResolver.__match_gh_create_for_dir()`
	@staticmethod
	def __match_unscoped_v2(unscoped: list[tuple[str, str]], repo_dir: Path) -> str | None:
		non_meta = [(slug, nl) for slug, nl in unscoped if not nl.endswith('--meta')]
		pars = list(repo_dir.parents[:5])
		tokens = {p.name.lower().replace('_', '-') for p in pars}
		tokens.update((f'{pars[i + 1].name}-{pars[i].name}'.lower().replace('_', '-') for i in range(len(pars) - 1)))
		return next((slug for slug, nl in non_meta if nl.replace('_', '-') in tokens), None)
	# @used-by :meth:`PendingRepoResolver.__gh_creates()`
	# @used-by :meth:`PendingRepoResolver.__init_entries()`
	# @used-by :meth:`PendingRepoResolver.resolve_pending_target()`
	# @used-by :meth:`PendingRepoResolver.resolve_slug_for_existing_repo()`
	@staticmethod
	def __norm_path(path: str | Path) -> Path:
		cand = HostPathNormalizer(path).normalize()
		try:
			r = cand.resolve()
		except OSError:
			r = cand
		return r
