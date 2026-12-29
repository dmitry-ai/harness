# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Core.lib.fs import df_path_suffix
from Df.Harness.Gate.IssueCommentChecker import IssueCommentChecker
from Df.Harness.Gate.IssueCommentScanner import IssueCommentScanner
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Tdd.Enforcement import Enforcement
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class IssueCommentStagedGate:
	# @used-by :func:`agent_tools.issue_comment_gate.verify_staged_issue_comment_placement()`
	# @used-by tests/121–140/126.py::T126::t5
	# @used-by tests/1–20/3.py::T3::t7
	def __init__(self, repo_root: Path, staged_paths: list[str], *, use_index: bool=True) -> None:
		self.__repo = Path(repo_root).resolve()
		self.__staged_paths = list(staged_paths or ())
		self.__use_index = use_index
	# @used-by :func:`agent_tools.issue_comment_gate.verify_staged_issue_comment_placement()`
	# @used-by tests/121–140/126.py::T126::t5
	# @used-by tests/1–20/3.py::T3::t7
	def verify(self) -> list[str]:
		violations: list[str] = []
		# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
		req_new = RepoGate(self.__repo).is_issue_tracked()
		for rel in self.__staged_paths:
			if df_path_suffix(rel) not in IssueCommentScanner.SUPPORTED_SUFFIXES or rel.casefold().startswith(('\ua616/', '\ua66e/', '.git/')):
				continue
			fpath = self.__repo / rel
			text = Enforcement.git_index_text(self.__repo, rel) if self.__use_index else (fpath.read_text(encoding='utf-8', errors='replace') if fpath.is_file() else None)
			if None is not text:
				# 2026-12-29
				# "Exempt upstream Magento core files from CODE-3 and issue-comment style gates":
				# https://github.com/dmitry-ai/harness/issues/1226
				is_up = NonPyCodeStyleSpecification.is_upstream_magento_core_path(self.__repo, rel)
				violations.extend(IssueCommentChecker(rel, text, baseline_source=Enforcement.git_head_text(self.__repo, rel), require_new_symbol_comment=req_new and (not is_up)).check(allow_hunk_author=is_up))
		return violations
