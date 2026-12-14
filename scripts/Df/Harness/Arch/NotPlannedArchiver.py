# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Enforce artifact-hash anti-ping-pong and guarded sibling supersession lifecycle": https://github.com/dmitry-ai/harness/issues/733
from __future__ import annotations
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import subprocess
from Df.Harness.lib.path_template import dfh_is_linked
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
class NotPlannedArchiver:
	MAX_PARENT_REPLACEMENTS = 1
	# @used-by :meth:`NotPlannedArchiver.__collect_issue_targets()`
	@staticmethod
	def __collect_active_ledgers(index: Mapping[str, Any], issue_url: str, repos: set[str], mods: set[str]) -> list[str]:
		led_keys: list[str] = []
		for key, entry in (index.get('convergence_ledgers') or {}).items():
			if NotPlannedArchiver.__is_active_ledger(entry, issue_url):
				led_keys.append(str(key))
				if entry.get('target_repo'):
					repos.add(str(entry['target_repo']))
				mods.update((str(m) for m in (entry.get('last_module_hashes') or {}).keys()))
		return led_keys
	# @used-by :meth:`NotPlannedArchiver.__mutate_index()`
	# @used-by :meth:`NotPlannedArchiver.check_close_preflight()`
	@staticmethod
	def __collect_issue_targets(index: Mapping[str, Any], issue_url: str) -> tuple[list[dict[str, Any]], list[str], set[str], set[str]]:
		repos: set[str] = set()
		mods: set[str] = set()
		open_f = NotPlannedArchiver.__collect_open_findings(index, issue_url, repos, mods)
		led_keys = NotPlannedArchiver.__collect_active_ledgers(index, issue_url, repos, mods)
		return (open_f, led_keys, repos, mods)
	# @used-by :meth:`NotPlannedArchiver.__collect_issue_targets()`
	@staticmethod
	def __collect_open_findings(index: Mapping[str, Any], issue_url: str, repos: set[str], mods: set[str]) -> list[dict[str, Any]]:
		open_f: list[dict[str, Any]] = []
		for item in index.get('open_findings') or ():
			if isinstance(item, dict) and 'open' == item.get('status') and NotPlannedArchiver.__norm(item.get('issue_url')) == issue_url:
				open_f.append(item)
				if item.get('target_repo'):
					repos.add(str(item['target_repo']))
				if item.get('target'):
					mods.add(str(item['target']))
		return open_f
	# @used-by :meth:`NotPlannedArchiver.__mutate_index()`
	@staticmethod
	def __commit_archive(index: dict[str, Any], issue_url: str, parent_key: str, open_f: list[dict[str, Any]], led_keys: list[str], mods: set[str], existing: list[Mapping[str, Any]], already: bool) -> dict[str, Any]:
		now_iso = datetime.now(timezone.utc).isoformat()
		for item in open_f:
			item['status'] = 'superseded_not_planned'
			item['archived_at'] = now_iso
		arch_led = index.setdefault('archived_convergence_ledgers', {})
		ledgers = index.get('convergence_ledgers') or {}
		for key in led_keys:
			arch_led[key] = {**dict(ledgers.pop(key)), 'archived_reason': 'not_planned', 'archived_at': now_iso}
		if not already:
			index.setdefault('not_planned_replacements', {})[parent_key] = [*existing, {'issue_url': issue_url, 'parent_url': parent_key, 'modules': sorted(mods), 'archived_at': now_iso}]
		return {'archived': True, 'blocked': False, 'archived_findings': len(open_f), 'archived_ledgers': len(led_keys), 'parent_url': parent_key}
	# @used-by :meth:`NotPlannedArchiver.__collect_active_ledgers()`
	@staticmethod
	def __is_active_ledger(entry: Any, issue_url: str) -> bool:
		is_open_clean = isinstance(entry, Mapping) and 'OPEN' == entry.get('state') and 0 == int(entry.get('total_rounds') or 0)
		return isinstance(entry, Mapping) and (not is_open_clean) and NotPlannedArchiver.__norm(entry.get('issue_url')) == issue_url
	# @used-by :meth:`NotPlannedArchiver.archive_on_not_planned_close()`
	@staticmethod
	def __mutate_index(index: dict[str, Any], issue_url: str, parent_key: str) -> tuple[dict[str, Any], bool]:
		open_f, led_keys, repos, mods = NotPlannedArchiver.__collect_issue_targets(index, issue_url)
		existing = [e for e in ((index.get('not_planned_replacements') or {}).get(parent_key) or ()) if isinstance(e, Mapping)]
		already = any((NotPlannedArchiver.__norm(e.get('issue_url')) == issue_url for e in existing))
		if (not open_f) and (not led_keys):
			res: tuple[dict[str, Any], bool] = ({'archived': already, 'blocked': False, 'idempotent': already, 'reason': 'already_archived' if already else 'no_matching_arch_state'}, False)
		elif NotPlannedArchiver.has_unclean_worktree(repos):
			res = ({'archived': False, 'blocked': True, 'reason': 'worktree_still_exists_or_dirty', 'target_repos': sorted(repos)}, False)
		elif (not already) and NotPlannedArchiver.MAX_PARENT_REPLACEMENTS <= len(existing):
			res = ({'archived': False, 'blocked': True, 'reason': 'max_parent_replacements_exceeded', 'parent_url': parent_key, 'limit': NotPlannedArchiver.MAX_PARENT_REPLACEMENTS}, False)
		else:
			res = (NotPlannedArchiver.__commit_archive(index, issue_url, parent_key, open_f, led_keys, mods, existing, already), True)
		return res
	# @used-by :meth:`NotPlannedArchiver.__collect_open_findings()`
	# @used-by :meth:`NotPlannedArchiver.__is_active_ledger()`
	# @used-by :meth:`NotPlannedArchiver.__mutate_index()`
	@staticmethod
	def __norm(value: Any) -> str:
		return str(value or '').strip().lower()
	# @used-by :meth:`NotPlannedArchiver.__resolve_store_root()`
	# @used-by :meth:`NotPlannedArchiver.apply_close_outcome()`
	# @used-by :meth:`NotPlannedArchiver.check_close_preflight()`
	@staticmethod
	def __path_is_linked(path: str | Path | None) -> bool:
		return None is not path and bool(str(path).strip()) and dfh_is_linked(Path(str(path)))
	# @used-by :meth:`NotPlannedArchiver.has_unclean_worktree()`
	@staticmethod
	def __repo_is_dirty(repo: Path) -> bool:
		try:
			proc = subprocess.run(['git', '--no-optional-locks', '-C', str(repo), 'status', '--porcelain'], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=15, check=False, creationflags=_NO_WINDOW)
			r = 0 != proc.returncode or bool(proc.stdout.strip())
		except (OSError, subprocess.SubprocessError):
			r = True
		return r
	# @used-by :meth:`NotPlannedArchiver.archive_on_not_planned_close()`
	@staticmethod
	def __resolve_parent_key(issue_url: str, repo_slug: str, fetched: Mapping[str, Any], roots: Sequence[Path], code_repo: Path | None, parent_number: int | None) -> str:
		pnum = parent_number if isinstance(parent_number, int) and (not isinstance(parent_number, bool)) else fetched.get('parent_number')
		if not isinstance(pnum, int) or isinstance(pnum, bool):
			from Df.Harness.Issue.Linter import Linter
			pnum = Linter.extract_parent_number(str(fetched.get('body') or ''), repo_slug)
		if isinstance(pnum, int) and (not isinstance(pnum, bool)):
			cand = f'https://github.com/{repo_slug}/issues/{int(pnum)}'.lower()
		else:
			from Df.Harness.Arch.SiblingSupersessionSpecification import SiblingSupersessionSpecification
			eff_roots = list(roots) + ([code_repo] if None is not code_repo and code_repo not in roots else [])
			cand = SiblingSupersessionSpecification.resolve_unlinked_parent_url(issue_url, eff_roots) or ''
		return cand if cand and cand != issue_url else issue_url
	# @used-by :meth:`NotPlannedArchiver.archive_on_not_planned_close()`
	# @used-by :meth:`NotPlannedArchiver.check_close_preflight()`
	@staticmethod
	def __resolve_store_root(project_root: str | Path | None, code_repo: Path | None, issue_url: str) -> tuple[Path | None, str | None]:
		if NotPlannedArchiver.__path_is_linked(project_root) or NotPlannedArchiver.__path_is_linked(code_repo):
			r: tuple[Path | None, str | None] = (None, 'linked_path_refused')
		else:
			eff_root = Path(project_root).resolve() if project_root else (Path(code_repo).resolve() if None is not code_repo else None)
			if None is eff_root:
				r = (None, None)
			else:
				try:
					from Df.Harness.Arch.ReviewStorageRouter import ReviewStorageRouter
					cand = ReviewStorageRouter.resolve_storage_root(eff_root, code_repo, kind='code_diff', issue_url=issue_url)
					r = NotPlannedArchiver.__select_unlinked_index_root(cand, eff_root)
				except (OSError, ValueError):
					r = (None, 'linked_path_refused')
		return r
	# @used-by :meth:`NotPlannedArchiver.__resolve_store_root()`
	@staticmethod
	def __select_unlinked_index_root(cand: Path, eff_root: Path) -> tuple[Path | None, str | None]:
		from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
		r: tuple[Path | None, str | None] = (None, None)
		for rt in (cand, eff_root) if cand != eff_root else (cand,):
			idx_p = ReviewIndexRepository.index_path(rt)
			if dfh_is_linked(rt) or dfh_is_linked(idx_p):
				r = (None, 'linked_path_refused')
				break
			if idx_p.is_file():
				r = (rt, None)
				break
		return r
	# @used-by :meth:`Df.Harness.Issue.Service.Service.__finalize_close()`
	# @used-by :meth:`test_convergence_sibling_supersession_and_not_planned.ConvergenceSiblingAndNotPlannedTests.test_05_open_sibling_cleaned_not_superseded_and_real_junction_repo_root_refused()`
	@staticmethod
	def apply_close_outcome(out: dict[str, Any], args: Any, repo_slug: str, number: int, fetched: Mapping[str, Any], code_repo: Path | None, project_root: str | Path | None) -> None:
		if 'not_planned' == str(getattr(args, 'reason', '') or '').strip().lower():
			if NotPlannedArchiver.__path_is_linked(getattr(args, 'repo_root', None)) or NotPlannedArchiver.__path_is_linked(project_root):
				res: dict[str, Any] = {'archived': False, 'blocked': True, 'reason': 'linked_path_refused'}
			else:
				res = NotPlannedArchiver.archive_on_not_planned_close(project_root, repo_slug, number, fetched, code_repo=code_repo)
			if res.get('archived') or res.get('blocked'):
				out['arch_not_planned'] = res
	# @used-by :meth:`NotPlannedArchiver.apply_close_outcome()`
	# @used-by :meth:`test_convergence_sibling_supersession_and_not_planned.ConvergenceSiblingAndNotPlannedTests.test_04_not_planned_ignores_open_approved_ledger_and_refuses_linked_index()`
	@staticmethod
	def archive_on_not_planned_close(project_root: str | Path | None, repo_slug: str, number: int, fetched: Mapping[str, Any], *, code_repo: Path | None=None, parent_number: int | None=None) -> dict[str, Any]:
		issue_url = f'https://github.com/{repo_slug}/issues/{int(number)}'.lower()
		store_root, link_err = NotPlannedArchiver.__resolve_store_root(project_root, code_repo, issue_url)
		if None is not link_err:
			r: dict[str, Any] = {'archived': False, 'blocked': True, 'reason': link_err}
		elif None is store_root:
			r = {'archived': False, 'blocked': False, 'reason': 'no_arch_index'}
		else:
			from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
			roots = [store_root] + ([Path(project_root).resolve()] if project_root and Path(project_root).resolve() != store_root else [])
			parent_key = NotPlannedArchiver.__resolve_parent_key(issue_url, repo_slug, fetched, roots, code_repo, parent_number)
			r = ReviewIndexRepository.locked_update(store_root, lambda idx: NotPlannedArchiver.__mutate_index(idx, issue_url, parent_key))
		return r
	# @used-by :meth:`Df.Harness.Issue.Service.Service.__verify_close_prereqs()`
	# @used-by :meth:`test_convergence_sibling_supersession_and_not_planned.ConvergenceSiblingAndNotPlannedTests.test_05_open_sibling_cleaned_not_superseded_and_real_junction_repo_root_refused()`
	@staticmethod
	def check_close_preflight(workspace: Any, args: Any, repo_slug: str, number: int, consumable: list[tuple[Path, bytes]], project_root: str | Path | None) -> tuple[Path | None, str | None, str]:
		raw_rr = getattr(args, 'repo_root', None)
		if 'not_planned' != str(getattr(args, 'reason', '') or '').strip().lower():
			r: tuple[Path | None, str | None, str] = (None, None, 'pre_flight_commit_check')
		elif NotPlannedArchiver.__path_is_linked(raw_rr) or NotPlannedArchiver.__path_is_linked(project_root):
			r = (None, f'ARCH-2 / EXEC-5: Refusing linked path before closing https://github.com/{repo_slug}/issues/{int(number)} as not_planned', 'pre_flight_not_planned_worktree')
		else:
			code_repo = workspace.find_local_code_repo(repo_slug, project_root=project_root, source_files=consumable, repo_root=raw_rr)
			issue_url = f'https://github.com/{repo_slug}/issues/{int(number)}'.lower()
			store_root, link_err = NotPlannedArchiver.__resolve_store_root(project_root, code_repo, issue_url)
			if None is not link_err:
				r = (code_repo, f'ARCH-2 / EXEC-5: Refusing linked arch-reviews path before closing {issue_url} as not_planned', 'pre_flight_not_planned_worktree')
			elif None is store_root:
				r = (code_repo, None, 'pre_flight_not_planned_worktree')
			else:
				from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
				open_f, led_keys, repos, _ = NotPlannedArchiver.__collect_issue_targets(ReviewIndexRepository.load(store_root), issue_url)
				err = f"ARCH-2 / EXEC-5: Remove or clean worktree(s) ({', '.join(sorted(repos))}) before closing {issue_url} as not_planned" if (open_f or led_keys) and NotPlannedArchiver.has_unclean_worktree(repos) else None
				r = (code_repo, err, 'pre_flight_not_planned_worktree')
		return r
	# @used-by :meth:`Df.Harness.Arch.SiblingSupersessionSpecification.SiblingSupersessionSpecification.__sibling_repo_clean()`
	# @used-by :meth:`NotPlannedArchiver.__mutate_index()`
	# @used-by :meth:`NotPlannedArchiver.check_close_preflight()`
	# @used-by :meth:`test_convergence_sibling_supersession_and_not_planned.ConvergenceSiblingAndNotPlannedTests.test_06_r4_unlinked_parent_resolution_junction_root_and_linked_dot_git_refused()`
	# @used-by :meth:`test_convergence_sibling_supersession_and_not_planned.ConvergenceSiblingAndNotPlannedTests.test_07_not_planned_checks_dirty_main_repo_via_repo_is_dirty()`
	@staticmethod
	def has_unclean_worktree(target_repos: set[str]) -> bool:
		r = False
		for raw_repo in sorted(target_repos):
			p = Path(raw_repo)
			if dfh_is_linked(p):
				r = True
				break
			if not p.exists():
				continue
			git_p = p / '.git'
			if dfh_is_linked(git_p) or git_p.is_file() or (git_p.is_dir() and NotPlannedArchiver.__repo_is_dirty(p)):
				r = True
				break
		return r