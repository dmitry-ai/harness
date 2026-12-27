# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
import stat
# 2026-12-27 "Resolve rebuilt generated artifacts and non-retryable FILE-3 denials in UnresolvedActionLedger": https://github.com/dmitry-ai/harness/issues/1046
class GeneratedArtifactSpecification:
	__GENERATED_PREFIXES = (('generated', 'code'), ('generated', 'metadata'), ('pub', 'static'), ('var', 'view_preprocessed'))
	__TRACKED_BASENAMES = frozenset({'.gitignore', '.htaccess'})
	# 2026-12-27 "Resolve rebuilt generated artifacts and non-retryable FILE-3 denials in UnresolvedActionLedger": https://github.com/dmitry-ai/harness/issues/1046
	# @used-by :meth:`GeneratedArtifactSpecification.is_rebuilt_generated()`
	@classmethod
	def __matches_generated_tree(cls, rel_parts: tuple[str, ...]) -> bool:
		parents = rel_parts[:-1]
		return bool(parents) and rel_parts[-1] not in cls.__TRACKED_BASENAMES and any((p == parents[:len(p)] for p in cls.__GENERATED_PREFIXES))
	# 2026-12-27 "Resolve rebuilt generated artifacts and non-retryable FILE-3 denials in UnresolvedActionLedger": https://github.com/dmitry-ai/harness/issues/1046
	# @used-by :meth:`GeneratedArtifactSpecification.is_rebuilt_generated()`
	@staticmethod
	def __repo_relative_parts(td: str, rr: str) -> tuple[str, ...]:
		try:
			rel = Path(td).resolve().relative_to(Path(rr).resolve())
			r = tuple((x.casefold() for x in rel.parts))
		except (OSError, ValueError):
			r = ()
		return r
	# 2026-12-27 "Resolve rebuilt generated artifacts and non-retryable FILE-3 denials in UnresolvedActionLedger": https://github.com/dmitry-ai/harness/issues/1046
	# @used-by :meth:`Df.Harness.Gate.UnresolvedActionLedger.UnresolvedActionLedger.read_unresolved()`
	@classmethod
	def is_rebuilt_generated(cls, it: Mapping[str, Any], d_ts: float | None) -> bool:
		rr, td = (str(it.get('repo_root') or '').strip(), str(it.get('target_display') or '').strip())
		r = False
		if None is not d_ts and str(it.get('target_key') or '').startswith('file:') and rr and td and cls.__matches_generated_tree(cls.__repo_relative_parts(td, rr)):
			try:
				st = Path(td).stat()
				r = stat.S_ISREG(st.st_mode) and d_ts <= st.st_mtime
			except OSError:
				r = False
		return r