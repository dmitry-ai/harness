# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any
from Df.Harness.Deploy.ProvenanceValidationOptions import ProvenanceValidationOptions
# 2026-12-27
# "Harden Magento remote Composer plan diffing and removal guard":
# https://github.com/dmitry-ai/harness/issues/1115
import re
# 2026-12-27
# "Encapsulate deploy options in Value Objects with per-path env config gating":
# https://github.com/dmitry-ai/harness/issues/1092
@dataclass(frozen=True)
class DeployRunOptions:
	# 2026-12-27
	# "Harden Magento remote Composer plan diffing and removal guard":
	# https://github.com/dmitry-ai/harness/issues/1115
	__PKG_SPEC_RE = re.compile(r'^[a-z0-9](?:[_.-]?[a-z0-9]+)*/[a-z0-9](?:[_.-]?[a-z0-9]+)*$')
	allow_core_mismatch: bool = False
	allow_env_paths: tuple[str, ...] = ()
	allow_package_removal: bool = False
	composer_packages: tuple[str, ...] = ()
	conversation_id: str = ''
	dry_run: bool = False
	extra_context: Mapping[str, Any] = field(default_factory=lambda: MappingProxyType({}))
	non_git_digests: Mapping[str, str] = field(default_factory=lambda: MappingProxyType({}))
	owner: str | None = None
	run_id: str | None = None
	skip_edge_cache: bool = False
	skip_provenance: bool = False
	skip_upstream_receipts: bool = False
	skip_verify: bool = False
	timeout: float = 600.0
	ttl: float = 1800.0
	wait: bool = False
	# 2026-12-27
	# "Encapsulate deploy options in Value Objects with per-path env config gating":
	# https://github.com/dmitry-ai/harness/issues/1092
	# @used-by :mod:`dataclasses`
	def __post_init__(self) -> None:
		object.__setattr__(self, 'allow_env_paths', ProvenanceValidationOptions.normalize_env_paths(self.allow_env_paths))
		# 2026-12-27
		# "Harden Magento remote Composer plan diffing and removal guard":
		# https://github.com/dmitry-ai/harness/issues/1115
		object.__setattr__(self, 'composer_packages', self.normalize_composer_packages(self.composer_packages))
		object.__setattr__(self, 'conversation_id', str(self.conversation_id or ''))
		object.__setattr__(self, 'extra_context', MappingProxyType(dict(self.extra_context or {})))
		object.__setattr__(self, 'non_git_digests', MappingProxyType(dict(self.non_git_digests or {})))
	# 2026-12-27
	# "Encapsulate deploy options in Value Objects with per-path env config gating":
	# https://github.com/dmitry-ai/harness/issues/1092
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.__exec_deploy_run()`
	# @used-by tests/81–100/95.py::T95::t1
	@classmethod
	def from_cli_args(cls, args: Any, *, non_git_digests: Mapping[str, str] | None=None) -> DeployRunOptions:
		raw_t, raw_ttl = (getattr(args, 'timeout', None), getattr(args, 'ttl', None))
		# 2026-12-27
		# "Harden Magento remote Composer plan diffing and removal guard":
		# https://github.com/dmitry-ai/harness/issues/1115
		return cls(allow_core_mismatch=bool(getattr(args, 'allow_core_mismatch', False)), allow_env_paths=getattr(args, 'allow_env_path', None) or (), allow_package_removal=bool(getattr(args, 'allow_package_removal', False)), composer_packages=getattr(args, 'composer_package', None) or (), conversation_id=str(getattr(args, 'conversation', '') or ''), dry_run=bool(getattr(args, 'dry_run', False)), non_git_digests=non_git_digests or {}, owner=getattr(args, 'owner', None), run_id=getattr(args, 'run_id', None), skip_edge_cache=bool(getattr(args, 'skip_edge_cache', False)), skip_provenance=bool(getattr(args, 'skip_provenance', False)), skip_upstream_receipts=bool(getattr(args, 'skip_upstream_receipts', False)), skip_verify=bool(getattr(args, 'skip_verify', False)), timeout=600.0 if None is raw_t else float(raw_t), ttl=1800.0 if None is raw_ttl else float(raw_ttl), wait=bool(getattr(args, 'wait', False)))
	# 2026-12-27
	# "Harden Magento remote Composer plan diffing and removal guard":
	# https://github.com/dmitry-ai/harness/issues/1115
	# @used-by :meth:`DeployRunOptions.__post_init__()`
	@classmethod
	def normalize_composer_packages(cls, raw: Sequence[str] | str | None) -> tuple[str, ...]:
		items = (raw,) if isinstance(raw, str) else tuple(raw or ())
		out: list[str] = []
		for item in items:
			spec = str(item or '').strip().lower()
			if not spec:
				continue
			if None is cls.__PKG_SPEC_RE.fullmatch(spec):
				raise ValueError(f'INVALID_COMPOSER_PACKAGE: {item!r}')
			out.append(spec)
		return tuple(sorted(set(out)))
	# 2026-12-27
	# "Encapsulate deploy options in Value Objects with per-path env config gating":
	# https://github.com/dmitry-ai/harness/issues/1092
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.deploy()`
	# @used-by tests/21–40/40.py::T40::t16
	# @used-by tests/81–100/95.py::T95::t1
	def to_context(self, eff_owner: str, eff_run: str, payload_sha256: str, repo_heads: Mapping[str, str]) -> dict[str, Any]:
		# 2026-12-27
		# "Harden Magento remote Composer plan diffing and removal guard":
		# https://github.com/dmitry-ai/harness/issues/1115
		return {**dict(self.extra_context), 'allow_core_mismatch': self.allow_core_mismatch, 'allow_env_paths': self.allow_env_paths, 'allow_package_removal': self.allow_package_removal, 'composer_packages': self.composer_packages, 'conversation_id': self.conversation_id, 'dry_run': self.dry_run, 'non_git_digests': dict(self.non_git_digests), 'owner': eff_owner, 'payload_sha256': payload_sha256, 'repo_heads': dict(repo_heads), 'run_id': eff_run, 'skip_edge_cache': self.skip_edge_cache, 'skip_provenance': self.skip_provenance, 'skip_upstream_receipts': self.skip_upstream_receipts, 'skip_verify': self.skip_verify}