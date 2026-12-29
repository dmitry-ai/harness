# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Model.CognitiveProfile import CognitiveProfile
from Df.Harness.Model.LiveModelCatalog import LiveModelCatalog
# 2026-12-29
# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
# https://github.com/dmitry-ai/harness/issues/1286
class CapabilityModelRanker:
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`CapabilityModelRanker.__is_eligible()`
	# @used-by :meth:`CapabilityModelRanker.rank()`
	@staticmethod
	def __has_excluded_marker(entry: LiveModelCatalog.Entry, profile: CognitiveProfile) -> bool:
		hay = f'{entry.tag_description} {entry.label}'.lower()
		return any((m in hay for m in profile.exclude_tag_markers if m))
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`CapabilityModelRanker.rank()`
	@staticmethod
	def __is_eligible(entry: LiveModelCatalog.Entry, profile: CognitiveProfile) -> bool:
		if entry.is_orchestrator and (not profile.allow_orchestrator):
			r = False
		elif CapabilityModelRanker.__has_excluded_marker(entry, profile):
			r = False
		else:
			q5, qw, floor = (entry.quota_fraction_5h, entry.quota_fraction_weekly, profile.min_remaining_quota_fraction)
			low_5h = None is not q5 and floor > q5
			low_wk = None is not qw and floor > qw
			r = not (low_5h or low_wk)
		return r
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`CapabilityModelRanker.rank()`
	@staticmethod
	def __pin_rank(entry: LiveModelCatalog.Entry, profile: CognitiveProfile) -> int:
		low_id, low_lbl = (entry.model_id.lower(), entry.label.lower())
		return next((idx for idx, pin in enumerate(profile.explicit_pins) if pin.lower() in (low_id, low_lbl)), len(profile.explicit_pins))
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`CapabilityModelRanker.rank()`
	@staticmethod
	def __thinking_rank(entry: LiveModelCatalog.Entry, profile: CognitiveProfile) -> int:
		prefs = profile.preferred_thinking_levels
		if entry.thinking_level:
			r = prefs.index(entry.thinking_level) if entry.thinking_level in prefs else len(prefs)
		else:
			r = next((idx for idx, lvl in enumerate(prefs) if lvl in entry.supported_thinking_levels), len(prefs))
		return r
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`Df.Harness.Model.ControlPlaneGateway.ControlPlaneGateway.resolve_candidates()`
	# @used-by tests/141–160/144.py::T144::t1
	# @used-by tests/141–160/144.py::T144::t3
	# @used-by tests/141–160/144.py::T144::t4
	# @used-by tests/141–160/144.py::T144::t6
	@classmethod
	def rank(cls, catalog: LiveModelCatalog, profile: CognitiveProfile) -> list[LiveModelCatalog.Entry]:
		non_orch = [(idx, e) for idx, e in enumerate(catalog.entries) if not (e.is_orchestrator and (not profile.allow_orchestrator))]
		eligible = [(idx, e) for idx, e in non_orch if cls.__is_eligible(e, profile)]
		if not eligible:
			eligible = [(idx, e) for idx, e in non_orch if not cls.__has_excluded_marker(e, profile)] or non_orch
		scored = [((0 if cls.__pin_rank(e, profile) < len(profile.explicit_pins) else 1, cls.__pin_rank(e, profile), 0 if e.tier == profile.preferred_tier else 1, cls.__thinking_rank(e, profile), e.sort_rank, idx), e) for idx, e in eligible]
		scored.sort(key=lambda item: item[0])
		return [e for _, e in scored]