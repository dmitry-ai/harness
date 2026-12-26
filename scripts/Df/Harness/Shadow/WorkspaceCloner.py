# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
import os
import shutil
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
class WorkspaceCloner:
	# @used-by :func:`Df.Harness.lib.shadow_command._stage_shadow_launcher()`
	# @used-by :func:`Df.Harness.lib.shadow_command.dfh_stage_command_shadow_copies()`
	# @used-by :func:`agent_tools.shadow_replay_clone.clone_project_tree()`
	# @used-by :meth:`Df.Harness.Shadow.ReplayRunner.ReplayRunner.__prepare_stage()`
	# @used-by tests/1–20/9.py::T9::t1
	# @used-by tests/1–20/9.py::T9::t4
	def __init__(self, src_root: Path, dst_root: Path, *, hardlink_evidence: bool=True) -> None:
		self.__src = Path(src_root).resolve()
		self.__dst = Path(dst_root).resolve()
		self.__hardlink_evidence = hardlink_evidence
	# @used-by :meth:`WorkspaceCloner.__maybe_copy()`
	@staticmethod
	def __copy_file(src: Path, dst: Path, *, hardlink: bool) -> None:
		dst.parent.mkdir(parents=True, exist_ok=True)
		linked = False
		if hardlink:
			try:
				os.link(src, dst)
				linked = True
			except OSError:
				linked = False
		if not linked:
			shutil.copy2(src, dst)
	# @used-by :meth:`WorkspaceCloner.__maybe_copy()`
	@staticmethod
	def __is_evidence(rel: Path) -> bool:
		parts = rel.parts
		return 3 <= len(parts) and '\ua616' == parts[0] and 'KB' == parts[1] and 'Evidence' == parts[2]
	# 2026-12-26 "Fix Windows read-only shadow-replay cleanup and self-workspace receipt persistence": https://github.com/dmitry-ai/harness/issues/951
	# @used-by :meth:`WorkspaceCloner.run()`
	def __keep_dir(self, rel_dir: Path, name: str, is_skipped: Any) -> bool:
		rel = rel_dir / name
		if is_skipped(rel):
			r = False
		else:
			try:
				r = self.__dst != (self.__src / rel).resolve()
			except OSError:
				r = True
		return r
	# 2026-12-26 "Fix Windows read-only shadow-replay cleanup and self-workspace receipt persistence": https://github.com/dmitry-ai/harness/issues/951
	# @used-by :meth:`WorkspaceCloner.run()`
	def __maybe_copy(self, rel: Path, is_skipped: Any) -> None:
		src_file = self.__src / rel
		if (not is_skipped(rel)) and src_file.is_file():
			self.__copy_file(src_file, self.__dst / rel, hardlink=self.__hardlink_evidence and self.__is_evidence(rel))
	# @used-by :func:`Df.Harness.lib.shadow_command._stage_shadow_launcher()`
	# @used-by :func:`Df.Harness.lib.shadow_command.dfh_stage_command_shadow_copies()`
	# @used-by :func:`agent_tools.shadow_replay_clone.clone_project_tree()`
	# @used-by :meth:`Df.Harness.Shadow.ReplayRunner.ReplayRunner.__prepare_stage()`
	# @used-by tests/1–20/9.py::T9::t1
	# @used-by tests/1–20/9.py::T9::t4
	def run(self) -> None:
		from Df.Harness.lib.project import dfh_is_skipped_rel
		self.__dst.mkdir(parents=True, exist_ok=True)
		# 2026-12-26 "Fix Windows read-only shadow-replay cleanup and self-workspace receipt persistence": https://github.com/dmitry-ai/harness/issues/951
		for dirpath, dirnames, filenames in os.walk(self.__src):
			rel_dir = Path(dirpath).relative_to(self.__src)
			dirnames[:] = [d for d in sorted(dirnames) if self.__keep_dir(rel_dir, d, dfh_is_skipped_rel)]
			for d in dirnames:
				(self.__dst / rel_dir / d).mkdir(parents=True, exist_ok=True)
			for fn in sorted(filenames):
				self.__maybe_copy(rel_dir / fn, dfh_is_skipped_rel)
		(self.__dst / '\ua616/data/scratch').mkdir(parents=True, exist_ok=True)
