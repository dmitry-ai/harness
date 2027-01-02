# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Core.Codec.FileUriCodec import FileUriCodec
# 2027-01-02
# "Port mage2pro/core fs/path/ds and url libraries into Df.Core (Slice P1)":
# https://github.com/dmitry-ai/harness/issues/1716
from Df.Core.lib.fs.path.ds.add import df_add_ds_right
from Df.Core.lib.fs.path.ds.cc import df_cc_path, df_cc_path_p, df_cc_path_t
from Df.Core.lib.fs.path.ds.const import DF_DS, DF_DS_CHARS, DF_DS_REAL
from Df.Core.lib.fs.path.ds.normalize import df_path_n, df_path_n_real
from Df.Core.lib.fs.path.ds.trim import df_trim_ds, df_trim_ds_left, df_trim_ds_right
# 2026-11-26 "Extract general duplicated helpers into Df/Core and Df/Qa": https://github.com/dmitry-ai/harness/issues/378
# Return True iff resolved `child` lies inside or equals resolved `parent`.
# @used-by unused
def df_path_inside(child: str | Path, parent: str | Path) -> bool:
	try:
		r = Path(child).resolve().is_relative_to(Path(parent).resolve())
	except (OSError, ValueError):
		r = False
	return r
# Normalize a path string or Path to forward-slash POSIX form.
# @used-by :func:`Df.Harness.lib.hook_addon_ops._norm_posix()`
# @used-by :meth:`Df.Harness.Git.WorktreeLockFinder.WorktreeLockFinder.__norm_posix()`
# @used-by :meth:`Df.Harness.Tdd.CodeClassifier.CodeClassifier.norm_posix()`
# @used-by tests/261–280/261.py::T261::t1
def df_path_posix(path: str | Path) -> str:
	# 2027-01-02
	# "Port mage2pro/core fs/path/ds and url libraries into Df.Core (Slice P1)":
	# https://github.com/dmitry-ai/harness/issues/1716
	return df_path_n(path)
# Return effective lowercase file suffix, treating dotfiles such as `.py` as their own suffix.
# @used-by :func:`agent_tools.xref_gate._path_suffix()`
# @used-by :meth:`Df.Harness.Arch.PolyglotAtomicitySpecification.PolyglotAtomicitySpecification.check_source()`
# @used-by :meth:`Df.Harness.Arch.PolyglotAtomicitySpecification.PolyglotAtomicitySpecification.check_tracked_path()`
# @used-by :meth:`Df.Harness.Arch.PolyglotAtomicitySpecification.PolyglotAtomicitySpecification.extract_surface()`
# @used-by :meth:`Df.Harness.Arch.PreflightSourceGuards.PreflightSourceGuards.evaluate_targets()`
# @used-by :meth:`Df.Harness.Arch.PreflightSourceGuards.PreflightSourceGuards.is_ratchet_target()`
# @used-by :meth:`Df.Harness.Arch.ResourceAtomicitySpecification.ResourceAtomicitySpecification.check_source()`
# @used-by :meth:`Df.Harness.Arch.ResourceAtomicitySpecification.ResourceAtomicitySpecification.extract_mutation_surface()`
# @used-by :meth:`Df.Harness.Arch.ResourceAtomicitySpecification.ResourceAtomicitySpecification.is_target_rel()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Code1CanonicalTermCasingCheck.Code1CanonicalTermCasingCheck.evaluate()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Code1HardcodedPathLiteralCheck.Code1HardcodedPathLiteralCheck.evaluate()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Code1HardcodedPathLiteralCheck.Code1HardcodedPathLiteralCheck.findings()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Code1LiteralUnicodeCheck.Code1LiteralUnicodeCheck.evaluate()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Code1MagentoEofNewlineCheck.Code1MagentoEofNewlineCheck.evaluate()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Code1MemberStaticOrderCheck.Code1MemberStaticOrderCheck.evaluate()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Code1StringifiedClassNameCheck.Code1StringifiedClassNameCheck.evaluate()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Code1StringifiedClassNameCheck.Code1StringifiedClassNameCheck.findings()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Code1StringifiedCodeBlobCheck.Code1StringifiedCodeBlobCheck.__scan_lexed()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Code1StringifiedCodeBlobCheck.Code1StringifiedCodeBlobCheck.evaluate()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Code1StringifiedCodeBlobCheck.Code1StringifiedCodeBlobCheck.findings()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Code2JsPrivateJsdocCheck.Code2JsPrivateJsdocCheck.evaluate()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Code2PhpDirectorySeparatorCheck.Code2PhpDirectorySeparatorCheck.__is_candidate()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Code2PhpPrivatePropNamingCheck.Code2PhpPrivatePropNamingCheck.__is_candidate()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Code2PhpUseAliasCheck.Code2PhpUseAliasCheck.evaluate()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Code3BlockCommentContinuityCheck.Code3BlockCommentContinuityCheck.evaluate()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Code3IssueCommentWrapCheck.Code3IssueCommentWrapCheck.evaluate()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Code3XrefRemovalNoCommentCheck.Code3XrefRemovalNoCommentCheck.__is_comment_only_diff()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Code4FuncParamsCheck.Code4FuncParamsCheck.evaluate()`
# @used-by :meth:`Df.Harness.Aspect.Checks.CodeOperationalAtomicityCheck.CodeOperationalAtomicityCheck.__eval_source()`
# @used-by :meth:`Df.Harness.Aspect.Checks.StagedIssueCommentCheck.StagedIssueCommentCheck.evaluate()`
# @used-by :meth:`Df.Harness.Gate.IssueCommentChecker.IssueCommentChecker.check()`
# @used-by :meth:`Df.Harness.Gate.IssueCommentScanner.IssueCommentScanner.is_governed_rel()`
# @used-by :meth:`Df.Harness.Gate.IssueCommentScanner.IssueCommentScanner.resolve_target()`
# @used-by :meth:`Df.Harness.Gate.IssueCommentStagedGate.IssueCommentStagedGate.verify()`
# @used-by :meth:`Df.Harness.Gate.LiteralUnicodeFixer.LiteralUnicodeFixer.__discover_files()`
# @used-by :meth:`Df.Harness.Gate.LiteralUnicodeFixer.LiteralUnicodeFixer.__walk_dir()`
# @used-by :meth:`Df.Harness.Gate.NonPyCodeStyleSpecification.NonPyCodeStyleSpecification.__git_head_resolver()`
# @used-by :meth:`Df.Harness.Gate.NonPyCodeStyleSpecification.NonPyCodeStyleSpecification.is_supported_rel()`
# @used-by :meth:`Df.Harness.Gate.PolyglotFuncParamsAnalyzer.PolyglotFuncParamsAnalyzer.analyze_source()`
# @used-by :meth:`Df.Harness.Gate.PolyglotLiteralUnicodeAnalyzer.PolyglotLiteralUnicodeAnalyzer.analyze_source()`
# @used-by :meth:`Df.Harness.Gate.PolyglotLiteralUnicodeAnalyzer.PolyglotLiteralUnicodeAnalyzer.has_escape_hint()`
# @used-by :meth:`Df.Harness.Gate.PolyglotMemberStaticOrderAnalyzer.PolyglotMemberStaticOrderAnalyzer.analyze_source()`
# @used-by :meth:`Df.Harness.Gate.PythonMemberOrderFixer.PythonMemberOrderFixer.__discover_files()`
# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__needs_head_baseline()`
# @used-by :meth:`Df.Harness.Gate.XrefChecker.XrefChecker.__iter_repo_source_files()`
# @used-by :meth:`Df.Harness.Gate.XrefChecker.XrefChecker.lang_for_rel()`
# @used-by :meth:`Df.Harness.Gate.XrefChecker.XrefChecker.resolve_target()`
# @used-by :meth:`Df.Harness.Issue.ReadCache.ReadCache.__iter_untracked_files()`
# @used-by :meth:`Df.Harness.Issue.ReadCache.ReadCache.dirty_referencing_issue()`
# @used-by :meth:`Df.Harness.Tdd.CommentDiff.CommentDiff.detect_language()`
# @used-by :meth:`Df.Harness.Tdd.LiteralUnicodeRefactorSpecification.LiteralUnicodeRefactorSpecification.is_literal_unicode_only()`
# @used-by :meth:`Df.Harness.Tdd.MemberOrderRefactorSpecification.MemberOrderRefactorSpecification.is_member_order_only()`
# @used-by :meth:`Df.Harness.Tdd.YodaLiteralRefactorSpecification.YodaLiteralRefactorSpecification.is_yoda_literal_only()`
# @used-by :meth:`Df.Harness.Xref.Php.Syncer.Syncer.__apply_overrides()`
# @used-by :meth:`Df.Harness.Xref.Php.Syncer.Syncer.__build_baseline_slices()`
# @used-by :meth:`Df.Harness.Xref.Php.Syncer.Syncer.__iter_repo_php_files()`
# @used-by :meth:`Df.Harness.Xref.Php.Syncer.Syncer.__walk_repo_php_files()`
# @used-by :meth:`Df.Harness.Xref.Php.Syncer.Syncer.check_file_local()`
# @used-by :meth:`Df.Harness.Xref.Php.Syncer.Syncer.sync_source()`
def df_path_suffix(path: str | Path) -> str:
	p = Path(path)
	return p.suffix.lower() or (p.name.lower() if p.name.startswith('.') else '')
# Return `(st_mtime_ns, st_size)` for an existing path, or None if unavailable.
# @used-by :func:`Df.Harness.lib.path_state._fast_sig()`
# @used-by :meth:`Df.Harness.Analysis.ObservationHtmlResolver.ObservationHtmlResolver.resolve()`
def df_stat_sig(path: str | Path) -> tuple[int, int] | None:
	try:
		st = Path(path).stat()
		r: tuple[int, int] | None = (st.st_mtime_ns, st.st_size)
	except OSError:
		r = None
	return r
# 2026-12-08 "Introduce layered Core and Harness text codecs with initial consumer migration": https://github.com/dmitry-ai/harness/issues/622
# Decode a `file://` URI into a readable host path string.
# @used-by unused
def df_uri_file_decode(uri: str) -> str:
	return FileUriCodec.decode_file_uri(uri)