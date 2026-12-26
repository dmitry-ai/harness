# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from dataclasses import dataclass
from typing import Any
from Df.Harness.Aspect.Polarity import Polarity
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
# 2026-12-23 "Implement stdlib AspectCore metadata registry and violation ratchet": https://github.com/dmitry-ai/harness/issues/844
@dataclass(frozen=True)
class AspectSpec:
	id: str
	rule_ref: str
	polarity: Polarity
	waivable: bool
	stages: frozenset[Stage]
	allowed_surfaces: frozenset[str]
	module_path: str
	class_name: str
	tool_selector: frozenset[str] | None = None
	ratchet_legacy: bool = False
	default_lifetime: str = 'turn'
	priority: int = 100
	# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
	description: str = ''
	# @used-by :mod:`dataclasses`
	def __post_init__(self) -> None:
		if not str(self.id or '').strip():
			raise ValueError('AspectSpec.id must be non-empty')
		if Polarity.HARD_INVARIANT == self.polarity and self.waivable:
			raise ValueError(f'HARD_INVARIANT aspect {self.id!r} cannot be waivable')
		if self.default_lifetime not in ('turn', 'conversation'):
			raise ValueError(f'Invalid default_lifetime {self.default_lifetime!r} for aspect {self.id!r}')
	# @used-by :meth:`AspectSpec.matches()`
	@staticmethod
	def __matches_tool(tool_name: str | None, selector: frozenset[str] | None) -> bool:
		if None is selector or None is tool_name:
			r = True
		else:
			r = any((tool_name.startswith(pat[:-1]) if pat.endswith('*') else tool_name == pat for pat in selector))
		return r
	# @used-by :meth:`Df.Harness.Aspect.AspectRegistry.AspectRegistry.select()`
	def matches(self, stage: Stage, target: TargetDescriptor) -> bool:
		in_stage = stage in self.stages
		in_surface = 'any' in self.allowed_surfaces or target.surface in self.allowed_surfaces
		return in_stage and in_surface and AspectSpec.__matches_tool(target.tool_name, self.tool_selector)
	# @used-by :meth:`Df.Harness.Aspect.AspectRegistry.AspectRegistry.registry_version()`
	# @used-by tests/21–40/36.py::T36::t1
	def to_metadata(self) -> dict[str, Any]:
		r: dict[str, Any] = {
			'allowed_surfaces': sorted(self.allowed_surfaces),
			'class_name': self.class_name,
			'default_lifetime': self.default_lifetime,
			'id': self.id,
			'module_path': self.module_path,
			'polarity': self.polarity.value,
			'priority': self.priority,
			'ratchet_legacy': self.ratchet_legacy,
			'rule_ref': self.rule_ref,
			'stages': sorted((s.value for s in self.stages)),
			'tool_selector': sorted(self.tool_selector) if None is not self.tool_selector else None,
			'waivable': self.waivable,
		}
		# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
		if self.description:
			r['description'] = self.description
		return r