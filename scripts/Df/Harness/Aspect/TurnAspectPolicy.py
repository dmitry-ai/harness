# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any
from Df.Harness.Aspect.AspectSpec import AspectSpec
from Df.Harness.Aspect.Polarity import Polarity
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
# 2026-12-23 "Implement StageContext flyweight providers and GateEngine pipeline": https://github.com/dmitry-ai/harness/issues/845
@dataclass(frozen=True)
class TurnAspectPolicy:
	grants: dict[str, frozenset[str]] = field(default_factory=dict)
	restrictions: dict[str, frozenset[str]] = field(default_factory=dict)
	presets: frozenset[str] = frozenset()
	policy_sha256: str = ''
	policy_verification_required: bool = False
	# @used-by :meth:`TurnAspectPolicy.applied_event()`
	# @used-by :meth:`TurnAspectPolicy.is_active()`
	@staticmethod
	def __matches_surface(surfaces: frozenset[str] | None, surface: str) -> bool:
		return None is not surfaces and ('any' in surfaces or surface in surfaces)
	# @used-by :meth:`TurnAspectPolicy.from_dict()`
	@staticmethod
	def __norm_surface_map(raw: Any) -> dict[str, frozenset[str]]:
		out: dict[str, frozenset[str]] = {}
		if isinstance(raw, dict):
			for key, vals in raw.items():
				aid = str(key or '').strip()
				if aid and isinstance(vals, (list, tuple, set, frozenset)):
					clean = frozenset((str(v).strip() for v in vals if str(v).strip()))
					if clean:
						out[aid] = clean
		return out
	# @used-by :meth:`Df.Harness.Aspect.GateEngine.GateEngine.__run_checks()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_01_turn_aspect_policy_polarities_and_from_dict()`
	def applied_event(self, spec: AspectSpec, target: TargetDescriptor) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if Polarity.DEFAULT_ENFORCED == spec.polarity and spec.waivable and TurnAspectPolicy.__matches_surface(self.grants.get(spec.id), target.surface):
			r = {'action': 'GRANT', 'aspect_id': spec.id, 'policy_sha256': self.policy_sha256, 'surface': target.surface}
		elif Polarity.OPT_IN_RESTRICTION == spec.polarity and TurnAspectPolicy.__matches_surface(self.restrictions.get(spec.id), target.surface):
			r = {'action': 'RESTRICT', 'aspect_id': spec.id, 'policy_sha256': self.policy_sha256, 'surface': target.surface}
		return r
	# @used-by :func:`Df.Core.lib.lang.call._bind_named_param()`
	# @used-by :func:`Df.Core.lib.reflection.param.type.dfr_param_type()`
	# @used-by :meth:`Df.Harness.Aspect.GateEngine.GateEngine.evaluate()`
	# @used-by :meth:`TurnAspectPolicy.from_dict()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_01_turn_aspect_policy_polarities_and_from_dict()`
	@classmethod
	def empty(cls) -> TurnAspectPolicy:
		return cls()
	# @used-by :meth:`Df.Harness.Policy.TurnPolicyRepository.TurnPolicyRepository.read_policy()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_01_turn_aspect_policy_polarities_and_from_dict()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_03_gate_engine_short_circuits_granted_aspect_with_zero_imports_and_runs_observers()`
	# @used-by :meth:`test_aspect_observers_and_mutators.AspectObserversAndMutatorsTests.test_02_observers_fire_under_full_policy_bypass_and_skip_allow_receipts_on_deny()`
	@classmethod
	def from_dict(cls, data: dict[str, Any] | None) -> TurnAspectPolicy:
		if not isinstance(data, dict):
			r = cls.empty()
		else:
			eff = data.get('effective') if isinstance(data.get('effective'), dict) else {}
			grants = cls.__norm_surface_map(eff.get('grants'))
			restrictions = cls.__norm_surface_map(eff.get('restrictions'))
			raw_presets = data.get('presets')
			presets = frozenset((str(p).strip() for p in raw_presets if str(p).strip())) if isinstance(raw_presets, (list, tuple, set, frozenset)) else frozenset()
			r = cls(grants=grants, restrictions=restrictions, presets=presets, policy_sha256=str(data.get('policy_sha256') or '').strip(), policy_verification_required=bool(data.get('policy_verification_required')))
		return r
	# @used-by :meth:`Df.Harness.Aspect.GateEngine.GateEngine.__run_checks()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_01_turn_aspect_policy_polarities_and_from_dict()`
	def is_active(self, spec: AspectSpec, target: TargetDescriptor) -> bool:
		if Polarity.HARD_INVARIANT == spec.polarity:
			r = True
		elif Polarity.OPT_IN_RESTRICTION == spec.polarity:
			r = TurnAspectPolicy.__matches_surface(self.restrictions.get(spec.id), target.surface)
		else:
			granted = spec.waivable and TurnAspectPolicy.__matches_surface(self.grants.get(spec.id), target.surface)
			r = not granted
		return r