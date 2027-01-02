# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Any
# 2026-12-01 "Implement ParentChildCommitSpecification for pre-commit blocking and post-push closure reconciliation": https://github.com/dmitry-ai/harness/issues/499
from Df.Harness.Git.ParentChildCommitSpecification import ParentChildCommitSpecification
from Df.Harness.lib.shell import ISSUE_LINKED_CODE_SUFFIXES, dfh_extract_issue_urls
# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
import json
# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
_ACTIVE_POLICY: ContextVar[Any] = ContextVar('issue_close_verifier_policy', default=None)
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class IssueCloseVerifier:
	# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.verify_issue_ready_for_close()`
	# @used-by tests/161–180/166.py::T166::_run_close_verify
	# @used-by tests/161–180/166.py::T166::t10
	# @used-by tests/161–180/166.py::T166::t11
	# @used-by tests/1–20/17.py::T17::t7
	# @used-by tests/201–220/201.py::T201::t4
	# @used-by tests/201–220/201.py::T201::t8
	# @used-by tests/21–40/37.py::T37::t11
	# @used-by tests/21–40/37.py::T37::t6
	# @used-by tests/61–80/73.py::T73::t13
	# @used-by tests/61–80/73.py::T73::t16
	# @used-by tests/61–80/73.py::T73::t9
	def __init__(self, gate) -> None:
		self.__gate = gate
	# @used-by :meth:`IssueCloseVerifier.verify()`
	def __ensure_clean(self, cache, issue_url: str) -> None:
		dirty = cache.dirty_referencing_issue(self.__gate.root, issue_url, ISSUE_LINKED_CODE_SUFFIXES, dfh_extract_issue_urls)
		if dirty:
			joined = ', '.join(dirty)
			raise ValueError(f'EXEC-5 violation: uncommitted file(s) in {self.__gate.root} still reference {issue_url}: {joined}; commit and push before closing the issue')
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# 2026-12-29
	# "Compact IssueCloseVerifier release verification signatures to four total parameters":
	# https://github.com/dmitry-ai/harness/issues/1205
	# @used-by :meth:`IssueCloseVerifier.__verify_release_or_raise()`
	# @used-by tests/61–80/73.py::T73::t16
	def __find_bound_releases(self, target: tuple[str, int, str], project_root: str | Path | None) -> list[dict[str, Any]]:
		repo, number, issue_url = target
		norm_url = issue_url.rstrip('/').lower()
		found: list[dict[str, Any]] = []
		for fp in self.__release_evidence_files(repo, project_root):
			data = self.__read_release_json(fp)
			if None is not data and self.__is_bound_release(data, repo, number, norm_url):
				found.append(data)
		return found
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`IssueCloseVerifier.__find_bound_releases()`
	def __release_evidence_files(self, repo: str, project_root: str | Path | None) -> list[Path]:
		from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
		from agent_tools.path_registry import store_path
		safe = repo.replace('/', '__')
		dirs = [(gh / safe).resolve() for gh, _ in EvidenceWorkspace().resolve_issue_targets([], repo, project_root=project_root, code_repo=self.__gate.root)]
		roots = [Path(project_root).resolve()] if None is not project_root else []
		for rt in (*roots, self.__gate.root.resolve(), self.__gate.root.resolve().parent):
			dirs.extend(self.__evidence_dirs_for_root(rt, safe))
		dirs.append((store_path('github_evidence_dir') / safe).resolve())
		return [fp for d in dict.fromkeys(dirs) if d.is_dir() for fp in sorted(d.glob('release-*.json'))]
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# 2026-12-31
	# "Enforce Magento PHPStan and IDEA receipts across release and close gates":
	# https://github.com/dmitry-ai/harness/issues/1453
	# @used-by :meth:`IssueCloseVerifier.__verify_magento_module_release()`
	# @uses :meth:`Df.Apps.Magento.ModuleRelease.ModuleReleaseSpecification.ModuleReleaseSpecification.audit_composer_version_digits()`
	# @uses :meth:`Df.Apps.Magento.Verify.MagentoReleaseVerificationPolicy.MagentoReleaseVerificationPolicy.audit_verification_receipts()`
	def __run_magento_release_checks(self, commit_sha: str, opts: dict[str, Any]) -> None:
		from Df.Harness.App.AppRegistry import AppRegistry
		spec = AppRegistry.load_symbol('magento', 'module_release_spec')
		is_mag = bool(spec.is_magento_composer_module(self.__gate.root))
		touches = is_mag and spec.commit_touches_programming(self.__gate.root, commit_sha)
		if (not opts['allow_rel']) and touches:
			err = spec().verify_release_error(self.__gate.root, check_version_digits=opts['chk_digits'])
			if None is not err:
				raise ValueError(err)
		if opts['chk_receipts'] and touches:
			# 2026-12-31
			# "Support per-file Magento verification receipts in release and close gates":
			# https://github.com/dmitry-ai/harness/issues/1472
			r_err = AppRegistry.load_symbol('magento', 'release_verification_policy').audit_verification_receipts(self.__gate.root, project_root=opts['project_root'], commit_sha=commit_sha)
			if isinstance(r_err, str) and r_err:
				raise ValueError(r_err)
		if opts['chk_digits'] and (opts['allow_rel'] or (not is_mag)):
			d_err = spec.audit_composer_version_digits(self.__gate.root, commit_sha=commit_sha)
			if isinstance(d_err, str) and d_err:
				raise ValueError(d_err)
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :meth:`IssueCloseVerifier.verify()`
	def __verify_cross_repo_linkage(self, repo: str, number: int, project_root: str | Path | None) -> None:
		from Df.Harness.Issue.CrossRepoIssueLinkageSpecification import CrossRepoIssueLinkageSpecification
		link_err = CrossRepoIssueLinkageSpecification.verify_close_linkage(repo, number, project_root, (self.__gate.root,))
		if None is not link_err:
			raise ValueError(link_err)
	# 2026-12-01 "Implement ParentChildCommitSpecification for pre-commit blocking and post-push closure reconciliation": https://github.com/dmitry-ai/harness/issues/499
	# 2026-12-16 "Implement MagentoModuleReleaseSpecification and Harness release validation gates": https://github.com/dmitry-ai/harness/issues/766
	# @used-by :meth:`IssueCloseVerifier.verify()`
	# @used-by tests/21–40/37.py::T37::t11
	# @used-by tests/21–40/37.py::T37::t6
	def __verify_magento_module_release(self, commit_sha: str | None, *, project_root: str | Path | None=None) -> None:
		# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
		if commit_sha and (self.__gate.root / 'composer.json').is_file():
			# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
			from Df.Harness.Aspect.StageAdapter import StageAdapter
			scoped = _ACTIVE_POLICY.get()
			pol = scoped if None is not scoped else StageAdapter.resolve_live_policy(Path(project_root).resolve() if None is not project_root else self.__gate.root)
			# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
			# https://github.com/dmitry-ai/harness/issues/1316
			allow_rel = (bool(pol.presets) or 'magento.module_release' in pol.grants) and StageAdapter.allows_aspect_for_turn('magento.module_release', 'any', policy=pol)
			chk_digits = not ((bool(pol.presets) or 'magento.composer_version_digits' in pol.grants) and StageAdapter.allows_aspect_for_turn('magento.composer_version_digits', 'any', policy=pol))
			# 2026-12-31
			# "Enforce Magento PHPStan and IDEA receipts across release and close gates":
			# https://github.com/dmitry-ai/harness/issues/1453
			chk_receipts = not ((bool(pol.presets) or 'magento.release_verification_receipts' in pol.grants) and StageAdapter.allows_aspect_for_turn('magento.release_verification_receipts', 'any', policy=pol))
			if (not allow_rel) or chk_digits or chk_receipts:
				self.__run_magento_release_checks(commit_sha, {'allow_rel': allow_rel, 'chk_digits': chk_digits, 'chk_receipts': chk_receipts, 'project_root': project_root})
	# 2026-12-29
	# "Compact IssueCloseVerifier release verification signatures to four total parameters":
	# https://github.com/dmitry-ai/harness/issues/1205
	# @used-by :meth:`IssueCloseVerifier.verify()`
	# @used-by tests/61–80/73.py::T73::t16
	def __verify_parent_children(self, target: tuple[str, str, str | None], state: tuple[list[dict], str | Path | None, set[int]], cache) -> dict:
		from agent_tools.repo_tag_gate import finalize_commit_close_check
		(repo, issue_url, commit_sha), (children, project_root, visiting) = (target, state)
		on_up = bool(commit_sha) and hasattr(cache, 'is_commit_on_upstream') and cache.is_commit_on_upstream(self.__gate.root, commit_sha)
		completed, reconcile_parent = ParentChildCommitSpecification.evaluate_parent_closure(issue_url, commit_sha, children, commit_on_upstream=on_up, visiting=visiting)
		child_shas = [c_res['commit_sha'] for child in completed for c_res in (self.verify(repo, child['number'], project_root=project_root, visiting=visiting, git_cache=cache),) if c_res.get('commit_sha')]
		r: dict = {'verified': True, 'repo': str(self.__gate.root), 'issue_url': issue_url, 'commit_sha': child_shas[0] if child_shas else (commit_sha or ''), 'child_issues': [c['number'] for c in completed], 'pushed': True}
		if reconcile_parent and commit_sha:
			parent_res = finalize_commit_close_check(self.__gate.root, commit_sha, issue_url, cache)
			r.update(reconciled_parent_commit=commit_sha, parent_commit_tag=parent_res.get('tag'))
		return r
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# 2026-12-29
	# "Compact IssueCloseVerifier release verification signatures to four total parameters":
	# https://github.com/dmitry-ai/harness/issues/1205
	# @used-by :meth:`IssueCloseVerifier.verify()`
	# @used-by tests/61–80/73.py::T73::t16
	def __verify_release_or_raise(self, target: tuple[str, int, str], project_root: str | Path | None) -> dict:
		from Df.Harness.Git.GitHubReleaseService import GitHubReleaseService
		_, _, issue_url = target
		r: dict | None = None
		for rel in self.__find_bound_releases(target, project_root):
			tag = str(rel.get('tag_name') or '').strip()
			pushed_sha = str(GitHubReleaseService.resolve_pushed_tag_sha(self.__gate.root, tag) or '').strip().lower()
			tc = str(rel.get('target_commitish') or '').strip().lower()
			if self.__is_hex40(pushed_sha) and ((not self.__is_hex40(tc)) or tc == pushed_sha):
				r = {'verified': True, 'repo': str(self.__gate.root), 'issue_url': issue_url, 'commit_sha': pushed_sha, 'release_tag': tag, 'release_url': str(rel.get('html_url') or rel.get('url') or ''), 'pushed': True}
				break
		if None is r:
			raise ValueError(f'EXEC-5 violation: no commit in {self.__gate.root} references {issue_url}; commit and push changes before closing the issue as completed')
		return r
	# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.verify_issue_ready_for_close()`
	# @used-by :meth:`IssueCloseVerifier.__verify_parent_children()`
	# @used-by tests/161–180/166.py::T166::_run_close_verify
	# @used-by tests/161–180/166.py::T166::t10
	# @used-by tests/161–180/166.py::T166::t11
	# @used-by tests/1–20/17.py::T17::t7
	# @used-by tests/201–220/201.py::T201::t4
	# @used-by tests/201–220/201.py::T201::t8
	# @used-by tests/61–80/73.py::T73::t13
	# @used-by tests/61–80/73.py::T73::t9
	def verify(self, repo: str, number: int, *, project_root: str | Path | None=None, visiting: set[int] | None=None, git_cache=None) -> dict:
		from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
		from Df.Harness.Issue.ReadCache import ReadCache
		from agent_tools.repo_tag_gate import finalize_commit_close_check
		cache = git_cache if None is not git_cache else ReadCache()
		issue_url = f'https://github.com/{repo}/issues/{number}'
		self.__ensure_clean(cache, issue_url)
		commit_sha = cache.find_commit_for_issue(self.__gate.root, issue_url, dfh_extract_issue_urls)
		children = EvidenceWorkspace().find_tracked_child_issues(repo, number, project_root=project_root, code_repo=self.__gate.root)
		seen = set(visiting or ())
		if children and int(number) not in seen:
			seen.add(int(number))
			# 2026-12-29
			# "Compact IssueCloseVerifier release verification signatures to four total parameters":
			# https://github.com/dmitry-ai/harness/issues/1205
			r = self.__verify_parent_children((repo, issue_url, commit_sha), (children, project_root, seen), cache)
		elif not commit_sha:
			# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
			# 2026-12-29
			# "Compact IssueCloseVerifier release verification signatures to four total parameters":
			# https://github.com/dmitry-ai/harness/issues/1205
			r = self.__verify_release_or_raise((repo, number, issue_url), project_root)
		else:
			r = finalize_commit_close_check(self.__gate.root, commit_sha, issue_url, cache)
		# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
		self.__verify_magento_module_release(r.get('commit_sha') or commit_sha, project_root=project_root)
		# 2026-12-30
		# "Add bidirectional --related cross-repo issue linking and closure verification":
		# https://github.com/dmitry-ai/harness/issues/1403
		self.__verify_cross_repo_linkage(repo, number, project_root)
		return r
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`IssueCloseVerifier.__release_evidence_files()`
	# @used-by tests/241–260/255.py::T255::t9
	@staticmethod
	def __evidence_dirs_for_root(rt: Path, safe: str) -> list[Path]:
		from agent_tools.path_registry import project_paths
		# 2027-01-02
		# "Route worktree and parity runtime lookups to V3 contours (Slice B3)":
		# https://github.com/dmitry-ai/harness/issues/1712
		cands = [rt / 'ꘖ/Ⰿ/♕/KB/Evidence/GitHub' / safe, rt / '_/ꘖ/KB/Evidence/GitHub' / safe, rt / 'ꘖ/KB/Evidence/GitHub' / safe]
		try:
			cands.insert(0, project_paths(rt).evidence_dir / 'GitHub' / safe)
		except (OSError, ValueError):
			pass
		return [d.resolve() for d in cands if d.is_dir()]
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`IssueCloseVerifier.__find_bound_releases()`
	@staticmethod
	def __is_bound_release(data: dict[str, Any], repo: str, number: int, norm_url: str) -> bool:
		ok_meta = 'release' == str(data.get('kind') or '').strip().lower() and str(data.get('repo') or '').strip().lower() == repo.lower() and False is data.get('draft') and True is data.get('verified')
		ok_tag = bool(str(data.get('tag_name') or '').strip()) and bool(str(data.get('html_url') or data.get('url') or '').strip())
		bound = (int is type(data.get('issue_number')) and data['issue_number'] == int(number)) or str(data.get('issue_url') or '').strip().rstrip('/').lower() == norm_url
		return ok_meta and ok_tag and bound
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`IssueCloseVerifier.__verify_release_or_raise()`
	@staticmethod
	def __is_hex40(val: str) -> bool:
		return 40 == len(val) and all((ch in '0123456789abcdef' for ch in val))
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`IssueCloseVerifier.__find_bound_releases()`
	@staticmethod
	def __read_release_json(fp: Path) -> dict[str, Any] | None:
		try:
			raw = json.loads(fp.read_text(encoding='utf-8')) if fp.is_file() else None
			r: dict[str, Any] | None = raw if isinstance(raw, dict) else None
		except (OSError, ValueError):
			r = None
		return r
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :meth:`Df.Harness.Issue.Service.Service.cmd_close()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__verify_close_ready()`
	# @used-by tests/181–200/193.py::T193::t8
	# @used-by tests/201–220/201.py::T201::t4
	# @used-by tests/201–220/201.py::T201::t8
	@staticmethod
	@contextmanager
	def scoped_linkage(conversation_id: str | None=None, pending_related: Sequence[str]=(), *, skip: bool=False) -> Iterator[None]:
		from Df.Harness.Issue.CrossRepoIssueLinkageSpecification import CrossRepoIssueLinkageSpecification
		with CrossRepoIssueLinkageSpecification.scoped_linkage(conversation_id, pending_related, skip=skip):
			yield
	# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__verify_close_ready()`
	# @used-by tests/161–180/166.py::T166::_run_close_verify
	# @used-by tests/161–180/166.py::T166::t10
	# @used-by tests/161–180/166.py::T166::t11
	# @used-by tests/201–220/201.py::T201::t4
	@staticmethod
	@contextmanager
	def scoped_policy(policy: Any) -> Iterator[None]:
		tok = _ACTIVE_POLICY.set(policy)
		try:
			yield
		finally:
			_ACTIVE_POLICY.reset(tok)
