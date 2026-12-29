# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any
from Df.Harness.Deploy.PayloadWorkspace import PayloadWorkspace
# 2026-12-27
# "Encapsulate deploy options in Value Objects with per-path env config gating":
# https://github.com/dmitry-ai/harness/issues/1092
@dataclass(frozen=True)
class ProvenanceValidationOptions:
	allow_env_paths: tuple[str, ...] = ()
	offline: bool = False
	target_kind: str = 'remote'
	# 2026-12-27
	# "Encapsulate deploy options in Value Objects with per-path env config gating":
	# https://github.com/dmitry-ai/harness/issues/1092
	# @used-by :mod:`dataclasses`
	def __post_init__(self) -> None:
		object.__setattr__(self, 'allow_env_paths', self.normalize_env_paths(self.allow_env_paths))
		object.__setattr__(self, 'target_kind', str(self.target_kind or 'remote').strip().lower() or 'remote')
	# 2026-12-27
	# "Encapsulate deploy options in Value Objects with per-path env config gating":
	# https://github.com/dmitry-ai/harness/issues/1092
	# @used-by :meth:`Df.Apps.Magento.Deploy.PayloadProvenanceValidator.PayloadProvenanceValidator.__check_env_sensitive()`
	def is_env_path_allowed(self, rel: str) -> bool:
		norm = self.normalize_env_path(rel)
		return bool(norm) and norm in self.allow_env_paths
	# 2026-12-27
	# "Encapsulate deploy options in Value Objects with per-path env config gating":
	# https://github.com/dmitry-ai/harness/issues/1092
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._validate_payload()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._validate_payload_safety()`
	# @used-by tests/21–40/40.py::T40::t16
	@classmethod
	def from_context(cls, context: Mapping[str, Any], env_cfg: Mapping[str, Any]) -> ProvenanceValidationOptions:
		kind = str(env_cfg.get('kind') or 'remote').strip().lower() or 'remote'
		return cls(allow_env_paths=context.get('allow_env_paths') or (), offline='local' == kind, target_kind=kind)
	# 2026-12-27
	# "Encapsulate deploy options in Value Objects with per-path env config gating":
	# https://github.com/dmitry-ai/harness/issues/1092
	# @used-by :meth:`ProvenanceValidationOptions.is_env_path_allowed()`
	# @used-by :meth:`ProvenanceValidationOptions.normalize_env_paths()`
	@staticmethod
	def normalize_env_path(raw: str) -> str:
		trimmed = str(raw or '').strip().replace('\\', '/').lstrip('/')
		return PayloadWorkspace.normalize_rel_path(trimmed).lower() if trimmed else ''
	# 2026-12-27
	# "Encapsulate deploy options in Value Objects with per-path env config gating":
	# https://github.com/dmitry-ai/harness/issues/1092
	# @used-by :meth:`Df.Harness.Deploy.DeployRunOptions.DeployRunOptions.__post_init__()`
	# @used-by :meth:`ProvenanceValidationOptions.__post_init__()`
	@classmethod
	def normalize_env_paths(cls, paths: Sequence[str] | str | None) -> tuple[str, ...]:
		items = (paths,) if isinstance(paths, str) else (paths or ())
		return tuple(sorted({norm for raw in items if (norm := cls.normalize_env_path(raw))}))