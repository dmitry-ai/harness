# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from dataclasses import dataclass
from typing import Any
# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
@dataclass(frozen=True)
class DeployGoalVector:
	affected_themes: tuple[dict[str, Any], ...] = ()
	# 2026-12-27
	# "Harden Magento remote Composer plan diffing and removal guard":
	# https://github.com/dmitry-ai/harness/issues/1115
	allow_package_removal: bool = False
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
	# 2026-12-28
	# "Strip unchanged root composer.json uploads via full JSON semantic equality":
	# https://github.com/dmitry-ai/harness/issues/1183
	root_composer_unchanged: bool = False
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
	# @used-by tests/101–120/118.py::T118::t4
	# @used-by tests/1–20/15.py::T15::t1
	# @used-by tests/81–100/95.py::T95::t2
	def to_dict(self) -> dict[str, Any]:
		# 2026-12-27
		# "Harden Magento remote Composer plan diffing and removal guard":
		# https://github.com/dmitry-ai/harness/issues/1115
		# 2026-12-28
		# "Strip unchanged root composer.json uploads via full JSON semantic equality":
		# https://github.com/dmitry-ai/harness/issues/1183
		return {'affected_themes': [dict(t) for t in self.affected_themes], 'allow_package_removal': self.allow_package_removal, 'cache': self.cache, 'composer': self.composer, 'composer_packages': self.composer_packages, 'deferred_lock_sync': self.deferred_lock_sync, 'di': self.di, 'dump_autoload': self.dump_autoload, 'hyva_build_themes': self.hyva_build_themes, 'maintenance': self.maintenance, 'opcache_reset': self.opcache_reset, 'reasons': self.reasons, 'root_composer_unchanged': self.root_composer_unchanged, 'static': self.static, 'static_areas': self.static_areas, 'upgrade': self.upgrade}