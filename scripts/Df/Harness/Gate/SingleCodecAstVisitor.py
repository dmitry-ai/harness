# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
# 2026-12-20 "Filter comment-only diffs and harden Tier-0 architecture preflight": https://github.com/dmitry-ai/harness/issues/798
from Df.Harness.Codec.SingleCodecAstChecker import SingleCodecAstChecker
from Df.Harness.Tdd.Enforcement import Enforcement
# 2026-12-08 "Add SingleCodecAstVisitor boundary guard to StagedGates": https://github.com/dmitry-ai/harness/issues/625
class SingleCodecAstVisitor(SingleCodecAstChecker):
	# @used-by :meth:`SingleCodecAstVisitor.verify_staged()`
	@staticmethod
	def __read_target_text(repo: Path, rel: str, use_index: bool) -> str | None:
		return Enforcement.git_index_text(repo, rel) if use_index else ((repo / rel).read_text(encoding='utf-8', errors='replace') if (repo / rel).is_file() else None)
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.verify()`
	# @used-by :meth:`test_single_codec_boundary.SingleCodecBoundaryTests.test_git_index_isolation_and_staged_gates()`
	# @used-by :meth:`test_single_codec_boundary.SingleCodecBoundaryTests.test_negative_staged_fixtures_both_index_modes()`
	@classmethod
	def verify_staged(cls, repo_root: Path, staged_paths: Sequence[str], *, use_index: bool=True) -> list[str]:
		repo = Path(repo_root).resolve()
		errs: list[str] = []
		for raw_rel in staged_paths or ():
			rel = cls.norm_rel(raw_rel)
			if cls.is_target(rel):
				text = cls.__read_target_text(repo, rel, use_index)
				if None is not text:
					errs.extend(cls.evaluate_source(text, rel_path=rel))
		return errs
