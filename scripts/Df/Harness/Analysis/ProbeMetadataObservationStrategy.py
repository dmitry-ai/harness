# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Add ObservationLoadStrategy for saved error-probe metadata verification": https://github.com/dmitry-ai/harness/issues/634
from __future__ import annotations
from pathlib import Path
from typing import override
from urllib.parse import unquote
from Df.Core.lib.sha256 import df_sha256
from Df.Harness.Analysis.JsonPointer import JsonPointer
from Df.Harness.Analysis.ObservationLoadStrategy import ObservationLoadStrategy
import json
class ProbeMetadataObservationStrategy(ObservationLoadStrategy):
	# @used-by :meth:`Df.Harness.Analysis.ObservationContentLoader.ObservationContentLoader.load()`
	# @used-by :meth:`test_probe_error_observation_strategy.ProbeErrorObservationStrategyTests.test_03_strategy_protocol_and_probe_metadata_loading()`
	# @see :meth:`Df.Harness.Analysis.ObservationLoadStrategy.ObservationLoadStrategy.load()`
	@override
	def load(self, obs_dir: Path, meta: dict, *, fragment: str='', need_sections: bool=True, extract_fn=None) -> dict:
		raw_bytes = (obs_dir / 'observation.json').read_bytes()
		sha = df_sha256(raw_bytes)
		value = JsonPointer(json.loads(raw_bytes.decode('utf-8-sig')), fragment).resolve()
		rendered = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2)
		return {'kind': 'json', 'text': rendered, 'fragment': unquote(fragment), 'meta': meta, 'sha256': sha, 'probe_metadata': True}
