# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Add BlockedReportInputSpecification and thread response_path across completion": https://github.com/dmitry-ai/harness/issues/635
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.lib.path_resolve import dfh_project_paths
from Df.Harness.lib.path_template import dfh_path_key
import os
class BlockedReportInputSpecification:
	# @used-by :func:`Df.Harness.lib.blocked_report_ops.dfh_blocked_report_issues()`
	# @used-by :func:`Df.Harness.lib.blocked_report_ops.dfh_evaluate_check_workflow_errors()`
	# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__check_blocked_report_input()`
	# @used-by :meth:`test_blocked_report_input_spec.BlockedReportInputSpecTests.test_01_specification_rejects_continuation_variants_and_allows_scratch_and_stdin()`
	def __init__(self, pp_or_root: Any) -> None:
		self.__pp = pp_or_root if hasattr(pp_or_root, 'continuation_md') and hasattr(pp_or_root, 'root') else dfh_project_paths(Path(pp_or_root), exact_root=True)
	# @used-by :meth:`BlockedReportInputSpecification.is_continuation_path()`
	def __candidates(self, response_path: str | Path | None) -> tuple[Path, ...]:
		raw = '' if None is response_path else str(response_path).strip()
		if not raw or '-' == raw:
			r: tuple[Path, ...] = ()
		else:
			cand = Path(raw)
			r = (cand,) if cand.is_absolute() else (Path(self.__pp.root) / cand, cand)
		return r
	# @used-by :meth:`BlockedReportInputSpecification.is_continuation_path()`
	@staticmethod
	def __canonical_key(path: Path) -> str:
		try:
			resolved = path.resolve()
		except (OSError, RuntimeError, ValueError):
			resolved = Path(os.path.abspath(path))
		return dfh_path_key(resolved)
	# @used-by :meth:`BlockedReportInputSpecification.issue()`
	# @used-by :meth:`test_blocked_report_input_spec.BlockedReportInputSpecTests.test_01_specification_rejects_continuation_variants_and_allows_scratch_and_stdin()`
	def is_continuation_path(self, response_path: str | Path | None) -> bool:
		cands = self.__candidates(response_path)
		if not cands:
			r = False
		else:
			target_key = self.__canonical_key(Path(self.__pp.continuation_md))
			r = any((self.__canonical_key(c) == target_key for c in cands))
		return r
	# @used-by :func:`Df.Harness.lib.blocked_report_ops.dfh_blocked_report_issues()`
	# @used-by :func:`Df.Harness.lib.blocked_report_ops.dfh_evaluate_check_workflow_errors()`
	# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__check_blocked_report_input()`
	# @used-by :meth:`test_blocked_report_input_spec.BlockedReportInputSpecTests.test_01_specification_rejects_continuation_variants_and_allows_scratch_and_stdin()`
	def issue(self, response_path: str | Path | None) -> str | None:
		return 'FILE-3 / REVIEW-3 blocked-report: --response-file must not point to \ua616/data/continuation.md; keep machine-readable \ua616/data/continuation.md intact and write the user-facing blocked report to a separate scratch file (\ua616/data/scratch/answer-<turn_key>.md)' if self.is_continuation_path(response_path) else None
