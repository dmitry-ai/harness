# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-08 "Add ObservationLoadStrategy for saved error-probe metadata verification": https://github.com/dmitry-ai/harness/issues/634
from Df.Harness.Analysis.ContentObservationStrategy import ContentObservationStrategy
from Df.Harness.Analysis.LocalSourceResolver import LocalSourceResolver
from Df.Harness.Analysis.ObservationLoadStrategy import ObservationLoadStrategy
from Df.Harness.Analysis.ProbeMetadataObservationStrategy import ProbeMetadataObservationStrategy
from Df.Harness.lib.research import dfh_is_error_probe
# 2026-11-26 "Move analysis workflow classes into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/380
class ObservationContentLoader:
	# 2026-12-08 "Add ObservationLoadStrategy for saved error-probe metadata verification": https://github.com/dmitry-ai/harness/issues/634
	# @used-by :func:`agent_tools.evidence_loader.load_observation_content()`
	# @used-by :meth:`Df.Harness.Analysis.SavedSourceLoader.SavedSourceLoader.load()`
	# @used-by :meth:`test_df_harness_s11_wave2a.DfHarnessS11Wave2aTests.test_evidence_and_observation_classes()`
	# @used-by :meth:`test_probe_error_observation_strategy.ProbeErrorObservationStrategyTests.test_04_content_loader_double_guard_preserves_2xx_json_and_html()`
	def __init__(self, root, observation_ref: str, meta: dict, *, fragment: str='', need_sections: bool=True, extract_fn=None, allow_probe_metadata: bool=False) -> None:
		self.__root = root
		self.__observation_ref = observation_ref
		self.__meta = meta
		self.__fragment = fragment
		self.__need_sections = need_sections
		self.__extract_fn = extract_fn
		self.__allow_probe_metadata = allow_probe_metadata
	# 2026-12-08 "Add ObservationLoadStrategy for saved error-probe metadata verification": https://github.com/dmitry-ai/harness/issues/634
	# @used-by :meth:`ObservationContentLoader.load()`
	def __select_strategy(self) -> ObservationLoadStrategy:
		return ProbeMetadataObservationStrategy() if self.__allow_probe_metadata and dfh_is_error_probe(self.__meta) else ContentObservationStrategy()
	# 2026-12-08 "Add ObservationLoadStrategy for saved error-probe metadata verification": https://github.com/dmitry-ai/harness/issues/634
	# @used-by :func:`agent_tools.evidence_loader.load_observation_content()`
	# @used-by :meth:`Df.Harness.Analysis.SavedSourceLoader.SavedSourceLoader.load()`
	# @used-by :meth:`test_df_harness_s11_wave2a.DfHarnessS11Wave2aTests.test_evidence_and_observation_classes()`
	# @used-by :meth:`test_probe_error_observation_strategy.ProbeErrorObservationStrategyTests.test_04_content_loader_double_guard_preserves_2xx_json_and_html()`
	# @uses :meth:`Df.Harness.Analysis.ContentObservationStrategy.ContentObservationStrategy.load()`
	# @uses :meth:`Df.Harness.Analysis.ObservationLoadStrategy.ObservationLoadStrategy.load()`
	# @uses :meth:`Df.Harness.Analysis.ProbeMetadataObservationStrategy.ProbeMetadataObservationStrategy.load()`
	def load(self) -> dict:
		obs_dir = LocalSourceResolver(self.__root, self.__observation_ref).resolve().parent
		strategy: ObservationLoadStrategy = self.__select_strategy()
		return strategy.load(obs_dir, self.__meta, fragment=self.__fragment, need_sections=self.__need_sections, extract_fn=self.__extract_fn)