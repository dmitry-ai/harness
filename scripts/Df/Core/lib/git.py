# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-12-08 "Remove runtime.py PATH shim side-effect and isolate CanaryProbe temp-repo git from shim": https://github.com/dmitry-ai/harness/issues/627
# 2026-12-24 "Memoize immutable commit-addressed Git reads in ImmutableGitReadCache": https://github.com/dmitry-ai/harness/issues/908
from Df.Core.Git.ImmutableGitReadCache import ImmutableGitReadCache
_NO_WINDOW = ImmutableGitReadCache._NO_WINDOW
# 2026-11-26 "Extract general duplicated helpers into Df/Core and Df/Qa": https://github.com/dmitry-ai/harness/issues/378
# 2026-12-24 "Memoize immutable commit-addressed Git reads in ImmutableGitReadCache": https://github.com/dmitry-ai/harness/issues/908
# Execute a read-only Git command with `--no-optional-locks` and return stdout on success, or None.
# @used-by :func:`agent_tools.python_integrity._git_read_text()`
# @used-by :meth:`Df.Harness.Gate.PythonIntegrity.PythonIntegrity.verify_worktree()`
# @used-by :meth:`Df.Harness.Gate.XrefChecker.XrefChecker.has_worktree_xref_diff()`
# @used-by :meth:`Df.Harness.Gate.XrefWorktreeGate.XrefWorktreeGate.__git_changed_paths()`
# @used-by :meth:`Df.Harness.Gate.XrefWorktreeGate.XrefWorktreeGate.verify()`
# @used-by :meth:`Df.Harness.Grounding.MarkdownBaselineResolver.MarkdownBaselineResolver.__git_baseline()`
# @used-by :meth:`Df.Harness.Tdd.CommentDiff.CommentDiff.git_read_text()`
# @used-by :meth:`Df.Harness.Tdd.Enforcement.Enforcement.__git_show_text()`
# @used-by :meth:`test_df_core_qa_s10.DfCoreQaS10Tests.test_fs_and_git_helpers()`
# @used-by :meth:`test_immutable_git_read_memoization.ImmutableGitReadMemoizationTests.test_01_df_git_read_text_memoizes_commit_reads_and_invalidates_on_head_advance()`
# @used-by :meth:`test_immutable_git_read_memoization.ImmutableGitReadMemoizationTests.test_02_mutable_index_working_tree_branch_and_override_reads_never_cache()`
# @used-by :meth:`test_immutable_git_read_memoization.ImmutableGitReadMemoizationTests.test_04_shallow_boundary_digest_and_verified_ancestor_negative_caching()`
# @used-by :meth:`test_immutable_git_read_memoization.ImmutableGitReadMemoizationTests.test_05_custom_log_format_and_tree_header_isolation()`
def df_git_read_text(repo: str | Path, *args: str, timeout: int=30) -> str | None:
	return ImmutableGitReadCache.read_text(repo, args, timeout=timeout)
# Locate the nearest enclosing Git repository root containing `.git`, or None.
# @used-by :func:`agent_tools.code_size_gate._find_git_root()`
# @used-by :meth:`Df.Harness.Gate.CodeSizeAnalyzer.CodeSizeAnalyzer.resolve_python_target()`
# @used-by :meth:`Df.Harness.Gate.IssueCommentScanner.IssueCommentScanner.resolve_target()`
# @used-by :meth:`Df.Harness.Gate.NonPyCodeStyleSpecification.NonPyCodeStyleSpecification.resolve_target()`
# @used-by :meth:`Df.Harness.Gate.WorktreeIsolationGate.WorktreeIsolationGate.__governed_repo_for_path()`
# @used-by :meth:`Df.Harness.Gate.XrefChecker.XrefChecker.resolve_target()`
# @used-by :meth:`Df.Harness.Git.BlobUrlBuilder.BlobUrlBuilder.build()`
# @used-by :meth:`Df.Harness.Git.MagentoComposerLocator.MagentoComposerLocator.__collect_candidates()`
# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.__path_to_repo_root()`
# @used-by :meth:`Df.Harness.Grounding.MarkdownBaselineResolver.MarkdownBaselineResolver.__git_baseline()`
# @used-by :meth:`Df.Harness.Magento.DeployStateStore.DeployStateStore.__inspect_repo()`
# @used-by :meth:`Df.Harness.Tdd.CodeClassifier.CodeClassifier.__resolve_code_scope_uncached()`
# @used-by :meth:`test_df_core_qa_s10.DfCoreQaS10Tests.test_fs_and_git_helpers()`
def df_git_root(path: str | Path) -> Path | None:
	p = Path(path)
	start = p if p.is_dir() else p.parent
	r: Path | None = None
	for anc in (start, *start.parents):
		if (anc / '.git').exists():
			r = anc
			break
	return r