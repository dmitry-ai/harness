# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Add ObservationLoadStrategy for saved error-probe metadata verification": https://github.com/dmitry-ai/harness/issues/634
from __future__ import annotations
from pathlib import Path
from typing import Protocol, runtime_checkable
@runtime_checkable
class ObservationLoadStrategy(Protocol):
	# @used-by :meth:`Df.Harness.Analysis.ObservationContentLoader.ObservationContentLoader.load()`
	# @used-by :meth:`test_probe_error_observation_strategy.ProbeErrorObservationStrategyTests.test_03_strategy_protocol_and_probe_metadata_loading()`
	# @used-by :meth:`test_probe_error_observation_strategy.ProbeErrorObservationStrategyTests.test_05_saved_source_loader_and_quote_verifier_end_to_end()`
	def load(self, obs_dir: Path, meta: dict, *, fragment: str='', need_sections: bool=True, extract_fn=None) -> dict:
		...
