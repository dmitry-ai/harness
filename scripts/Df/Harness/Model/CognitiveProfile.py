# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, ClassVar
# 2026-12-29
# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
# https://github.com/dmitry-ai/harness/issues/1286
@dataclass(frozen=True)
class CognitiveProfile:
	name: str
	allow_orchestrator: bool = False
	exclude_tag_markers: tuple[str, ...] = ('precursor', 'deprecated', 'legacy', 'retired')
	explicit_pins: tuple[str, ...] = ()
	min_remaining_quota_fraction: float = 0.05
	preferred_thinking_levels: tuple[str, ...] = ('high', 'medium')
	preferred_tier: str = 'economy'
	timeout_seconds: float = 12.0
	DEFAULT_DENIAL_REFRESH_TIMEOUT_S = 9.0
	DEFAULT_QUARANTINE_TTL_S = 300.0
	FAST_CLASSIFIER = 'fast_classifier'
	SEMANTIC_COMPILER = 'semantic_compiler'
	__DEFAULTS: ClassVar[dict[str, dict[str, Any]]] = {
		'fast_classifier': {'allow_orchestrator': False, 'exclude_tag_markers': ('precursor', 'deprecated', 'legacy', 'retired'), 'explicit_pins': (), 'min_remaining_quota_fraction': 0.05, 'preferred_thinking_levels': ('medium', 'low'), 'preferred_tier': 'economy', 'timeout_seconds': 10.0},
		'semantic_compiler': {'allow_orchestrator': False, 'exclude_tag_markers': ('precursor', 'deprecated', 'legacy', 'retired'), 'explicit_pins': (), 'min_remaining_quota_fraction': 0.05, 'preferred_thinking_levels': ('high', 'medium'), 'preferred_tier': 'economy', 'timeout_seconds': 12.0},
	}
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`CognitiveProfile.control_plane_config()`
	@staticmethod
	def __load_runtime_cfg() -> Mapping[str, Any]:
		try:
			from Df.Harness.Runtime.SettingsLoader import SettingsLoader
			loaded = SettingsLoader().run()
			r: Mapping[str, Any] = loaded if isinstance(loaded, Mapping) else {}
		except (ImportError, OSError, ValueError):
			r = {}
		return r
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`CognitiveProfile.for_name()`
	@staticmethod
	def __str_tuple(raw: Any, fallback: Sequence[str]) -> tuple[str, ...]:
		if isinstance(raw, Sequence) and (not isinstance(raw, (str, bytes))):
			r = tuple((str(x).strip().lower() for x in raw if str(x).strip()))
		else:
			r = tuple((str(x).strip().lower() for x in fallback if str(x).strip()))
		return r
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`CognitiveProfile.for_name()`
	# @used-by :meth:`Df.Harness.Model.ControlPlaneGateway.ControlPlaneGateway.__resolve_ttl()`
	# @used-by :meth:`Df.Harness.Model.ControlPlaneHealthAuditor.ControlPlaneHealthAuditor.__audit_profiles()`
	# @used-by :meth:`Df.Harness.Policy.DenialPolicyRefresher.DenialPolicyRefresher.default_timeout_seconds()`
	# @used-by tests/141–160/144.py::T144::t5
	# @used-by tests/141–160/152.py
	@classmethod
	def control_plane_config(cls, config: Mapping[str, Any] | None=None) -> dict[str, Any]:
		src = config if isinstance(config, Mapping) else cls.__load_runtime_cfg()
		cp = src.get('control_plane') if isinstance(src, Mapping) else None
		return dict(cp) if isinstance(cp, Mapping) else {}
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`Df.Harness.Model.ControlPlaneGateway.ControlPlaneGateway.resolve_candidates()`
	# @used-by :meth:`Df.Harness.Model.ControlPlaneHealthAuditor.ControlPlaneHealthAuditor.__audit_profiles()`
	# @used-by :meth:`Df.Harness.Platform.Antigravity.DaemonPolicyAdapter.DaemonPolicyAdapter.__build_run_cfg()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.DaemonPolicyAdapter.DaemonPolicyAdapter.extract()`
	# @used-by tests/141–160/144.py::T144::t1
	# @used-by tests/141–160/144.py::T144::t3
	# @used-by tests/141–160/144.py::T144::t4
	# @used-by tests/141–160/144.py::T144::t5
	# @used-by tests/141–160/144.py::T144::t6
	# @used-by tests/141–160/144.py::T144::t7
	@classmethod
	def for_name(cls, name: str, *, config: Mapping[str, Any] | None=None) -> CognitiveProfile:
		key = str(name or cls.SEMANTIC_COMPILER).strip().lower() or cls.SEMANTIC_COMPILER
		base = cls.__DEFAULTS.get(key, cls.__DEFAULTS[cls.SEMANTIC_COMPILER])
		profs = cls.control_plane_config(config).get('profiles')
		ov = profs.get(key) if isinstance(profs, Mapping) and isinstance(profs.get(key), Mapping) else {}
		raw_pins = ov.get('explicit_pins') if isinstance(ov.get('explicit_pins'), Sequence) and (not isinstance(ov.get('explicit_pins'), (str, bytes))) else base['explicit_pins']
		pins = tuple((str(x).strip() for x in raw_pins if str(x).strip()))
		min_q = float(ov.get('min_remaining_quota_fraction', base['min_remaining_quota_fraction']))
		tout = float(ov.get('timeout_seconds', base['timeout_seconds']))
		return cls(name=key, allow_orchestrator=bool(ov.get('allow_orchestrator', base['allow_orchestrator'])), exclude_tag_markers=cls.__str_tuple(ov.get('exclude_tag_markers'), base['exclude_tag_markers']), explicit_pins=pins, min_remaining_quota_fraction=max(0.0, min(1.0, min_q)), preferred_thinking_levels=cls.__str_tuple(ov.get('preferred_thinking_levels'), base['preferred_thinking_levels']), preferred_tier=str(ov.get('preferred_tier') or base['preferred_tier']).strip().lower(), timeout_seconds=max(0.1, tout))