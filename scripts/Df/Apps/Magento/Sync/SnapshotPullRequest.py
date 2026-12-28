# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any
from Df.Apps.Magento.Sync.SnapshotPolicySpecification import SnapshotPolicySpecification
# 2026-12-29
# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
# https://github.com/dmitry-ai/harness/issues/1201
@dataclass(frozen=True)
class SnapshotPullRequest:
	allow_anomalies: bool = False
	apply_win_adaptations: bool = True
	dry_run: bool = False
	force: bool = False
	include_paths: tuple[str, ...] = ()
	max_file_bytes: int = SnapshotPolicySpecification.DEFAULT_MAX_FILE_BYTES
	max_files: int = SnapshotPolicySpecification.DEFAULT_MAX_FILES
	max_total_bytes: int = SnapshotPolicySpecification.DEFAULT_MAX_TOTAL_BYTES
	mode: str = 'delta'
	reconcile_gitignore: bool = True
	# 2026-12-29
	# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
	# https://github.com/dmitry-ai/harness/issues/1201
	# @used-by :mod:`dataclasses`
	def __post_init__(self) -> None:
		if self.mode not in ('delta', 'full'):
			raise ValueError(f'Unsupported snapshot mode: {self.mode!r}')
		raw_inc: Sequence[str] | str | None = self.include_paths
		inc = (raw_inc,) if isinstance(raw_inc, str) else tuple(raw_inc or ())
		object.__setattr__(self, 'include_paths', tuple((str(p) for p in inc)))
		object.__setattr__(self, 'max_file_bytes', max(0, int(self.max_file_bytes)))
		object.__setattr__(self, 'max_files', max(0, int(self.max_files)))
		object.__setattr__(self, 'max_total_bytes', max(0, int(self.max_total_bytes)))
	# 2026-12-29
	# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
	# https://github.com/dmitry-ai/harness/issues/1201
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.__exec_sync_remote()`
	# @used-by tests/21–40/38.py::T38::t5
	@classmethod
	def from_cli_args(cls, args: Any) -> SnapshotPullRequest:
		raw_mfb, raw_mtb, raw_mf = (getattr(args, 'max_file_bytes', None), getattr(args, 'max_total_bytes', None), getattr(args, 'max_files', None))
		return cls(allow_anomalies=bool(getattr(args, 'allow_anomalies', False)), apply_win_adaptations=not bool(getattr(args, 'no_win_adaptations', False)), dry_run=bool(getattr(args, 'dry_run', False)), force=bool(getattr(args, 'force', False)), include_paths=getattr(args, 'include_path', None) or (), max_file_bytes=SnapshotPolicySpecification.DEFAULT_MAX_FILE_BYTES if None is raw_mfb else int(raw_mfb), max_files=SnapshotPolicySpecification.DEFAULT_MAX_FILES if None is raw_mf else int(raw_mf), max_total_bytes=SnapshotPolicySpecification.DEFAULT_MAX_TOTAL_BYTES if None is raw_mtb else int(raw_mtb), mode=str(getattr(args, 'mode', 'delta') or 'delta'), reconcile_gitignore=not bool(getattr(args, 'no_reconcile_gitignore', False)))
	# 2026-12-29
	# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
	# https://github.com/dmitry-ai/harness/issues/1201
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.__exec_sync_remote()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.pull_snapshot()`
	# @used-by tests/21–40/38.py::T38::t5
	def to_policy(self) -> SnapshotPolicySpecification:
		return SnapshotPolicySpecification(extra_includes=self.include_paths, max_file_bytes=self.max_file_bytes, max_total_bytes=self.max_total_bytes, max_files=self.max_files)