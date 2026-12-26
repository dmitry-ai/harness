# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Any
# 2026-12-01 "Implement ParentChildCommitSpecification for pre-commit blocking and post-push closure reconciliation": https://github.com/dmitry-ai/harness/issues/499
from Df.Harness.Git.ParentChildCommitSpecification import ParentChildCommitSpecification
from Df.Harness.lib.shell import ISSUE_LINKED_CODE_SUFFIXES, dfh_extract_issue_urls
# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
_ACTIVE_POLICY: ContextVar[Any] = ContextVar('issue_close_verifier_policy', default=None)
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class IssueCloseVerifier:
	# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.verify_issue_ready_for_close()`
	# @used-by tests/1–20/17.py::T17::t7
	# @used-by tests/21–40/37.py::T37::t11
	# @used-by tests/21–40/37.py::T37::t6
	def __init__(self, gate) -> None:
		self.__gate = gate
	# @used-by :meth:`IssueCloseVerifier.verify()`
	def __ensure_clean(self, cache, issue_url: str) -> None:
		dirty = cache.dirty_referencing_issue(self.__gate.root, issue_url, ISSUE_LINKED_CODE_SUFFIXES, dfh_extract_issue_urls)
		if dirty:
			joined = ', '.join(dirty)
			raise ValueError(f'EXEC-5 violation: uncommitted file(s) in {self.__gate.root} still reference {issue_url}: {joined}; commit and push before closing the issue')
	# 2026-12-01 "Implement ParentChildCommitSpecification for pre-commit blocking and post-push closure reconciliation": https://github.com/dmitry-ai/harness/issues/499
	# 2026-12-16 "Implement MagentoModuleReleaseSpecification and Harness release validation gates": https://github.com/dmitry-ai/harness/issues/766
	# @used-by :meth:`IssueCloseVerifier.verify()`
	# @used-by tests/21–40/37.py::T37::t11
	# @used-by tests/21–40/37.py::T37::t6
	def __verify_magento_module_release(self, commit_sha: str | None, *, project_root: str | Path | None=None) -> None:
		# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
		if commit_sha and (self.__gate.root / 'composer.json').is_file():
			from Df.Harness.App.AppRegistry import AppRegistry
			# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
			from Df.Harness.Aspect.StageAdapter import StageAdapter
			scoped = _ACTIVE_POLICY.get()
			pol = scoped if None is not scoped else StageAdapter.resolve_live_policy(Path(project_root).resolve() if None is not project_root else self.__gate.root)
			if not StageAdapter.allows_aspect_for_turn('magento.module_release', 'any', policy=pol):
				spec = AppRegistry.load_symbol('magento', 'module_release_spec')
				if spec.is_magento_composer_module(self.__gate.root) and spec.commit_touches_programming(self.__gate.root, commit_sha):
					err = spec().verify_release_error(self.__gate.root)
					if None is not err:
						raise ValueError(err)
	# @used-by :meth:`IssueCloseVerifier.verify()`
	def __verify_parent_children(self, repo: str, issue_url: str, commit_sha: str | None, children: list[dict], *, project_root: str | Path | None, visiting: set[int], cache) -> dict:
		from agent_tools.repo_tag_gate import finalize_commit_close_check
		on_up = bool(commit_sha) and hasattr(cache, 'is_commit_on_upstream') and cache.is_commit_on_upstream(self.__gate.root, commit_sha)
		completed, reconcile_parent = ParentChildCommitSpecification.evaluate_parent_closure(issue_url, commit_sha, children, commit_on_upstream=on_up, visiting=visiting)
		child_shas = [c_res['commit_sha'] for child in completed for c_res in (self.verify(repo, child['number'], project_root=project_root, visiting=visiting, git_cache=cache),) if c_res.get('commit_sha')]
		r: dict = {'verified': True, 'repo': str(self.__gate.root), 'issue_url': issue_url, 'commit_sha': child_shas[0] if child_shas else (commit_sha or ''), 'child_issues': [c['number'] for c in completed], 'pushed': True}
		if reconcile_parent and commit_sha:
			parent_res = finalize_commit_close_check(self.__gate.root, commit_sha, issue_url, cache)
			r.update(reconciled_parent_commit=commit_sha, parent_commit_tag=parent_res.get('tag'))
		return r
	# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__verify_close_ready()`
	@staticmethod
	@contextmanager
	def scoped_policy(policy: Any) -> Iterator[None]:
		tok = _ACTIVE_POLICY.set(policy)
		try:
			yield
		finally:
			_ACTIVE_POLICY.reset(tok)
	# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.verify_issue_ready_for_close()`
	# @used-by :meth:`IssueCloseVerifier.__verify_parent_children()`
	# @used-by tests/1–20/17.py::T17::t7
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
			r = self.__verify_parent_children(repo, issue_url, commit_sha, children, project_root=project_root, visiting=seen, cache=cache)
		elif not commit_sha:
			raise ValueError(f'EXEC-5 violation: no commit in {self.__gate.root} references {issue_url}; commit and push changes before closing the issue as completed')
		else:
			r = finalize_commit_close_check(self.__gate.root, commit_sha, issue_url, cache)
		# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
		self.__verify_magento_module_release(r.get('commit_sha') or commit_sha, project_root=project_root)
		return r
