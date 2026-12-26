# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from dataclasses import dataclass
from typing import Any
# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
@dataclass(frozen=True)
class DeployGoalVector:
	affected_themes: tuple[dict[str, Any], ...] = ()
	cache: tuple[str, ...] = ()
	composer: bool = False
	composer_packages: tuple[str, ...] = ()
	deferred_lock_sync: tuple[str, ...] = ()
	di: bool = False
	dump_autoload: bool = False
	hyva_build_themes: tuple[str, ...] = ()
	maintenance: bool = False
	opcache_reset: bool = False
	reasons: tuple[str, ...] = ()
	static: bool = False
	static_areas: tuple[str, ...] = ()
	upgrade: bool = False
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.build()`
	# @used-by tests/1–20/15.py::T15::t1
	def is_hot_overlay(self) -> bool:
		return not self.maintenance
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._build_execution_plan()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__build_hot_overlay()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__build_maintenance_plan()`
	# @used-by tests/1–20/15.py::T15::t1
	def to_dict(self) -> dict[str, Any]:
		return {'affected_themes': [dict(t) for t in self.affected_themes], 'cache': self.cache, 'composer': self.composer, 'composer_packages': self.composer_packages, 'deferred_lock_sync': self.deferred_lock_sync, 'di': self.di, 'dump_autoload': self.dump_autoload, 'hyva_build_themes': self.hyva_build_themes, 'maintenance': self.maintenance, 'opcache_reset': self.opcache_reset, 'reasons': self.reasons, 'static': self.static, 'static_areas': self.static_areas, 'upgrade': self.upgrade}