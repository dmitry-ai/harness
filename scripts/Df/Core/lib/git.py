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
# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.collect_repo_heads()`
# @used-by :meth:`Df.Apps.Magento.Common.ComposerVersionPolicy.ComposerVersionPolicy.__read_repo_manifests()`
# @used-by :meth:`Df.Apps.Magento.Deploy.ComposerBypassEvaluator.ComposerBypassEvaluator.__resolve_git_tag_ref()`
# @used-by :meth:`Df.Apps.Magento.Deploy.ComposerBypassEvaluator.ComposerBypassEvaluator.resolve_release_changed_files()`
# @used-by :meth:`Df.Harness.Arch.DiffCohesionSpecification.DiffCohesionSpecification.__git_changed_files()`
# @used-by :meth:`Df.Harness.Gate.PythonIntegrity.PythonIntegrity.verify_worktree()`
# @used-by :meth:`Df.Harness.Gate.XrefChecker.XrefChecker.has_worktree_xref_diff()`
# @used-by :meth:`Df.Harness.Gate.XrefWorktreeGate.XrefWorktreeGate.__git_changed_paths()`
# @used-by :meth:`Df.Harness.Grounding.MarkdownBaselineResolver.MarkdownBaselineResolver.__git_baseline()`
# @used-by :meth:`Df.Harness.Tdd.CommentDiff.CommentDiff.git_read_text()`
def df_git_read_text(repo: str | Path, *args: str, timeout: int=30) -> str | None:
	return ImmutableGitReadCache.read_text(repo, args, timeout=timeout)
# Locate the nearest enclosing Git repository root containing `.git`, or None.
# @used-by :func:`agent_tools.code_size_gate._find_git_root()`
# @used-by :meth:`Df.Apps.Magento.Common.ComposerModuleLocator.ComposerModuleLocator.__collect_candidates()`
# @used-by :meth:`Df.Harness.Gate.CodeSizeAnalyzer.CodeSizeAnalyzer.resolve_python_target()`
# @used-by :meth:`Df.Harness.Gate.CommandRegexBanPreToolGate.CommandRegexBanPreToolGate.__resolve_target()`
# @used-by :meth:`Df.Harness.Gate.IssueCommentPreToolGate.IssueCommentPreToolGate.__resolve_extra_target()`
# @used-by :meth:`Df.Harness.Gate.IssueCommentScanner.IssueCommentScanner.resolve_target()`
# @used-by :meth:`Df.Harness.Gate.NonPyCodeStyleSpecification.NonPyCodeStyleSpecification.resolve_target()`
# @used-by :meth:`Df.Harness.Gate.RepoTouchLedger.RepoTouchLedger.__resolve_target()`
# @used-by :meth:`Df.Harness.Gate.RulesAuditor.RulesAuditor.__resolve_ratchet_baseline()`
# @used-by :meth:`Df.Harness.Gate.UnresolvedActionLedger.UnresolvedActionLedger.__build_file_target()`
# @used-by :meth:`Df.Harness.Gate.UnresolvedActionLedger.UnresolvedActionLedger.__extract_git_repo()`
# @used-by :meth:`Df.Harness.Gate.WorktreeIsolationGate.WorktreeIsolationGate.__governed_target()`
# @used-by :meth:`Df.Harness.Gate.XrefChecker.XrefChecker.resolve_target()`
# @used-by :meth:`Df.Harness.Git.BlobUrlBuilder.BlobUrlBuilder.build()`
# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.__path_to_repo_root()`
# @used-by :meth:`Df.Harness.Grounding.MarkdownBaselineResolver.MarkdownBaselineResolver.__git_baseline()`
# @used-by :meth:`Df.Harness.Tdd.CodeClassifier.CodeClassifier.__resolve_code_scope_uncached()`
def df_git_root(path: str | Path) -> Path | None:
	p = Path(path)
	start = p if p.is_dir() else p.parent
	r: Path | None = None
	for anc in (start, *start.parents):
		if (anc / '.git').exists():
			r = anc
			break
	return r