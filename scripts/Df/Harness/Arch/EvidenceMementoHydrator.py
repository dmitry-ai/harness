# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Implement external specification Memento hydration and HTTP-only KB auto-credit": https://github.com/dmitry-ai/harness/issues/577
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
# 2026-12-08 "Implement layer-neutral EvidenceExcerptHydrator and multi-anchor quote Memento": https://github.com/dmitry-ai/harness/issues/636
from Df.Harness.Research.EvidenceExcerptHydrator import EvidenceExcerptHydrator
import tempfile
class EvidenceMementoHydrator:
	MAX_EXCERPT_CHARS = 1500
	MAX_TOTAL_BYTES = 24576
	MAX_URLS = 12
	# 2026-12-08 "Implement layer-neutral EvidenceExcerptHydrator and multi-anchor quote Memento": https://github.com/dmitry-ai/harness/issues/636
	__MISSING_TEMPLATE = 'UNCOLLECTED_EXTERNAL_SPEC: {url}; collect via harness.py collect-http before arch-prepare'
	# @used-by :meth:`EvidenceMementoHydrator.hydrate()`
	@staticmethod
	def __is_in_tempdir(path: Path) -> bool:
		try:
			r = Path(path).resolve().is_relative_to(Path(tempfile.gettempdir()).resolve())
		except (OSError, ValueError):
			r = False
		return r
	# 2026-12-08 "Implement layer-neutral EvidenceExcerptHydrator and multi-anchor quote Memento": https://github.com/dmitry-ai/harness/issues/636
	# @used-by unused
	@staticmethod
	def extract_external_doc_urls(spec_text: str | None, *, exclude_slugs: Sequence[str]=()) -> list[str]:
		return EvidenceExcerptHydrator.extract_external_doc_urls(spec_text, exclude_slugs=exclude_slugs, max_urls=EvidenceMementoHydrator.MAX_URLS, exclude_workspace_github=True)
	# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
	# 2026-12-08 "Implement layer-neutral EvidenceExcerptHydrator and multi-anchor quote Memento": https://github.com/dmitry-ai/harness/issues/636
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.prepare_artifacts()`
	@staticmethod
	def hydrate(root: Path | None, spec_text: str | None, *, repo: Path | None=None, kind: str='design', strict_external_specs: bool | None=None, unified_design: bool=False) -> tuple[list[str], list[dict[str, Any]]]:
		if ('design' != kind and (not unified_design)) or None is root or (not spec_text):
			r: tuple[list[str], list[dict[str, Any]]] = ([], [])
		else:
			slug = RepoReceiptSpecification.repo_slug(repo)
			is_strict = (not EvidenceMementoHydrator.__is_in_tempdir(root)) if None is strict_external_specs else bool(strict_external_specs)
			r = EvidenceExcerptHydrator.hydrate(root, spec_text, max_urls=EvidenceMementoHydrator.MAX_URLS, max_total_bytes=EvidenceMementoHydrator.MAX_TOTAL_BYTES, max_excerpt_chars=EvidenceMementoHydrator.MAX_EXCERPT_CHARS, exclude_slugs=(slug,) if slug else (), strict=is_strict, error_template=EvidenceMementoHydrator.__MISSING_TEMPLATE, exclude_workspace_github=True)
		return r