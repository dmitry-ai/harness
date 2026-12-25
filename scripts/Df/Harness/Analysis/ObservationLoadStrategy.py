# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Add ObservationLoadStrategy for saved error-probe metadata verification": https://github.com/dmitry-ai/harness/issues/634
from __future__ import annotations
from pathlib import Path
from typing import Protocol, runtime_checkable
@runtime_checkable
class ObservationLoadStrategy(Protocol):
	# @used-by :meth:`Df.Harness.Analysis.ObservationContentLoader.ObservationContentLoader.load()`
	def load(self, obs_dir: Path, meta: dict, *, fragment: str='', need_sections: bool=True, extract_fn=None) -> dict:
		...
