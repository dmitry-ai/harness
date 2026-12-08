# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Extract TrackedWorkspaceSpecification with exact canonical root boundary": https://github.com/dmitry-ai/harness/issues/596
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.lib.path_discovery import dfh_is_registered_single_project
from Df.Harness.lib.path_schema import dfh_canonicalize_root_dir
from Df.Harness.lib.path_template import dfh_path_key
class TrackedWorkspaceSpecification:
	# @used-by :meth:`TrackedWorkspaceSpecification.resolve()`
	@staticmethod
	def __evaluate_explicit(raw_canon: Path, reg: Any) -> bool | None:
		from Df.Harness.lib.path_resolve import dfh_project_paths, dfh_workspace_override
		rk = dfh_path_key(raw_canon)
		if rk in reg.untracked_workspaces or None is not dfh_workspace_override(raw_canon, registry=reg):
			r: bool | None = False
		else:
			pp = dfh_project_paths(raw_canon, registry=reg, exact_root=True)
			if False is pp.tracked:
				r = False
			elif pp.has_overlay or pp.project_json.is_file() or pp.journal_dir.is_dir() or pp.turns_dir.is_dir():
				r = True
			else:
				r = None
		return r
	# @used-by :meth:`test_tracked_workspace_specification.TrackedWorkspaceSpecificationTests.test_01_nested_registered_workspace_under_marker_bearing_ancestor_is_not_hijacked()`
	@classmethod
	def is_satisfied_by(cls, root: str | Path, *, registry: Any=None, projects_dirs: Any=None) -> bool:
		return cls.resolve(root, registry=registry, projects_dirs=projects_dirs)[0]
	# @used-by :func:`Df.Harness.lib.path_resolve.dfh_is_tracked_workspace()`
	# @used-by :meth:`TrackedWorkspaceSpecification.is_satisfied_by()`
	# @used-by :meth:`test_tracked_workspace_specification.TrackedWorkspaceSpecificationTests.test_01_nested_registered_workspace_under_marker_bearing_ancestor_is_not_hijacked()`
	# @used-by :meth:`test_tracked_workspace_specification.TrackedWorkspaceSpecificationTests.test_02_opt_outs_direct_artifacts_and_dual_repo_v2_canonicalization_preserved()`
	@classmethod
	def resolve(cls, root: str | Path, *, registry: Any=None, projects_dirs: Any=None) -> tuple[bool, Path]:
		from Df.Harness.lib.path_resolve import dfh_load_registry
		reg = registry or dfh_load_registry()
		raw_canon = dfh_canonicalize_root_dir(root, reg)
		direct = cls.__evaluate_explicit(raw_canon, reg)
		tracked = direct if None is not direct else dfh_is_registered_single_project(raw_canon, registry=reg, projects_dirs=projects_dirs)
		return (tracked, raw_canon)
